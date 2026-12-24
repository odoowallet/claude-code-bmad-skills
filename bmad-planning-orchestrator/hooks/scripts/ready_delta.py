#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — does this edit move a story to ready-for-dev? (night floor)

  ready_delta.py <project-root>   < hook JSON (PreToolUse: Write / Edit / MultiEdit)

Applies the edit to the file's CURRENT content (Write: the new content; Edit: old → new,
replace_all honoured; MultiEdit: every edit in order; CRLF folded to LF first) and compares
before / after on the whole file:
  - sprint-status.yaml: each story id's status (list items, keys in any order);
  - a story file: its status (every form a reader takes for it: **Status:**, - **Status:**,
    status:, a ## Status heading) and the number of ready-for-dev status values;
  - elsewhere: the number of ready-for-dev status lines.
A story file that is already ready-for-dev is locked at night: an audited story reaches dev
as it was audited. The parsers are skills/night/scripts/ready_check.py's, shared with the
dawn check.

Exit 0 allowed · 1 sets ready-for-dev · 3 edits a story that is ready-for-dev ·
2 cannot tell (old_string not found in a story / sprint-status file, bad input). The floor
denies on 1, 2 and 3. Reads only; changes nothing.
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "ready_check", os.path.join(HERE, "..", "..", "skills", "night", "scripts", "ready_check.py"))
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

READY = re.compile(r"""(\*\*Status:\*\*|^[ \t-]*status:)[ \t]*["'`]?ready-for-dev""", re.M | re.I)


def lf(t):
    return t.replace("\r\n", "\n") if isinstance(t, str) else t


def main():
    try:
        root = sys.argv[1]
        data = json.loads(sys.stdin.read() or "{}")
    except (IndexError, ValueError):
        return 2
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    path = ti.get("file_path") or ""
    if not path:
        return 2
    if not os.path.isabs(path):
        path = os.path.join(data.get("cwd") or root, path)
    low = path.replace("\\", "/").lower()
    is_sprint, is_story = low.endswith("sprint-status.yaml"), low.endswith(".story.md")
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            before = lf(f.read())
    except FileNotFoundError:
        before = ""
    except OSError:
        return 2
    after = before
    if tool == "Write":
        after = lf(ti.get("content") or "")
    elif tool in ("Edit", "MultiEdit"):
        edits = ti.get("edits") if tool == "MultiEdit" else [ti]
        if not isinstance(edits, list):
            return 2
        for e in edits:
            old, new = lf((e or {}).get("old_string", "")), lf((e or {}).get("new_string", ""))
            if not isinstance(old, str) or not isinstance(new, str):
                return 2
            if old == "":
                after = new if not after else after
                continue
            if old not in after:
                if is_sprint or is_story:
                    return 2   # cannot tell what Claude Code will change: deny, do not guess
                continue
            after = after.replace(old, new) if e.get("replace_all") else after.replace(old, new, 1)
    else:
        return 0
    if is_sprint:
        b, a = rc.sprint_statuses(before), rc.sprint_statuses(after)
        return 1 if any(st == "ready-for-dev" and b.get(i) != "ready-for-dev" for i, st in a.items()) else 0
    if is_story:
        if rc.story_status(before) == "ready-for-dev":
            return 3 if after != before else 0
        if rc.story_status(after) == "ready-for-dev":
            return 1
        return 1 if rc.status_values(after).count("ready-for-dev") > rc.status_values(before).count("ready-for-dev") else 0
    return 1 if len(READY.findall(after)) > len(READY.findall(before)) else 0


if __name__ == "__main__":
    sys.exit(main())
