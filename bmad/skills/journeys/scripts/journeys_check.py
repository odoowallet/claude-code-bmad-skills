#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — journey coverage check (read-only).

Reads <output>/journeys.md and every story file, and reports:
  - each journey's steps and which stories cover them (story line `**Journey:** J-01 steps 2-3`);
  - steps no story covers;
  - journeys with no planned E2E (a story whose `E2E affected` names `journey:<slug>`);
  - stories pointing at a journey or step that does not exist;
  - Needs (what must be true first): every need has a maker (`J-00 step N`, `J-NN`, `seed`,
    `outside: …`, `CQ-NNN`); a journey maker and its step exist; no cycle between journeys;
    a `seed` maker has a seed command (evidence.seed or the Demo data line); a journey whose
    steps need something but has no Needs table is reported.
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
            p = re.sub(r"^\{project-root\}/?", "", m.group(1))
            return p if os.path.isabs(p) else os.path.join(ROOT, p)
    return os.path.join(ROOT, "bmad-output")


REPEAT_HEAD = re.compile(r"^\s*[-*]?\s*\*\*(?:Repeat step|Lặp lại bước)\s+(\d+)[^*]*\*\*:?\s*(.*)$", re.M | re.I)


def parse_repeats(body):
    """`**Repeat step N:** note` + the table under it → ({N: rows}, body without those blocks).
    Same rule as dev-runner's evidence.py (kept in sync by hand)."""
    out, cut = {}, []
    for m in REPEAT_HEAD.finditer(body):
        lines, used = [], 0
        for ln in body[m.end():].splitlines(keepends=True):
            if not ln.strip():
                if lines:
                    break
                used += len(ln)
                continue
            if not ln.lstrip().startswith("|"):
                break
            used += len(ln)
            lines.append(ln)
        rows = [ln for ln in lines if not re.match(r"^\s*\|[\s:|-]+\|\s*$", ln)]
        out[int(m.group(1))] = max(0, len(rows) - 1)
        cut.append((m.start(), m.end() + used))
    for a, b in reversed(cut):
        body = body[:a] + body[b:]
    return out, body


def check_guide(journeys):
    """Steps a person can follow in a guide: one person, one screen, one action; a step repeated for many
    records is written once with a Repeat table; a seed shortcut is never a step's result.
    → (concerns, info)."""
    soft, info = [], []
    nosay = 0
    for j in journeys:
        raw_p = re.sub(r"<!--.*?-->", "", j.get("persona") or "")
        names = []
        for p in re.split(r"[,;]\s*", raw_p):
            p = re.sub(r"\s+for step\s+\d+.*$|\s*\([^)]*\)\s*$", "", p, flags=re.I).strip()
            toks = [w for w in p.split() if not w.isdigit()]
            if toks:
                names.append(toks[-1])
        if j.get("alpha_steps"):
            soft.append(f"{j['id']}: alphanumeric sub-steps ({', '.join(j['alpha_steps'])}) are ignored by tour/map parsers; "
                        "renumber steps sequentially as integers (1, 2, 3, …)")
        for s in j["steps"]:
            who = {n for n in names if len(n) >= 2 and re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", s["do"])}
            if len(who) >= 2 or len(s["do"]) > 220:
                soft.append(f"{j['id']} step {s['n']}: too much for one step ({len(who)} person(s), {len(s['do'])} characters):"
                            " split it (one person, one screen, one action) or write it once with a **Repeat step "
                            f"{s['n']}:** table")
            if re.search(r"(?i)\bseed\b|seed sẵn|cấp sẵn|màn (?:này )?trống", s["expect"] + " " + s["do"]):
                soft.append(f"{j['id']} step {s['n']}: a seed shortcut is written into the step; a step says what a person does"
                            " and sees. Put the shortcut on the Demo data line")
            nosay += not s.get("say")
    if nosay:
        info.append(f"guide: {nosay} step(s) have no Say line (the voice-over of the user guide; a draft is read from the step)")
    return soft, info


def parse_journeys(text):
    """journeys.md → [{id, title, slug, persona, priority, start, data, steps: [{n, do, expect, screen}], branches}]"""
    out = []
    parts = re.split(r"^##\s+(J-\d+)\s*·\s*(.+)$", text, flags=re.M)
    for i in range(1, len(parts) - 2, 3):
        jid, title, body = parts[i], parts[i + 1].strip(), parts[i + 2]
        body = re.split(r"^##\s", body, maxsplit=1, flags=re.M)[0]   # a journey ends at any ## heading (Code findings, Open questions)

        def field(*names):
            for name in names:
                m = re.search(r"^\s*-\s*\*\*" + name + r":\*\*\s*(.+)$", body, re.M | re.I)
                if m:
                    return re.sub(r"<!--.*?-->", "", m.group(1)).strip()
            return ""
        repeats, plain = parse_repeats(body)   # a Repeat table's rows are data, not steps
        steps = []
        for row in re.finditer(r"^\|\s*(\d+)\s*\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|(?:([^|\n]*)\|)?", plain, re.M):
            steps.append({"n": int(row.group(1)), "do": row.group(2).strip(), "expect": row.group(3).strip(),
                          "screen": row.group(4).strip().strip("`"), "say": (row.group(5) or "").strip(),
                          "repeat": repeats.get(int(row.group(1)))})
        alpha_steps = re.findall(r"^\|\s*(\d+[a-zA-Z])\s*\|", plain, re.M)
        needs = []
        nm = re.search(r"\*\*(?:Needs|Cần có trước):?\*\*:?\s*\n(.*?)(?=^\s*\|\s*(?:#|Bước|STT)\s*\||^##\s|^\s*-\s*\*\*|\Z)", body, re.S | re.M | re.I)
        for row in re.finditer(r"^\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|", nm.group(1) if nm else "", re.M):
            cells = [c.strip() for c in row.groups()]
            if cells[0].lower() in ("need", "cần có", "cần có trước") or set(cells[0]) <= set("-: "):
                continue
            needs.append({"need": cells[0], "kind": cells[1].lower(), "by": cells[2], "source": cells[3]})
        slug = field("Slug") or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
        out.append({"id": jid, "title": title, "slug": slug, "persona": field("Persona", "Nhân vật", "Vai trò"),
                    "kind": (field("Kind", "Loại") or "main").split()[0].lower(), "needs": needs,
                    "has_needs": bool(nm), "alpha_steps": alpha_steps,
                    "goal": field("Goal", "Mục tiêu"), "priority": (field("Priority", "Ưu tiên") or "important").split()[0].lower(),
                    "start": field("Start", "Bắt đầu"), "data": field("Data", "Dữ liệu"), "done": field("Done when", "Xong khi"),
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


KINDS = {"people", "records", "state", "outside", "time"}


def check_needs(journeys, text, seed_cfg):
    """→ (problems that block a critical journey, other problems), each 'J-01: …'."""
    by_id = {j["id"]: j for j in journeys}
    has_seed = bool(seed_cfg) or bool(re.search(r"^\*\*Demo data:\*\*.*`[^`\n]* [^`\n]*`", text, re.M))
    hard, soft, edges = [], [], {}
    for j in journeys:
        if not j["has_needs"]:
            if j["kind"] != "setup":
                soft.append(f"{j['id']}: no Needs table (what must be true before step 1, and what makes it)")
            continue
        for n in j["needs"]:
            by, label = n["by"], f"{j['id']}: need \"{n['need']}\""
            if n["kind"] and n["kind"] not in KINDS:
                soft.append(f"{label}: kind '{n['kind']}' is not one of {', '.join(sorted(KINDS))}")
            if not by or by in ("?", "—", "-") or "{{" in by:
                (hard if j["priority"] == "critical" else soft).append(f"{label}: no maker")
                continue
            if not re.match(r"\s*`?(J-\d+|seed|outside\b|CQ-)", by, re.I):
                soft.append(f"{label}: maker '{by}' is not J-NN [step N] / seed / outside: … / CQ-NNN"
                            " (a setup-map maker? translate it: REFERENCE §1)")
            if re.search(r"\bCQ-[A-Z]?\d+", by) and not re.search(r"J-\d+|seed|outside", by, re.I):
                (hard if j["priority"] == "critical" else soft).append(f"{label}: made by an open question ({by})")
            for mid, step in re.findall(r"(J-\d+[a-z]?)(?:\s+steps?\s+(\d+))?", by):
                m = by_id.get(mid)
                if not m:
                    hard.append(f"{label}: maker {mid} is not in journeys.md")
                    continue
                if step and int(step) not in [s["n"] for s in m["steps"]]:
                    hard.append(f"{label}: {mid} has no step {step}")
                if mid != j["id"]:
                    edges.setdefault(j["id"], set()).add(mid)
            if re.search(r"\bseed\b", by, re.I) and not has_seed:
                soft.append(f"{label}: made by the seed, but there is no seed command (evidence.seed or a `command` on the Demo data line)")
            if not n["source"] or "{{" in n["source"]:
                soft.append(f"{label}: no source (path:line, a document, or [Inference])")
    # cycles between journeys
    seen, stack = set(), []

    def visit(a):
        if a in stack:
            hard.append("needs cycle: " + " → ".join(stack[stack.index(a):] + [a]))
            return
        if a in seen:
            return
        seen.add(a)
        stack.append(a)
        for b in sorted(edges.get(a, ())):
            visit(b)
        stack.pop()
    for a in sorted(edges):
        visit(a)
    return hard, soft, edges


def seed_cmd():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^evidence:\s*$(.*?)(?=^\S|\Z)", t, re.S | re.M)
        s = re.search(r"^\s+seed:\s*['\"]?([^'\"#\n]*)", m.group(1), re.M) if m else None
        if s and s.group(1).strip():
            return s.group(1).strip()
    return ""


def main():
    out = out_dir()
    jf = os.path.join(out, "journeys.md")
    if not os.path.isfile(jf):
        print("no journeys.md — run bmad:journeys")
        return 2
    jtext = open(jf, encoding="utf-8").read()
    journeys = parse_journeys(jtext)
    need_hard, need_soft, need_edges = check_needs(journeys, jtext, seed_cmd())
    guide_soft, guide_info = check_guide(journeys)
    need_soft += guide_soft
    broken = len(re.findall(r"\[Broken:", jtext))
    if broken:
        if not re.search(r"^##\s+Code findings", jtext, re.M):
            need_soft.append(f"{broken} [Broken: …] step(s) but no '## Code findings' section")
        if not re.search(r"\*\*Status:\*\*[^\n]*\(partial\)", jtext):
            need_soft.append(f"{broken} [Broken: …] step(s) but the Status line does not say 'as-built (partial)'")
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
        report.append({"id": j["id"], "title": j["title"], "kind": j["kind"], "priority": j["priority"], "steps": len(j["steps"]),
                       "needs": len(j["needs"]), "needs_journeys": sorted(need_edges.get(j["id"], ())),
                       "uncovered_steps": gaps, "e2e_planned_in": planned,
                       "stories": sorted({x for (jid, _), v in cover.items() if jid == j["id"] for x in v})})
    if "--json" in sys.argv:
        print(json.dumps({"journeys": report, "problems": bad, "needs_fail": need_hard, "needs_concerns": need_soft,
                          "info": guide_info},
                         ensure_ascii=False, indent=2))
    else:
        print(f"{len(journeys)} journey(s), {len(stories)} story file(s)")
        for r in report:
            mark = "✓" if not r["uncovered_steps"] and r["e2e_planned_in"] else ("✗" if r["priority"] == "critical" else "!")
            print(f"{mark} {r['id']} {r['title']} [{r['priority']}{', setup' if r['kind'] == 'setup' else ''}] · {r['steps']} steps · stories {', '.join(r['stories']) or '—'}"
                  + (f" · steps not covered: {r['uncovered_steps']}" if r["uncovered_steps"] else "")
                  + (f" · E2E in {', '.join(r['e2e_planned_in'])}" if r["e2e_planned_in"] else " · no story plans its E2E (journey:<slug>)"))
        for b in bad:
            print("! " + b)
        for b in need_hard:
            print("✗ " + b)
        for b in need_soft:
            print("! " + b)
        for b in guide_info:
            print("· " + b)
        if not stories:
            print("(no stories yet: coverage is checked once epics-and-stories has run)")
    return 1 if fail or need_hard else (2 if concern or bad or need_soft else 0)


if __name__ == "__main__":
    sys.exit(main())
