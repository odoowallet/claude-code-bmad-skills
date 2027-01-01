#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — drives a go: bmad:parallel-plan until the handoff exists, or (--audit)
bmad:epics-and-stories until every story of the scope passed an independent audit and is ready-for-dev.

A model told "do it all in one go" still stops after a few stories. This script holds the plan instead:
it says the ONE next thing, makes complete stories ready-for-dev itself, and its Stop hook sends the tab
back to work until every story of the scope is handed off or left out with a reason.

Usage: bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/parallel-plan/scripts/plan_go.py" <command> [output-folder]

  start [--batch 2 | --epics 3 | --stories 2.1,2.4]   open a go and print the first step
  start --audit [...]        the same for bmad:epics-and-stories: ends with audited ready-for-dev stories, no handoff
  next                       print the next step (run it after each step)
  accept <id,...> --why TEXT the user accepted the CONCERNS of the last audit; TEXT names the D-ID. Never a FAIL
  skip <id,...> --why TEXT   leave stories out of this go; they stay backlog
  end                        close the go (the user wants to stop or do something else)
  stop-hook                  Stop hook: reads the payload on stdin
  prompt-hook                UserPromptSubmit hook: the user typed /bmad:parallel-plan (or finishing a batch or the
                             backlog with /bmad:epics-and-stories) -> opens the go itself, so it never depends on
                             the model running `start`; "stop" / "dừng" closes it

A story is complete when it has its sections, acceptance criteria, citations, a "Blocked by" line and an
Owned Scope, no open CQ and no {{placeholder}}, does not say itself that it must stay backlog, and is under
TWICE the size limits (delivery.story_limits): a little over the limit is no reason to hold a story back.

With --audit a complete story needs a PASS of bmad:readiness-auditor that is newer than its last edit. What was begun
is finished before anything new is written (fix, audit, decide, complete, write), so an interrupted go leaves ready
stories and not a pile of drafts. Without --audit an open FAIL still holds a story back.

It ends: a story tried 3 times without a change is left out by itself. A parked CQ is decided like any other, unless
it failed its audit, contradicts a D-ID, or (cq.preflight auto) needs a fact only the user has; ask / off: left out.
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
import audit_round  # noqa: E402
import board  # noqa: E402
import host_models  # noqa: E402
import story_size_check as size  # noqa: E402

REPORT = re.compile(r"^validate-story-(\d+\.\d+[a-z]?)(?:\.[a-z][\w-]*?)?-\d{4}-\d\d-\d\d(?:-f\d+)?(?:-r\d+)?\.md$", re.I)
MAKE = re.compile(r"\b(?:create|write|finish|complete|ready|viết|tạo|hoàn thiện|hoàn thành|sẵn sàng)\b", re.I)
SAID_STORIES = re.compile(r"^\s*(?:bmad\s+)?(?:write|finish|complete|viết|hoàn thiện|hoàn thành)\s+(?:(?:hết|all|the|các)\s+)*"
                          r"(?:story|stories)\b.*?\b(?:đợt|lượt|batch)\s*\d", re.I)
GROUP, CQS, TRIES, MAX_AGE = 8, 15, 3, 24 * 3600
OPEN = ("undecided", "unfinished", "unwritten")
SECTIONS = ("Acceptance Criteria", "Tasks", "Dev Notes", "Testing", "Dependency Maps", "Owned File/Module Scope")
HOLD = re.compile(r"(?:giữ|để)\s+(?:nguyên\s+)?[`*]*backlog|(?:keep|stays?|remain)s?\s+(?:in\s+)?[`*]*backlog", re.I)
STAYS = re.compile(r"\bD-\d+|audit.{0,40}(?:fail|twice|hai lần)|(?:fail|trượt).{0,20}audit", re.I)   # parked for good
USER_FACT = re.compile(r"user fact|only the user|chỉ (?:người dùng|user)", re.I)
TYPED = re.compile(r'^\s*(?:The user explicitly invoked the "/|/|\$)?bmad[:\- ](parallel-plan|epics-and-stories)\b"?', re.I)
SAID = re.compile(r"^\s*(?:bmad\s+)?(?:plan parallel|lên plan parallel|chốt (?:hết )?(?:đợt|lượt|batch) \d)", re.I)
BATCH = re.compile(r"(?:đợt|lượt|batch)\s*(\d+)(?:\s*(?:-|–|tới|đến|to)\s*(\d+))?", re.I)
STOP = re.compile(r"^\s*(?:bmad\s+)?(?:dừng|ngưng|ngừng|khoan|hủy|huỷ|stop|cancel)\b", re.I)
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
    ep = os.path.join(out, "epics.md")
    rows = read_raw(ep)
    row = re.sub(r"^(\|[ \t*`]*" + re.escape(sid) + r"[ \t*`]*\|.*\|[ \t*`]*)(?:backlog|draft)(?=[ \t*`]*\|[ \t]*\r?$)", r"\1ready-for-dev",
                 rows, flags=re.M | re.I)
    if row != rows:
        write_raw(ep, row)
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


def preflight(out):
    m = re.search(r"^cq:[^\n]*\n(?:[ \t]+.*\n|[ \t]*\n|#.*\n)*?[ \t]+preflight:[ \t]*[\"']?(\w+)", read_raw(os.path.join(out, "config.yaml")), re.M)
    return m.group(1).lower() if m else "auto"


def stays_parked(cq, mode):
    """A parked CQ this go may not decide. "Check it against the code first" is none of these reasons."""
    why = cq.get("Parked", "") if cq.get("parked") else ""
    return bool(why and (mode in ("ask", "off") or STAYS.search(why) or (mode != "all" and USER_FACT.search(why))))


def audits(out):
    """{story: (verdict, time, path)} of its newest audit report."""
    d, found = os.path.join(out, "audit"), {}
    for n in os.listdir(d) if os.path.isdir(d) else ():
        m, p = REPORT.match(n), os.path.join(d, n)
        if m and mtime(p) >= found.get(m.group(1), ("", -1, ""))[1]:
            found[m.group(1)] = (audit_round.verdict_of(p), mtime(p), p)
    return found


def audit_need(out, st, sid, path, last):
    """(what, detail) for a complete story: pass | fix (report) | audit (round) | left (why)."""
    verdict, when, report = last or ("", 0, "")
    if verdict == "CONCERNS" and sid in st.get("accepted", {}):
        return "pass", ""
    edited = mtime(path) > when
    if verdict == "PASS" and not edited:
        return "pass", ""
    name = "story-" + sid
    res = audit_round.next_round(out, name)
    if report and edited and (verdict == "PASS" or (res["ACTION"] == "stop" and when < st.get("t0", 0))):
        res = audit_round.next_round(out, name, fresh=True)      # changed after a PASS, or after an earlier go gave up
    if res["ACTION"] == "stop":
        return "left", "the audit still says %s after %d rounds, see audit/%s" % (verdict, res["ROUND"] - 1, os.path.basename(report))
    if verdict in ("FAIL", "CONCERNS") and not edited and res["MODE"] == "delta":
        return "fix", report
    return "audit", res


def models():
    """Which model the agents get on this host: a weak default model is what wastes most."""
    h = host_models.host()
    if h == "claude":
        return ""
    s = host_models.saved().get(h)
    if not s:
        return "First run `host_models.py check` (free) and pass its models to the agents. "
    if s.get("auto_only"):
        return ""
    pairs = [(a, s.get(r)) for a, r in (("story-author", "implement"), ("readiness-auditor", "review")) if s.get(r)]
    return "Pass the model on every agent call: %s. " % ", ".join("%s = %s" % p for p in pairs) if pairs else ""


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


def step(out, st, count=False, drop=False):
    """(done?, text). Makes complete stories ready, leaves hopeless ones out, names the next thing to do.

    count: this look was forced by the Stop hook, so the work it names counts as tried.
    drop: the same work was named again and again and nothing changed: leave it out now."""
    audited = bool(st.get("audit"))
    lim, files, pulled, mode = size.limits(), story_files(out), set(st.get("pulled", [])), preflight(out)
    while True:
        col, why, _late, holds, cqs, man, _plan, texts = board.collect(out)
        ids = (scope_ids(out, st, col) | pulled) & set(col)
        bad = {s: defects(files[s], lim) for s in ids if col[s] == "unfinished" and s in files}
        last, need = audits(out), {}
        for s in bad:
            verdict, when, report = last.get(s, ("", 0, ""))
            if audited and not bad[s]:
                need[s] = audit_need(out, st, s, files[s], last.get(s))
            elif verdict == "FAIL" and not audited and mtime(files[s]) <= when:
                bad[s].append("its audit says FAIL: fix the findings of audit/%s" % os.path.basename(report))
        flip = [s for s in bad if not bad[s] and need.get(s, ("pass",))[0] == "pass" and s not in st["skipped"]
                and make_ready(out, s, files[s])]
        st["made_ready"] = sorted(set(st["made_ready"]) | set(flip), key=board.key)
        # a complete story outside the scope that one of ours waits for comes along
        deps = {d for s in ids if s in files and col[s] not in ("done",) for d in board.ready_now.blocked_by(texts[s])}
        more = set() if audited else {d for d in deps - ids if d in files and col.get(d) in ("unfinished", "ready") and not defects(files[d], lim)}
        pulled |= more
        if not flip and not more:
            break
    st["pulled"] = sorted(pulled, key=board.key)
    for s in ids:
        hs = [c for c in holds.get(s, []) if stays_parked(cqs.get(c) or {}, mode)] if col[s] == "undecided" else []
        if hs:
            st["skipped"].setdefault(s, "waits for parked " + ", ".join(hs))
    for s, (what, detail) in need.items():
        if what == "left":
            st["skipped"].setdefault(s, detail)
    todo = {c: sorted((s for s in ids if col[s] == c and s not in st["skipped"]), key=board.key) for c in OPEN}
    by_audit = {k: [s for s in todo["unfinished"] if need.get(s, ("",))[0] == k][:GROUP] for k in ("fix", "audit")}
    ready = sorted((s for s in ids if col[s] == "ready"), key=board.key)

    def tried(names, stamp):
        """Count a forced look; after TRIES without a change, give up on these. True = gave up."""
        st["looked"] = "|".join("%s=%s" % (s, stamp(s)) for s in names)
        if drop:
            for s in names:
                st["skipped"].setdefault(s, "nothing came back for it after %d rounds (%s)" % (
                    TRIES, "; ".join(bad.get(s) or []) or why.get(s) or "its agents returned no result"))
            return True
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

    def audit_work():
        """The finish-what-was-begun half of an audited go."""
        if by_audit["fix"]:
            group = by_audit["fix"]
            if tried(group, lambda s: mtime(files[s])):
                return step(out, st)
            return False, head + models() + (
                "NEXT: fix the audit findings of these %d stories, in parallel story-author agents (one per story; the agent that wrote it, "
                "when it can go on). Fix every FAIL and CONCERNS item the documents or the code answer, in one pass, and check each fix "
                "against the code it names. An open choice takes its best option as a Dev Note, raise no CQ. Only a finding that breaks an accepted "
                "decision or needs a fact of the user: `plan_go.py skip <id> --why \"<the question; your recommendation>\"`. Do not "
                "change their status.\n%s\nThen `plan_go.py next`: it asks for the re-check.") % (
                    len(group), "\n".join("- %s: audit/%s" % (s, os.path.basename(need[s][1])) for s in group))
        group = by_audit["audit"]
        if tried(group, lambda s: "%s/%s" % (mtime(files[s]), last.get(s, ("", 0))[1])):
            return step(out, st)
        rows = []
        for s in group:
            r = need[s][1]
            rows.append("- %s: MODE=%s%s REPORT=%s" % (s, r["MODE"], " PREVIOUS=" + r["PREVIOUS"] if r["MODE"] == "delta" else "", r["REPORT"]))
        return False, head + models() + (
            "NEXT: get these %d stories audited.\n"
            "1. Free checks first, so that the audit is not spent on them: scope-conflict-check.sh, trace_check.py --partial, "
            "story_size_check.py (brownfield: brownfield-check.sh). Fix what names these stories.\n"
            "2. Then readiness-auditor agents in parallel, domain `artifact`, up to 4 stories of one epic per agent, ONE report per story at "
            "its REPORT path with its `**Verdict:**` line. Checklist: the Validate part of bmad:epics-and-stories and its "
            "REFERENCE.md, and every path, symbol and citation checked against the code. Never the agent that wrote the story. Do "
            "not edit a story while it is audited.\n%s\n3. `plan_go.py next`: it makes the ones that PASS ready-for-dev by itself.") % (len(group), "\n".join(rows))

    if by_audit["fix"] or by_audit["audit"]:
        return audit_work()
    if not audited and ready and st["ship_tries"] < TRIES:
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
        group, names = [], set()
        for s in todo["undecided"]:               # a turn's worth of questions, whole stories
            if group and len(names | set(holds.get(s, []))) > CQS:
                continue
            group.append(s)
            names |= set(holds.get(s, []))
        if tried(group, lambda s: ",".join(holds.get(s, []))):
            return step(out, st)
        return False, head + (
            "NEXT: bmad:cq Decide all for %s (they hold %s). Take the option each one recommends: Status Provisional, Decided by the "
            "user (delegated), delete its Parked line, tick it in the stories, then cq_sync.py --fix. \"Compare with the base / contract / "
            "app first\" is no reason to keep one open: look once in the code, and what stays unsure becomes the first task of the story. "
            "Raise no new CQ and park nothing; no question to the user (a decided one that waits for its audit: run that audit once). "
            "Only an option that breaks an accepted decision stays parked, with that D-ID in the Parked line. A story that truly waits for someone outside (a bank, a lawyer): `plan_go.py skip`. Then `plan_go.py next`.") % (
                ", ".join(sorted(names)), ", ".join(group))
    for kind in ("unfinished", "unwritten"):
        group = todo[kind][:GROUP]
        if not group:
            continue
        if tried(group, lambda s: mtime(files.get(s))):
            return step(out, st)
        lines = ["- %s: %s" % (s, "; ".join(bad.get(s) or []) or "write the story file") for s in group]
        return False, head + models() + (
            "NEXT: complete these %d of %d stories, all of them, in parallel story-author agents where the host has agents. Fix ONLY what is "
            "listed. Planning still owns these drafts, so Acceptance Criteria / Dev Notes / Testing may be edited; one decision-log line "
            "covers the go. An unclear point takes its best option as a Dev Note: raise no CQ, park nothing. %s, do not change their status: this script does it.\n%s\n"
            "An agent that returned without a file is not started again the same way: give that story another model, or write it yourself.\n"
            "Then `plan_go.py next`. Truly impossible: `plan_go.py skip <id> --why \"...\"`.") % (len(group), len(todo[kind]),
                "The audit comes next: write for it, with every path, symbol and citation looked up and not guessed. Write no other story before these passed"
                if audited else "Do not audit, do not re-check the base branch", "\n".join(lines))

    st["finished"] = time.strftime("%Y-%m-%d %H:%M")
    if audited:
        good = sorted((s for s in ids if col[s] in ("ready", "waiting")), key=board.key)
        left = ["- %s: %s" % (s, st["skipped"].get(s) or why.get(s) or col[s]) for s in sorted(ids, key=board.key) if col[s] in OPEN]
        return True, head + "FINISHED. Ready-for-dev (%d): %s\n%s%s" % (
            len(good), ", ".join(good) or "none", "NOT ready, still drafts (%d):\n" % len(left) + "\n".join(left) + "\n" if left else "",
            "Tell the user first how many are ready and how many are not; never call a draft done. Put all that needs the user in ONE table "
            "(question, recommendation, stories). CONCERNS the user accepts: log the D-ID, then `plan_go.py accept <id> --why \"D-NNN\"`. "
            + ("Coding: `/bmad:parallel-plan` for this scope hands the ready ones off." if good else ""))
    handed = sorted((s for s in ids if col[s] in ("queued", "running", "stuck")), key=board.key)
    left = ["- %s: %s" % (s, st["skipped"].get(s) or why.get(s) or col[s]) for s in sorted(ids, key=board.key)
            if col[s] in OPEN + ("waiting", "check", "ready")]
    return True, head + "FINISHED. Handed off (%d): %s\n%s%s" % (
        len(handed), ", ".join(handed) or "none", "Left out:\n" + "\n".join(left) + "\n" if left else "",
        "Tell the user this in a short table and that `/dev-runner:run` in a new session (or `/dev-runner:continue` when a run is "
        "open) starts the coding." if handed else "Nothing could be handed off: tell the user exactly which facts are missing.")


NAME = {False: "bmad:parallel-plan One go", True: "bmad:epics-and-stories audited go"}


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
        text if done else NAME[bool(st.get("audit"))] + " is not finished: do not end with a status report and do not ask the user. "
        "(The user asked to stop or for something else? `plan_go.py end`, then answer them.)\n" + text)}, ensure_ascii=False))
    return 0


def asked_for(prompt):
    """(the words after the command when this prompt asks for a go, else None; an audited go?)"""
    m = TYPED.match(prompt)
    if m:
        words = prompt[m.end():]
        if "<skill-context" in words:             # Copilot sends the whole skill text, the user's words last
            a = re.search(r"\nARGUMENTS:([^\0]*?)(?:</skill-context>\s*)?$", words[words.rfind("\nARGUMENTS:"):]) if "\nARGUMENTS:" in words else None
            words = a.group(1) if a else ""
        if re.search(r"\b(?:validate|kiểm tra|audit)\b", words, re.I):
            return None, False
        stories = m.group(1).lower() == "epics-and-stories"
        if stories and not re.search(r"backlog|đợt|lượt|batch", words, re.I) and not (MAKE.search(words) and re.search(r"\bepics?\s+\d", words, re.I)):
            return None, False
        return words, stories
    return prompt if SAID.match(prompt) or SAID_STORIES.match(prompt) else None, bool(SAID_STORIES.match(prompt))


def scope_of(out, words, audit=False):
    """Options for a go from the user's words; None = the script cannot tell, the model starts it."""
    col, rows, m = board.collect(out)[0], board.read_batches(out), BATCH.search(words)
    if not m and len(words) < 300:
        ids = sorted(s for s in set(re.findall(r"(?<![\w.])" + board.SID, words)) if s in col)
        epics = re.findall(r"\bepics?\s+(\d+(?:\s*,\s*\d+)*)", words, re.I)
        if ids:
            return {"--stories": ids}
        if epics:
            return {"--epics": sorted({n for e in epics for n in re.findall(r"\d+", e)})}
    want = board.numbers({m.group(1) + ("-" + m.group(2) if m.group(2) else "")}) if m else None
    for b, _name, _ids in rows:                   # several batches: the first one with work left
        opts = {"--batch": [b]}
        if (want is None or b in want) and any(
                col[s] in OPEN + (() if audit else ("ready", "waiting")) for s in scope_ids(out, {"args": opts}, col)):
            return opts
    return None if rows or want else {}


def prompt_hook():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    prompt, sess = str(data.get("prompt") or ""), data.get("session_id") or ""
    (words, audit), stop = asked_for(prompt), STOP.match(prompt)
    if words is None and not stop:
        return 0
    out = board.find_out(None)
    if not out or not sess or night(out):
        return 0
    st = board.load(state_path(out))
    is_open = bool(st) and not st.get("finished") and time.time() - st.get("touched", 0) < MAX_AGE
    if stop:
        if is_open and st.get("session") == sess:
            st["finished"] = "ended"
            save(out, st)
            print("The %s was closed: the user asked to stop." % NAME[bool(st.get("audit"))])
        return 0
    opts = scope_of(out, words, audit)
    if opts is None or (audit and not scope_ids(out, {"args": opts}, board.collect(out)[0])):
        return 0                                  # no epics or batches yet: the skill writes them, then starts the go
    if not is_open or st["args"] != opts or bool(st.get("audit")) != audit:
        st = new_state(opts, audit)
    st["session"], st["touched"] = sess, time.time()
    _done, text = step(out, st)
    save(out, st)
    print("%s is OPEN for %s: this hook ran `plan_go.py start`. Do its NEXT now, then `plan_go.py next`, until "
          "it prints FINISHED. This replaces the other steps of the skill; no status report in between.\n%s" % (
              NAME[audit],
              " ".join("%s %s" % (k, ",".join(v)) for k, v in opts.items()) or "the whole plan", text))
    return 0


def new_state(opts, audit=False):
    return {"args": opts, "audit": audit, "t0": time.time(), "accepted": {}, "token": "plan-go-%x" % int(time.time() * 1000), "session": "", "started": time.strftime("%Y-%m-%d %H:%M"),
            "skipped": {}, "tries": {}, "made_ready": [], "pulled": [], "ship_tries": 0}


def night(out):
    return os.path.exists(os.path.join(out, "night", ".active"))


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if args else 2
    cmd = args.pop(0)
    if cmd in ("stop-hook", "prompt-hook"):
        try:
            return stop_hook() if cmd == "stop-hook" else prompt_hook()
        except Exception as e:                    # a hook must never trap the tab
            print("plan-go: %s" % e, file=sys.stderr)
            return 0
    opts, rest, audit = {}, [], False
    while args:
        a = args.pop(0)
        if a in ("--batch", "--epics", "--stories", "--why") and args:
            v = args.pop(0)
            opts[a] = v if a == "--why" else sorted(x.strip() for x in v.split(",") if x.strip())
        elif a == "--audit" and cmd == "start":
            audit = True
        elif a.startswith("-"):
            print("unknown option " + a, file=sys.stderr)
            return 2
        else:
            rest.append(a)
    named = cmd in ("skip", "accept")
    skip = rest.pop(0) if named and rest else ""
    out = board.find_out(rest[0] if rest else None)
    if not out or cmd not in ("start", "next", "skip", "accept", "end") or (named and not (skip and opts.get("--why"))):
        print("no BMAD planning folder found" if not out else __doc__, file=sys.stderr)
        return 2
    if night(out):
        print("a night charter is open: only bmad:night makes stories ready", file=sys.stderr)
        return 2
    if cmd == "start":
        st = board.load(state_path(out))
        if not st or st.get("finished") or st["args"] != opts or (audit and not st.get("audit")) or time.time() - st.get("touched", 0) > MAX_AGE:
            st = new_state(opts, audit)           # the same go is open (the prompt hook did it): go on with it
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
    if cmd == "accept":
        last = audits(out)
        for s in (x.strip() for x in skip.split(",")):
            if last.get(s, ("",))[0] != "CONCERNS" or not re.search(r"\bD-\d+", opts["--why"]):
                print("accept: %s needs a last audit of CONCERNS (a FAIL is fixed, not accepted) and the D-ID of the user's yes in --why" % s, file=sys.stderr)
                return 2
            st.setdefault("accepted", {})[s] = opts["--why"]
            st["skipped"].pop(s, None)
    st.pop("finished", None)
    before = st.pop("looked", "")
    _done, text = step(out, st)
    if cmd == "next" and not _done and before and st.get("looked") == before:
        st["idle"] = st.get("idle", 0) + 1        # the model asks again and nothing came of the last round
        if st["idle"] >= TRIES:
            st["idle"] = 0
            _done, text = step(out, st, drop=True)
        else:
            text = ("NOTHING CHANGED since the last step (%d of %d, then these stories are left out). Agents still at work? Wait for them. They came "
                    "back empty? Do not start the same agents again: another model, or do one story yourself.\n" % (st["idle"], TRIES)) + text
    elif cmd == "next":
        st["idle"] = 0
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
