#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — report facts (bmad:report). Read-only.

Collects the FACTS a report may state, with their source, so the written report never
claims more than the evidence shows.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" report_facts.py story <id|path> [--branch B] [--base BASE] [--tests FILE]
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" report_facts.py epic <N>
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" report_facts.py due
      story: title, status, ticket, ACs, Owned Scope, Dev Agent Record, and from git
             (read-only) the commits and files of BASE...BRANCH, files outside Owned Scope,
             migrations touched; test counts from a JUnit XML / `go test -json` file if given
      epic:  every story of the epic with status, ticket, and whether a report exists
      due:   done stories that have no report yet (used by bmad:help)
Branch default: a local branch named like story/<id>-… . Base default: the integration
branch from config (testing.integration_branch, or integration/epic-<N>), else main.
It reads files and git only; it never runs tests or changes anything.
"""
import fnmatch
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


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


m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", CFG, re.M)
OUT = m.group(1).rstrip("/") if m and "{{" not in m.group(1) else "bmad-output"
OUT_DIR = os.path.join(ROOT, OUT)


def story_dir():
    for d in (os.path.join(OUT_DIR, "stories"), os.path.join(OUT_DIR, "implementation", "stories"), OUT_DIR):
        if glob.glob(os.path.join(d, "*.story.md")):
            return d
    return os.path.join(OUT_DIR, "stories")


def read(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def section(text, title):
    m = re.search(r"^##\s+" + title + r"[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip() if m else ""


def field(text, name):
    m = re.search(r"^\*\*" + name + r":\*\*\s*([^\n<]*)", text, re.M | re.I)
    return m.group(1).strip() if m else ""


def git(*a):
    r = subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def jira_map():
    """{story_id: (temp, real, note)} from <output>/jira-map.md (| Story | Temp | Real | ...)."""
    out = {}
    for line in read(os.path.join(OUT_DIR, "jira-map.md")).splitlines():
        c = [x.strip().strip("`") for x in line.strip().strip("|").split("|")]
        if len(c) >= 3 and re.match(r"^(\d+(\.\d+[a-z]?)?|Epic\s+\d+)$", c[0], re.I):
            out[c[0].lower()] = (c[1], c[2] if c[2] not in ("-", "—", "") else "", c[3] if len(c) > 3 else "")
    return out


def ticket_of(sid, text):
    real = jira_map().get(sid.lower(), ("", "", ""))
    t = field(text, "Ticket")
    if real[1]:
        return real[1], "real (jira-map.md)"
    if t and not re.search(r"\bnone\b", t, re.I):
        prefix = section_val("tickets", "temp_prefix") or "TMP"
        return t.split()[0], "temporary" if t.startswith(prefix + "-") else "story Ticket field"
    return "", "no ticket"


def find_story(arg):
    if os.path.isfile(arg):
        return arg
    hits = sorted(glob.glob(os.path.join(story_dir(), arg + ".*.story.md")))
    return hits[0] if hits else None


def scope_patterns(text):
    pats = []
    for ln in section(text, r"Owned File/Module Scope").splitlines():
        m = re.match(r"^\s*[-*]\s+(?:Shared/contended[^:]*:\s*)?`?([^`\s]+)`?", ln)
        if m and not m.group(1).startswith("{{"):
            pats.append(m.group(1).rstrip("/"))
    return pats


def in_scope(path, pats):
    for p in pats:
        base = p.replace("/**", "").replace("**", "").rstrip("*").rstrip("/")
        if path == p or path.startswith(base + "/") or (p.endswith("*") and path.startswith(base)) or path == base:
            return True
        if fnmatch.fnmatch(path, p):
            return True
    return False


def default_branch(sid):
    names = git("for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines()
    for n in names:
        if re.search(r"(^|/)" + re.escape(sid) + r"([-_/]|$)", n):
            return n
    return ""


def default_base(epic):
    if section_val("testing", "final_pr_scope") in ("", "epic") and git("rev-parse", "--verify", "-q", f"integration/epic-{epic}"):
        return f"integration/epic-{epic}"
    ib = section_val("testing", "integration_branch")
    if ib and git("rev-parse", "--verify", "-q", ib):
        return ib
    return "main" if git("rev-parse", "--verify", "-q", "main") else "master"


def test_counts(path):
    t = read(path)
    if not t:
        return f"test report {path}: not readable"
    if "<testsuite" in t:
        tot = sum(int(x) for x in re.findall(r"<testsuite\b[^>]*\btests=\"(\d+)\"", t))
        fail = sum(int(x) for x in re.findall(r"<testsuite\b[^>]*\bfailures=\"(\d+)\"", t))
        err = sum(int(x) for x in re.findall(r"<testsuite\b[^>]*\berrors=\"(\d+)\"", t))
        skip = sum(int(x) for x in re.findall(r"<testsuite\b[^>]*\bskipped=\"(\d+)\"", t))
        return f"JUnit {os.path.basename(path)}: {tot} tests, {fail} failures, {err} errors, {skip} skipped"
    res = {"pass": 0, "fail": 0, "skip": 0}
    for line in t.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("Test") and e.get("Action") in res:
            res[e["Action"]] += 1
    if sum(res.values()):
        return f"go test -json {os.path.basename(path)}: {res['pass']} passed, {res['fail']} failed, {res['skip']} skipped"
    return f"test report {os.path.basename(path)}: format not recognised — quote it, do not summarise"


def cmd_story(a):
    p = find_story(a[0]) if a else None
    if not p:
        print("story not found")
        return 2
    t = read(p)
    sid = os.path.basename(p).split(".")[0] + "." + os.path.basename(p).split(".")[1]
    title = re.search(r"^#\s+(.*)$", t, re.M)
    ticket, kind = ticket_of(sid, t)
    print(f"# Facts — story {sid}  [source: {os.path.relpath(p, ROOT)}]")
    print(f"- Title: {title.group(1).strip() if title else '?'}")
    print(f"- Epic: {field(t, 'Epic') or '?'}")
    print(f"- Status: {field(t, 'Status').split()[0] if field(t, 'Status') else '?'}")
    print(f"- Ticket: {ticket or '(none)'} — {kind}")
    print(f"- Risk: {field(t, 'Risk') or '-'}")
    print("\n## Acceptance Criteria [story]")
    print(section(t, "Acceptance Criteria") or "(none)")
    rec = section(t, "Dev Agent Record")
    print("\n## Dev Agent Record [written by the dev tool]")
    print(rec if rec and "to be completed" not in rec else "(EMPTY — the dev tool recorded nothing; say so in the report)")
    pats = scope_patterns(t)
    print("\n## Owned Scope [story]")
    print("\n".join(f"- {x}" for x in pats) or "(none)")
    epic = sid.split(".")[0]
    br = a[a.index("--branch") + 1] if "--branch" in a else default_branch(sid)
    base = a[a.index("--base") + 1] if "--base" in a else default_base(epic)
    print("\n## Git [read-only]")
    if not br:
        print(f"(no local branch found for {sid}; pass --branch, or report from the Dev Agent Record only)")
    else:
        rng = f"{base}...{br}"
        log = git("log", "--no-merges", "--format=%h %ad %s", "--date=short", f"{base}..{br}")
        files = git("diff", "--name-status", rng).splitlines()
        stat = git("diff", "--shortstat", rng)
        print(f"- Range: {rng}")
        print(f"- Commits ({len(log.splitlines()) if log else 0}):")
        for ln in (log.splitlines() if log else [])[:40]:
            print(f"  - {ln}")
        print(f"- Diff: {stat or 'no changes'}")
        outside, migs = [], []
        for ln in files:
            parts = ln.split("\t")
            path = parts[-1]
            if pats and not in_scope(path, pats):
                outside.append(ln)
            if re.search(r"(^|/)(migrations?|migrate|alembic/versions|db/migration)/", path):
                migs.append(ln)
        print(f"- Files changed ({len(files)}):")
        for ln in files[:80]:
            print(f"  - {ln}")
        print(f"- Outside Owned Scope ({len(outside)}): " + (", ".join(x.split(chr(9))[-1] for x in outside[:20]) if outside else "none"))
        print(f"- Migrations touched ({len(migs)}): " + (", ".join(x.split(chr(9))[-1] for x in migs) if migs else "none"))
    print("\n## Tests [evidence]")
    if "--tests" in a:
        print("- " + test_counts(a[a.index("--tests") + 1]))
    else:
        print("- no test report given — test results are 'not verified' unless the Dev Agent Record quotes them")
    return 0


def cmd_epic(a):
    if not a:
        print(__doc__)
        return 2
    n = a[0]
    rows = []
    reports = os.path.join(OUT_DIR, "reports")
    for p in sorted(glob.glob(os.path.join(story_dir(), f"{n}.*.story.md")), key=lambda x: [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", os.path.basename(x))]):
        t = read(p)
        sid = ".".join(os.path.basename(p).split(".")[:2])
        title = re.search(r"^#\s+(.*)$", t, re.M)
        st = (field(t, "Status").split() or ["?"])[0]
        ticket, kind = ticket_of(sid, t)
        has = bool(glob.glob(os.path.join(reports, f"story-{sid}-*.md")))
        rows.append((sid, title.group(1).strip() if title else "?", st, ticket or "-", kind, "yes" if has else "no"))
    em = jira_map().get(f"epic {n}", ("", "", ""))
    print(f"# Facts — epic {n}  [source: {os.path.relpath(story_dir(), ROOT)}/, epics.md, jira-map.md]")
    print(f"- Epic ticket: {em[1] or em[0] or '(none)'}")
    counts = {}
    for r in rows:
        counts[r[2]] = counts.get(r[2], 0) + 1
    print("- Status counts: " + ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print("\n| Story | Title | Status | Ticket | Ticket kind | Report |")
    print("|---|---|---|---|---|---|")
    for r in rows:
        print("| " + " | ".join(r) + " |")
    return 0


def cmd_due():
    reports = os.path.join(OUT_DIR, "reports")
    due = []
    for p in sorted(glob.glob(os.path.join(story_dir(), "*.story.md"))):
        t = read(p)
        if (field(t, "Status").split() or [""])[0].lower() != "done":
            continue
        sid = ".".join(os.path.basename(p).split(".")[:2])
        if not glob.glob(os.path.join(reports, f"story-{sid}-*.md")):
            due.append(sid)
    print(",".join(due))
    return 0


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "story":
        return cmd_story(a[1:])
    if a[0] == "epic":
        return cmd_epic(a[1:])
    if a[0] == "due":
        return cmd_due()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
