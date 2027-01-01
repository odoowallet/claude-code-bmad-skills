#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — Validate round counter (read-only).

Keeps Fix → re-validate from looping: it counts the audit reports already written for one
artifact today, on disk, so the cap is the same on every host (Claude Code CLI / VS Code,
Antigravity, Copilot) and survives a compacted or restarted conversation.

Usage (through the wrapper, never a bare python call):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/audit_round.py" \
      --artifact <name> [--output <folder>] [--fresh] [--json]

  --artifact  short name of what is validated, as in the report file name (prd, architecture,
              story-2.1, setup-map …); letters, digits, dot, dash
  --fresh     the USER asked for a new full audit: start again at round 1 (writes nothing;
              the round-1 report of a fresh pass gets a -f<N> suffix so older ones still count
              as history, not as rounds)

Prints key=value lines (or one JSON object with --json):
  ACTION=audit | stop
  ROUND=<n>          the round this audit would be (1 = full audit)
  MAX=<n>            audit.max_rounds from config.yaml (default 2); 2 while a night charter is open
  MODE=full | delta  delta = check only the previous report's FAIL / CONCERNS items + regressions
  PREVIOUS=<path>    the last report (delta rounds)
  PREVIOUS_VERDICT=PASS | CONCERNS | FAIL | unknown
  REPORT=<path>      where this round's report goes
  WHY=<one line>

ACTION=stop when the last verdict is PASS (nothing to re-check), or the cap is reached:
present the remaining findings to the user and let them decide. Exit 0 always (2 = usage).
Planning only: it reads file names and one line of each report; it never runs an audit.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys

NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,80}$")
VERDICT = re.compile(r"^\*\*Verdict:\*\*\s*\**\s*(PASS|CONCERNS|FAIL)\b", re.M)
OVERALL = re.compile(r"^##\s+Overall Verdict:\s*\**\s*(PASS|CONCERNS|FAIL)\b", re.M)


def out_folder(given):
    if given:
        return given
    env = os.environ.get("BMAD_CONFIG")
    if env and os.path.isfile(env):
        return os.path.dirname(env)
    return "bmad-output"


def cfg_val(out, section, key):
    try:
        text = open(os.path.join(out, "config.yaml"), encoding="utf-8-sig").read()
    except OSError:
        return ""
    inside = False
    for line in text.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.startswith(section + ":")
            continue
        if inside:
            m = re.match(r"^\s+" + re.escape(key) + r":\s*['\"]?([^'\"#\n]*?)['\"]?\s*(#.*)?$", line)
            if m:
                return m.group(1).strip()
    return ""


def night_open(out):
    d = os.path.join(out, "night")
    return os.path.isfile(os.path.join(d, ".active")) and not os.path.isfile(os.path.join(d, ".done"))


def verdict_of(path):
    try:
        text = open(path, encoding="utf-8-sig", errors="replace").read()
    except OSError:
        return "unknown"
    m = OVERALL.search(text) or VERDICT.search(text)
    return m.group(1) if m else "unknown"


def next_round(out, artifact, fresh=False, go=False):
    """What the next audit of this artifact is, from the reports on disk (the keys of Usage)."""
    audit = os.path.join(out, "audit")
    today = datetime.date.today().isoformat()
    base = "validate-%s-%s" % (artifact, today)

    try:
        cap = max(1, int(cfg_val(out, "audit", "max_rounds") or 2))
    except ValueError:
        cap = 2
    unattended = night_open(out)
    if unattended:
        cap = min(cap, 2)
    if go:
        cap = 1

    # this pass: reports after the newest fresh start (-fN), or all of today's
    files = glob.glob(os.path.join(glob.escape(audit), glob.escape(base) + "*.md"))
    pat = re.compile(r"^" + re.escape(base) + r"(?:-f(\d+))?(?:-r(\d+))?\.md$")
    reports = []
    for f in files:
        m = pat.match(os.path.basename(f))
        if m:
            reports.append((int(m.group(1) or 0), int(m.group(2) or 1), f))
    fresh_no = max((r[0] for r in reports), default=0)
    if fresh:
        fresh_no = fresh_no + 1 if reports else 0
        current = []
    else:
        current = sorted([r for r in reports if r[0] == fresh_no], key=lambda r: r[1])

    done = len(current)
    prev = current[-1][2] if current else ""
    prev_verdict = verdict_of(prev) if prev else ""
    rnd = done + 1
    stem = base + ("-f%d" % fresh_no if fresh_no else "")
    report = os.path.join(audit, stem + ("" if rnd == 1 else "-r%d" % rnd) + ".md")

    if prev_verdict == "PASS":
        action, why = "stop", "the last audit passed: nothing to re-check"
    elif done >= cap:
        action = "stop"
        why = ("round cap reached (%d audits today%s): show the user the open findings of %s and let them "
               "decide (fix by hand, accept the CONCERNS, or ask for a fresh audit)"
               % (done, ", night cap 2" if unattended else "", os.path.basename(prev)))
    else:
        action = "audit"
        why = ("first audit: full checklist" if rnd == 1 else
               "re-check %d of %d: only the FAIL / CONCERNS items of %s and anything the fixes broke"
               % (rnd, cap, os.path.basename(prev)))

    return {"ACTION": action, "ROUND": rnd, "MAX": cap, "MODE": "full" if rnd == 1 else "delta",
           "PREVIOUS": prev, "PREVIOUS_VERDICT": prev_verdict, "REPORT": report, "WHY": why}


def main():
    ap = argparse.ArgumentParser(description="Validate round counter (planning only).")
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--output")
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--go", action="store_true", help="straight to code: one audit, no re-check")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not NAME.match(a.artifact):
        print("audit_round: --artifact must be a short name (letters, digits, . _ -)", file=sys.stderr)
        return 2

    res = next_round(out_folder(a.output), a.artifact, a.fresh, a.go)
    if a.json:
        print(json.dumps(res, ensure_ascii=False))
    else:
        for k, v in res.items():
            print("%s=%s" % (k, v))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
