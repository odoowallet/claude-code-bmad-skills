#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — does this edit move a story to ready-for-dev? (night floor)

  ready_delta.py <project-root>   < hook JSON (PreToolUse: Write / Edit / MultiEdit)

Applies the edit to the file's CURRENT content (Write: the new content; Edit: old → new,
replace_all honoured; MultiEdit: every edit in order) and compares before / after on the whole
file, by position: in sprint-status.yaml each story id's status, in a story file its Status
line, elsewhere the number of ready-for-dev status lines. Looking at the edit fragments, or
only at a count, misses an edit that changes just the value or swaps one story for another.

Exit 0 no new ready-for-dev · 1 the edit adds one · 2 cannot tell (the floor denies).
Reads only; changes nothing.
"""
import json
import os
import re
import sys


def sprint_statuses(text):
    res, cur = {}, ""
    for line in text.split("\n"):
        m = re.match(r"^\s*-?\s*id:\s*['\"]?([^'\"#\s]+)", line)
        if m:
            cur = m.group(1)
            continue
        m = re.match(r"^\s*status:\s*['\"]?([A-Za-z-]+)", line)
        if m and cur and cur not in res:
            res[cur] = m.group(1)
    return res


def story_status(text):
    m = re.search(r"^\*\*Status:\*\*\s*`?([A-Za-z-]+)", text, re.M)
    return m.group(1) if m else ""


READY = re.compile(r"""(\*\*Status:\*\*|^[ \t-]*status:)[ \t]*["'`]?ready-for-dev""", re.M)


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
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            before = f.read()
    except FileNotFoundError:
        before = ""
    except OSError:
        return 2
    after = before
    if tool == "Write":
        after = ti.get("content") or ""
    elif tool in ("Edit", "MultiEdit"):
        edits = ti.get("edits") if tool == "MultiEdit" else [ti]
        if not isinstance(edits, list):
            return 2
        for e in edits:
            old, new = (e or {}).get("old_string", ""), (e or {}).get("new_string", "")
            if not isinstance(old, str) or not isinstance(new, str):
                return 2
            if old == "":
                after = new + after if not after else after
                continue
            after = after.replace(old, new) if e.get("replace_all") else after.replace(old, new, 1)
    else:
        return 0
    if path.endswith("sprint-status.yaml"):
        b, a = sprint_statuses(before), sprint_statuses(after)
        return 1 if any(st == "ready-for-dev" and b.get(i) != "ready-for-dev" for i, st in a.items()) else 0
    if path.endswith(".story.md"):
        return 1 if story_status(after) == "ready-for-dev" and story_status(before) != "ready-for-dev" else 0
    return 1 if len(READY.findall(after)) > len(READY.findall(before)) else 0


if __name__ == "__main__":
    sys.exit(main())
