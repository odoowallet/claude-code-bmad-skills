#!/usr/bin/env python3
"""dev-runner — state, queue, merge and test lists for a rolling wave run.

The skills (/dev-runner:run, :continue, :status) call this script; the script never
spawns agents and never pushes. It reads the handoff manifest written by the planning
plugin (handoff-manifest.json, schema >= 1.5) and keeps the run state in
<output>/.local/dev-run/state.json (local, git-ignored).

  runner.py init                 load / resume the run; print the plan summary
  runner.py approve [--focused CMD] [--e2e CMD] [--full CMD]
                                 record the user's one approval and the test commands
  runner.py next                 JSON: stories that may start now (deps merged, free slots)
  runner.py brief ID             the developer agent's brief for one story
  runner.py start ID             mark a story running (sprint-status: in-progress)
  runner.py set ID STATUS [--sha SHA] [--note TEXT]
                                 STATUS: running review fixing parked failed queued test-failed
  runner.py merge ID             merge the story branch into the integration branch (--no-ff,
                                 in its own worktree); conflict -> abort, park, exit 3
  runner.py scope ID             files the branch changed outside the story's Owned Scope
  runner.py tests ID|final       what to test after a merge / at the end, with commands
  runner.py status [--line]      progress table or one line
  runner.py report               write the end-of-run report; print its path

Exit codes: 0 ok, 1 usage / missing input, 3 merge conflict.
"""
import datetime
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
RUNNING = ("running", "review", "fixing")
DONE = ("merged",)
SPRINT = {"running": "in-progress", "merged": "review", "parked": "ready-for-dev",
          "queued": "ready-for-dev"}


# ---------------------------------------------------------------- config / paths
def cfg_text():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        if "output_folder" in t:
            return t
    return ""


CFG = cfg_text()


def cfg(section, key, default=""):
    inside = False
    for line in CFG.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.split(":", 1)[0].strip() == section
            continue
        m = re.match(r"^\s+" + re.escape(key) + r":\s*(.*)$", line)
        if inside and m:
            v = re.sub(r"\s+#.*$", "", m.group(1)).strip().strip("\"'")
            return v if v and "{{" not in v else default
    return default


def out_dir():
    m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", CFG, re.M)
    rel = m.group(1).rstrip("/") if m and "{{" not in m.group(1) else "bmad-output"
    return os.path.join(ROOT, rel), rel


OUT, OUT_REL = out_dir()
STATE_DIR = os.path.join(OUT, ".local", "dev-run")
STATE = os.path.join(STATE_DIR, "state.json")
MANIFEST = os.path.join(OUT, "handoff-manifest.json")


def git(*args, cwd=None, check=False):
    r = subprocess.run(["git", "-C", cwd or ROOT] + list(args), capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r


def exclude(rel):
    """Keep a local path out of git status (.git/info/exclude), never committed."""
    r = git("rev-parse", "--git-common-dir")
    if r.returncode:
        return
    gd = r.stdout.strip()
    path = os.path.join(gd if os.path.isabs(gd) else os.path.join(ROOT, gd), "info", "exclude")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cur = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
    line = "/" + rel.strip("/") + "/"
    if line not in cur.split("\n"):
        with open(path, "a", encoding="utf-8") as f:
            f.write(("\n" if cur and not cur.endswith("\n") else "") + line + "\n")


# ---------------------------------------------------------------- state
def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def load():
    if not os.path.isfile(STATE):
        raise SystemExit("no run yet: run `runner.py init` (the /dev-runner:run skill does it)")
    return json.load(open(STATE, encoding="utf-8"))


def save(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    st["updated"] = now()
    tmp = STATE + ".tmp"
    json.dump(st, open(tmp, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    os.replace(tmp, STATE)


def short(sid):
    m = re.match(r"^(\d+)\.(\d+)", sid)
    return f"{m.group(1)}.{m.group(2)}" if m else sid


def branch_for(sid):
    m = re.match(r"^(\d+)\.(\d+)(?:\.(.+))?$", sid)
    if not m:
        return "story/" + re.sub(r"[^A-Za-z0-9._-]+", "-", sid)
    return f"story/{m.group(1)}.{m.group(2)}" + (f"-{m.group(3)}" if m.group(3) else "")


def int_dir(branch):
    return os.path.join(ROOT, ".worktrees", re.sub(r"[^A-Za-z0-9._-]+", "-", branch))


def branch_exists(b):
    return git("rev-parse", "--verify", "--quiet", "refs/heads/" + b).returncode == 0


def is_merged(b, into):
    return branch_exists(b) and branch_exists(into) and \
        git("merge-base", "--is-ancestor", b, into).returncode == 0


# ---------------------------------------------------------------- commands
def cmd_init(_args):
    if not os.path.isfile(MANIFEST):
        print(f"missing {OUT_REL}/handoff-manifest.json — in the planning session run "
              "bmad:parallel-plan, then bmad:handoff")
        return 1
    m = json.load(open(MANIFEST, encoding="utf-8"))
    ver = str(m.get("schemaVersion", "1.0"))
    rp, tp, mp = m.get("runPolicy") or {}, m.get("testPolicy") or {}, m.get("modelPolicy") or {}
    integ = rp.get("integrationBranch") or tp.get("integrationBranch") or "integration/next"
    main_branch = (tp.get("finalPr") or "").split("->")[-1].strip() or "main"
    old = json.load(open(STATE, encoding="utf-8")) if os.path.isfile(STATE) else {}
    if old and old.get("integration") != integ:
        os.replace(STATE, STATE.replace(".json", f".prev-{datetime.date.today()}.json"))
        old = {}
    olds = old.get("stories", {})
    stories = {}
    for s in m.get("stories", []):
        sid = s["id"]
        prev = olds.get(sid, {})
        st = {
            "short": short(sid), "title": s.get("title", ""), "file": s.get("storyFilePath", ""),
            "wave": s.get("wave"), "deps": s.get("dependencies", []), "scope": s.get("ownedScope", []),
            "risk": (s.get("risk") or {}).get("tier", ""), "branch": prev.get("branch") or branch_for(sid),
            "status": prev.get("status", "queued"), "sha": prev.get("sha", ""),
            "note": prev.get("note", ""), "rounds": prev.get("rounds", 0),
        }
        if st["status"] != "merged" and is_merged(st["branch"], integ):
            st["status"] = "merged"
        elif st["status"] in RUNNING:
            # the agent is gone after a restart: commits on the branch -> review again, else start over
            ahead = branch_exists(st["branch"]) and git("rev-list", "--count", f"{integ}..{st['branch']}").stdout.strip() not in ("", "0")
            st["status"] = "review" if ahead else "queued"
            st["note"] = "resumed after a restart"
        stories[sid] = st
    zones = {z.get("wave"): z for z in tp.get("conflictZones", [])}
    st = {
        "schemaVersion": ver, "project": m.get("projectName", ""), "integration": integ,
        "base": main_branch, "main": main_branch, "worktree": int_dir(integ),
        "maxParallel": int(rp.get("maxParallel") or 3), "mode": rp.get("mode", "roll"),
        "models": {"implement": mp.get("implement") or {"model": "sonnet", "effort": "medium"},
                   "review": mp.get("review") or {"model": "opus", "effort": "medium"}},
        "testPolicy": {"finalPrRequirements": tp.get("finalPrRequirements", ["full test suite"]),
                       "e2e": tp.get("e2e") or {}, "zones": {str(k): v for k, v in zones.items()}},
        "commands": old.get("commands") or {"focused": cfg("dev_runner", "test_focused"),
                                            "e2e": cfg("dev_runner", "test_e2e"),
                                            "full": cfg("dev_runner", "test_full")},
        "approved": old.get("approved", False), "started": old.get("started", now()),
        "stories": stories,
    }
    save(st)
    exclude(os.path.join(OUT_REL, ".local"))
    exclude(".worktrees")
    if float(re.match(r"\d+\.\d+", ver).group(0) if re.match(r"\d+\.\d+", ver) else 0) < 1.5:
        print(f"! handoff schema {ver} has no runPolicy: re-run bmad:handoff for the full policy; "
              "using roll / maxParallel 3")
    return cmd_plan(None)


def deps_ok(st, s):
    for d in s["deps"]:
        dep = st["stories"].get(d)
        if dep is None:
            dep = next((v for k, v in st["stories"].items() if v["short"] == short(d)), None)
        if dep is not None and dep["status"] != "merged":
            return False
    return True


def cmd_plan(_args):
    st = load()
    ss = st["stories"]
    waves = {}
    for sid, s in ss.items():
        waves.setdefault(s["wave"] or 0, []).append(s)
    im, rv = st["models"]["implement"], st["models"]["review"]
    e2e = st["testPolicy"]["e2e"]
    print(f"Run: {st['project']} · {len(ss)} stories · {len(waves)} waves · up to {st['maxParallel']} agents at once")
    print(f"Integration branch: {st['integration']} (local, never pushed) · worktree {os.path.relpath(st['worktree'], ROOT)}")
    for w in sorted(waves, key=lambda x: (x is None, x)):
        row = []
        for s in sorted(waves[w], key=lambda v: v["short"]):
            deps = ",".join(short(d) for d in s["deps"])
            row.append(f"{s['short']}[{s['status']}]" + (f"(needs {deps})" if deps else "") + (" !" + s["risk"] if s["risk"] in ("critical", "high") else ""))
        print(f"  Wave {w}: " + "  ".join(row))
    print(f"Models: implement {im.get('model')}/{im.get('effort')} · review {rv.get('model')}/{rv.get('effort')}")
    print("Tests: conflict-zone tests after each merge · E2E "
          + (f"{e2e.get('scope', 'affected')} at {e2e.get('when', 'end-of-epic')} ({len(e2e.get('targets') or [])} targets)" if e2e else "per the project")
          + " · full suite once at the end")
    c = st["commands"]
    print("Commands: focused=" + (c.get("focused") or "?") + " · e2e=" + (c.get("e2e") or "?") + " · full=" + (c.get("full") or "?"))
    if not all(c.get(k) for k in ("focused", "full")):
        print("! test commands unknown: ask the user once (with the plan approval), then `runner.py approve --focused … --full …`")
    print("approved: " + ("yes" if st["approved"] else "NO — show this plan and wait for the user's one OK"))
    return 0


def cmd_approve(args):
    st = load()
    for k in ("focused", "e2e", "full"):
        if f"--{k}" in args:
            st["commands"][k] = args[args.index(f"--{k}") + 1]
    st["approved"] = True
    save(st)
    print("approved — run every wave back to back; do not ask the user again until the end")
    return 0


def cmd_next(_args):
    st = load()
    if not st["approved"]:
        print("[]")
        print("not approved yet", file=sys.stderr)
        return 0
    ss = st["stories"]
    busy = sum(1 for s in ss.values() if s["status"] in RUNNING)
    free = max(0, st["maxParallel"] - busy)
    ready = [sid for sid, s in sorted(ss.items(), key=lambda kv: (kv[1]["wave"] or 0, kv[1]["short"]))
             if s["status"] == "queued" and deps_ok(st, s)]
    out = [{"id": sid, "short": ss[sid]["short"], "branch": ss[sid]["branch"], "wave": ss[sid]["wave"],
            "storyFile": ss[sid]["file"]} for sid in ready[:free]]
    print(json.dumps(out, ensure_ascii=False))
    left = [s for s in ss.values() if s["status"] in ("queued",) + RUNNING]
    if not out and not busy:
        print("queue empty — run `runner.py tests final`, then `runner.py report`" if not left else
              "nothing can start: the remaining stories wait on parked / failed ones — finish with the report",
              file=sys.stderr)
    return 0


def find(st, sid):
    if sid in st["stories"]:
        return sid
    for k, v in st["stories"].items():
        if v["short"] == sid:
            return k
    raise SystemExit(f"unknown story {sid}")


def cmd_brief(args):
    st = load()
    sid = find(st, args[0])
    s = st["stories"][sid]
    im = st["models"]["implement"]
    print(f"""Story {s['short']} — {s['title']}
Story file (your full brief, read it first): {s['file']}
Branch: create it as your first command — `git switch -c {s['branch']} {st['integration']}`
  (if it already exists: `git switch {s['branch']}`). Never touch any other branch.
Owned scope (change only these): {', '.join(s['scope']) or 'see story file'}
Do not edit the story's Acceptance Criteria, Dev Notes or Testing sections.
Run only this story's tests: the story's Testing › Dev run line{(' — e.g. ' + st['commands']['focused']) if st['commands'].get('focused') else ''}.
One command per shell call (no `cd … &&`, no `;` chains around writes). Never push, merge or open a PR.
Commit on your branch with a plain message describing the change.
Needs a human decision (migration, money, public contract, env / prod, unclear AC)? Stop and reply
  `NEEDS-DECISION: <10 lines max>`.
Reply in 15 lines max: branch, commit SHA, files changed, test command + result, anything unverified.
(model {im.get('model')}, effort {im.get('effort')})""")
    return 0


def sprint_status(sid, status):
    path = os.path.join(OUT, "sprint-status.yaml")
    new = SPRINT.get(status)
    if not new or not os.path.isfile(path):
        return
    lines = open(path, encoding="utf-8").read().split("\n")
    for i, line in enumerate(lines):
        if re.match(r"^\s*-\s*id:\s*['\"]?" + re.escape(sid) + r"['\"]?\s*$", line):
            for j in range(i + 1, min(i + 15, len(lines))):
                if re.match(r"^\s*-\s*id:", lines[j]):
                    break
                m = re.match(r"^(\s*status:\s*)(\S+)(.*)$", lines[j])
                if m:
                    lines[j] = m.group(1) + new + m.group(3)
                    open(path, "w", encoding="utf-8").write("\n".join(lines))
                    return


def cmd_set(args, status=None):
    st = load()
    sid = find(st, args[0])
    status = status or args[1]
    s = st["stories"][sid]
    s["status"] = status
    if "--sha" in args:
        s["sha"] = args[args.index("--sha") + 1]
    if "--note" in args:
        s["note"] = args[args.index("--note") + 1]
    if status == "fixing":
        s["rounds"] += 1
    save(st)
    sprint_status(sid, status)
    print(f"{s['short']} → {status}" + (f" ({s['note']})" if s.get("note") and "--note" in args else ""))
    return cmd_status(["--line"])


def ensure_worktree(st):
    d, b = st["worktree"], st["integration"]
    if os.path.isdir(d):
        return d
    if branch_exists(b):
        git("worktree", "add", d, b, check=True)
    else:
        git("worktree", "add", "-b", b, d, st["base"], check=True)
    return d


def cmd_merge(args):
    st = load()
    sid = find(st, args[0])
    s = st["stories"][sid]
    if not branch_exists(s["branch"]):
        print(f"branch {s['branch']} does not exist")
        return 1
    d = ensure_worktree(st)
    r = git("merge", "--no-ff", "-m", f"merge story {s['short']} (wave {s['wave']})", s["branch"], cwd=d)
    if r.returncode:
        files = git("diff", "--name-only", "--diff-filter=U", cwd=d).stdout.split()
        git("merge", "--abort", cwd=d)
        s["status"], s["note"] = "parked", "merge conflict" + (": " + ", ".join(files[:5]) if files else "")
        save(st)
        sprint_status(sid, "parked")
        print(f"CONFLICT — {s['short']} parked ({s['note']}); go on with the others")
        return 3
    s["status"] = "merged"
    s["sha"] = git("rev-parse", "--short", "HEAD", cwd=d).stdout.strip()
    save(st)
    sprint_status(sid, "merged")
    print(f"merged {s['short']} into {st['integration']} at {s['sha']}")
    return cmd_tests([sid])


def cmd_scope(args):
    st = load()
    sid = find(st, args[0])
    s = st["stories"][sid]
    changed = git("diff", "--name-only", f"{st['integration']}...{s['branch']}").stdout.split()
    scope = [p.rstrip("/") for p in s["scope"]]
    outside = [f for f in changed if not any(f == p or f.startswith(p + "/") for p in scope)
               and not f.startswith(OUT_REL + "/")]
    print(json.dumps({"changed": len(changed), "outside_scope": outside}, ensure_ascii=False))
    return 0


def cmd_tests(args):
    st = load()
    c, tp = st["commands"], st["testPolicy"]
    e2e = tp.get("e2e") or {}
    d = os.path.relpath(st["worktree"], ROOT)
    if args and args[0] == "final":
        print(f"Final tests, in {d} (cd there first, one command per call):")
        if e2e and e2e.get("when", "end-of-epic") in ("end-of-epic", "final-pr"):
            tg = e2e.get("targets") or []
            if e2e.get("scope") == "full" or tg == "full suite":
                print("  1. E2E: the whole E2E suite" + (f" — {c['e2e']}" if c.get("e2e") else ""))
            elif tg:
                print("  1. E2E, only: " + " ".join(tg) + (f" — with {c['e2e']}" if c.get("e2e") else ""))
            else:
                print("  1. E2E: no targets listed by the stories — skip")
        print("  2. Full suite once" + (f": {c['full']}" if c.get("full") else ""))
        for r in tp.get("finalPrRequirements") or []:
            if "full test suite" not in r:
                print(f"  +  {r}")
        print("Then `runner.py report`. Never push or open the PR: the user does.")
        return 0
    sid = find(st, args[0])
    s = st["stories"][sid]
    z = tp["zones"].get(str(s["wave"]), {})
    paths = z.get("paths", []) + z.get("modules", [])
    print(f"Tests after merging {s['short']}, in {d} (cd there first, one command per call):")
    if paths or z.get("sharedSurfaces"):
        print("  conflict zone: tests covering " + ", ".join(paths + z.get("sharedSurfaces", []))
              + (f" — with {c['focused']}" if c.get("focused") else ""))
    else:
        print("  conflict zone: none for this wave — merge-clean check only")
    if sid in (z.get("ownTests") or []) or s["short"] in (z.get("ownTests") or []):
        print("  own tests: this story's own tests too (foundation / critical)")
    if e2e.get("when") == "per-wave" and z.get("e2e"):
        print("  E2E (per-wave): " + " ".join(z["e2e"]))
    print("  failing → `runner.py set " + s["short"] + " test-failed --note '<what failed>'`; dependents then wait")
    return 0


def cmd_status(args):
    st = load()
    ss = st["stories"].values()
    count = {}
    for s in ss:
        count[s["status"]] = count.get(s["status"], 0) + 1
    running = [s["short"] for s in ss if s["status"] in RUNNING]
    line = (f"✓ {count.get('merged', 0)} merged · running: {', '.join(running) or '—'} · "
            f"{count.get('queued', 0)} queued · {count.get('parked', 0)} parked · "
            f"{count.get('failed', 0) + count.get('test-failed', 0)} failed")
    if "--line" in args:
        print(line)
        return 0
    print(f"{st['project']} · {st['integration']} · updated {st.get('updated', '')}")
    print(line)
    print(f"{'story':8} {'wave':4} {'status':12} {'commit':9} note")
    for s in sorted(ss, key=lambda v: ((v["wave"] or 0), v["short"])):
        print(f"{s['short']:8} {str(s['wave'] or '-'):4} {s['status']:12} {s['sha'][:9]:9} {s['note'][:70]}")
    return 0


def cmd_report(_args):
    st = load()
    ss = st["stories"]
    path = os.path.join(STATE_DIR, f"report-{datetime.date.today()}.md")
    rows = ["| Story | Branch | Commit | Status | Note |", "|---|---|---|---|---|"]
    for sid, s in sorted(ss.items(), key=lambda kv: ((kv[1]["wave"] or 0), kv[1]["short"])):
        rows.append(f"| {s['short']} {s['title']} | `{s['branch']}` | {s['sha']} | {s['status']} | {s['note']} |")
    merged = [s["short"] for s in ss.values() if s["status"] == "merged"]
    parked = [f"- **{s['short']}**: {s['note']}" for s in ss.values() if s["status"] in ("parked", "failed", "test-failed")]
    text = "\n".join([
        f"# Dev run report — {st['project']}", "",
        f"{now()} · integration branch `{st['integration']}` (local)", "",
        *rows, "",
        f"Merged in this order: {' → '.join(merged) or 'none'}", "",
        "## Needs you", "", *(parked or ["- nothing"]), "",
        "## Tests", "", "- E2E: _fill in from the final run_", "- Full suite: _fill in from the final run_", "",
        "## Next", "",
        f"Review `{st['integration']}`, push it and open the PR `{st['integration']} → {st['main']}` yourself.",
        "Parked stories: answer the questions above, then `/dev-runner:continue`.", ""])
    os.makedirs(STATE_DIR, exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)
    print(os.path.relpath(path, ROOT))
    return 0


def cmd_hint(_args):
    """SessionStart: one line when a run is unfinished or allow_all is on; silent otherwise."""
    if not CFG:
        return 0
    if cfg("dev_runner", "allow_all").lower() == "true":
        print("dev-runner: allow_all is ON in config.yaml — tool calls are approved without prompts "
              "except the safety floor (push, reset --hard, deploy, sudo, edits outside the project); "
              f"every decision is logged to {OUT_REL}/.local/dev-run/permission-log.jsonl.")
    if not os.path.isfile(STATE):
        return 0
    st = json.load(open(STATE, encoding="utf-8"))
    left = [s for s in st["stories"].values() if s["status"] != "merged"]
    if left:
        merged = len(st["stories"]) - len(left)
        print(f"dev-runner: a dev run on {st['integration']} is unfinished ({merged} merged, {len(left)} left, "
              f"updated {st.get('updated', '?')}). To go on, the user types /dev-runner:continue; "
              "/dev-runner:status shows the table.")
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 1
    cmds = {"init": cmd_init, "plan": cmd_plan, "approve": cmd_approve, "next": cmd_next,
            "brief": cmd_brief, "start": lambda a: cmd_set(a, "running"), "set": cmd_set,
            "merge": cmd_merge, "scope": cmd_scope, "tests": cmd_tests, "status": cmd_status,
            "report": cmd_report, "hint": cmd_hint}
    if argv[0] not in cmds:
        print(__doc__)
        return 1
    if argv[0] in ("brief", "start", "set", "merge", "scope", "tests") and len(argv) < 2:
        print(f"usage: runner.py {argv[0]} ID …")
        return 1
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
