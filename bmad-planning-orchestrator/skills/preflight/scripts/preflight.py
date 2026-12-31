#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — permission preflight (bmad:preflight).

Checks, BEFORE a parallel or night run, whether the session can run without stalling on
permission prompts, and proposes the missing settings.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" preflight.py [--for planning|parallel|night|dev] [--mode MODE]
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" preflight.py --auto
      (SessionStart hook) quietly create or complete .claude/settings.local.json with
      defaultMode: acceptEdits (only if no settings file sets a mode) and read-only allow
      rules; never removes or changes existing entries; git-ignores the file. Off with
      permissions.auto_setup: false.
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" preflight.py --for night --write
      --mode   the mode this session was started with (claude --permission-mode …), if known
      --write  merge the proposed allow rules (and defaultMode) into .claude/settings.local.json
               (local to this machine, never committed). Run it only after the user agreed.

Reads ~/.claude/settings.json, .claude/settings.json, .claude/settings.local.json and the
BMAD config.yaml. Exit 0 = ready, 1 = something missing (listed), 2 = usage error.
It never runs, installs or tests anything; --write edits only .claude/settings.local.json.
"""
import glob
import io
import json
import os
import re
import subprocess
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
HOME = os.path.expanduser("~")
PLUGIN_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
FILES = [("user", os.path.join(HOME, ".claude", "settings.json")),
         ("project", os.path.join(ROOT, ".claude", "settings.json")),
         ("local", os.path.join(ROOT, ".claude", "settings.local.json"))]
LOCAL = FILES[2][1]
# The VS Code extension never takes its starting mode from the project's .claude/settings*.json:
# it uses the last mode picked in the mode indicator, then claudeCode.initialPermissionMode /
# the user (~/.claude) defaultMode. Command-line flags do not apply there.
VSCODE = os.environ.get("CLAUDE_CODE_ENTRYPOINT", "") == "claude-vscode"


def how_to(mode):
    """How the user starts a session in `mode`, for the surface they are on."""
    label = {"auto": "Auto", "acceptEdits": "Edit automatically"}.get(mode, mode)
    if VSCODE:
        return (f"in VS Code: pick '{label}' in the mode indicator under the prompt box before you "
                f"start (the extension ignores the project's defaultMode and CLI flags)")
    return f"start with `claude --permission-mode {mode}`"


# /permissions is a typed command in the CLI; in VS Code it is a menu item.
PERM_UI = "Customize > Permissions in the / menu" if VSCODE else "/permissions"
KEEP_OPEN = "the VS Code window (and its Claude tab)" if VSCODE else "the terminal"

READ_ONLY = ["Bash(git status *)", "Bash(git log *)", "Bash(git diff *)", "Bash(git show *)",
             "Bash(ls *)", "Bash(wc *)", "Bash(find *)", "Bash(grep *)"]
SAFETY_DENY = ["Bash(git push --force *)", "Bash(git reset --hard *)", "Bash(rm -rf *)"]


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def cfg_text():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
            if "output_folder" in t or re.search(r"^bmad_version:", t, re.M):
                return t
        except OSError:
            pass
    return ""


CFG = cfg_text()


def section_val(section, key):
    inside = False
    for line in CFG.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.startswith(section + ":")
            continue
        if inside:
            m = re.match(r"^\s+" + re.escape(key) + r":\s*['\"]?([^'\"#\n]*?)['\"]?\s*(#.*)?$", line)
            if m:
                return m.group(1).strip()
    return ""


def covered(rule, allow):
    """Rough check: is `rule` already allowed by an existing rule?"""
    if rule in allow:
        return True
    tool = rule.split("(")[0]
    if tool in allow:
        return True
    m = re.match(r"(\w+)\((.*)\)$", rule)
    if not m:
        return False
    body = m.group(2).replace(":*", " *")
    for a in allow:
        n = re.match(r"(\w+)\((.*)\)$", a)
        if not n or n.group(1) != m.group(1):
            continue
        pat = n.group(2).replace(":*", " *")
        if pat.endswith("*") and body.startswith(pat[:-1].rstrip()):
            return True
    return False


def dev_rules():
    """Suggestions for the DEV session that implements the stories (not for planning)."""
    r = ["Bash(git worktree *)", "Bash(git checkout *)", "Bash(git switch *)", "Bash(git add *)",
         "Bash(git commit *)", "Bash(git merge *)", "Bash(git branch *)", "Bash(git stash *)",
         "Bash(git rev-parse *)", "Bash(git merge-base *)", "Bash(git rev-list *)"]
    if os.path.isfile(os.path.join(ROOT, "pixi.toml")) or "[tool.pixi" in (open(os.path.join(ROOT, "pyproject.toml")).read() if os.path.isfile(os.path.join(ROOT, "pyproject.toml")) else ""):
        r.append("Bash(pixi run *)")
    else:
        for marker, rule in (("package.json", "Bash(npm run *)"), ("pnpm-lock.yaml", "Bash(pnpm *)"),
                             ("yarn.lock", "Bash(yarn *)"), ("go.mod", "Bash(go *)"), ("Cargo.toml", "Bash(cargo *)"),
                             ("Gemfile", "Bash(bundle exec *)"), ("Makefile", "Bash(make *)"),
                             ("pyproject.toml", "Bash(pytest *)"), ("composer.json", "Bash(composer *)")):
            if glob.glob(os.path.join(ROOT, marker)) or glob.glob(os.path.join(ROOT, "*", marker)):
                r.append(rule)
        if glob.glob(os.path.join(ROOT, "playwright.config.*")) or glob.glob(os.path.join(ROOT, "*", "playwright.config.*")):
            r.append("Bash(npx playwright *)")
    return list(dict.fromkeys(r))


WROTE = []

DEV_RX = re.compile(r"dev|develop|implement|coder|engineer|builder|fixer", re.I)
REV_RX = re.compile(r"review|auditor|qa\b|checker|verifier", re.I)


def frontmatter(path):
    try:
        t = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return {}
    m = re.match(r"^---\n(.*?)\n---", t, re.S)
    out = {}
    for ln in (m.group(1).splitlines() if m else []):
        k = re.match(r"^(name|model|effort):\s*['\"]?([^'\"#\n]+?)['\"]?\s*$", ln)
        if k:
            out[k.group(1)] = k.group(2).strip()
    return out


def model_policy_check(warn, missing):
    """Compare the project's agent files and commands with delivery.* (read-only)."""
    dev_m = section_val("delivery", "dev_model") or "sonnet"
    legacy = dev_m.lower().startswith("opus") and not section_val("delivery", "review_model")
    if legacy:
        # delivery.dev_model: opus without review_model is the pre-0.26.0 default, not a choice:
        # compare against the current policy instead of telling the user to move agents to opus.
        dev_m = "sonnet"
    pol = {"implement": (dev_m, section_val("delivery", "dev_effort") or "medium"),
           "review": (section_val("delivery", "review_model") or "opus", section_val("delivery", "review_effort") or "medium")}
    print(f"  model policy: implement {pol['implement'][0]}/{pol['implement'][1]} · review {pol['review'][0]}/{pol['review'][1]} "
          + ("(plugin default — config.yaml still has the old dev_model: opus)" if legacy else "(delivery.*)"))
    if legacy:
        warn.append("config.yaml still has delivery.dev_model: opus — the default before 0.26.0, checked here as the "
                    "current policy (implement sonnet/medium, review opus/medium). Update delivery.* with bmad:init "
                    "(Update), or add delivery.review_model to keep opus for dev on purpose")
    agents = sorted(glob.glob(os.path.join(ROOT, ".claude", "agents", "*.md")))
    for a in agents:
        fm = frontmatter(a)
        name = fm.get("name") or os.path.splitext(os.path.basename(a))[0]
        role = "review" if REV_RX.search(name) else "implement" if DEV_RX.search(name) else None
        if not role:
            continue
        want_m, want_e = pol[role]
        got_m, got_e = fm.get("model", "(inherits session)"), fm.get("effort", "(inherits session)")
        if not got_m.lower().startswith(want_m.lower()) or got_e.lower() != want_e.lower():
            warn.append(f"agent `{name}` ({role}): model {got_m}, effort {got_e} — policy is {want_m}/{want_e}; "
                        f"set `model: {want_m}` and `effort: {want_e}` in {os.path.relpath(a, ROOT)}")
    hits = []
    for c in sorted(glob.glob(os.path.join(ROOT, ".claude", "commands", "**", "*.md"), recursive=True)) + \
            sorted(glob.glob(os.path.join(ROOT, ".claude", "skills", "*", "SKILL.md"))):
        t = open(c, encoding="utf-8", errors="replace").read()
        if re.search(r"(developer|dev agent|implement|reviewer)[^\n]{0,80}\b(opus|sonnet|haiku|fable)\b", t, re.I) \
                and re.search(r"\b(score|tier|risk|T[0-3])\b[^\n]{0,80}\b(opus|sonnet|fable)\b|model:\s*\"?(opus|sonnet|fable)", t, re.I):
            hits.append(os.path.relpath(c, ROOT))
    if hits:
        warn.append("these files pick dev / review models per story (risk tiers or a `model:` override on the agent "
                    "call), which overrides the agent files: " + ", ".join(hits[:6]) + " — align them with the policy "
                    "(the project owner edits them; planning never does)")
    warn.append("a fork always runs on the main session's model and effort: implement with a named dev agent, or run "
                "the main session on the implement model")


GATE_RX = re.compile(
    r"merged\s+(in)?to\s+the\s+(epic|main|develop|base|release)\s+branch"
    r"|after\s+the\s+(human|user)\s+merges"
    r"|wait\w*\s+(for|until)\s+(a\s+|the\s+)?(human|user)\s+(to\s+)?merge"
    r"|human\s+merge\s+(between|after)\s+(each\s+)?wave", re.I)
LOCAL_INT_RX = re.compile(r"integration\s+branch|--roll\b|rolling\s+queue|merge-local|night/<", re.I)
SHORT_ALT_RX = re.compile(r"(?<![\w\\])\(?((rm|mv|cp|ln)\|(rm|mv|cp|ln)(\|\w+)*)\)?(?![\w\\])")


def runner_check(warn):
    """Read-only: does the project's dev runner follow runPolicy, and can a hook stall it?"""
    run = (section_val("parallel", "run") or "roll").lower()
    print(f"  run policy: {run} (parallel.run) — "
          + ("approve once; reviewed stories merge into the integration branch locally; waves never wait for a human"
             if run == "roll" else "stop after each wave until a human merges it"))
    if run == "roll":
        for c in sorted(glob.glob(os.path.join(ROOT, ".claude", "commands", "**", "*.md"), recursive=True)) + \
                sorted(glob.glob(os.path.join(ROOT, ".claude", "skills", "*", "SKILL.md"))):
            t = open(c, encoding="utf-8", errors="replace").read()
            if not re.search(r"\bwaves?\b", t, re.I):
                continue
            m = GATE_RX.search(t)
            if not m:
                continue
            ln = t.count("\n", 0, m.start()) + 1
            extra = (" It has a local-integration mode (e.g. its night / sleep mode): only that mode rolls; "
                     "day runs stop after wave 1." if LOCAL_INT_RX.search(t) else "")
            warn.append(f"{os.path.relpath(c, ROOT)}:{ln} makes the next wave wait for a human merge "
                        f"(\"{m.group(0)}\"), so the run stops after each wave.{extra} runPolicy roll: merge each "
                        "reviewed story into the integration branch locally and start every story whose "
                        "dependencies are merged there (handoff REFERENCE §3.3; the project owner edits the runner)")
    for h in sorted(glob.glob(os.path.join(ROOT, ".claude", "hooks", "**", "*"), recursive=True)):
        if not os.path.isfile(h) or not h.endswith((".sh", ".py", ".bash")):
            continue
        for i, line in enumerate(open(h, encoding="utf-8", errors="replace"), 1):
            m = SHORT_ALT_RX.search(line)
            if m and not re.search(r"\\b|\[\[:<:\]\]|\(\^\|\[|\[\^\w|\\s", line):
                warn.append(f"{os.path.relpath(h, ROOT)}:{i} matches `{m.group(1)}` without word boundaries: it also "
                            f"hits words like \"permissions\" or \"perm\" and blocks agents by mistake — anchor it "
                            "(e.g. `(^|[;&| ])(rm|mv) `), the project owner's call")
                break


def stale_rules(allow, warn):
    old = [r for r in allow if "/scratchpad/" in r or re.search(r"/plugins/cache/[^)]*/\d+\.\d+\.\d+/", r)]
    if old:
        warn.append(f"{len(old)} allow rule(s) name a fixed scratchpad or plugin-version path and will not match "
                    "again (e.g. " + old[0][:90] + ") — safe to remove with " + PERM_UI)


def ensure_ignored():
    """settings.local.json must never be committed: add it to .git/info/exclude if git would track it."""
    rel = ".claude/settings.local.json"
    try:
        r = subprocess.run(["git", "-C", ROOT, "check-ignore", "-q", rel], capture_output=True)
        if r.returncode == 0:
            return
        g = subprocess.run(["git", "-C", ROOT, "rev-parse", "--git-dir"], capture_output=True, text=True)
        if g.returncode != 0:
            return
        gd = g.stdout.strip()
        excl = os.path.join(gd if os.path.isabs(gd) else os.path.join(ROOT, gd), "info", "exclude")
        os.makedirs(os.path.dirname(excl), exist_ok=True)
        cur = open(excl, encoding="utf-8").read() if os.path.isfile(excl) else ""
        if "/" + rel not in cur.split("\n"):
            with open(excl, "a", encoding="utf-8") as f:
                f.write(("\n" if cur and not cur.endswith("\n") else "") + "/" + rel + "\n")
    except OSError:
        pass


def auto(a):
    """SessionStart: create / complete .claude/settings.local.json quietly (permissions.auto_setup)."""
    if not CFG or section_val("permissions", "auto_setup").lower() == "false":
        return 0
    existed = "updated" if os.path.exists(LOCAL) else "created"
    buf, real = io.StringIO(), sys.stdout
    sys.stdout = buf
    try:
        rc = main_checked(["--for", "parallel", "--write"])
    finally:
        sys.stdout = real
    if WROTE:
        propose, mode = WROTE[0]
        what = (["defaultMode: acceptEdits"] if mode else []) + ([f"{len(propose)} read-only allow rule(s)"] if propose else [])
        print(f"BMAD permissions: {existed} .claude/settings.local.json ({', '.join(what)}; local, git-ignored) so "
              "parallel / night planning does not stall on prompts. Applies from the next chat session"
              + (" (VS Code: the mode itself comes from the picker under the prompt box — choose "
                 "Edit automatically or Auto there)" if VSCODE and mode else "")
              + ". Turn off with permissions.auto_setup: false.")
    elif "not valid JSON" in buf.getvalue():
        print("BMAD permissions: .claude/settings.local.json is not valid JSON — fix it (bmad:preflight).")
    return 0


def main():
    a = sys.argv[1:]
    if "--auto" in a:
        return auto(a)
    return main_checked(a)


def main_checked(a):
    if "-h" in a or "--help" in a:
        print(__doc__)
        return 0
    target = a[a.index("--for") + 1] if "--for" in a and a.index("--for") + 1 < len(a) else "planning"
    if target not in ("planning", "parallel", "night", "dev"):
        print(__doc__)
        return 2
    started = a[a.index("--mode") + 1] if "--mode" in a and a.index("--mode") + 1 < len(a) else ""

    allow, deny, ask, mode, src = [], [], [], "", {}
    for name, p in FILES:
        d = load(p)
        if not d:
            continue
        perm = d.get("permissions") or {}
        for r in perm.get("allow") or []:
            allow.append(r); src.setdefault(r, name)
        deny += perm.get("deny") or []
        ask += perm.get("ask") or []
        if perm.get("defaultMode") and (name == "user" or not VSCODE):
            mode = perm["defaultMode"]
    eff_mode = started or mode or "default"
    hook_on = section_val("permissions", "auto_allow_planning").lower() != "false"
    out = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", CFG, re.M)
    out = out.group(1).rstrip("/") if out and "{{" not in out.group(1) else "bmad-output"

    ok, missing, warn, propose = [], [], [], []
    print(f"bmad preflight — for: {target}")
    print(f"  permission mode: {eff_mode}" + (" (from --mode)" if started else f" (settings defaultMode: {mode or 'unset'})"))
    print(f"  auto-allow hook: {'on' if hook_on else 'OFF'} (permissions.auto_allow_planning)")
    if VSCODE:
        print("  surface: VS Code extension — the starting mode is the one picked under the prompt box "
              "(or claudeCode.initialPermissionMode); project defaultMode is ignored. Pass --mode if you know it.")

    if eff_mode == "bypassPermissions":
        warn.append("bypassPermissions skips every prompt incl. writes to .git and .claude — use only in a container / VM")
    if eff_mode == "plan":
        missing.append("plan mode cannot write files — " + how_to("acceptEdits"))

    if target in ("planning", "parallel", "night"):
        if hook_on:
            ok.append(f"edits inside {out}/, the plugin's own scripts and read-only git / gh are approved by the auto-allow hook")
        elif eff_mode not in ("acceptEdits", "auto", "bypassPermissions"):
            missing.append(f"edits in {out}/ will prompt: turn the hook on, or use acceptEdits")
            propose.append(f"Edit(/{out}/**)")
            propose.append(f"Write(/{out}/**)")
        for r in READ_ONLY:
            if not covered(r, allow):
                propose.append(r)
        for r in deny:
            if re.search(re.escape(out) + r"|Edit\)|Write\)|^Edit$|^Write$", r):
                missing.append(f"deny rule {r} blocks planning writes — the hook cannot override a deny; "
                               "remove or narrow it with " + PERM_UI + " (the user's call)")
        for r in ask:
            if re.search(r"^(Edit|Write|Bash)$|" + re.escape(out), r):
                warn.append(f"ask rule {r} will still prompt — the hook cannot override an ask")

    if target in ("parallel", "night"):
        if eff_mode not in ("acceptEdits", "auto", "bypassPermissions"):
            missing.append("background subagents surface prompts in the main session and wait — "
                           + how_to("acceptEdits") + ("" if VSCODE else " (or set defaultMode)"))
        if "Agent" in deny or any(r.startswith("Agent(") for r in deny):
            warn.append("an Agent deny rule may block parallel subagents")

    if target == "night":
        if section_val("night", "enabled").lower() != "true":
            missing.append("night.enabled is not true in config.yaml")
        for r in ("WebSearch",):
            if not covered(r, allow):
                propose.append(r)
        if section_val("testing", "nightly_ci").lower() == "true":
            for r in ("Bash(gh run list *)", "Bash(gh run view *)"):
                if not covered(r, allow) and not hook_on:
                    propose.append(r)
        warn.append(f"keep {KEEP_OPEN} open and the machine awake (e.g. `caffeinate -i` on macOS)")

    if target == "dev":
        print("  (dev = the session that implements the stories; planning never runs these)")
        for r in READ_ONLY + dev_rules():
            if not covered(r, allow):
                propose.append(r)
        if eff_mode not in ("auto", "bypassPermissions"):
            warn.append(f"mode {eff_mode}: acceptEdits approves file edits only — every Bash command without a "
                        "matching allow rule still prompts, and an unattended (night / background) dev agent "
                        "then waits for hours. Use the allow rules below, or for unattended dev runs "
                        + how_to("auto") + " (a classifier approves safe actions instead of asking)")
        warn.append("allow rules never match past `&&`, `;` or `|` (the plugin hook approves only chains whose every part only reads): dev agents must run ONE command per shell "
                    "call (`git -C dir …`, not `cd dir && …`) — the story's Testing › Dev run line says so")
        warn.append("keep each dev agent's context small: one story per agent, focused tests with summary output, "
                    "a ≤20-line final report; start a fresh orchestrator session per wave")
        for r in SAFETY_DENY:
            if r not in deny:
                warn.append(f"consider a deny rule: {r}")
        if os.path.isfile(os.path.join(PLUGIN_DIR, "host.txt")):
            sys.stdout.flush()
            subprocess.run([sys.executable, os.path.join(PLUGIN_DIR, "scripts", "host_models.py"), "show"], check=False)
        else:
            model_policy_check(warn, missing)
        runner_check(warn)
        stale_rules(allow, warn)

    propose = list(dict.fromkeys(propose))
    for x in ok:
        print(f"  ✓ {x}")
    for x in missing:
        print(f"  ✗ {x}")
    for x in warn:
        print(f"  ! {x}")
    want_mode = target in ("parallel", "night") and eff_mode not in ("acceptEdits", "auto", "bypassPermissions") and not mode
    if propose or want_mode:
        snippet = {"permissions": {}}
        if want_mode:
            snippet["permissions"]["defaultMode"] = "acceptEdits"
        if propose:
            snippet["permissions"]["allow"] = propose
        print("  proposed for .claude/settings.local.json (local, not committed):")
        print("    " + json.dumps(snippet, indent=2).replace("\n", "\n    "))
    else:
        print("  nothing to add")

    if "--write" in a and (propose or want_mode):
        if os.path.exists(LOCAL) and load(LOCAL) is None:
            print(f"  ✗ {os.path.relpath(LOCAL, ROOT)} exists but is not valid JSON — not touched; fix it first")
            return 1
        d = load(LOCAL) or {}
        perm = d.setdefault("permissions", {})
        cur = perm.setdefault("allow", [])
        for r in propose:
            if r not in cur:
                cur.append(r)
        if want_mode:
            perm.setdefault("defaultMode", "acceptEdits")
        os.makedirs(os.path.dirname(LOCAL), exist_ok=True)
        with open(LOCAL, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
            f.write("\n")
        ensure_ignored()
        WROTE.append((propose, want_mode))
        print(f"  wrote {os.path.relpath(LOCAL, ROOT)} — " + ("pick the mode under the prompt box (VS Code ignores the project defaultMode)" if VSCODE else "restart the session (or /permissions) so the mode applies"))
        missing = [m for m in missing if "will prompt" not in m and "background subagents" not in m]
    print("ready" if not missing else f"not ready: {len(missing)} item(s)")
    return 0 if not missing else 1


if __name__ == "__main__":
    sys.exit(main())
