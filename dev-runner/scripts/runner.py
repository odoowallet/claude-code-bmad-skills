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
                                 in its own worktree); conflict -> abort, status `conflict`
                                 (or parked once fix_attempts are used), exit 3
  runner.py resolve ID           conflict: worktree .worktrees/resolve-ID on branch resolve/ID from
                                 the story branch, with the integration branch merged in and the
                                 conflicts left for the resolver agent
  runner.py sync [--commit|--abort]
                                 merge the main branch (origin/<main> after a fetch) into the
                                 integration branch; conflicts are left staged-for-resolution in its
                                 worktree; --commit after the review passes, --abort to give up
  runner.py fix NAME [--story ID] [--test T] [--bug TEXT]
                                 worktree .worktrees/fix-NAME on branch fix/NAME from the
                                 integration branch, for the fixer agent
  runner.py merge-fix NAME       merge fix/NAME into the integration branch (--no-ff)
  runner.py fix-set NAME STATUS [--note TEXT]
  runner.py bugs                 the range, files and stories the bug hunter reviews
  runner.py cleanup              remove merged resolve-* / fix-* worktrees (branches are kept)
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
RUNNING = ("running", "review", "fixing", "resolving")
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
            "resolves": prev.get("resolves", 0),
        }
        if st["status"] != "merged" and is_merged(st["branch"], integ):
            st["status"] = "merged"
        elif st["status"] in RUNNING:
            # the agent is gone after a restart: commits on the branch -> review again, else start over
            ahead = branch_exists(st["branch"]) and git("rev-list", "--count", f"{integ}..{st['branch']}").stdout.strip() not in ("", "0")
            st["status"] = "review" if ahead else "queued"
            st["note"] = "resumed after a restart"
        stories[sid] = st
    # stories added to the manifest after the user's approval wait for their own OK
    approved_ids = old.get("approved_ids") or (list(olds) if old.get("approved") else [])
    pending = [sid for sid in stories if old.get("approved") and sid not in approved_ids
               and stories[sid]["status"] != "merged"]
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
        "fixes": old.get("fixes", {}), "sync": old.get("sync", {}),
        "approved_ids": approved_ids, "pending": pending,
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
    pend = st.get("pending") or []
    if pend:
        print(f"NEW since the approval ({len(pend)}) — they do not start until the user OKs them:")
        for sid in pend:
            s = ss[sid]
            deps = ",".join(short(d) for d in s["deps"]) or "none"
            print(f"  + {s['short']} {s['title']} · wave {s['wave']} · needs {deps} · scope {', '.join(s['scope'][:4])}"
                  + (" …" if len(s["scope"]) > 4 else "") + (f" · risk {s['risk']}" if s["risk"] else ""))
        print("→ show these to the user and ask ONE question; on OK `runner.py approve`; the rest keeps running meanwhile")
    print("approved: " + ("yes" + (f" (except {len(pend)} new)" if pend else "") if st["approved"]
                          else "NO — show this plan and wait for the user's one OK"))
    return 0


def cmd_approve(args):
    st = load()
    for k in ("focused", "e2e", "full"):
        if f"--{k}" in args:
            st["commands"][k] = args[args.index(f"--{k}") + 1]
    st["approved"] = True
    st["approved_ids"] = list(st["stories"])
    added, st["pending"] = st.get("pending") or [], []
    save(st)
    if added:
        print("approved the new stories: " + ", ".join(st["stories"][s]["short"] for s in added))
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
    pend = set(st.get("pending") or [])
    ready = [sid for sid, s in sorted(ss.items(), key=lambda kv: (kv[1]["wave"] or 0, kv[1]["short"]))
             if s["status"] == "queued" and sid not in pend and deps_ok(st, s)]
    if pend:
        print(f"{len(pend)} new stor(ies) wait for the user's OK (`runner.py plan` lists them)", file=sys.stderr)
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
Change files only with the Edit / Write tools (no `sed -i`, no Python / Node scripts rewriting files);
no bare python3 / node / npx in a pixi project: use `pixi run …`.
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
        note = "merge conflict" + (": " + ", ".join(files[:5]) if files else "")
        if s.get("resolves", 0) < fix_attempts():
            s["status"], s["note"] = "conflict", note
            save(st)
            print(f"CONFLICT — {s['short']} ({note}). Next: `runner.py resolve {s['short']}`, then the "
                  "resolver agent, the reviewer, and `runner.py merge` again")
        else:
            s["status"], s["note"] = "parked", note + " (resolve attempt used)"
            save(st)
            sprint_status(sid, "parked")
            print(f"CONFLICT — {s['short']} parked ({s['note']}); go on with the others")
        return 3
    s["status"] = "merged"
    if s.get("resolves"):
        s["note"] = "merge conflict resolved on " + s["branch"]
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
    print("  failing → `runner.py set " + s["short"] + " test-failed --note '<test>'`, then "
          "`runner.py fix test-" + s["short"].replace(".", "-") + " --story " + s["short"] + " --test '<test>'` and the fixer "
          "agent; dependents wait until the fix is merged")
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
            f"{count.get('failed', 0) + count.get('test-failed', 0)} failed"
            + (f" · {count.get('conflict', 0)} in conflict" if count.get("conflict") else "")
            + (f" · fixes {sum(1 for f in st.get('fixes', {}).values() if f.get('status') == 'merged')}"
               f"/{len(st.get('fixes', {}))} merged" if st.get("fixes") else ""))
    if "--line" in args:
        print(line)
        return 0
    print(f"{st['project']} · {st['integration']} · updated {st.get('updated', '')}")
    print(line)
    print(f"{'story':8} {'wave':4} {'status':12} {'commit':9} note")
    for s in sorted(ss, key=lambda v: ((v["wave"] or 0), v["short"])):
        print(f"{s['short']:8} {str(s['wave'] or '-'):4} {s['status']:12} {s['sha'][:9]:9} {s['note'][:70]}")
    for n, f in st.get("fixes", {}).items():
        print(f"fix {n:22} {f.get('status', ''):12} {f.get('sha', '')[:9]:9} {(f.get('test') or f.get('bug') or '')[:50]} {f.get('note', '')[:30]}")
    if st.get("sync"):
        print(f"sync with {st['main']}: {st['sync'].get('status')} ({st['sync'].get('at', '')})")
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
        "## Fixes and conflict resolutions", "",
        *([f"- `{f.get('branch')}` — {f.get('status')}: {f.get('test') or f.get('bug') or n} {f.get('sha', '')} {f.get('note', '')}"
           for n, f in st.get("fixes", {}).items()] or ["- none"]),
        *[f"- story {s['short']}: merge conflict resolved on `{s['branch']}`" for s in ss.values()
          if s.get("resolves") and s["status"] == "merged"],
        f"- sync with `{st['main']}`: {st.get('sync', {}).get('status', 'not run')}"
        + (f" (conflicts resolved in {', '.join(st['sync']['resolved'])})" if st.get("sync", {}).get("resolved") else ""), "",
        "## Needs you", "", *(parked or ["- nothing"]),
        *[f"- **{ss[x]['short']}** was added after the approval and is waiting for your OK (`/dev-runner:continue`)"
          for x in st.get("pending") or []],
        *[f"- fix `{n}`: {f.get('note') or f.get('status')}" for n, f in st.get("fixes", {}).items()
          if f.get("status") in ("parked", "failed")], "",
        "## Tests", "", "- E2E: _fill in from the final run_", "- Full suite: _fill in from the final run_", "",
        "## Next", "",
        f"Review `{st['integration']}`, push it and open the PR `{st['integration']} → {st['main']}` yourself.",
        "Parked stories: answer the questions above, then `/dev-runner:continue`.", ""])
    os.makedirs(STATE_DIR, exist_ok=True)
    open(path, "w", encoding="utf-8").write(text)
    print(os.path.relpath(path, ROOT))
    return 0


# ---------------------------------------------------------------- conflicts, sync, fixes
def fix_attempts():
    try:
        return int(cfg("dev_runner", "fix_attempts", "1"))
    except ValueError:
        return 1


def add_worktree(d, branch, base):
    if os.path.isdir(d):
        return d
    if branch_exists(branch):
        git("worktree", "add", d, branch, check=True)
    else:
        git("worktree", "add", "-b", branch, d, base, check=True)
    return d


def unmerged(d):
    return git("diff", "--name-only", "--diff-filter=U", cwd=d).stdout.split()


def touching(st, files, skip=None):
    """Merged stories whose Owned Scope covers any of `files` — the other side of a conflict."""
    out = []
    for sid, s in st["stories"].items():
        if sid == skip or s["status"] != "merged":
            continue
        scope = [p.rstrip("/") for p in s["scope"]]
        if any(f == p or f.startswith(p + "/") for f in files for p in scope):
            out.append(f"{s['short']} ({s['file']})")
    return out


def cmd_resolve(args):
    st = load()
    sid = find(st, args[0])
    s = st["stories"][sid]
    if s["status"] != "conflict":
        print(f"{s['short']} is {s['status']}, not in conflict")
        return 1
    rb = "resolve/" + s["short"]
    d = os.path.join(ROOT, ".worktrees", "resolve-" + s["short"].replace(".", "-"))
    add_worktree(d, rb, s["branch"])
    r = git("merge", "--no-ff", "-m", f"merge {st['integration']} into {rb}", st["integration"], cwd=d)
    files = unmerged(d)
    s["status"], s["branch"], s["resolves"] = "resolving", rb, s.get("resolves", 0) + 1
    save(st)
    if not r.returncode and not files:
        print(f"no conflict left: {rb} now contains {st['integration']}; review it, then `runner.py merge {s['short']}`")
        return 0
    others = touching(st, files, sid)
    print(f"""Resolver brief — story {s['short']} ({s['file']})
Work only in: {os.path.relpath(d, ROOT)}  (branch {rb}; a merge of {st['integration']} is in progress)
Conflicted files: {', '.join(files)}
The other side was written by: {', '.join(others) or 'stories already on ' + st['integration']}
Keep the intent of BOTH stories: read both story files before editing. Do not take one side wholesale.
Then run this story's tests{(' (' + st['commands']['focused'] + ')') if st['commands'].get('focused') else ''} and the tests covering the conflicted files,
`git -C {os.path.relpath(d, ROOT)} add <files>` and `git -C {os.path.relpath(d, ROOT)} commit --no-edit`. Never push.
Reply in 15 lines: files resolved and how, tests and result, anything unsure.
Then: reviewer on {rb} vs {st['integration']} (conflict resolution focus) → PASS: `runner.py merge {s['short']}`; else `runner.py set {s['short']} parked --note '…'`.""")
    return 3


def main_ref(st):
    has_remote = git("remote").stdout.split()
    if "origin" in has_remote:
        git("fetch", "--quiet", "origin", st["main"])
        if git("rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{st['main']}").returncode == 0:
            return f"origin/{st['main']}"
    return st["main"]


def cmd_sync(args):
    st = load()
    d = ensure_worktree(st)
    sy = st.setdefault("sync", {})
    if "--abort" in args:
        git("merge", "--abort", cwd=d)
        sy.update({"status": "aborted", "at": now()})
        save(st)
        print(f"sync aborted; {st['integration']} is unchanged. Tell the user: the final PR will conflict with {st['main']}.")
        return 0
    if "--commit" in args:
        left = unmerged(d)
        if left:
            print("still unresolved: " + ", ".join(left))
            return 3
        r = git("commit", "--no-edit", cwd=d)
        if r.returncode and "nothing to commit" not in r.stdout + r.stderr:
            print(r.stdout + r.stderr)
            return 1
        sy.update({"status": "merged", "at": now(), "sha": git("rev-parse", "--short", "HEAD", cwd=d).stdout.strip(),
                   "resolved": sy.get("files", [])})
        save(st)
        print(f"synced: {st['main']} merged into {st['integration']} at {sy['sha']} — run the conflict-zone tests for the files resolved")
        return 0
    if git("rev-parse", "--verify", "--quiet", "MERGE_HEAD", cwd=d).returncode == 0:
        print("a sync merge is already in progress: resolve it, then `runner.py sync --commit` (or `--abort`)")
        return 3
    ref = main_ref(st)
    if git("merge-base", "--is-ancestor", ref, st["integration"]).returncode == 0:
        sy.update({"status": "up-to-date", "at": now()})
        save(st)
        print(f"{st['integration']} already contains {ref}")
        return 0
    r = git("merge", "--no-ff", "-m", f"merge {st['main']} into {st['integration']}", ref, cwd=d)
    if not r.returncode:
        sy.update({"status": "merged", "at": now(), "sha": git("rev-parse", "--short", "HEAD", cwd=d).stdout.strip()})
        save(st)
        print(f"synced cleanly: {ref} merged into {st['integration']} — run the tests covering the files {st['main']} changed")
        return 0
    files = unmerged(d)
    sy.update({"status": "conflict", "at": now(), "files": files})
    save(st)
    print(f"""SYNC CONFLICT — {ref} into {st['integration']}
Resolver brief — work only in: {os.path.relpath(d, ROOT)}  (merge in progress; DO NOT commit)
Conflicted files: {', '.join(files)}
Stories on this side: {', '.join(touching(st, files)) or 'see git log'}
Keep what {st['main']} changed AND what the stories changed. Run the tests covering these files,
then `git -C {os.path.relpath(d, ROOT)} add <files>` — no commit. Reply in 15 lines.
Then: reviewer on `git -C {os.path.relpath(d, ROOT)} diff --cached` → PASS: `runner.py sync --commit`; else `runner.py sync --abort`.""")
    return 3


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "fix"


def cmd_fix(args):
    st = load()
    name = slug(args[0])
    opt = lambda k: args[args.index(k) + 1] if k in args and args.index(k) + 1 < len(args) else ""
    fx = st["fixes"].get(name) or {"attempts": 0}
    if fx.get("attempts", 0) >= fix_attempts() + 1 and fx.get("status") != "merged":
        print(f"fix {name} already tried {fx['attempts']} time(s): park it for the user")
        return 1
    d = os.path.join(ROOT, ".worktrees", "fix-" + name)
    add_worktree(d, "fix/" + name, st["integration"])
    fx.update({"branch": "fix/" + name, "dir": os.path.relpath(d, ROOT), "status": "fixing",
               "story": opt("--story"), "test": opt("--test") or fx.get("test", ""),
               "bug": opt("--bug") or fx.get("bug", ""), "attempts": fx.get("attempts", 0) + 1,
               "note": fx.get("note", ""), "sha": fx.get("sha", "")})
    st["fixes"][name] = fx
    save(st)
    what = (f"failing test: {fx['test']}" if fx["test"] else "") + (f"; bug: {fx['bug']}" if fx["bug"] else "")
    sfile = st["stories"][find(st, fx["story"])]["file"] if fx["story"] else ""
    print(f"""Fixer brief — {name}
Work only in: {fx['dir']}  (branch {fx['branch']}, cut from {st['integration']})
Problem: {what or 'see the request'}
{('Story behind it: ' + sfile) if sfile else ''}
1. Reproduce it first{(' (' + st['commands']['focused'] + ')') if st['commands'].get('focused') else ''}: a failing test, or a new test that fails for this bug.
2. Find the root cause; fix the code, never weaken or skip the test.
3. Re-run the reproducing test and the tests around the change. Commit on {fx['branch']}. Never push.
Reply in 15 lines: root cause, files changed, tests and result, anything unsure — or NEEDS-DECISION.
Then: reviewer on {fx['branch']} vs {st['integration']} (fix focus) → PASS: `runner.py merge-fix {name}`.""")
    return 0


def cmd_merge_fix(args):
    st = load()
    name = slug(args[0])
    fx = st["fixes"].get(name)
    if not fx:
        print(f"unknown fix {name}")
        return 1
    d = ensure_worktree(st)
    label = fx.get("test") or fx.get("bug") or name
    r = git("merge", "--no-ff", "-m", f"fix: {label[:60]}", fx["branch"], cwd=d)
    if r.returncode:
        files = unmerged(d)
        git("merge", "--abort", cwd=d)
        fx.update({"status": "parked", "note": "merge conflict: " + ", ".join(files[:5])})
        save(st)
        print(f"CONFLICT merging {fx['branch']} — parked")
        return 3
    fx.update({"status": "merged", "sha": git("rev-parse", "--short", "HEAD", cwd=d).stdout.strip()})
    if fx.get("story"):
        sid = find(st, fx["story"])
        if st["stories"][sid]["status"] == "test-failed":
            st["stories"][sid]["status"] = "merged"
            st["stories"][sid]["note"] = f"fixed by {fx['branch']}"
    save(st)
    print(f"merged {fx['branch']} into {st['integration']} at {fx['sha']} — re-run: {fx.get('test') or 'the reproducing test'}")
    return cmd_status(["--line"])


def cmd_fix_set(args):
    st = load()
    name = slug(args[0])
    fx = st["fixes"].setdefault(name, {"attempts": 0, "branch": "fix/" + name})
    fx["status"] = args[1]
    if "--note" in args:
        fx["note"] = args[args.index("--note") + 1]
    save(st)
    print(f"fix {name} → {args[1]}")
    return 0


def cmd_bugs(_args):
    st = load()
    base = main_ref(st)
    rng = f"{base}...{st['integration']}"
    stat = git("diff", "--stat", rng).stdout.strip().splitlines()
    files = git("diff", "--name-only", rng).stdout.split()
    merged = [f"{s['short']} {s['title']} ({s['file']})" for s in st["stories"].values() if s["status"] == "merged"]
    print(f"""Bug hunt — range {rng} ({len(files)} files)
{chr(10).join(stat[-1:])}
Stories merged: {'; '.join(merged) or 'none'}
Hunter brief: review `git diff {rng}` for bugs BETWEEN stories (contracts, shared data, migrations,
ordering, auth, money, races, error paths) and inside them. Each finding: severity (critical/high/
medium/low), file:line, how to reproduce, the fix in one line, files the fix touches. 40 lines max.
Then: per chosen finding `runner.py fix bug-<n> --bug '<one line>'` → fixer → reviewer → `runner.py merge-fix bug-<n>`;
findings whose files do not overlap can be fixed in parallel.""")
    return 0


def cmd_cleanup(_args):
    st = load()
    gone = []
    for d in sorted(glob.glob(os.path.join(ROOT, ".worktrees", "*"))):
        name = os.path.basename(d)
        if not (name.startswith("resolve-") or name.startswith("fix-")):
            continue
        b = git("rev-parse", "--abbrev-ref", "HEAD", cwd=d).stdout.strip()
        if b and is_merged(b, st["integration"]) and not git("status", "--porcelain", cwd=d).stdout.strip():
            git("worktree", "remove", d)
            gone.append(name)
    print("removed: " + (", ".join(gone) or "nothing") + " (branches are kept)")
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
            "report": cmd_report, "hint": cmd_hint, "resolve": cmd_resolve, "sync": cmd_sync,
            "fix": cmd_fix, "merge-fix": cmd_merge_fix, "fix-set": cmd_fix_set, "bugs": cmd_bugs,
            "cleanup": cmd_cleanup}
    if argv[0] not in cmds:
        print(__doc__)
        return 1
    if argv[0] in ("brief", "start", "set", "merge", "scope", "tests", "resolve", "fix", "merge-fix", "fix-set") and len(argv) < 2:
        print(f"usage: runner.py {argv[0]} ID …")
        return 1
    if argv[0] in ("set", "fix-set") and len(argv) < 3:
        print(f"usage: runner.py {argv[0]} ID …")
        return 1
    return cmds[argv[0]](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
