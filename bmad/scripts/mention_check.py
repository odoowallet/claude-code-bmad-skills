#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — "do not mention BMAD outside" checker.

Active when config.yaml has publish.mention_bmad: false (or brownfield.publish: export).
Everything that leaves the machine — committed files, commit messages, branch names, PR
and issue text — must not reveal that BMAD was used. The planning workspace (<output>/)
stays local.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" mention_check.py commit [--all] [--cmd "<git commit …>"]
      staged files (or all uncommitted with --all) + the commit message in --cmd
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" mention_check.py text --cmd "<gh pr create …>"
      PR / issue / release title and body (also --body-file / -F files)
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" mention_check.py exclude
      add <output>/ and CLAUDE.local.md to .git/info/exclude (local, never committed)
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" mention_check.py status
      prints "on" or "off"
Exit 0 = clean, 1 = something mentions BMAD (each hit printed), 2 = usage error.
Reads files and git (read-only) only; `exclude` writes .git/info/exclude and nothing else.
"""
import glob
import os
import re
import shlex
import subprocess
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def find_cfg():
    # set by the publish guard when the config lives in the main checkout of a git worktree
    env = os.environ.get("BMAD_CONFIG")
    if env and os.path.isfile(env):
        return env
    p = os.path.join(ROOT, "bmad-output", "config.yaml")
    if os.path.isfile(p):
        return p
    for c in sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            if re.search(r"^bmad_version:", open(c, encoding="utf-8").read(), re.M):
                return c
        except OSError:
            pass
    return None


CFG = find_cfg()
CFG_TEXT = open(CFG, encoding="utf-8").read() if CFG else ""


def section_val(section, key):
    inside = False
    for line in CFG_TEXT.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.startswith(section + ":")
            continue
        if inside:
            m = re.match(r"^\s+" + re.escape(key) + r":\s*['\"]?([^'\"#\n]*?)['\"]?\s*(#.*)?$", line)
            if m:
                return m.group(1).strip()
    return ""


def out_folder():
    m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", CFG_TEXT, re.M)
    if m and "{{" not in m.group(1):
        return m.group(1).rstrip("/")
    return os.path.basename(os.path.dirname(CFG)) if CFG else "bmad-output"


OUT = out_folder()


def active():
    return bool(CFG) and (section_val("publish", "mention_bmad").lower() == "false"
                          or section_val("brownfield", "publish") == "export")


# the word itself (bmad, BMAD, /bmad:x, bmad-output, _bmad) plus a custom output-folder name
MENTION = re.compile(r"bmad" if "bmad" in OUT.lower() else r"bmad|(?<![\w-])" + re.escape(OUT) + r"(?![\w-])", re.I)


def hits(text):
    return sorted({m.group(0) for m in MENTION.finditer(text or "")})


def git(*args):
    r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout


def message_from_cmd(cmd):
    """Collect -m/--message values and -F/--file contents from a git commit command."""
    try:
        toks = shlex.split(cmd, posix=True)
    except ValueError:
        return cmd  # unbalanced quotes: check the whole command text
    msg, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t in ("-m", "--message") and i + 1 < len(toks):
            msg.append(toks[i + 1]); i += 2; continue
        if t.startswith("--message="):
            msg.append(t.split("=", 1)[1])
        elif t.startswith("-m") and len(t) > 2 and not t.startswith("--"):
            msg.append(t[2:])
        elif t in ("-F", "--file") and i + 1 < len(toks):
            msg.append(read_file(toks[i + 1])); i += 2; continue
        elif t.startswith("--file="):
            msg.append(read_file(t.split("=", 1)[1]))
        i += 1
    return "\n".join(msg)


def read_file(p):
    if p == "-":
        return ""
    p = p if os.path.isabs(p) else os.path.join(ROOT, p)
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def arg_value(cmd):
    try:
        toks = shlex.split(cmd, posix=True)
    except ValueError:
        return cmd
    vals, i = [], 0
    keys_text = ("-t", "--title", "-b", "--body", "--notes", "-n")
    keys_file = ("-F", "--body-file", "--notes-file")
    while i < len(toks):
        t = toks[i]
        if t in keys_text and i + 1 < len(toks):
            vals.append(toks[i + 1]); i += 2; continue
        if t in keys_file and i + 1 < len(toks):
            vals.append(read_file(toks[i + 1])); i += 2; continue
        for k in keys_text:
            if t.startswith(k + "=") and k.startswith("--"):
                vals.append(t.split("=", 1)[1])
        for k in keys_file:
            if t.startswith(k + "=") and k.startswith("--"):
                vals.append(read_file(t.split("=", 1)[1]))
        i += 1
    return "\n".join(vals)


def cmd_commit(a):
    problems = []
    cmd = a[a.index("--cmd") + 1] if "--cmd" in a and a.index("--cmd") + 1 < len(a) else ""
    files = git("diff", "--cached", "--name-only")[1].split()
    diffs = git("diff", "--cached", "-U0")[1]
    if "--all" in a:
        files += git("diff", "--name-only")[1].split()
        diffs += git("diff", "-U0")[1]
    for f in sorted(set(files)):
        if f == OUT or f.startswith(OUT + "/") or f == "CLAUDE.local.md":
            problems.append(f"planning workspace file staged: {f} — it stays local")
        elif hits(f):
            problems.append(f"file path mentions BMAD: {f}")
    cur = None
    for line in diffs.splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        if cur and (cur == OUT or cur.startswith(OUT + "/") or cur == "CLAUDE.local.md"):
            continue
        h = hits(line[1:])
        if h:
            hint = " (use .git/info/exclude, not .gitignore)" if cur and cur.endswith(".gitignore") else ""
            problems.append(f"{cur}: added line mentions {', '.join(h)}: {line[1:].strip()[:100]}{hint}")
    h = hits(message_from_cmd(cmd)) if cmd else []
    if h:
        problems.append(f"commit message mentions {', '.join(h)}")
    return report(problems)


def cmd_text(a):
    cmd = a[a.index("--cmd") + 1] if "--cmd" in a and a.index("--cmd") + 1 < len(a) else ""
    if not cmd:
        print(__doc__)
        return 2
    h = hits(arg_value(cmd))
    return report([f"title / body mentions {', '.join(h)}"] if h else [])


def report(problems):
    if problems:
        print(f"mention-check: {len(problems)} problem(s)")
        for p in problems[:40]:
            print("  - " + p)
        print("Nothing that leaves this machine may mention BMAD (publish.mention_bmad: false). "
              "Use plain titles; keep planning files and ids out.")
        return 1
    print("mention-check: clean")
    return 0


def cmd_exclude():
    rc, gd = git("rev-parse", "--git-dir")
    if rc != 0:
        print("not a git repository", file=sys.stderr)
        return 2
    gd = gd.strip()
    excl = os.path.join(gd if os.path.isabs(gd) else os.path.join(ROOT, gd), "info", "exclude")
    os.makedirs(os.path.dirname(excl), exist_ok=True)
    cur = open(excl, encoding="utf-8").read() if os.path.isfile(excl) else ""
    want = ["/%s/" % OUT, "/CLAUDE.local.md"]
    add = [w for w in want if w not in cur.split("\n")]
    if add:
        with open(excl, "a", encoding="utf-8") as f:
            f.write(("\n" if cur and not cur.endswith("\n") else "") + "# local planning workspace\n" + "\n".join(add) + "\n")
    print("local exclude: %s" % ", ".join(want) + (" (added)" if add else " (already present)"))
    rc, tracked = git("ls-files", "--", OUT)
    if tracked.strip():
        print("⚠ %d file(s) under %s/ are already committed. Untrack them yourself if you agree:\n    git rm -r --cached %s" % (len(tracked.split()), OUT, OUT))
    for f in (".gitignore", "CLAUDE.md", "README.md"):
        t = read_file(f)
        if hits(t):
            print(f"⚠ {f} mentions BMAD ({', '.join(hits(t))}). Move those lines to a local file (CLAUDE.local.md, .git/info/exclude).")
    return 0


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "status":
        print("on" if active() else "off")
        return 0
    if not CFG:
        print("No BMAD config.yaml found.", file=sys.stderr)
        return 2
    if a[0] == "commit":
        return cmd_commit(a[1:])
    if a[0] == "text":
        return cmd_text(a[1:])
    if a[0] == "exclude":
        return cmd_exclude()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
