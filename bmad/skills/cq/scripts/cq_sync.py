#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — what is really still undecided (bmad:cq).

cq-log.md is the source of truth; the `- [ ] CQ-NNN` boxes in the stories are copies. When a CQ
is decided and a box stays unticked, the router keeps sending the user back to bmad:cq although
nothing is open. This script compares the two, lists the finite set of things left to decide, and
repairs the copies.

Usage (through the wrapper, never a bare python call):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/cq/scripts/cq_sync.py" \
      [output-folder] [--fix] [--keys]

  (default)  readable list: DECIDE, RAISE, AUDIT, PARKED, STALE
  --fix      tick stale boxes in the stories and correct the Status cell of the Overview rows.
             Nothing else is edited: no decision, no story status, no AC.
  --keys     key=value lines for detect-state.sh / readiness-check.sh

  DECIDE   Open in the log, not parked
  RAISE    a story names a CQ that is not in the log (`CQ-?` or an unknown id)
  AUDIT    decided by the AI, its audit is missing or FAIL: the story still waits
  PARKED   Open with a `- **Parked:** <date> — <reason>` line: holds its own stories only
  STALE    decided in the log, still unticked in a story (or another Status in the Overview)

Exit codes: 0 ok, 2 bad usage. Planning files only; never reads or edits code.
"""
import glob
import os
import re
import sys

BOX = re.compile(r"^(\s*- )\[ \](\s*)(CQ-(?:\d+|\?))(.*)$")
HEAD = re.compile(r"^##+ +(CQ-\d+)\b:?\s*(.*)$")
FIELD = re.compile(r"^- \*\*(Status|Parked|Decided by|Audit):\*\*\s*(.*)$")
DROPPED = ("split", "cancelled", "canceled", "dropped", "superseded")
DECIDED = ("Provisional", "Confirmed")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
            return f.read()
    except OSError:
        return ""


def write(path, text):
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(text)


def visible(lines):
    """(index, line without its EOL) for lines outside <!-- --> blocks."""
    hidden = False
    for n, raw in enumerate(lines):
        line = raw.rstrip("\r\n")
        if hidden:
            hidden = "-->" not in line
            continue
        if "<!--" in line and "-->" not in line.split("<!--", 1)[1]:
            hidden = True
            line = line.split("<!--", 1)[0]
        yield n, line


def parse_log(text):
    cqs, cur = {}, None
    for _, line in visible(text.splitlines(True)):
        m = HEAD.match(line)
        if m:
            cur = cqs.setdefault(m.group(1), {"title": m.group(2).strip()})
            continue
        if line.startswith("## "):
            cur = None
        m = FIELD.match(line)
        if m and cur is not None:
            cur.setdefault(m.group(1), m.group(2).strip())
    for c in cqs.values():
        c["state"] = (re.match(r"[A-Za-z]+", c.get("Status", "")) or [""])[0]
        ai = re.match(r"AI\b", c.get("Decided by", ""))
        audit = re.match(r"\W*(PASS|CONCERNS)\b", c.get("Audit", ""))
        c["wait_audit"] = bool(c["state"] in DECIDED and ai and not audit)
        c["parked"] = c["state"] == "Open" and bool(c.get("Parked"))
    return cqs


def story_status(text):
    want = False
    for line in text.splitlines():
        if want and line.strip():
            v = line
            break
        m = re.match(r"^(?:\*\*status:\*\*|status:)\s*(.*)$", line, re.I)
        if m:
            v = m.group(1)
            break
        if re.match(r"^##\s*status", line, re.I):
            want = True
    else:
        return ""
    return (v.split() or [""])[0].strip("\"`*").lower()


def cq_log_path(out):
    m = re.search(r"^\s+cq_log:\s*[\"']?([^\"'#\n]+)", read(os.path.join(out, "config.yaml")), re.M)
    if m and "{{" not in m.group(1):
        v = m.group(1).strip()
        for p in (v, os.path.join(os.path.dirname(os.path.abspath(out)), v)):
            if os.path.isfile(p):
                return p
    return os.path.join(out, "cq-log.md")


def main():
    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        print(__doc__)
        return 0
    flags = [a for a in args if a.startswith("--")]
    rest = [a for a in args if not a.startswith("--")]
    if len(rest) > 1 or any(f not in ("--fix", "--keys") for f in flags):
        print("usage: cq_sync.py [output-folder] [--fix] [--keys]", file=sys.stderr)
        return 2
    fix, keys = "--fix" in flags, "--keys" in flags
    out = rest[0] if rest else "bmad-output"
    log = cq_log_path(out)
    log_text = read(log)
    cqs = parse_log(log_text)

    folder = next((d for d in (os.path.join(out, "stories"), os.path.join(out, "implementation", "stories"), out)
                   if glob.glob(os.path.join(glob.escape(d), "*.story.md"))), None)
    blocked, parked_st, stale, raise_, waits = [], [], [], [], {}
    for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*.story.md"))) if folder else []:
        text = read(path)
        status = story_status(text)
        if status in DROPPED:
            continue
        base = os.path.basename(path)
        sid = (re.match(r"\d+\.\d+", base) or [base])[0]
        lines, holds, changed = text.splitlines(True), [], False
        for n, line in visible(lines):
            m = BOX.match(line)
            if not m:
                continue
            cid, cq = m.group(3), cqs.get(m.group(3))
            if cq is None:
                raise_.append((sid, cid, m.group(4).strip(" —-:")))
                holds.append("raise")
            elif cq["state"] in DECIDED and not cq["wait_audit"]:
                stale.append((sid, cid, cq["state"], len(re.findall(re.escape(cid) + r"(?!\d)", text)) > 1))
                if fix:
                    tail = re.sub(r"\(Open\b[^)]*\)", "(%s)" % cq["state"], m.group(4), count=1)
                    if tail == m.group(4):
                        tail += " (%s)" % cq["state"]
                    eol = lines[n][len(lines[n].rstrip("\r\n")):]
                    lines[n] = m.group(1) + "[x]" + m.group(2) + cid + tail + eol
                    changed = True
            else:
                holds.append("parked" if cq["parked"] else "open")
                waits.setdefault(cid, []).append(sid)
        if changed:
            write(path, "".join(lines))
        if holds and status != "done":
            (parked_st if all(h == "parked" for h in holds) else blocked).append(sid)

    # Overview rows: | CQ-NNN | Title | Status | …
    rows, lines = [], log_text.splitlines(True)
    for n, line in visible(lines):
        m = re.match(r"^(\|\s*(CQ-\d+)\s*\|(?:[^|\\]|\\.)*\|)([^|]*)(\|.*)$", line)
        if m and m.group(2) in cqs:
            want, have = cqs[m.group(2)]["state"], m.group(3).strip()
            if want in DECIDED + ("Open",) and have in DECIDED + ("Open",) and have != want:
                rows.append((m.group(2), have, want))
                if fix:
                    eol = lines[n][len(lines[n].rstrip("\r\n")):]
                    lines[n] = "%s %s %s%s" % (m.group(1), want, m.group(4), eol)
    if fix and rows:
        write(log, "".join(lines))

    decide = [c for c in cqs if cqs[c]["state"] == "Open" and not cqs[c]["parked"]]
    parked = [c for c in cqs if cqs[c]["parked"]]
    audit = [c for c in cqs if cqs[c]["wait_audit"] and c in waits]
    if keys:
        print("CQ_BLOCKED_COUNT=%d" % len(blocked))
        print("CQ_BLOCKED_IDS=%s" % ",".join(blocked))
        print("CQ_PARKED=%d" % len(parked))
        print("CQ_PARKED_STORIES=%d" % len(parked_st))
        print("CQ_STALE=%d" % (0 if fix else len(stale) + len(rows)))
        return 0

    def show(name, items):
        print("%s: %d" % (name, len(items)))
        for x in items:
            print("  - " + x)

    on = lambda c: " → stories " + ", ".join(waits[c]) if c in waits else ""
    show("DECIDE", ["%s: %s%s" % (c, cqs[c]["title"], on(c)) for c in decide])
    show("RAISE", ["story %s: %s %s" % r for r in raise_])
    show("AUDIT", ["%s: %s%s" % (c, cqs[c]["title"], on(c)) for c in audit])
    show("PARKED", ["%s: %s — %s%s" % (c, cqs[c]["title"], cqs[c]["Parked"], on(c)) for c in parked])
    show("FIXED" if fix else "STALE",
         ["story %s: %s is %s%s" % (s, c, st, "" if cited else "; no AC / Dev Note cites it yet: check it was propagated")
          for s, c, st, cited in stale]
         + ["overview row %s: %s, the block says %s" % r for r in rows])
    if not (decide or raise_ or audit):
        print("Nothing left to decide." + (" Run with --fix to tick the stale boxes." if (stale or rows) and not fix else ""))
    return 0


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    sys.exit(main())
