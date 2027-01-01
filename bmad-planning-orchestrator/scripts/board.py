#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — one board: what is done, what runs, what is ready, what is undecided.

Every story is in exactly one column, so the numbers add up. Read-only: planning files, the dev run's
state file and `git log`. It changes no status.

Usage: bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/board.py" \\
           [output-folder] [--epics 2,3] [--stories 2.1,2.4] [--batch 2 | 2-4] [--ids ready,queued]

  --batch  the stories of a batch in <output>/batches.md, rows `| 2 | name | 2.1, 2.4, epic 5 |`
  --ids    print only the ids in these columns, comma-separated (for build-dependency-graph.py --only)

  done        status done, or merged: by the dev run, or a `merge story X.Y` commit in git
  running     a dev agent has it, or its status says in-progress / review
  stuck       the dev run parked it or it failed
  queued      handed off, not started
  ready       complete and not handed off yet
  waiting     complete, but behind a story that is not complete
  check       says ready-for-dev but has ticked tasks: probably built, not proven by a merge
  undecided   an open question (CQ) holds it
  unfinished  a story file exists, still a draft
  unwritten   named in epics.md or sprint-status.yaml, no story file

Exit codes: 0 ok, 2 bad usage or no planning folder.
"""
import glob
import json
import os
import re
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
for d in ("cq", "help"):
    sys.path.insert(0, os.path.join(HERE, "..", "skills", d, "scripts"))
import cq_sync  # noqa: E402
import ready_now  # noqa: E402

COLS = ["done", "running", "stuck", "queued", "ready", "waiting", "check", "undecided", "unfinished", "unwritten"]
SID = r"\d+\.\d+[a-z]?(?![\w]|\.\d)"
DROPPED = cq_sync.DROPPED


def key(s):
    return [int(n) for n in re.findall(r"\d+", s)], s


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def find_out(arg):
    """The output folder: the argument, or the one with BMAD's config here or in a parent folder."""
    if arg and any(os.path.exists(os.path.join(arg, f)) for f in ("config.yaml", "stories", "epics.md")):
        return arg
    d = os.path.abspath(arg or ".")
    while True:
        for c in [os.path.join(d, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(glob.escape(d), "*", "config.yaml"))):
            if os.path.isfile(c) and (os.path.basename(os.path.dirname(c)) == "bmad-output" or "bmad_version:" in cq_sync.read(c)):
                return os.path.dirname(c)
        if os.path.exists(os.path.join(d, ".git")) or os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def sprint(out):
    """{id: {status, wave}} from sprint-status.yaml."""
    rows, cur = {}, None
    for line in cq_sync.read(os.path.join(out, "sprint-status.yaml")).splitlines():
        m = re.match(r"^\s*-\s*id:\s*[\"']?([^\"'\s#]+)", line)
        if m:
            i = re.match(SID, ready_now.short(m.group(1)))
            cur = rows.setdefault(i.group(0), {}) if i else None
            continue
        if re.match(r"^\S", line):
            cur = None
        m = re.match(r"^\s+(status|parallel_set):\s*[\"']?([\w-]+)", line)
        if m and cur is not None:
            cur[m.group(1)] = m.group(2).lower()
    return rows


def epic_rows(out):
    """{id: status} for the stories epics.md names: table rows, headings or list items of an epic."""
    rows, inside = {}, False
    for _, line in cq_sync.visible(cq_sync.read(os.path.join(out, "epics.md")).splitlines(True)):
        if re.match(r"^#{1,2}\s", line):
            inside = bool(re.match(r"^#{1,2}\s+\W*epic\b", line, re.I))
        m = re.match(r"^\s*(?:\|\s*|#{3,}\s+|[-*]\s+)(?:\*\*|`|\[)*(?:story\s+)?(" + SID + ")", line, re.I)
        if inside and m:
            cells = [c.strip(" *`").lower() for c in line.strip().strip("|").split("|")]
            rows.setdefault(m.group(1), cells[-1] if line.lstrip().startswith("|") else "")
    return rows


def read_batches(out):
    """[(batch, name, tokens)] from batches.md; a token is a story id or an epic number ("epic 5")."""
    rows = []
    for _, line in cq_sync.visible(cq_sync.read(os.path.join(out, "batches.md")).splitlines(True)):
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        if line.lstrip().startswith("|") and len(c) >= 3 and re.match(r"^\d+$", c[0]):
            ids = set(re.findall(r"(?<![\w.])" + SID, c[2])) | {"E" + e for e in re.findall(r"\bepic\s+(\d+)", c[2], re.I)}
            rows.append((c[0], c[1], ids))
    return rows


def merged_in_git(out):
    """Stories a `merge story X.Y` commit brought in, on any branch. Commits older than this plan's first decision
    belong to an earlier plan of the same repository that used the same numbers."""
    days = re.findall(r"^#{2,}\s+D-\d+\b[^\n]*?(\d{4}-\d\d-\d\d)", cq_sync.read(os.path.join(out, "decision-log.md")), re.M)
    start = min(days) if days else ""
    r = subprocess.run(["git", "-C", os.path.dirname(os.path.abspath(out)), "log", "--all", "--format=%cs %s", "--grep=^merge story "],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    found = re.findall(r"^(\S+) merge story (" + SID + ")", r.stdout, re.M) if r.returncode == 0 else []
    return {sid for day, sid in found if day >= start}


def numbers(tokens):
    """{"2", "4-6"} -> {"2", "4", "5", "6"}"""
    want = set()
    for x in tokens:
        m = re.match(r"^(\d+)-(\d+)$", x)
        want |= {str(i) for i in range(int(m.group(1)), int(m.group(2)) + 1)} if m else {x}
    return want


def collect(out):
    """One column per story: (col, why, outdated, holds, cqs, manifest stories, sprint rows, story texts)."""
    # ---- sources
    files = {}
    for d in ("stories", "implementation/stories", "."):
        for p in glob.glob(os.path.join(glob.escape(os.path.join(out, d)), "*.story.md")):
            files[ready_now.short(os.path.basename(p))] = cq_sync.read(p).replace("\r\n", "\n")
        if files:
            break
    plan, listed = sprint(out), epic_rows(out)
    cqs = cq_sync.parse_log(cq_sync.read(cq_sync.cq_log_path(out)))
    man = {ready_now.short(str(s.get("id", ""))): s for s in load(os.path.join(out, "handoff-manifest.json")).get("stories", [])}
    run_dir = os.path.join(out, ".local", "dev-run")
    run = {ready_now.short(k): v for k, v in load(os.path.join(run_dir, "state.json")).get("stories", {}).items()}
    merged = {k for k, v in run.items() if v.get("status") == "merged"}
    for p in glob.glob(os.path.join(glob.escape(run_dir), "state.prev-*.json")):
        merged |= {ready_now.short(k) for k, v in load(p).get("stories", {}).items() if v.get("status") == "merged"}
    merged |= merged_in_git(out)

    # ---- one column per story
    col, why, outdated, holds = {}, {}, [], {}
    for s in set(files) | set(plan) | set(listed) | set(man):
        text = files.get(s, "")
        st, sp = cq_sync.story_status(text), plan.get(s, {}).get("status", "")
        if st in DROPPED or sp in DROPPED or (not text and listed.get(s) in DROPPED):
            continue
        rs = run.get(s, {}).get("status", "")
        said = {st, sp} | ({listed.get(s)} if not text else set())
        for _, line in cq_sync.visible(text.splitlines(True)):
            m = cq_sync.BOX.match(line)
            c = cqs.get(m.group(3)) if m else None
            if m and not (c and c["state"] in cq_sync.DECIDED and not c["wait_audit"]):
                holds.setdefault(s, []).append(m.group(3))
        if "done" in said or s in merged:
            col[s] = "done"
            if "done" not in said:
                outdated.append(s)
        elif rs in ("running", "review", "fixing", "resolving"):
            col[s] = "running"
        elif rs and rs != "queued":
            col[s], why[s] = "stuck", run[s].get("note") or rs
        elif not rs and said & {"in-progress", "review"}:
            col[s] = "running"
        elif s in man:
            col[s] = "queued"
        elif not text:
            col[s] = "unwritten"
        elif holds.get(s):
            col[s], why[s] = "undecided", ", ".join(holds[s])
        elif "ready-for-dev" not in said:
            col[s] = "unfinished"
        else:
            col[s] = "check" if ready_now.worked_on(text) else "ready"
    grew = True
    while grew:                                   # behind a story that is not complete = not ready
        grew = False
        for s in [x for x in col if col[x] == "ready"]:
            bad = [d for d in sorted(ready_now.blocked_by(files[s]), key=key)
                   if col.get(d) in ("waiting", "undecided", "unfinished", "unwritten")]
            if bad:
                col[s], why[s], grew = "waiting", "after " + ", ".join(bad), True
    return col, why, outdated, holds, cqs, man, plan, files


def main():
    args, opts, rest = sys.argv[1:], {}, []
    if "-h" in args or "--help" in args:
        print(__doc__)
        return 0
    while args:
        a = args.pop(0)
        if a in ("--epics", "--stories", "--batch", "--ids") and args:
            opts[a] = {x.strip() for x in args.pop(0).split(",") if x.strip()}
        elif a.startswith("-") or rest:
            print("usage: board.py [output-folder] [--epics 2,3] [--stories 2.1,2.4] [--batch 2-4] [--ids ready,queued]", file=sys.stderr)
            return 2
        else:
            rest.append(a)
    out = find_out(rest[0] if rest else None)
    if not out:
        print("no BMAD planning folder found here", file=sys.stderr)
        return 2

    col, why, outdated, holds, cqs, man, plan, _files = collect(out)

    batches = [(b, name, {s for s in col if s in ids or "E" + s.split(".")[0] in ids}, ids) for b, name, ids in read_batches(out)]
    if "--batch" in opts:
        want = numbers(opts["--batch"])
        lost = want - {b[0] for b in batches}
        if lost:
            print("batches.md has no batch %s" % ", ".join(sorted(lost, key=key)), file=sys.stderr)
            return 2
        batches = [b for b in batches if b[0] in want]
        known = set().union(*(b[2] for b in batches))
        lost = {i for b in batches for i in b[3] if not i.startswith("E")} - known
        if lost and "--ids" not in opts:
            print("In batches.md but not in the plan: %s\n" % ", ".join(sorted(lost, key=key)))
        col = {s: c for s, c in col.items() if s in known}
    if "--epics" in opts:
        col = {s: c for s, c in col.items() if s.split(".")[0] in opts["--epics"]}
    if "--stories" in opts:
        gone = sorted(opts["--stories"] - set(col), key=key)
        col = {s: c for s, c in col.items() if s in opts["--stories"]}
        if gone and "--ids" not in opts:
            print("Not found in the plan: %s\n" % ", ".join(gone))
    if "--ids" in opts:
        if opts["--ids"] - set(COLS):
            print("unknown column; use: " + ", ".join(COLS), file=sys.stderr)
            return 2
        print(",".join(sorted((s for s in col if col[s] in opts["--ids"]), key=key)))
        return 0
    if not col:
        print("No stories found in %s" % out)
        return 0

    # ---- print
    used = [c for c in COLS if c in col.values()]

    def table(first, groups):
        print("| %s | total | %s |\n|%s" % (first, " | ".join(used), "---|" * (len(used) + 2)))
        for name, ids in groups:
            n = [sum(col[s] == c for s in ids) for c in used]
            print("| %s | %d | %s |" % (name, len(ids), " | ".join(str(x) if x else "–" for x in n)))

    if batches:
        print("## By batch\n")
        table("batch", [("%s %s" % b[:2], [s for s in b[2] if s in col]) for b in batches])
        print()
    epics = sorted({s.split(".")[0] for s in col}, key=int)
    print("## By epic\n")
    table("epic", [(e, [s for s in col if s.split(".")[0] == e]) for e in epics] + [("**all**", list(col))])

    waves = {}
    for w in load(os.path.join(out, "waves.json")).get("waves", []):
        for s in w.get("stories", []):
            waves[ready_now.short(str(s.get("id", "")))] = w.get("wave")
    src = "waves.json"
    if not waves:
        waves, src = {s: v.get("wave") for s, v in man.items()}, "handoff-manifest.json"
    if not waves:
        waves, src = {s: v.get("parallel_set") for s, v in plan.items()}, "sprint-status.yaml"
    num = {s: int(w) for s, w in waves.items() if s in col and str(w).isdigit()}
    print("\n## By wave (%s)\n" % src)
    if num:
        rows = [(str(w), [s for s in num if num[s] == w]) for w in sorted(set(num.values()))]
        left = [s for s in col if s not in num and col[s] != "done"]
        table("wave", rows + ([("no wave yet", left)] if left else []))
    else:
        print("No waves planned yet.")

    print("\n## Stories\n")
    for c in used:
        if c == "done":
            continue
        ids = sorted((s for s in col if col[s] == c), key=key)
        print("- **%s** (%d): %s" % (c, len(ids), "; ".join("%s (%s)" % (s, why[s]) if s in why else s for s in ids)))

    asks = {}
    for s in sorted((s for s in col if col[s] == "undecided"), key=key):
        for c in holds[s]:
            asks.setdefault(c, []).append(s)
    if asks:
        print("\n## Questions to decide\n")
        for c in sorted(asks):
            q = cqs.get(c)
            state = "not in cq-log.md" if not q else "decided, waits for its audit" if q["wait_audit"] else \
                "parked: " + q["Parked"] if q["parked"] else "open"
            print("- %s %s [%s] → %s" % (c, q["title"] if q else "", state, ", ".join(asks[c])))

    n = {c: sum(v == c for v in col.values()) for c in COLS}
    todo = [(n["queued"] + n["stuck"], "code now: /dev-runner:run (or /dev-runner:continue) in a dev tab"),
            (n["ready"], "hand off: bmad:dev-handoff"),
            (n["undecided"], "decide in one go: bmad:cq Decide all"),
            (n["unfinished"] + n["unwritten"], "write or finish: bmad:epics-and-stories"),
            (n["check"], "probably built: confirm, then set to done (bmad:sprint-planning Update)")]
    print("\n## Next\n")
    for count, text in todo:
        if count:
            print("- %d → %s" % (count, text))
    if outdated:
        late = [s for s in sorted(outdated, key=key) if s in col]
        if late:
            print("- %d merged, status not updated (counted as done): %s" % (len(late), ", ".join(late)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
