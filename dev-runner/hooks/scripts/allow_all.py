#!/usr/bin/env python3
"""dev-runner — PreToolUse permission hook: allow-all with a safety floor, and a log.

Reads the hook JSON on stdin. Never runs the command it looks at.

Always (when the project has a config.yaml with output_folder, or allow_all is on for the machine):
  - approves this plugin's own scripts (runner.py: run state, local merges, and pushes of the run's
    integration branch after the user's OK) and read-only inspection;
  - always ASKS for `runner.py publish --yes`: that prompt is the user's one OK to push and open the PR.
allow_all is ON when the project's config.yaml says `dev_runner.allow_all: true`, or when it says
nothing and the machine-wide file ~/.claude/dev-runner.yaml says `allow_all: true`
(a project's explicit `false` always wins). When it is on:
  - approves every other Bash command and every file edit inside the project, EXCEPT the
    floor below, which is turned into a normal prompt ("ask") even in Auto mode;
  - with `log: true` (default) appends every decision to <output>/.local/dev-run/permission-log.jsonl
    (local, git-ignored), or, in a project without the planning plugin, to
    ~/.claude/dev-runner/logs/<project>-<hash>/permission-log.jsonl.
  - also approves WebFetch / WebSearch (research) and Read / Glob / Grep outside the project
    (reads inside it never prompt anyway), except credential folders (~/.ssh, ~/.aws, …);
Floor (always asks):
  git push / force / reset --hard / clean -f / branch -D / filter-branch / update-ref -d,
  rm -r outside the project (absolute, ~, ..), sudo, curl|wget piped to a shell, dd / mkfs,
  chmod -R 777, deploy and release tools (kubectl, terraform apply|destroy, helm install|
  upgrade|uninstall, docker push, npm|pnpm|yarn publish, gh release),
  anything that posts to GitHub (gh pr / issue comment, review, create, merge, edit, close…;
  gh api with a write method or fields, except a GraphQL query that is not a mutation),
  edits outside the project or the temp folder, edits of .git/ and .claude/settings*.json.
  `edit_dirs:` in ~/.claude/dev-runner.yaml (a list of absolute folders; never read from a project,
  so a repository cannot widen its own reach) lets edits into those folders through as well, except
  handoff-manifest.json, anything in .local/, .git/ and .claude/settings*.json there.
Deny / ask rules in the user's settings still win over this hook.
Windows: paths are compared case-insensitively with / separators. PowerShell commands only get
the floor (an "ask" when they hit it); they are never auto-approved, because the checks read
bash syntax: dev runs use the Bash tool (Git Bash).
"""
import datetime
import json
import os
import re
import sys
import tempfile

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def npath(p):
    """Absolute, resolved path for comparisons; on Windows lower-case with / separators."""
    p = os.path.realpath(os.path.expanduser(p))
    return os.path.normcase(p).replace("\\", "/") if os.name == "nt" else p


ROOT_N = npath(ROOT)
PLUGIN = os.path.realpath(os.path.join(os.path.dirname(__file__), "..", ".."))

FLOOR_BASH = [
    (r"\bgit\b[^;&|\n]*\bpush\b", "git push (only runner.py publish pushes the run's branch)"),
    (r"\bgit\b[^;&|\n]*\breset\b[^;&|\n]*--hard\b", "git reset --hard"),
    (r"\bgit\b[^;&|\n]*\bclean\b[^;&|\n]*\s-[a-zA-Z]*f", "git clean -f"),
    (r"\bgit\b[^;&|\n]*\bbranch\b[^;&|\n]*\s-(D|d|-delete)\b", "deleting a branch"),
    (r"\bgit\b[^;&|\n]*\b(filter-branch|filter-repo)\b", "history rewrite"),
    (r"\bgit\b[^;&|\n]*\bupdate-ref\b[^;&|\n]*\s-d\b", "deleting a ref"),
    (r"\brm\b[^;&|\n]*\s-[a-zA-Z]*[rR][a-zA-Z]*\b[^;&|\n]*\s(/|~|\$HOME|\.\.)", "rm -r outside the project"),
    (r"(^|[;&|(\s])sudo\b", "sudo"),
    (r"\b(curl|wget)\b[^;&\n]*\|\s*(ba|z|da)?sh\b", "piping a download into a shell"),
    (r"(^|[;&|\s])(dd\s+if=|mkfs)", "disk write"),
    (r"\bchmod\b[^;&|\n]*-R[^;&|\n]*\b777\b", "chmod -R 777"),
    (r"(^|[;&|\s])kubectl\b", "kubectl (cluster)"),
    (r"\bterraform\s+(apply|destroy)\b", "terraform apply / destroy"),
    (r"\bhelm\s+(install|upgrade|uninstall|delete|rollback)\b", "helm release change"),
    (r"\bdocker\s+push\b", "docker push"),
    (r"\b(npm|pnpm|yarn)\s+publish\b", "package publish"),
    (r"\bgh\s+(pr|issue)\s+(create|merge|comment|review|edit|close|reopen|ready|lock|delete)\b", "posting to GitHub (gh pr / issue write)"),
    (r"\bgh\s+release\b", "gh release"),
    (r"\bgh\s+(repo|secret|variable|workflow|run|label|gist|ssh-key|gpg-key|cache|ruleset|project|org)\s+"
     r"(?!(view|list|ls|status|watch|download|clone)\b)[a-z]", "GitHub write (gh repo / secret / workflow / run …)"),
    (r"\brm\b[^;&|\n]*\s-[a-zA-Z]*[rR][^;&|\n]*(\s|/)\.git(\s|/|$)", "deleting .git"),
]


SECRET_READ = re.compile(r"(^|/)(\.ssh|\.aws|\.gnupg|\.kube|\.docker|\.config/gh|\.netrc|Keychains)(/|$)")


def gh_api_write(cmd):
    """gh api that writes: an explicit non-GET method, or fields / input (which make it a POST),
    except a GraphQL query that is not a mutation."""
    for seg in re.split(r"[;&|\n]", cmd):
        if not re.search(r"\bgh\s+api\b", seg):
            continue
        if re.search(r"(-X|--method)\s*=?\s*(POST|PATCH|PUT|DELETE)\b", seg, re.I):
            return True
        if re.search(r"\s(-f|-F|--field|--raw-field|--input)(\s|=)", seg):
            if re.search(r"\bgh\s+api\s+graphql\b", seg) and not re.search(r"\bmutation\b", seg):
                continue
            return True
    return False


def cfg_text():
    import glob
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        if "output_folder" in t:
            return t
    return ""


def cfg(text, section, key):
    inside = False
    for line in text.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.split(":", 1)[0].strip() == section
            continue
        m = re.match(r"^\s+" + re.escape(key) + r":\s*(.*)$", line)
        if inside and m:
            return re.sub(r"(^|\s+)#.*$", "", m.group(1)).strip().strip("\"'").lower()
    return ""


def where(data, subject):
    """The worktree a call runs in and its branch (story/…, fix/…, resolve/…), for the log.
    Only paths under .claude/worktrees/ or .worktrees/ are looked up (one cheap git call)."""
    import subprocess
    for cand in (subject if os.path.isabs(subject) else "", data.get("cwd") or ""):
        cand = cand.replace("\\", "/")
        m = re.match(r"^(.*?/(?:\.claude/worktrees|\.worktrees)/[^/]+)", cand)
        if m:
            wt = m.group(1)
            try:
                b = subprocess.run(["git", "-C", wt, "rev-parse", "--abbrev-ref", "HEAD"],
                                   capture_output=True, text=True, timeout=3).stdout.strip()
            except (OSError, subprocess.SubprocessError):
                b = ""
            return os.path.basename(wt), b
    return "", ""


def exclude_local(rel):
    """Keep <output>/.local/ out of git (.git/info/exclude); the log is never committed."""
    import subprocess
    try:
        gd = subprocess.run(["git", "-C", ROOT, "rev-parse", "--git-common-dir"],
                            capture_output=True, text=True).stdout.strip()
        if not gd:
            return
        path = os.path.join(gd if os.path.isabs(gd) else os.path.join(ROOT, gd), "info", "exclude")
        cur = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
        line = "/" + rel.strip("/") + "/"
        if line not in cur.split("\n"):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(("\n" if cur and not cur.endswith("\n") else "") + line + "\n")
    except OSError:
        pass


USER_CFG = os.path.join(os.path.expanduser("~"), ".claude", "dev-runner.yaml")


def user_val(key):
    """`key: value` from the machine-wide ~/.claude/dev-runner.yaml (flat keys)."""
    try:
        for line in open(USER_CFG, encoding="utf-8"):
            m = re.match(r"^\s*" + re.escape(key) + r":\s*(.*)$", line)
            if m:
                return re.sub(r"(^|\s+)#.*$", "", m.group(1)).strip().strip("\"'").lower()
    except OSError:
        pass
    return ""


def edit_dirs():
    """Folders outside the project the user opened for edits: `edit_dirs:` in the machine-wide file only.
    One path per `- ` line. Relative paths, the disk root, the home folder and its parents are ignored."""
    out, on = [], False
    try:
        lines = open(USER_CFG, encoding="utf-8").read().splitlines()
    except OSError:
        return out
    home = npath("~")
    for line in lines:
        if re.match(r"^edit_dirs:\s*(#.*)?$", line):
            on = True
            continue
        m = re.match(r"^\s*-\s+(.+?)\s*$", line)
        if on and m:
            raw = re.sub(r"\s+#.*$", "", m.group(1)).strip().strip("\"'")
            p = npath(raw)
            if os.path.isabs(os.path.expanduser(raw)) and os.path.dirname(p) != p and not inside(home, p):
                out.append(p)
        elif line.strip() and not line.lstrip().startswith("#"):
            on = False
    return out


def setting(text, key, default):
    """Project config.yaml wins when it sets the key; else the machine-wide file; else default."""
    v = cfg(text, "dev_runner", key) if text else ""
    if v in ("true", "false"):
        return v
    v = user_val(key)
    return v if v in ("true", "false") else default


def log_dir(text):
    if text:
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", text, re.M)
        out = os.path.join(ROOT, m.group(1).rstrip("/") if m and "{{" not in m.group(1) else "bmad-output")
        return os.path.join(out, ".local", "dev-run"), True
    import hashlib
    tag = os.path.basename(ROOT) + "-" + hashlib.sha1(ROOT.encode()).hexdigest()[:6]
    return os.path.join(os.path.expanduser("~"), ".claude", "dev-runner", "logs", tag), False


def decide(decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": decision,
                                             "permissionDecisionReason": "dev-runner: " + reason}}))


def own_script(cmd):
    """The runner's own script, also when written as a shell function (R() { … runner.py "$@"; }; R next)
    or chained with read-only look-arounds (… runner.py next; git worktree list | grep story/)."""
    c = cmd.strip()
    roots = "(" + "|".join([re.escape(PLUGIN), r"\$\{CLAUDE_PLUGIN_ROOT\}", r"\$CLAUDE_PLUGIN_ROOT"]) + ")"
    call = r'bash\s+"?' + roots + r'/scripts/py\.sh"?\s+"?' + roots + r'/scripts/runner\.py"?'
    if ".." in c:
        return False
    if re.match("^" + call + r"(\s|$)", c) and not re.search(r"[;&|`<>]|\$\(|\n", c):
        return True
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import readonly_cmd
    m = re.match(r"^(\w+)\s*\(\)\s*\{\s*" + call + r'\s+"\$@"\s*;?\s*\}\s*;?\s*(.*)$', c, re.S)
    if m:
        name, rest = m.group(1), m.group(m.lastindex)
        return not rest.strip() or readonly_cmd.check(rest, extra={name})
    if re.search(call, c):
        return readonly_cmd.check(re.sub(call, "__runner__", c), extra={"__runner__"})
    return False


def inside(path, base):
    return path == base or path.startswith(base.rstrip("/") + "/")


def edit_floor(path):
    p = npath(path)
    tmps = [npath(t) for t in ("/tmp", os.environ.get("TMPDIR", "/tmp"), tempfile.gettempdir())]
    if not (inside(p, ROOT_N) or any(inside(p, t) for t in tmps)):
        base = next((d for d in edit_dirs() if inside(p, d)), "")
        if not base:
            return "edit outside the project"
        low = p.lower()  # macOS and Windows file names ignore case
        if re.search(r"/\.git(/|$)", low):
            return "edit inside .git/"
        if re.search(r"/\.claude/settings(\.local)?\.json$", low):
            return "edit of Claude permission settings"
        if re.search(r"/\.local(/|$)", low[len(base):]) or low.endswith("/handoff-manifest.json"):
            return "edit of another run's state or handoff"
        return ""
    rel = p[len(ROOT_N):].lstrip("/") if inside(p, ROOT_N) else p
    if rel == ".git" or rel.startswith(".git/") or "/.git/" in "/" + rel:
        return "edit inside .git/"
    if re.match(r"^\.claude/settings(\.local)?\.json$", rel):
        return "edit of Claude permission settings"
    return ""


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    text = cfg_text()
    on = setting(text, "allow_all", "false") == "true"
    if not text and not on:
        return 0
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    shell = tool in ("Bash", "PowerShell")
    cmd = ti.get("command", "") if shell else ""
    if shell and re.search(r"runner\.py\"?\s+publish\b[^\n]*--yes", cmd):
        decide("ask", "first push of this run and the PR: this prompt is the user's one OK")
        return 0
    if shell and re.search(r"runner\.py[\"']?\s+allow-all\s+on\b", cmd):
        decide("ask", "turning allow_all on is the user's own call")
        return 0
    if shell and re.search(r"runner\.py[\"']?\s+test-env\s+set(-cleanup)?\b", cmd):
        decide("ask", "writing the test isolation template to config.yaml is the user's call")
        return 0
    # `runner.py test` runs the project's test commands: approved only under allow_all (it checks the floor)
    runs_tests = tool == "Bash" and re.search(r"runner\.py[\"']?\s+test\s+(full|e2e|targets?)\b", cmd)
    if tool == "Bash" and not runs_tests and own_script(cmd):
        decide("allow", "own run-state script (with read-only look-arounds only)")
        return 0
    if tool == "Bash" and cmd:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import readonly_cmd
        if readonly_cmd.check(cmd):
            decide("allow", "read-only inspection (every part only reads)")
            return 0
    if not on:
        return 0

    if shell:
        subject = cmd
        hit = next((why for rx, why in FLOOR_BASH if re.search(rx, cmd)), "")
        if not hit and gh_api_write(cmd):
            hit = "posting to GitHub (gh api write)"
        if tool == "PowerShell" and not hit:
            return 0  # never auto-approved: the normal permission flow decides
    elif tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        subject = ti.get("file_path") or ti.get("notebook_path") or ""
        hit = edit_floor(subject) if subject else ""
    elif tool in ("WebFetch", "WebSearch"):
        subject = ti.get("url") or ti.get("query") or ""
        hit = ""
    elif tool in ("Read", "Glob", "Grep"):
        subject = ti.get("file_path") or ti.get("path") or ""
        if not subject or inside(npath(subject), ROOT_N):
            return 0  # reads inside the project never prompt; no need to log them
        hit = "reading a credentials folder" if SECRET_READ.search(subject.replace("\\", "/")) else ""
    else:
        return 0

    decision = "ask" if hit else "allow"
    decide(decision, ("safety floor: " + hit) if hit else "allow_all (logged)")

    if setting(text, "log", "true") != "false":
        d, in_project = log_dir(text)
        try:
            if not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
                if in_project:
                    exclude_local(os.path.relpath(os.path.dirname(d), ROOT))
            with open(os.path.join(d, "permission-log.jsonl"), "a", encoding="utf-8") as f:
                wt, branch = where(data, subject)
                f.write(json.dumps({
                    "ts": datetime.datetime.now().isoformat(timespec="seconds"),
                    "session": data.get("session_id", "")[:8],
                    "agent": data.get("agent_type") or "main",
                    "agent_id": (data.get("agent_id") or "")[:12],
                    "worktree": wt, "branch": branch,
                    "tool": tool, "subject": subject[:2000], "decision": decision,
                    "reason": hit}, ensure_ascii=False) + "\n")
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
