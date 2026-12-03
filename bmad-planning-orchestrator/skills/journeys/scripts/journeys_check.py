#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — journey coverage check (read-only).

Reads <output>/journeys.md and every story file, and reports:
  - each journey's steps and which stories cover them (story line `**Journey:** J-01 steps 2-3`);
  - steps no story covers;
  - journeys with no planned E2E (a story whose `E2E affected` names `journey:<slug>`);
  - stories pointing at a journey or step that does not exist.
Exit 0 = clean, 1 = a critical journey has a gap (FAIL), 2 = other gaps (CONCERNS).

Usage:
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/journeys/scripts/journeys_check.py" [--json]
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def out_dir():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        if m and "{{" not in m.group(1):
            return os.path.join(ROOT, m.group(1))
    return os.path.join(ROOT, "bmad-output")


def parse_journeys(text):
    """journeys.md → [{id, title, slug, persona, priority, start, data, steps: [{n, do, expect, screen}], branches}]"""
    out = []
    parts = re.split(r"^##\s+(J-\d+)\s*·\s*(.+)$", text, flags=re.M)
    for i in range(1, len(parts) - 2, 3):
        jid, title, body = parts[i], parts[i + 1].strip(), parts[i + 2]

        def field(name):
            m = re.search(r"^\s*-\s*\*\*" + name + r":\*\*\s*(.+)$", body, re.M)
            return re.sub(r"<!--.*?-->", "", m.group(1)).strip() if m else ""
        steps = []
        for row in re.finditer(r"^\|\s*(\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|", body, re.M):
            steps.append({"n": int(row.group(1)), "do": row.group(2).strip(), "expect": row.group(3).strip(),
                          "screen": row.group(4).strip().strip("`")})
        slug = field("Slug") or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        out.append({"id": jid, "title": title, "slug": slug, "persona": field("Persona"),
                    "goal": field("Goal"), "priority": (field("Priority") or "important").split()[0].lower(),
                    "start": field("Start"), "data": field("Data"), "done": field("Done when"),
                    "steps": steps, "branches": re.findall(r"\*\*(J-\d+[a-z])\s*·\s*([^:*]+):\*\*\s*(.+)", body)})
    return out


def parse_refs(text):
    """A story's `**Journey:** J-01 steps 2-3; J-02 step 1` → {"J-01": [2, 3], "J-02": [1]} (no steps = all)."""
    m = re.search(r"^\s*[-*]?\s*\*\*Journey:\*\*\s*(.+)$", text, re.M)
    if not m or m.group(1).strip().lower().startswith("none"):
        return {}
    refs = {}
    for part in re.split(r"[;,]\s*(?=J-)", m.group(1)):
        j = re.match(r"(J-\d+)\b(.*)", part.strip())
        if not j:
            continue
        nums = []
        for a, b in re.findall(r"(\d+)(?:\s*[-–]\s*(\d+))?", j.group(2)):
            nums += list(range(int(a), int(b or a) + 1))
        refs.setdefault(j.group(1), [])
        refs[j.group(1)] += nums
    return refs


def main():
    out = out_dir()
    jf = os.path.join(out, "journeys.md")
    if not os.path.isfile(jf):
        print("no journeys.md — run bmad:journeys")
        return 2
    journeys = parse_journeys(open(jf, encoding="utf-8").read())
    stories = sorted(glob.glob(os.path.join(out, "**", "*.story.md"), recursive=True))
    cover, e2e, bad = {}, {}, []
    by_id = {j["id"]: j for j in journeys}
    for sf in stories:
        t = open(sf, encoding="utf-8").read()
        name = os.path.basename(sf).split(".story.md")[0]
        short = ".".join(name.split(".")[:2])
        for jid, steps in parse_refs(t).items():
            j = by_id.get(jid)
            if not j:
                bad.append(f"{short}: {jid} is not in journeys.md")
                continue
            for n in steps or [s["n"] for s in j["steps"]]:
                if n not in [s["n"] for s in j["steps"]]:
                    bad.append(f"{short}: {jid} has no step {n}")
                cover.setdefault((jid, n), []).append(short)
        m = re.search(r"\*\*E2E affected:\*\*\s*(.+)$", t, re.M)
        for slug in re.findall(r"journey:([a-z0-9-]+)", m.group(1) if m else ""):
            e2e.setdefault(slug, []).append(short)
    fail = concern = False
    report = []
    for j in journeys:
        gaps = [s["n"] for s in j["steps"] if (j["id"], s["n"]) not in cover]
        planned = e2e.get(j["slug"], [])
        crit = j["priority"] == "critical"
        if (gaps or not planned) and stories:
            fail |= crit
            concern |= not crit
        report.append({"id": j["id"], "title": j["title"], "priority": j["priority"], "steps": len(j["steps"]),
                       "uncovered_steps": gaps, "e2e_planned_in": planned,
                       "stories": sorted({x for (jid, _), v in cover.items() if jid == j["id"] for x in v})})
    if "--json" in sys.argv:
        print(json.dumps({"journeys": report, "problems": bad}, ensure_ascii=False, indent=2))
    else:
        print(f"{len(journeys)} journey(s), {len(stories)} story file(s)")
        for r in report:
            mark = "✓" if not r["uncovered_steps"] and r["e2e_planned_in"] else ("✗" if r["priority"] == "critical" else "!")
            print(f"{mark} {r['id']} {r['title']} [{r['priority']}] · {r['steps']} steps · stories {', '.join(r['stories']) or '—'}"
                  + (f" · steps not covered: {r['uncovered_steps']}" if r["uncovered_steps"] else "")
                  + (f" · E2E in {', '.join(r['e2e_planned_in'])}" if r["e2e_planned_in"] else " · no story plans its E2E (journey:<slug>)"))
        for b in bad:
            print("! " + b)
        if not stories:
            print("(no stories yet: coverage is checked once epics-and-stories has run)")
    return 1 if fail else (2 if concern or bad else 0)


if __name__ == "__main__":
    sys.exit(main())
