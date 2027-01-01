#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — drives bmad:parallel-plan One go until the handoff exists.

A model told "do it all in one go" still stops after a few stories. This script holds the plan instead:
it says the ONE next thing, makes complete stories ready-for-dev itself, and its Stop hook sends the tab
back to work until every story of the scope is handed off or left out with a reason.

Usage: bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/parallel-plan/scripts/plan_go.py" <command> [output-folder]

  start [--batch 2 | --epics 3 | --stories 2.1,2.4]   open a go and print the first step
  next                       print the next step (run it after each step)
  skip <id,...> --why TEXT   leave stories out of this go; they stay backlog
  end                        close the go (the user wants to stop or do something else)
  stop-hook                  Stop hook: reads the payload on stdin

A story is complete when it has its sections, acceptance criteria, citations, a "Blocked by" line and an
Owned Scope, no open CQ and no {{placeholder}}, does not say itself that it must stay backlog, and is under
TWICE the size limits (delivery.story_limits): a little over the limit is no reason to hold a story back.

It ends: a story tried 3 times without a change is left out by itself, and so is one held by a parked CQ.
State: <output>/.local/plan-go.json. Writes that file and the status of complete stories
(backlog -> ready-for-dev) in the story file and sprint-status.yaml. Planning files only; never code or git.
"""
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(PLUGIN, "scripts"))
import board  # noqa: E402
import story_size_check as size  # noqa: E402

GROUP, TRIES, MAX_AGE = 8, 3, 24 * 3600
OPEN = ("undecided", "unfinished", "unwritten")
SECTIONS = ("Acceptance Criteria", "Tasks", "Dev Notes", "Testing", "Dependency Maps", "Owned File/Module Scope")
HOLD = re.compile(r"(?:giữ|để)\s+(?:nguyên\s+)?[`*]*backlog|(?:keep|stays?|remain)s?\s+(?:in\s+)?[`*]*backlog", re.I)
PY = 'bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/'


def state_path(out):
    return os.path.join(out, ".local", "plan-go.json")


def save(out, st):
    os.makedirs(os.path.dirname(state_path(out)), exist_ok=True)
    tmp = state_path(out) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1, ensure_ascii=False)
    os.replace(tmp, state_path(out))


def read_raw(path):
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
            return f.read()
    except OSError:
        return ""


def write_raw(path, text):
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(text)


def story_files(out):
    import glob
    for d in ("stories", "implementation/stories", "."):
        fs = glob.glob(os.path.join(glob.escape(os.path.join(out, d)), "*.story.md"))
        if fs:
            return {board.ready_now.short(os.path.basename(f)): f for f in fs}
    return {}


def defects(path, lim):
    """What keeps one written story from ready-for-dev; [] = complete."""
    text = read_raw(path).replace("\r\n", "\n")
    body = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    bad = [f"section '{s}' is missing or empty" for s in SECTIONS if not size.section(body, re.escape(s)).strip()]
    _e, scope, acs, words, _h = size.check(path, lim)
    if not bad:
        if not acs:
            bad.append("no numbered acceptance criterion")
        if not scope:
            bad.append("no path in Owned File/Module Scope")
        if "[Source:" not in size.section(body, "Dev Notes"):
            bad.append("Dev Notes cite no source")
        if not re.search(r"^\s*[-*]\s+\**Blocked by:?\**", size.section(body, "Dependency Maps"), re.I | re.M):
            bad.append("Dependency Maps has no '- **Blocked by:** <ids | none>' line")
    if "{{" in body:
        bad.append("a {{placeholder}} is left")
    for n, k, what in ((acs, "max_acs", "acceptance criteria"), (scope, "max_owned_paths", "owned paths"), (words, "max_words", "words")):
        if n > 2 * lim[k]:
            bad.append(f"{n} {what}, more than twice the limit of {lim[k]}: split it in two stories")
    for line in re.split(r"^## Change Log", body, flags=re.M)[0].splitlines():
        if HOLD.search(line):
            bad.append("the story says it must stay backlog: settle that on the recommended option and delete the remark (%s)"
                       % line.strip()[:110])
            break
    return bad


def make_ready(out, sid, path):
    text = read_raw(path)
    new = re.sub(r"^(\*\*Status:\*\*[ \t]*[`'\"]?)(?:backlog|draft)\b", r"\g<1>ready-for-dev", text, count=1, flags=re.M | re.I)
    if new == text:
        return False
    write_raw(path, new)
    sp = os.path.join(out, "sprint-status.yaml")
    lines, inside = read_raw(sp).splitlines(True), False
    for i, line in enumerate(lines):
        m = re.match(r"^\s*-\s*id:\s*[\"']?(\d+\.\d+[a-z]?)", line)
        if re.match(r"^\s*-\s*id:", line):
            inside = bool(m and m.group(1) == sid)
        elif inside and re.match(r"^\s+status:\s*[\"']?(backlog|draft)\b", line):
            lines[i] = re.sub(r"(status:\s*[\"']?)(?:backlog|draft)\b", r"\1ready-for-dev", line, count=1)
            write_raw(sp, "".join(lines))
            break
    return True


def scope_ids(out, st, col):
    a = st["args"]
    if "--batch" in a:
        want, ids = board.numbers(a["--batch"]), set()
        for b, _name, toks in board.read_batches(out):
            if b in want:
                ids |= {s for s in col if s in toks or "E" + s.split(".")[0] in toks}
        return ids
    if "--epics" in a:
        return {s for s in col if s.split(".")[0] in a["--epics"]}
    if "--stories" in a:
        return {s for s in col if s in a["--stories"]}
    return set(col)


def mtime(path):
    try:
        return os.path.getmtime(path)
    except (OSError, TypeError):
        return 0


def step(out, st, count=False):
    """(done?, text). Makes complete stories ready, leaves hopeless ones out, names the next thing to do.

    count: this look was forced by the Stop hook, so the work it names counts as tried."""
    lim, files, pulled = size.limits(), story_files(out), set(st.get("pulled", []))
    while True:
        col, why, _late, holds, cqs, man, _plan, texts = board.collect(out)
        ids = (scope_ids(out, st, col) | pulled) & set(col)
        bad = {s: defects(files[s], lim) for s in ids if col[s] == "unfinished" and s in files}
        flip = [s for s in bad if not bad[s] and s not in st["skipped"] and make_ready(out, s, files[s])]
        st["made_ready"] = sorted(set(st["made_ready"]) | set(flip), key=board.key)
        # a complete story outside the scope that one of ours waits for comes along
        deps = {d for s in ids if s in files and col[s] not in ("done",) for d in board.ready_now.blocked_by(texts[s])}
        more = {d for d in deps - ids if d in files and col.get(d) in ("unfinished", "ready") and not defects(files[d], lim)}
        pulled |= more
        if not flip and not more:
            break
    st["pulled"] = sorted(pulled, key=board.key)
    for s in ids:
        hs = holds.get(s, []) if col[s] == "undecided" else []
        if hs and s not in st["skipped"] and all((cqs.get(c) or {}).get("parked") for c in hs):
            st["skipped"][s] = "waits for parked " + ", ".join(hs)
    todo = {c: sorted((s for s in ids if col[s] == c and s not in st["skipped"]), key=board.key) for c in OPEN}
    ready = sorted((s for s in ids if col[s] == "ready"), key=board.key)

    def tried(names, stamp):
        """Count a forced look; after TRIES without a change, give up on these. True = gave up."""
        if not count:
            return False
        gave = False
        for s in names:
            old = st["tries"].get(s) or {}
            n = old.get("n", 0) + 1 if old.get("stamp") == stamp(s) else 1
            st["tries"][s] = {"n": n, "stamp": stamp(s)}
            if n > TRIES:
                gave = True
                st["skipped"].setdefault(s, "; ".join(bad.get(s) or []) or why.get(s) or "could not be completed")
        return gave

    head = "plan-go: %d stories in scope, %d done, %d handed off, %d ready, %d to complete, %d left out.\n" % (
        len(ids), sum(col[s] == "done" for s in ids), sum(col[s] in ("queued", "running", "stuck") for s in ids), len(ready),
        sum(map(len, todo.values())), len([s for s in st["skipped"] if s in ids and col[s] in OPEN]))

    if ready and st["ship_tries"] < TRIES:
        st["ship_tries"] += 1 if count else 0
        live = [s for s in man if col.get(s) in ("queued", "running", "stuck")]
        batch = sorted(board.numbers(st["args"].get("--batch", [])), key=int)
        branch = "the manifest's current integration branch (it still has %d unmerged stories: keep them in it)" % len(live) if live \
            else "integration/batch-%s" % batch[0] if len(batch) == 1 else "the one config.yaml names"
        plan_ids = ",".join(sorted(set(ready) | set(live), key=board.key))
        return False, head + (
            "NEXT: hand off the %d ready stories now%s. In this turn:\n"
            "1. build-dependency-graph.py --only %s, then plan-parallel-waves.py, then parallelization-plan.md;\n"
            "2. bmad:dev-handoff for exactly these ids, no model card, integration branch: %s;\n"
            "3. `plan_go.py next`.") % (len(ready), ", the rest follows" if any(todo.values()) else "", plan_ids, branch)
    if todo["undecided"]:
        group = todo["undecided"]
        if tried(group, lambda s: ",".join(holds.get(s, []))):
            return step(out, st)
        names = sorted({c for s in group for c in holds.get(s, [])})
        return False, head + ("NEXT: bmad:cq Decide all for %s, on the recommended options, without a question to the user "
                              "(a decided one that waits for its audit: run that audit once). Then `plan_go.py next`.") % ", ".join(names)
    for kind in ("unfinished", "unwritten"):
        group = todo[kind][:GROUP]
        if not group:
            continue
        if tried(group, lambda s: mtime(files.get(s))):
            return step(out, st)
        lines = ["- %s: %s" % (s, "; ".join(bad.get(s) or []) or "write the story file") for s in group]
        return False, head + (
            "NEXT: complete these %d of %d stories, all of them, in parallel story-author agents where the host has agents. Fix ONLY what is "
            "listed. Planning still owns these drafts, so Acceptance Criteria / Dev Notes / Testing may be edited; one decision-log line "
            "covers the go. Do not audit, do not re-check the base branch, do not change their status: this script does it.\n%s\n"
            "Then `plan_go.py next`. Truly impossible: `plan_go.py skip <id> --why \"...\"`.") % (len(group), len(todo[kind]), "\n".join(lines))

    st["finished"] = time.strftime("%Y-%m-%d %H:%M")
    handed = sorted((s for s in ids if col[s] in ("queued", "running", "stuck")), key=board.key)
    left = ["- %s: %s" % (s, st["skipped"].get(s) or why.get(s) or col[s]) for s in sorted(ids, key=board.key)
            if col[s] in OPEN + ("waiting", "check", "ready")]
    return True, head + "FINISHED. Handed off (%d): %s\n%s%s" % (
        len(handed), ", ".join(handed) or "none", "Left out:\n" + "\n".join(left) + "\n" if left else "",
        "Tell the user this in a short table and that `/dev-runner:run` in a new session (or `/dev-runner:continue` when a run is "
        "open) starts the coding." if handed else "Nothing could be handed off: tell the user exactly which facts are missing.")


def live_work(data):
    """Do agents of this tab still work? None when the host does not say."""
    tasks = data.get("background_tasks")
    if isinstance(tasks, list):
        return any(not isinstance(t, dict) or str(t.get("status", "running")).lower() in ("running", "pending", "in_progress")
                   for t in tasks)
    agents = set()
    for line in tail(data.get("transcript_path")).splitlines():
        if '"subagent.' not in line and '"agent_idle"' not in line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        t, d = e.get("type", ""), e.get("data") or {}
        if t == "subagent.started":
            agents.add(e.get("agentId"))
        elif t in ("subagent.completed", "subagent.failed"):
            agents.discard(e.get("agentId"))
        elif isinstance(d.get("kind"), dict):
            agents.discard(d["kind"].get("agentId"))
    return bool(agents) or None


def tail(path, size_=8 * 1024 * 1024):
    try:
        with open(path or "", "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - size_))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def stop_hook():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    out = board.find_out(None)
    st = board.load(state_path(out)) if out else {}
    if not st or st.get("finished") or time.time() - st.get("touched", 0) > MAX_AGE or night(out):
        return 0
    sess = data.get("session_id") or ""
    if not st.get("session"):
        log = tail(data.get("transcript_path"))
        if not sess or (log and st["token"] not in log):
            return 0                              # another tab: the go's own tab printed the token
        st["session"] = sess
    if st["session"] != sess or live_work(data):
        return 0
    st["forced"] = st.get("forced", 0) + 1
    done, text = step(out, st, count=True)
    if st["forced"] > 200:                        # a backstop; the tries above end it long before
        st["finished"] = "gave up"
    st["touched"] = time.time()
    save(out, st)
    print(json.dumps({"decision": "block", "reason": (
        text if done else "bmad:parallel-plan One go is not finished: do not end with a status report and do not ask the user. "
        "(The user asked to stop or for something else? `plan_go.py end`, then answer them.)\n" + text)}, ensure_ascii=False))
    return 0


def night(out):
    return os.path.exists(os.path.join(out, "night", ".active"))


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if args else 2
    cmd = args.pop(0)
    if cmd == "stop-hook":
        try:
            return stop_hook()
        except Exception as e:                    # a hook must never trap the tab
            print("plan-go: %s" % e, file=sys.stderr)
            return 0
    opts, rest = {}, []
    while args:
        a = args.pop(0)
        if a in ("--batch", "--epics", "--stories", "--why") and args:
            v = args.pop(0)
            opts[a] = v if a == "--why" else sorted(x.strip() for x in v.split(",") if x.strip())
        elif a.startswith("-"):
            print("unknown option " + a, file=sys.stderr)
            return 2
        else:
            rest.append(a)
    skip = rest.pop(0) if cmd == "skip" and rest else ""
    out = board.find_out(rest[0] if rest else None)
    if not out or cmd not in ("start", "next", "skip", "end") or (cmd == "skip" and not (skip and opts.get("--why"))):
        print("no BMAD planning folder found" if not out else __doc__, file=sys.stderr)
        return 2
    if night(out):
        print("a night charter is open: only bmad:night makes stories ready", file=sys.stderr)
        return 2
    if cmd == "start":
        st = {"args": opts, "token": "plan-go-%x" % int(time.time() * 1000), "session": "", "started": time.strftime("%Y-%m-%d %H:%M"),
              "skipped": {}, "tries": {}, "made_ready": [], "pulled": [], "ship_tries": 0}
        col = board.collect(out)[0]
        if "--batch" in opts and not board.numbers(opts["--batch"]) <= {b[0] for b in board.read_batches(out)}:
            print("batches.md does not have that batch: write its row first (| 2 | name | 2.1, 2.4, epic 5 |)", file=sys.stderr)
            return 2
        if not scope_ids(out, st, col):
            print("no story in that scope", file=sys.stderr)
            return 2
        print("[%s]" % st["token"])
    else:
        st = board.load(state_path(out))
        if not st:
            print("no go is open: plan_go.py start", file=sys.stderr)
            return 2
    st["touched"] = time.time()
    if cmd == "end":
        st["finished"] = "ended"
        save(out, st)
        print("closed. What was made ready stays ready.")
        return 0
    if cmd == "skip":
        for s in skip.split(","):
            st["skipped"][s.strip()] = opts["--why"]
    st.pop("finished", None)
    _done, text = step(out, st)
    save(out, st)
    print(text)
    if cmd == "start" and st["made_ready"]:
        print("Made ready-for-dev (complete, no open question): " + ", ".join(st["made_ready"]))
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
