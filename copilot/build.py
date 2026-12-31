#!/usr/bin/env python3
"""Build the VS Code GitHub Copilot edition of this marketplace's plugins.

The Claude Code plugins stay the single source of truth. This script copies each one into
<out>/<plugin>/ and converts what VS Code GitHub Copilot reads differently:

  .claude-plugin/plugin.json   -> plugin.json (Agent Plugins 1.0 schema; userConfig dropped)
  skills/<x>/SKILL.md          -> skills/<prefix><x>/SKILL.md, frontmatter = name +
                                  description (<= 1024 chars) (+ argument-hint /
                                  user-invocable / disable-model-invocation / license /
                                  compatibility)
  agents/<x>.md                -> com.github.copilot/agents/<prefix><x>.agent.md,
                                  tools -> VS Code Copilot tool aliases (read, search,
                                  edit, execute, web), user-invocable: false
  hooks/hooks.json             -> com.github.copilot/hooks/hooks.json calling
                                  hooks/copilot/run.sh, which runs the ORIGINAL hook
                                  scripts through hooks/copilot/adapter.py
  (new) instructions/<plugin>-copilot.instructions.md
                               -> always-on instruction (applyTo: "**"): how to read
                                  Claude Code names, tools, models, paths and UI here
  every *.md (not templates)   -> ${CLAUDE_PLUGIN_ROOT} gets a default
                                  ($HOME/.copilot/plugins/<plugin>); <plugin>:<name>
                                  skill / agent references stay as in Claude Code
  (new) .github/plugin/marketplace.json
                               -> marketplace manifest at <out> for VS Code
                                  chat.plugins.marketplaces

Scripts (.sh / .py) are copied unchanged. Then the build validates the result and exits 1
on an error. Usage (from the repo root):

  bash bmad-planning-orchestrator/scripts/py.sh copilot/build.py [--out dist/copilot] [--only bmad]
"""
import argparse
import json
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(REPO, "copilot")

# source dir, plugin name, skill / agent name prefix on Copilot, extra rules file.
# No prefix: Copilot (CLI and VS Code) puts the plugin name in front itself, so skill `prd` of
# plugin `bmad` is /bmad:prd, the same command as in Claude Code. A prefix here would make it
# /bmad:bmad-prd.
PLUGINS = [
    ("bmad-planning-orchestrator", "bmad", "", "bmad.md"),
    ("dev-runner", "dev-runner", "", "dev-runner.md"),
    ("bmad-cq-gate", "bmad-cq-gate", "", None),
    ("pixi-env", "pixi-env", "", None),
]
# VS Code Copilot .agent.md built-in tool aliases
TOOL_MAP = {
    "Read": "read",
    "Glob": "search",
    "Grep": "search",
    "Edit": "edit",
    "MultiEdit": "edit",
    "Write": "edit",
    "NotebookEdit": "edit",
    "Bash": "execute",
    "PowerShell": "execute",
    "WebSearch": "web",
    "WebFetch": "web",
}
# Claude Code hook commands with no meaning on Copilot (they read Claude's transcript)
DROP_HOOK_COMMANDS = ("context_watch.py",)
# VS Code Copilot hook events (PascalCase, matching VS Code Copilot hooks v1)
EVENT_MAP = {
    "SessionStart": "SessionStart",
    "UserPromptSubmit": "UserPromptSubmit",
    "PreToolUse": "PreToolUse",
    "PostToolUse": "PostToolUse",
    "Stop": "Stop",
}
SKILL_KEYS = (
    "name",
    "description",
    "argument-hint",
    "user-invocable",
    "disable-model-invocation",
    "license",
    "compatibility",
)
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
    skill_md_re = re.compile(
        r"(?<![\w-])skills/(" + "|".join(map(re.escape, sorted(own, key=len, reverse=True))) + r")/SKILL\.md"
    ) if own and prefix else None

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
    out = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": plugin,
    }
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
            note += (
                "> **VS Code Copilot:** this skill runs in a forked context in Claude Code. Here, "
                "delegate it to a subagent (reviews go to the `bmad:readiness-auditor` custom agent) "
                "and relay its verdict.\n\n"
            )
        new_path = path
        if name != e:
            # VS Code Copilot (agentskills.io) requires folder == name, while the scripts reach
            # each other through the original folders (../cq/scripts, $P/skills/help/...). So
            # only SKILL.md moves; its REFERENCE.md, scripts/ and templates/ stay in skills/<e>/.
            os.remove(path)
            os.makedirs(os.path.join(sdir, name))
            new_path = os.path.join(sdir, name, "SKILL.md")
            note += (
                "> **VS Code Copilot:** this skill's own files (REFERENCE.md, scripts/, templates/, "
                "examples) are in `%s/skills/%s/`; a relative path below means that folder.\n\n"
                % (root_expr, e)
            )
        with open(new_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n" + note + body)
        built.append((name, desc, new_path))
    return built


def build_agents(dest, prefix):
    adir = os.path.join(dest, "agents")
    if not os.path.isdir(adir):
        return []
    copilot_adir = os.path.join(dest, "com.github.copilot", "agents")
    os.makedirs(copilot_adir, exist_ok=True)
    built = []
    for e in sorted(os.listdir(adir)):
        if not e.endswith(".md"):
            continue
        path = os.path.join(adir, e)
        with open(path, encoding="utf-8") as f:
            fm_text, body = split_frontmatter(f.read())
        fm = parse_frontmatter(fm_text or "")
        name = prefix + (fm.get("name") or e[:-3])
        orig_model = (fm.get("model") or "inherit").strip()
        desc = re.sub(r"\s+", " ", fm.get("description", "")).strip()
        lines = [
            "---",
            "name: " + name,
            "description: " + yaml_str(desc),
            "user-invocable: false",
        ]
        if fm.get("tools"):
            tools = []
            for t in re.split(r"[,\s\[\]]+", fm["tools"]):
                mapped = TOOL_MAP.get(t.strip().strip("'\""))
                if mapped and mapped not in tools:
                    tools.append(mapped)
            if tools:
                lines.append("tools: [" + ", ".join("'%s'" % t for t in tools) + "]")
        # Never write `model:` here, not even a fallback list: on an account that can only use Auto,
        # Copilot CLI 1.0.129 then fails every call of the agent (400 "model is not supported").
        notes = []
        if orig_model in ("opus", "sonnet", "haiku"):
            notes.append(
                "> **Copilot:** role: **%s**. Runs on the conversation's model unless the caller passes one."
                % ("review" if orig_model == "opus" else "implement / plan")
            )
        if fm.get("isolation") == "worktree":
            notes.append(
                "> **VS Code Copilot:** the orchestrator created your git worktree and named it at the "
                "top of your prompt. Run every command in that folder."
            )
        lines.append("---")
        prefix_notes = ("\n\n".join(notes) + "\n\n") if notes else ""
        os.remove(path)
        new_path = os.path.join(copilot_adir, name + ".agent.md")
        with open(new_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n" + prefix_notes + body)
        built.append((name, orig_model, new_path))
    # Remove now-empty legacy agents/ directory
    try:
        os.rmdir(adir)
    except OSError:
        pass
    return built


def rewrite_markdown(dest, rewrite):
    for base, dirs, files in os.walk(dest):
        rel = os.path.relpath(base, dest).split(os.sep)
        if "templates" in rel or rel[:1] == ["instructions"]:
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
    kept, copilot_hooks = {}, {}
    for event, groups in claude.items():
        if event not in EVENT_MAP:
            warnings.append("%s: Claude Code hook %s has no Copilot event; dropped" % (plugin, event))
            continue
        new_groups, total = [], 0
        for g in groups:
            hooks = [h for h in g.get("hooks", []) if not any(d in h.get("command", "") for d in DROP_HOOK_COMMANDS)]
            if len(hooks) < len(g.get("hooks", [])):
                warnings.append("%s: Claude-only %s hook dropped (%s)" % (plugin, event, ", ".join(DROP_HOOK_COMMANDS)))
            if not hooks:
                continue
            new_groups.append(dict(g, hooks=hooks))
            total += sum(int(h.get("timeout", 60)) for h in hooks)
        if not new_groups:
            continue
        kept[event] = new_groups
        ev = EVENT_MAP[event]
        copilot_hooks[ev] = [
            {
                "type": "command",
                "command": 'bash "${PLUGIN_ROOT}/hooks/copilot/run.sh" %s' % ev,
                "timeout": min(max(total + 5, 10), 120),
            }
        ]
    os.remove(os.path.join(dest, "hooks", "hooks.json"))
    cp_dir = os.path.join(dest, "hooks", "copilot")
    os.makedirs(cp_dir, exist_ok=True)
    shutil.copy2(os.path.join(HERE, "hook_adapter.py"), os.path.join(cp_dir, "adapter.py"))
    shutil.copy2(os.path.join(HERE, "run.sh"), os.path.join(cp_dir, "run.sh"))
    for fn in ("adapter.py", "run.sh"):
        os.chmod(os.path.join(cp_dir, fn), 0o755)
    prefixes = sorted({k.split(":")[0] for k in name_map}, key=len, reverse=True)
    with open(os.path.join(cp_dir, "config.json"), "w", encoding="utf-8") as f:
        json.dump(
            {"plugin": plugin, "prefixes": prefixes, "names": name_map, "hooks": kept},
            f,
            indent=2,
            ensure_ascii=False,
        )
        f.write("\n")
    copilot_hooks_dir = os.path.join(dest, "com.github.copilot", "hooks")
    os.makedirs(copilot_hooks_dir, exist_ok=True)
    with open(os.path.join(copilot_hooks_dir, "hooks.json"), "w", encoding="utf-8") as f:
        json.dump({"version": 1, "hooks": copilot_hooks}, f, indent=2)
        f.write("\n")


def build_instructions(dest, plugin, extra):
    with open(os.path.join(dest, "host.txt"), "w", encoding="utf-8") as f:
        f.write("copilot\n")   # read by scripts run from a shell, where no hook sets BMAD_HOST
    with open(os.path.join(HERE, "rules", "common.md"), encoding="utf-8") as f:
        text = f.read()
    text = text.replace("{{PLUGIN}}", plugin).replace("{{ROOT}}", "$HOME/.copilot/plugins/" + plugin)
    if extra:
        with open(os.path.join(HERE, "rules", extra), encoding="utf-8") as f:
            text += f.read()
    header = "---\napplyTo: \"**\"\n---\n\n"
    idir = os.path.join(dest, "instructions")
    os.makedirs(idir, exist_ok=True)
    out_path = os.path.join(idir, "%s-copilot.instructions.md" % plugin)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + text)
    return len(text)


def build_marketplace(out, built_plugins):
    with open(os.path.join(REPO, ".claude-plugin", "marketplace.json"), encoding="utf-8") as f:
        src_m = json.load(f)
    by_name = {p["name"]: p for p in src_m.get("plugins", [])}
    entries = []
    for plugin, manifest in built_plugins:
        meta = by_name.get(plugin, {})
        entries.append(
            {
                "name": plugin,
                "source": "./" + plugin,
                "description": manifest.get("description", meta.get("description", "")),
                "version": manifest.get("version", meta.get("version", "0.0.0")),
                "category": meta.get("category", "workflow"),
                "keywords": manifest.get("keywords", meta.get("keywords", [])),
            }
        )
    mkt = {
        "name": src_m.get("name", "bmad-method-harness") + "-copilot",
        "owner": src_m.get("owner", {}),
        "description": src_m.get("description", "") + " (VS Code GitHub Copilot edition)",
        "version": src_m.get("version", "0.0.0"),
        "plugins": entries,
    }
    mdir = os.path.join(out, ".github", "plugin")
    os.makedirs(mdir, exist_ok=True)
    with open(os.path.join(mdir, "marketplace.json"), "w", encoding="utf-8") as f:
        json.dump(mkt, f, indent=2, ensure_ascii=False)
        f.write("\n")


# ---------------------------------------------------------------- validation
def validate(plugin, dest, skills, agents):
    with open(os.path.join(dest, "plugin.json"), encoding="utf-8") as f:
        m = json.load(f)
    if not NAME_RE.match(m.get("name", "")):
        errors.append("%s: plugin name is not kebab-case" % plugin)
    hpath = os.path.join(dest, "com.github.copilot", "hooks", "hooks.json")
    if os.path.isfile(hpath):
        hj = json.load(open(hpath, encoding="utf-8"))
        if hj.get("version") != 1 or not isinstance(hj.get("hooks"), dict):
            errors.append("%s: hooks.json must have version=1 and hooks object" % plugin)
    for name, desc, path in skills:
        if not NAME_RE.match(name) or len(name) > 64:
            errors.append("%s: skill name %r is not kebab-case <= 64" % (plugin, name))
        if os.path.basename(os.path.dirname(path)) != name:
            errors.append("%s: skill %s folder does not match its name" % (plugin, name))
        if not 1 <= len(desc) <= DESC_MAX:
            errors.append("%s: skill %s description is %d chars" % (plugin, name, len(desc)))
        size = os.path.getsize(path)
        if size > BODY_MAX:
            warnings.append(
                "%s: skill %s SKILL.md is %d bytes (> %d, may be truncated)" % (plugin, name, size, BODY_MAX)
            )
    for name, model, path in agents:
        if not NAME_RE.match(name):
            errors.append("%s: agent name %r is not kebab-case" % (plugin, name))
        if not path.endswith(".agent.md"):
            errors.append("%s: agent %s must end with .agent.md" % (plugin, name))
    leak = re.compile(r"(?<!\\)\$\{CLAUDE_PLUGIN_ROOT\}")
    for base, _, files in os.walk(dest):
        rel = os.path.relpath(base, dest).split(os.sep)
        if "templates" in rel or rel[:1] == ["instructions"]:
            continue
        for fn in files:
            if fn.endswith(".md"):
                with open(os.path.join(base, fn), encoding="utf-8") as f:
                    if leak.search(f.read()):
                        errors.append(
                            "%s: %s still has a bare ${CLAUDE_PLUGIN_ROOT}"
                            % (plugin, os.path.relpath(os.path.join(base, fn), dest))
                        )


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(REPO, "dist", "copilot"))
    ap.add_argument("--only", action="append", help="plugin name to build (repeatable)")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    name_map = collect_names()
    os.makedirs(out, exist_ok=True)
    built_plugins = []
    for src, plugin, prefix, extra in PLUGINS:
        if args.only and plugin not in args.only:
            continue
        dest = os.path.join(out, plugin)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        shutil.copytree(os.path.join(REPO, src), dest, ignore=COPY_IGNORE)
        root_default = "$HOME/.copilot/plugins/" + plugin
        rewrite = make_rewriter(name_map, root_default, plugin, prefix)
        manifest = build_manifest(src, dest, plugin)
        rewrite_markdown(dest, rewrite)
        skills = build_skills(dest, prefix, rewrite, "${CLAUDE_PLUGIN_ROOT:-%s}" % root_default)
        agents = build_agents(dest, prefix)
        build_hooks(src, dest, plugin, name_map)
        rules_len = build_instructions(dest, plugin, extra)
        validate(plugin, dest, skills, agents)
        built_plugins.append((plugin, manifest))
        budget = sum(len(d) for _, d, _ in skills) + rules_len
        print(
            "%-13s %s  %2d skills  %d agents  ~%d tokens always loaded (descriptions + instructions)"
            % (plugin, manifest.get("version", "?"), len(skills), len(agents), budget // 4)
        )
    if built_plugins:
        build_marketplace(out, built_plugins)
    for w in warnings:
        print("warning: " + w)
    for e in errors:
        print("ERROR: " + e)
    print("built into %s%s" % (out, "" if not errors else " (with errors)"))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
