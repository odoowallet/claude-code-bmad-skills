#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — which stories may be ready-for-dev after a night?

  ready_check.py snapshot <output> <file>      at Sleep: write the story ids ready-for-dev now
  ready_check.py verify   <output> <charter>   at dawn: list stories ready-for-dev now that were
                                               neither ready at Sleep nor made READY by the
                                               night_ready.py gate (exit 1 when any)
  ready_check.py manifest <output> <charter>   < handoff-manifest JSON: exit 1 when it lists a
                                               story outside that allowed set

The backstop behind the night floor: the floor stops direct ways of writing ready-for-dev,
this catches any way it missed, whatever the trick, by comparing states. A story counts as
ready-for-dev when its story file's Status line says so or sprint-status.yaml does.
Reads planning files only; `snapshot` writes one list file.
"""
import json
import os
import re
import sys

STORY_ID = re.compile(r"^(\d+)\.(\d+)")


def read(p):
    try:
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            return f.read().replace("\r\n", "\n")
    except OSError:
        return ""


def cfg_val(cfg_text, section, key):
    m = re.search(r"^" + section + r":\s*\n((?:[ \t]+.*\n?|\s*\n)*)", cfg_text, re.M)
    k = re.search(r"^[ \t]+" + key + r":\s*['\"]?([^'\"#\n]*)", m.group(1), re.M) if m else None
    return k.group(1).strip() if k else ""


def project_root(out):
    return os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(os.path.abspath(out))


def stories_dir(out):
    v = cfg_val(read(os.path.join(out, "config.yaml")), "paths", "stories_folder")
    if v and "{{" not in v:
        p = v if os.path.isabs(v) else os.path.join(project_root(out), v)
        if os.path.isdir(p):
            return p
    return os.path.join(out, "stories")


def sid(text):
    m = STORY_ID.match(str(text).strip().strip("'\""))
    return "%s.%s" % (m.group(1), m.group(2)) if m else ""


def sprint_statuses(text):
    """{story id: status} from sprint-status.yaml (ids like "2.1" or "2.1.slug")."""
    res, cur = {}, ""
    for line in text.split("\n"):
        m = re.match(r"^\s*-?\s*id:\s*['\"]?([^'\"#\s]+)", line)
        if m:
            cur = sid(m.group(1))
            continue
        m = re.match(r"^\s*status:\s*['\"]?([A-Za-z-]+)", line)
        if m and cur and cur not in res:
            res[cur] = m.group(1)
    return res


def story_status(text):
    m = re.search(r"^\*\*Status:\*\*\s*`?([A-Za-z-]+)", text, re.M)
    return m.group(1) if m else ""


def ready_now(out):
    ids = set()
    d = stories_dir(out)
    for base, _, files in os.walk(d):
        for f in files:
            if f.endswith(".story.md") and sid(f) and story_status(read(os.path.join(base, f))) == "ready-for-dev":
                ids.add(sid(f))
    for i, st in sprint_statuses(read(os.path.join(out, "sprint-status.yaml"))).items():
        if st == "ready-for-dev":
            ids.add(i)
    return ids


def fm(text, key):
    m = re.search(r"^---\n(.*?)\n---", text, re.S)
    k = re.search(r"^\s*" + re.escape(key) + r":\s*\"?([^\"\n#]*)\"?", m.group(1), re.M) if m else None
    return k.group(1).strip() if k else ""


def allowed(out, charter):
    """Ready at Sleep + made READY by the gate since the charter opened."""
    nd = os.path.join(out, "night")
    ok = {l.strip() for l in read(os.path.join(nd, "ready-at-sleep.txt")).split("\n") if sid(l)}
    since = fm(read(charter), "opened_at")
    for line in read(os.path.join(nd, "ready-log.md")).split("\n"):
        m = re.match(r"^- (\S+) · READY · `([^`]+)`", line)
        if m and m.group(1) >= since:
            ok.add(sid(os.path.basename(m.group(2))))
    return ok


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 2
    cmd, out = argv[0], argv[1]
    if cmd == "snapshot":
        with open(argv[2], "w", encoding="utf-8") as f:
            f.write("# story ids ready-for-dev when the night opened (bmad:night)\n")
            f.write("".join(i + "\n" for i in sorted(ready_now(out))))
        return 0
    if cmd == "verify":
        if not os.path.isfile(os.path.join(out, "night", "ready-at-sleep.txt")):
            print("(no ready-at-sleep.txt: this night has no snapshot to compare with)")
            return 0
        extra = sorted(ready_now(out) - allowed(out, argv[2]))
        for i in extra:
            print(i)
        return 1 if extra else 0
    if cmd == "manifest":
        try:
            data = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            return 2
        ti = data.get("tool_input") if isinstance(data.get("tool_input"), dict) else None
        text = ti.get("content", "") if ti is not None else json.dumps(data)
        try:
            man = json.loads(text) if isinstance(text, str) else text
        except ValueError:
            return 2   # not valid JSON: the floor denies
        ids = {sid(s.get("id", "")) for s in (man.get("stories") or []) if isinstance(s, dict)}
        bad = sorted(i for i in ids - allowed(out, argv[2]) if i)
        for i in bad:
            print(i)
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
