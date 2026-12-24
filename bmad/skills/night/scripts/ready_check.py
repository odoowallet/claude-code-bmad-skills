#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — which stories may be ready-for-dev after a night?

  ready_check.py snapshot <output> <file>      at Sleep: write the story ids ready-for-dev now
  ready_check.py verify   <output> <charter>   at dawn: list stories ready-for-dev now that were
                                               neither ready at Sleep nor made READY by the
                                               night_ready.py gate (exit 1 when any)
  ready_check.py manifest <output> <charter>   < handoff-manifest JSON: exit 1 when it lists a
                                               story outside that allowed set, or one whose id
                                               it cannot read

verify prints "<id> — <reason>" lines: ready now but neither ready at Sleep nor READY from
the gate; or changed after its READY line; or ready at Sleep and changed tonight (an audited
story must reach dev as it was audited).
The story / sprint-status parsers here are also used by the floor (hooks/scripts/ready_delta.py),
so both read a status the same way.

The backstop behind the night floor: the floor stops direct ways of writing ready-for-dev,
this catches any way it missed, whatever the trick, by comparing states. A story counts as
ready-for-dev when its story file's Status line says so or sprint-status.yaml does.
Reads planning files only; `snapshot` writes one list file.
"""
import calendar
import json
import os
import re
import sys
import time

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
    """{story id: status} from sprint-status.yaml, per list item, keys in any order
    ("- id: 2.1.x / status: …" or "- status: … / id: …"); nested lists are skipped."""
    res, item, item_ind, key_ind = {}, None, -1, -1

    def close():
        if item and item.get("id") and item.get("status") and sid(item["id"]) not in res:
            res[sid(item["id"])] = item["status"]

    for line in text.replace("\r\n", "\n").split("\n"):
        m = re.match(r"^(\s*)-\s+(.*)$", line)
        if m and (item is None or len(m.group(1)) <= item_ind):
            close()
            item, item_ind, key_ind = {}, len(m.group(1)), len(m.group(1)) + 2
            line = " " * key_ind + m.group(2)
        elif m:
            continue
        k = re.match(r"^(\s*)([A-Za-z_]+):\s*['\"]?([^'\"#\n]*?)['\"]?\s*(#.*)?$", line)
        if item is not None and k and len(k.group(1)) == key_ind and k.group(2) in ("id", "status"):
            item[k.group(2)] = k.group(3).strip()
    close()
    return {i: st for i, st in res.items() if i}


STATUS_FORMS = [
    re.compile(r"^[ \t]*(?:[-*+][ \t]+)?\*\*Status:?\*\*:?[ \t]*[`'\"]?([A-Za-z-]+)", re.M),
    re.compile(r"^[ \t]*(?:[-*+][ \t]+)?status:[ \t]*[`'\"]?([A-Za-z-]+)", re.M | re.I),
    re.compile(r"^#+[ \t]*Status[ \t]*\n+[ \t]*[`'\"]?([A-Za-z-]+)", re.M | re.I),
]


def status_values(text):
    """Every status value a reader could take for the story's status, in document order."""
    text = text.replace("\r\n", "\n")
    found = [(m.start(), m.group(1).lower()) for r in STATUS_FORMS for m in r.finditer(text)]
    return [v for _, v in sorted(found)]


def story_status(text):
    v = status_values(text)
    return v[0] if v else ""


def ready_now(out):
    """{story id: story file or ""} ready-for-dev in a story file or in sprint-status.yaml."""
    ids = {}
    d = stories_dir(out)
    for base, _, files in os.walk(d):
        for f in files:
            if f.endswith(".story.md") and sid(f) and story_status(read(os.path.join(base, f))) == "ready-for-dev":
                ids[sid(f)] = os.path.join(base, f)
    for i, st in sprint_statuses(read(os.path.join(out, "sprint-status.yaml"))).items():
        if st == "ready-for-dev" and i not in ids:
            ids[i] = next((os.path.join(b, f) for b, _, fs in os.walk(d) for f in fs
                           if f.endswith(".story.md") and sid(f) == i), "")
    return ids


def fm(text, key):
    m = re.search(r"^---\n(.*?)\n---", text, re.S)
    k = re.search(r"^\s*" + re.escape(key) + r":\s*\"?([^\"\n#]*)\"?", m.group(1), re.M) if m else None
    return k.group(1).strip() if k else ""


def at_sleep(out):
    return {l.strip() for l in read(os.path.join(out, "night", "ready-at-sleep.txt")).split("\n") if sid(l)}


def ready_lines(out, charter):
    """{story id: epoch of its READY line} since the charter opened."""
    since, res = fm(read(charter), "opened_at"), {}
    for line in read(os.path.join(out, "night", "ready-log.md")).split("\n"):
        m = re.match(r"^- (\S+) · READY · `([^`]+)`", line)
        if m and m.group(1) >= since:
            try:
                res[sid(os.path.basename(m.group(2)))] = calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%SZ"))
            except ValueError:
                res[sid(os.path.basename(m.group(2)))] = 0
    return res


def allowed(out, charter):
    """Ready at Sleep + made READY by the gate since the charter opened."""
    return at_sleep(out) | set(ready_lines(out, charter))


def problems(out, charter):
    """[(id, reason)] for stories ready-for-dev now that did not get there cleanly tonight."""
    sleep, gate = at_sleep(out), ready_lines(out, charter)
    opened = float(fm(read(charter), "opened_epoch") or 0)
    res = []
    for i, path in sorted(ready_now(out).items()):
        mt = os.path.getmtime(path) if path and os.path.isfile(path) else 0
        if i in gate:
            if mt and gate[i] and mt > gate[i] + 120:
                res.append((i, "changed after the gate made it ready: the dev run would get what the audit did not see"))
        elif i in sleep:
            if mt and opened and mt > opened + 60:
                res.append((i, "was ready at Sleep and its story file changed tonight"))
        else:
            res.append((i, "not ready at Sleep and no READY line from night_ready.py"))
    return res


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
        bad = problems(out, argv[2])
        for i, why in bad:
            print("%s — %s" % (i, why))
        return 1 if bad else 0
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
        ok, bad = allowed(out, argv[2]), []
        for s in man.get("stories") or []:
            if not isinstance(s, dict):
                bad.append("(an entry that is not an object)")
                continue
            ids = {sid(s.get("id", "")), sid(os.path.basename(str(s.get("storyFilePath", ""))))} - {""}
            if not ids:
                bad.append("(an entry with no readable story id: %s)" % str(s.get("id") or s.get("storyFilePath"))[:40])
            bad += sorted(i for i in ids if i not in ok)
        for i in bad:
            print(i)
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
