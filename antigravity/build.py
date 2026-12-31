#!/usr/bin/env python3
"""Build the Antigravity (Google, Gemini) edition of this marketplace's plugins.

The Claude Code plugins stay the single source of truth. This script copies each one into
<out>/<plugin>/ and converts what Antigravity reads differently:

  .claude-plugin/plugin.json   -> plugin.json (Antigravity schema; userConfig dropped)
  skills/<x>/SKILL.md          -> skills/<prefix><x>/SKILL.md, frontmatter = name +
                                  description (<= 1024 chars) (+ disable-model-invocation)
  agents/<x>.md                -> agents/<prefix><x>.md, model sonnet/opus/haiku ->
                                  flash/pro/flash_lite, tools -> Antigravity tool names
  hooks/hooks.json             -> hooks.json calling hooks/agy/run.sh, which runs the
                                  ORIGINAL hook scripts through hooks/agy/adapter.py
  (new) rules/AGENTS.md        -> always-on rule: how to read Claude Code names here
  every *.md (not templates)   -> ${CLAUDE_PLUGIN_ROOT} gets a default
                                  ($HOME/.gemini/config/plugins/<plugin>); <plugin>:<name>
                                  skill / agent references -> <prefix><name>

Scripts (.sh / .py) are copied unchanged. Then the build validates the result and exits 1
on an error. Usage (from the repo root):

  bash bmad-planning-orchestrator/scripts/py.sh antigravity/build.py [--out dist/antigravity] [--only bmad]
"""
import argparse
import json
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(REPO, "antigravity")

# source dir, plugin name, skill / agent name prefix on Antigravity, extra rules file
PLUGINS = [
    ("bmad-planning-orchestrator", "bmad", "bmad-", "bmad.md"),
    ("dev-runner", "dev-runner", "dev-runner-", "dev-runner.md"),
    ("bmad-cq-gate", "bmad-cq-gate", "", None),
    ("pixi-env", "pixi-env", "", None),
]
MODEL_MAP = {"sonnet": "flash", "opus": "pro", "haiku": "flash_lite", "fable": "pro", "inherit": "inherit"}
TOOL_MAP = {"Read": "read_file", "Glob": "read_file", "Grep": "read_file", "Edit": "edit_file",
            "MultiEdit": "edit_file", "Write": "write_file", "Bash": "run_command",
            "WebSearch": "search_web", "WebFetch": "search_web"}
# Claude Code hook commands with no meaning on Antigravity (they read Claude's transcript)
DROP_HOOK_COMMANDS = ("context_watch.py",)
# Antigravity event <- Claude Code event
EVENT_MAP = {"SessionStart": "SessionStart", "UserPromptSubmit": "PreInvocation",
             "PreToolUse": "PreToolUse", "PostToolUse": "PostToolUse", "Stop": "Stop"}
SKILL_KEYS = ("name", "description", "disable-model-invocation", "license", "compatibility")
DESC_MAX = 1024
BODY_MAX = 24000
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
COPY_IGNORE = shutil.ignore_patterns(".claude-plugin", "__pycache__", ".DS_Store", "*.pyc")

errors, warnings = [], []


# ---------------------------------------------------------------- frontmatter
def split_frontmatter(text):
    if not text.startswith("---"):
        return None, text
    end = text.find("\n---", 3)
    if end < 0:
        return None, text
    return text[text.index("\n") + 1:end], text[end + 4:].lstrip("\n")


def parse_frontmatter(fm):
    """Minimal YAML for frontmatter: top-level `key: value`, folded / literal blocks,
    quoted scalars and indented continuation lines. Lists come back as text."""
    out, key, buf, style = {}, None, [], None

    def flush():
        if key is None:
            return
        if style in (">", "|"):
            lines = [b.strip() for b in buf]
            val = ("\n" if style == "|" else " ").join(l for l in lines if l or style == "|").strip()
        else:
            val = " ".join(b.strip() for b in buf).strip()
            if len(val) >= 2 and val[0] == val[-1] == "'":
                val = val[1:-1].replace("''", "'")
            elif len(val) >= 2 and val[0] == val[-1] == '"':
                try:
                    val = json.loads(val)
                except ValueError:
                    val = val[1:-1]
        out[key] = val

    for line in fm.splitlines():
        m = re.match(r"^([A-Za-z][\w-]*):(.*)$", line)
        if m and not line.startswith((" ", "\t")):
            flush()
            key, rest = m.group(1), m.group(2).strip()
            style = rest[0] if rest[:1] in (">", "|") else None
            buf = [] if style else ([rest] if rest else [])
        elif key is not None:
            buf.append(line)
    flush()
    return out


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def shorten(desc, limit=DESC_MAX):
    desc = re.sub(r"\s+", " ", desc).strip()
    if len(desc) <= limit:
        return desc
    cut = desc[:limit - 1]
    for sep in (". ", "; ", ", "):
        i = cut.rfind(sep)
        if i > limit * 0.6:
            return cut[:i + 1].rstrip(",; ") + "…"
    return cut.rstrip() + "…"


# ---------------------------------------------------------------- text rewrite
def make_rewriter(name_map, root_default, plugin, prefix):
    prefixes = sorted({k.split(":")[0] for k in name_map}, key=len, reverse=True)
    name_re = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, prefixes)) + r"):([a-z][a-z0-9-]*)")
    root_re = re.compile(r"(?<!\\)\$\{CLAUDE_PLUGIN_ROOT\}|(?<![\\{])\$CLAUDE_PLUGIN_ROOT\b")
    root_expr = "${CLAUDE_PLUGIN_ROOT:-%s}" % root_default
    # skills/<old>/SKILL.md -> skills/<new>/SKILL.md (only SKILL.md moves, see build_skills)
    own = {k.split(":", 1)[1] for k in name_map if k.startswith(plugin + ":")}
    skill_md_re = re.compile(r"(?<![\w-])skills/(" + "|".join(map(re.escape, sorted(own, key=len, reverse=True))) +
                             r")/SKILL\.md") if own and prefix else None

    def rewrite(text):
        text = root_re.sub(lambda m: root_expr, text)
        if skill_md_re:
            text = skill_md_re.sub(lambda m: "skills/%s%s/SKILL.md" % (prefix, m.group(1)), text)
        return name_re.sub(lambda m: name_map.get(m.group(0), m.group(0)), text)
    return rewrite


def collect_names():
    names = {}
    for src, plugin, prefix, _ in PLUGINS:
        for sub in ("skills", "agents"):
            d = os.path.join(REPO, src, sub)
            if not os.path.isdir(d):
                continue
            for e in sorted(os.listdir(d)):
                n = e[:-3] if e.endswith(".md") else e
                if sub == "skills" and not os.path.isfile(os.path.join(d, e, "SKILL.md")):
                    continue
                names["%s:%s" % (plugin, n)] = prefix + n
    return names


# ---------------------------------------------------------------- per plugin
def build_manifest(src, dest, plugin):
    with open(os.path.join(REPO, src, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        m = json.load(f)
    keep = ("displayName", "description", "version", "author", "homepage", "repository", "license", "keywords")
    out = {"name": plugin}
    out.update({k: m[k] for k in keep if k in m})
    with open(os.path.join(dest, "plugin.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return out


def build_skills(dest, prefix, rewrite, root_expr):
    sdir = os.path.join(dest, "skills")
    if not os.path.isdir(sdir):
        return []
    built = []
    for e in sorted(os.listdir(sdir)):
        path = os.path.join(sdir, e, "SKILL.md")
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8") as f:
            fm_text, body = split_frontmatter(f.read())
        fm = parse_frontmatter(fm_text or "")
        name = prefix + (fm.get("name") or e)
        desc = shorten(rewrite(fm.get("description", "")))
        lines = ["---", "name: " + name, "description: " + yaml_str(desc)]
        for k in SKILL_KEYS[2:]:
            if k in fm:
                lines.append("%s: %s" % (k, fm[k]))
        lines.append("---")
        note = ""
        if fm.get("context") == "fork":
            note += ("> **Antigravity:** this skill runs in a forked context in Claude Code. Here, run it "
                     "inside a subagent (`invoke_subagent`; reviews go to `bmad-readiness-auditor`) and "
                     "relay its verdict.\n\n")
        new_path = path
        if name != e:
            # Antigravity wants folder == name, but the scripts reach each other through the
            # original folders (../cq/scripts, $P/skills/help/...). So only SKILL.md moves; its
            # REFERENCE.md, scripts/ and templates/ stay in skills/<e>/.
            os.remove(path)
            os.makedirs(os.path.join(sdir, name))
            new_path = os.path.join(sdir, name, "SKILL.md")
            note += ("> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, "
                     "examples) are in `%s/skills/%s/`; a relative path below means that folder.\n\n"
                     % (root_expr, e))
        with open(new_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n" + note + body)
        built.append((name, desc, new_path))
    return built


def build_agents(dest, prefix):
    adir = os.path.join(dest, "agents")
    if not os.path.isdir(adir):
        return []
    built = []
    for e in sorted(os.listdir(adir)):
        if not e.endswith(".md"):
            continue
        path = os.path.join(adir, e)
        with open(path, encoding="utf-8") as f:
            fm_text, body = split_frontmatter(f.read())
        fm = parse_frontmatter(fm_text or "")
        name = prefix + (fm.get("name") or e[:-3])
        model = MODEL_MAP.get((fm.get("model") or "inherit").strip(), "inherit")
        lines = ["---", "name: " + name, "description: " + yaml_str(re.sub(r"\s+", " ", fm.get("description", "")).strip()),
                 "model: " + model, "mainAgent: false", "subagent: true"]
        if fm.get("tools"):
            tools = []
            for t in re.split(r"[,\s\[\]]+", fm["tools"]):
                t = TOOL_MAP.get(t.strip().strip("'\""))
                if t and t not in tools:
                    tools.append(t)
            if tools:
                lines.append("tools: [" + ", ".join(tools) + "]")
        if fm.get("isolation") == "worktree":
            body = ("> **Antigravity:** the orchestrator created your git worktree and named it at the top "
                    "of your prompt. Run every command in that folder.\n\n") + body
        lines.append("---")
        os.remove(path)
        new_path = os.path.join(adir, name + ".md")
        with open(new_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n" + body)
        built.append((name, model, new_path))
    return built


def rewrite_markdown(dest, rewrite):
    for base, dirs, files in os.walk(dest):
        rel = os.path.relpath(base, dest).split(os.sep)
        if "templates" in rel or rel[:1] == ["rules"]:
            continue
        for fn in files:
            if fn.endswith(".md"):
                p = os.path.join(base, fn)
                with open(p, encoding="utf-8") as f:
                    t = f.read()
                n = rewrite(t)
                if n != t:
                    with open(p, "w", encoding="utf-8") as f:
                        f.write(n)


def build_hooks(src, dest, plugin, name_map):
    hp = os.path.join(REPO, src, "hooks", "hooks.json")
    if not os.path.isfile(hp):
        return
    with open(hp, encoding="utf-8") as f:
        claude = json.load(f).get("hooks", {})
    kept, agy = {}, {"enabled": True}
    for event, groups in claude.items():
        if event not in EVENT_MAP:
            warnings.append("%s: Claude Code hook %s has no Antigravity event; dropped" % (plugin, event))
            continue
        new_groups, tools, total = [], set(), 0
        for g in groups:
            hooks = [h for h in g.get("hooks", []) if not any(d in h.get("command", "") for d in DROP_HOOK_COMMANDS)]
            if len(hooks) < len(g.get("hooks", [])):
                warnings.append("%s: Claude-only %s hook dropped (%s)" % (plugin, event, ", ".join(DROP_HOOK_COMMANDS)))
            if not hooks:
                continue
            new_groups.append(dict(g, hooks=hooks))
            total += sum(int(h.get("timeout", 60)) for h in hooks)
            m = g.get("matcher")
            if not m or m == "*":
                tools.add("*")
            else:
                tools.update(TOOL_MAP[t] for t in m.split("|") if t in TOOL_MAP)
        if not new_groups:
            continue
        kept[event] = new_groups
        handler = {"type": "command", "command": "bash ./hooks/agy/run.sh %s" % EVENT_MAP[event],
                   "timeout": min(max(total + 5, 10), 120)}
        if EVENT_MAP[event] in ("PreToolUse", "PostToolUse"):
            matcher = "*" if "*" in tools else "|".join(sorted(tools))
            agy[EVENT_MAP[event]] = [{"matcher": matcher, "hooks": [handler]}]
        else:
            agy[EVENT_MAP[event]] = [handler]
    os.remove(os.path.join(dest, "hooks", "hooks.json"))
    agy_dir = os.path.join(dest, "hooks", "agy")
    os.makedirs(agy_dir, exist_ok=True)
    shutil.copy2(os.path.join(HERE, "hook_adapter.py"), os.path.join(agy_dir, "adapter.py"))
    shutil.copy2(os.path.join(HERE, "run.sh"), os.path.join(agy_dir, "run.sh"))
    for fn in ("adapter.py", "run.sh"):
        os.chmod(os.path.join(agy_dir, fn), 0o755)
    prefixes = sorted({k.split(":")[0] for k in name_map}, key=len, reverse=True)
    with open(os.path.join(agy_dir, "config.json"), "w", encoding="utf-8") as f:
        json.dump({"plugin": plugin, "prefixes": prefixes, "names": name_map, "hooks": kept},
                  f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(os.path.join(dest, "hooks.json"), "w", encoding="utf-8") as f:
        json.dump({plugin: agy}, f, indent=2)
        f.write("\n")


def build_rules(dest, plugin, extra):
    with open(os.path.join(dest, "host.txt"), "w", encoding="utf-8") as f:
        f.write("antigravity\n")   # read by scripts run from a shell, where no hook sets BMAD_HOST
    with open(os.path.join(HERE, "rules", "common.md"), encoding="utf-8") as f:
        text = f.read()
    text = text.replace("{{PLUGIN}}", plugin).replace(
        "{{ROOT}}", "$HOME/.gemini/config/plugins/" + plugin)
    if extra:
        with open(os.path.join(HERE, "rules", extra), encoding="utf-8") as f:
            text += f.read()
    os.makedirs(os.path.join(dest, "rules"), exist_ok=True)
    with open(os.path.join(dest, "rules", "AGENTS.md"), "w", encoding="utf-8") as f:
        f.write(text)
    return len(text)


# ---------------------------------------------------------------- validation
def validate(plugin, dest, skills, agents):
    with open(os.path.join(dest, "plugin.json"), encoding="utf-8") as f:
        m = json.load(f)
    if not NAME_RE.match(m.get("name", "")):
        errors.append("%s: plugin name is not kebab-case" % plugin)
    if os.path.isfile(os.path.join(dest, "hooks.json")):
        json.load(open(os.path.join(dest, "hooks.json"), encoding="utf-8"))
    for name, desc, path in skills:
        if not NAME_RE.match(name) or len(name) > 64:
            errors.append("%s: skill name %r is not kebab-case <= 64" % (plugin, name))
        if os.path.basename(os.path.dirname(path)) != name:
            errors.append("%s: skill %s folder does not match its name" % (plugin, name))
        if not 1 <= len(desc) <= DESC_MAX:
            errors.append("%s: skill %s description is %d chars" % (plugin, name, len(desc)))
        size = os.path.getsize(path)
        if size > BODY_MAX:
            warnings.append("%s: skill %s SKILL.md is %d bytes (> %d, truncated when preloaded)" % (plugin, name, size, BODY_MAX))
    for name, model, path in agents:
        if not NAME_RE.match(name):
            errors.append("%s: agent name %r is not kebab-case" % (plugin, name))
    leak = re.compile(r"(?<!\\)\$\{CLAUDE_PLUGIN_ROOT\}")
    for base, _, files in os.walk(dest):
        rel = os.path.relpath(base, dest).split(os.sep)
        if "templates" in rel or rel[:1] == ["rules"]:
            continue
        for fn in files:
            if fn.endswith(".md"):
                with open(os.path.join(base, fn), encoding="utf-8") as f:
                    if leak.search(f.read()):
                        errors.append("%s: %s still has a bare ${CLAUDE_PLUGIN_ROOT}" % (plugin, os.path.relpath(os.path.join(base, fn), dest)))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(REPO, "dist", "antigravity"))
    ap.add_argument("--only", action="append", help="plugin name to build (repeatable)")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    name_map = collect_names()
    os.makedirs(out, exist_ok=True)
    for src, plugin, prefix, extra in PLUGINS:
        if args.only and plugin not in args.only:
            continue
        dest = os.path.join(out, plugin)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        shutil.copytree(os.path.join(REPO, src), dest, ignore=COPY_IGNORE)
        root_default = "$HOME/.gemini/config/plugins/" + plugin
        rewrite = make_rewriter(name_map, root_default, plugin, prefix)
        manifest = build_manifest(src, dest, plugin)
        rewrite_markdown(dest, rewrite)
        skills = build_skills(dest, prefix, rewrite, "${CLAUDE_PLUGIN_ROOT:-%s}" % root_default)
        agents = build_agents(dest, prefix)
        build_hooks(src, dest, plugin, name_map)
        rules_len = build_rules(dest, plugin, extra)
        validate(plugin, dest, skills, agents)
        budget = sum(len(d) for _, d, _ in skills) + rules_len
        print("%-13s %s  %2d skills  %d agents  ~%d tokens always loaded (descriptions + rules)" % (
            plugin, manifest.get("version", "?"), len(skills), len(agents), budget // 4))
    for w in warnings:
        print("warning: " + w)
    for e in errors:
        print("ERROR: " + e)
    print("built into %s%s" % (out, "" if not errors else " (with errors)"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
