#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — which stories can go to the dev tool now, without the rest.

One open question or one unfinished story must not hold back the stories that are complete.
Prints key=value lines for detect-state.sh; bmad:dev-handoff uses the ids. Reads planning files only.

Usage: bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/help/scripts/ready_now.py" [output-folder]

  READY_NEW / READY_NEW_IDS    ready-for-dev, not in handoff-manifest.json, and everything they are
                               blocked by is finished, handed off, or on this list too
  READY_HELD / READY_HELD_IDS  ready-for-dev, but blocked by a story that is still being planned, or
                               with an undecided CQ
  READY_WORKED / …_IDS         still marked ready-for-dev although tasks are ticked: probably built
                               already with an outdated status. Never handed off without a check
  DEV_OPEN                     stories in the manifest the dev tool has not finished
"""
import glob
import json
import os
import re
import sys

SID = re.compile(r"(?<![\w.])(\d+\.\d+[a-z]?)(?![\w]|\.\d)")
STATUS = re.compile(r"^(?:\*\*)?status:(?:\*\*)?[ \t]*[\"'`*]*([\w-]+)", re.I | re.M)
STATUS_H = re.compile(r"^## *status[^\n]*\n\s*[\"'`*]*([\w-]+)", re.I | re.M)
WORKED = re.compile(r"^\s*- \[[xX]\] (?!\s*CQ-)", re.M)
CQ_BOX = re.compile(r"^\s*- \[ \]\s*(CQ-(?:\d+|\?))", re.M)
CQ_DONE = re.compile(r"^##+ +(CQ-\d+)\b(?:(?!\n##).)*?^- \*\*Status:\*\*\s*(?:Provisional|Confirmed)", re.M | re.S)
PLANNING = ("backlog", "draft", "blocked", "")


def short(name):
    m = re.match(r"\d+\.\d+[a-z]?", name)
    return m.group(0) if m else name


def worked_on(text):
    """Ticked tasks. Ticks in Clarifications (`- [x] D-012 — …`) are decisions, not work."""
    m = re.search(r"^##+ *Tasks\b.*?$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return bool(WORKED.search(m.group(1) if m else re.sub(r"^## *Clarifications.*?(?=^## |\Z)", "", text, flags=re.M | re.S)))


def blocked_by(text):
    """Ids on the Blocked-by line: the part before each reason ("1.1 — reads v2.0 of …; 1.2 — …")."""
    m = re.search(r"^\s*- \*\*Blocked by:\*\*(.*)$", text, re.I | re.M)
    if m and re.match(r"\W*(?:none|không(?: có)?)\b", m.group(1), re.I):
        return set()                              # "none; 9.46 already merged"
    parts = re.split(r";", m.group(1)) if m else []
    return {i for p in parts for i in SID.findall(re.split(r"\s[—–-]\s", p)[0])}


def past_ready(out):
    """{id: status} of the stories sprint-status.yaml calls in-progress, review or done."""
    try:
        text = open(os.path.join(out, "sprint-status.yaml"), encoding="utf-8", errors="replace").read()
    except OSError:
        return {}
    ids, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^\s*-\s*id:\s*[\"']?([^\"'\s#]+)", line)
        if m:
            cur = short(m.group(1))
        elif re.match(r"^\S", line):
            cur = None
        elif cur:
            m = re.match(r"^\s+status:\s*[\"']?(in-progress|review|done)\b", line)
            if m:
                ids[cur] = m.group(1)
    return ids


def merged(out):
    """Stories a `merge story X.Y` commit brought in, whatever their status says (board.py knows how)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts"))
    try:
        import board                              # here and not above: board imports this file
        return board.merged_in_git(out)
    except (ImportError, OSError):
        return set()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "bmad-output"
    files = []
    for d in ("stories", "implementation/stories", "."):
        files = glob.glob(os.path.join(glob.escape(os.path.join(out, d)), "*.story.md"))
        if files:
            break
    try:
        decided = set(CQ_DONE.findall(open(os.path.join(out, "cq-log.md"), encoding="utf-8", errors="replace").read()))
    except OSError:
        decided = set()
    status, deps, worked, asks = {}, {}, set(), set()
    for f in files:
        try:
            text = open(f, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
        except OSError:
            continue
        sid = short(os.path.basename(f))
        m = STATUS.search(text) or STATUS_H.search(text)
        status[sid] = m.group(1).lower() if m else ""
        deps[sid] = blocked_by(text)
        if status[sid] == "ready-for-dev":
            if worked_on(text):
                worked.add(sid)
            elif set(CQ_BOX.findall(text)) - decided:
                asks.add(sid)
    for sid, now in list(past_ready(out).items()) + [(s, "done") for s in merged(out)]:      # an old story file often still says ready-for-dev
        if sid not in status:
            continue
        status[sid] = now
        worked.discard(sid)
        asks.discard(sid)
    try:
        handed = {short(str(s.get("id", ""))) for s in json.load(
            open(os.path.join(out, "handoff-manifest.json"), encoding="utf-8")).get("stories", [])}
    except (OSError, ValueError, AttributeError):
        handed = set()

    held = {s for s, v in status.items() if v in PLANNING} | (asks - handed)
    grew = True
    while grew:                                   # a story behind a held one is held too
        more = {s for s, v in status.items() if v == "ready-for-dev" and s not in held and s not in handed
                and deps[s] & held}
        grew = bool(more)
        held |= more
    ready = [s for s, v in status.items() if v == "ready-for-dev" and s not in handed and s not in worked]

    def key(s):
        return [int(n) for n in re.findall(r"\d+", s)], s
    new = sorted((s for s in ready if s not in held), key=key)
    wait = sorted((s for s in ready if s in held), key=key)
    dev = [s for s in handed if status.get(s) in ("ready-for-dev", "in-progress", "review")]
    print("READY_NEW=%d\nREADY_NEW_IDS=%s" % (len(new), ",".join(new)))
    print("READY_HELD=%d\nREADY_HELD_IDS=%s" % (len(wait), ",".join(wait)))
    old = sorted(worked - handed, key=key)
    print("READY_WORKED=%d\nREADY_WORKED_IDS=%s" % (len(old), ",".join(old)))
    print("DEV_OPEN=%d" % len(dev))
    return 0


if __name__ == "__main__":
    sys.exit(main())
