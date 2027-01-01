#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — workflow map (bmad:help). Read-only.

Prints the WHOLE workflow for the project's track, each step with its status and the
facts behind it, then the next actions ranked by how much they block.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" workflow_map.py [output-folder] [--write]
      --write  also save <output>/workflow-status.md (plain step names, no plugin
               command names when publish.mention_bmad is false)

Status marks:  ✓ done (and, for reviewable documents, a review PASSed and nothing changed since)
               ◐ made but not reviewed / changed since   → current   ⚠ needs attention
               ○ to do   – skipped / not for this track     (help.require_review: false = old ✓)
Sources: detect-state.sh + recommend-next.sh (the bmad:help router), story size and hotspot
checks, and the files in the output folder. It reads files only.
"""
import glob
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
PLUGIN = os.path.realpath(os.path.join(HERE, "..", "..", ".."))
ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def bash_exe():
    """Windows: Git Bash, never WSL's System32\\bash.exe (CreateProcess searches System32 first)."""
    if os.name != "nt":
        return "bash"
    import shutil
    pf = [os.environ.get(k) for k in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
    cands = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"), shutil.which("bash")]
    cands += [os.path.join(b, "Git", "bin", "bash.exe") for b in pf if b]
    for c in cands:
        if c and os.path.isfile(c) and "\\system32\\" not in c.lower().replace("/", "\\"):
            return c
    return "bash"


def run(args):
    if args and args[0] == "bash":
        args = [bash_exe()] + list(args[1:])
    r = subprocess.run(args, capture_output=True, text=True, cwd=ROOT,
                       env=dict(os.environ, CLAUDE_PROJECT_DIR=ROOT))
    return r.stdout


def state(out):
    s = {}
    for ln in run(["bash", os.path.join(HERE, "detect-state.sh"), out]).splitlines():
        m = re.match(r"^([A-Z_]+)=(.*)$", ln)
        if m:
            s[m.group(1)] = m.group(2)
    rec = run(["bash", os.path.join(HERE, "recommend-next.sh"), out])
    s["NEXT_SKILL"] = (re.search(r"^NEXT_SKILL=(.*)$", rec, re.M) or [None, ""])[1]
    s["NEXT_WHY"] = (re.search(r"^Why:\s*(.*)$", rec, re.M) or [None, ""])[1]
    return s


def i(s, k):
    try:
        return int(s.get(k) or 0)
    except ValueError:
        return 0


def has(out, *pats):
    return any(glob.glob(os.path.join(ROOT, out, p)) for p in pats)


def cfg(out, section, key):
    try:
        t = open(os.path.join(ROOT, out, "config.yaml"), encoding="utf-8").read()
    except OSError:
        return ""
    inside = False
    for line in t.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.startswith(section + ":")
            continue
        if inside:
            m = re.match(r"^\s+" + key + r":\s*['\"]?([^'\"#\n]*?)['\"]?\s*(#.*)?$", line)
            if m:
                return m.group(1).strip()
    return ""


def story_dir(out):
    for d in ("stories", "implementation/stories", ""):
        p = os.path.join(ROOT, out, d)
        if glob.glob(os.path.join(p, "*.story.md")):
            return p
    return ""


def oversized(out):
    d = story_dir(out)
    if not d:
        return 0
    o = run(["bash", os.path.join(PLUGIN, "scripts", "py.sh"), os.path.join(PLUGIN, "scripts", "story_size_check.py"), d])
    m = re.search(r"^(\d+) stor(?:y|ies) too big", o, re.M)
    return int(m.group(1)) if m else 0


REVIEW_KEYS = {
    "product-brief": (["product-brief*.md", "analysis/product-brief*.md"], r"product-brief|brief"),
    "prd": (["prd*.md", "planning/prd*.md"], r"prd|requirements"),
    "tech-spec": (["tech-spec*.md", "planning/tech-spec*.md"], r"tech-spec"),
    "journeys": (["journeys*.md"], r"journey"),
    "ux": (["DESIGN.md", "EXPERIENCE.md", "ux-design*.md", "ux/*.md", "ux/board.json"], r"ux|design|experience"),
    "architecture": (["architecture*.md", "solutioning/architecture*.md"], r"architecture"),
    "devops": (["devops-plan*.md"], r"devops"),
    "threat-model": (["threat-model*.md"], r"threat"),
    "cybersec": (["security/*.md"], r"security|cybersec|compliance|abuse"),
    "epics": (["epics*.md"], r"epics?"),
}
GATE_COVERS = {"prd", "tech-spec", "architecture", "epics", "devops", "threat-model", "cybersec"}
VERDICT = re.compile(r"verdict\W{0,12}(?:[^\n]{0,40}?)\b(PASS|CONCERNS|FAIL)\b|^\*\*(PASS|CONCERNS|FAIL)\*\*", re.I | re.M)


def verdict_of(path):
    try:
        t = open(path, encoding="utf-8", errors="replace").read(20000)
    except OSError:
        return ""
    m = VERDICT.search(t)
    return (m.group(1) or m.group(2)).upper() if m else ""


def reviewed(out, step):
    """✓ reviewed PASS · ◐ made but not reviewed / changed since · ⚠ review CONCERNS or FAIL."""
    globs, rx = REVIEW_KEYS[step]
    arts = [p for g in globs for p in glob.glob(os.path.join(ROOT, out, g))]
    if not arts:
        return None
    reps = [p for p in glob.glob(os.path.join(ROOT, out, "audit", "*.md"))
            if re.search(r"(validate|readiness-audit)-[^/]*(" + rx + r")", os.path.basename(p), re.I)]
    gate = False
    if not reps and step in GATE_COVERS:
        # the readiness gate (opus) reviews these documents together
        reps = glob.glob(os.path.join(ROOT, out, "readiness-report*.md")) + glob.glob(os.path.join(ROOT, out, "audit", "readiness*.md"))
        gate = bool(reps)
    if not reps:
        return "◐", "made, not reviewed yet"
    latest = max(reps, key=os.path.getmtime)
    v = verdict_of(latest)
    day = os.path.basename(latest)
    if max(os.path.getmtime(a) for a in arts) > os.path.getmtime(latest) + 2:
        return "◐", f"changed since the last review ({v or '?'})"
    src = "readiness gate" if gate else "review"
    if v == "PASS":
        return "✓", f"{src}: PASS"
    if v in ("CONCERNS", "FAIL"):
        return "⚠", f"{src}: {v} — fix, then re-validate ({day})"
    return "◐", "review has no verdict"


def finished(out):
    d = story_dir(out)
    n = 0
    for p in glob.glob(os.path.join(d, "*.story.md")) if d else []:
        t = open(p, encoding="utf-8", errors="replace").read(3000)
        m = re.search(r"^\*\*Status:\*\*\s*([\w-]+)", t, re.M)
        if m and m.group(1).lower() == "done":
            n += 1
    return n


def build(out, s):
    track = (s.get("TRACK") or "unknown").lower()
    T = {"quick-flow": "Quick Flow", "bmad-method": "BMad Method", "enterprise": "Enterprise"}.get(track, track)
    ent, quick = track == "enterprise", track == "quick-flow"
    story_n, ready, beyond = i(s, "STORY_COUNT"), i(s, "READY_COUNT"), i(s, "BEYOND_COUNT")
    big = oversized(out) if story_n else 0
    done_n = finished(out)
    all_done = story_n > 0 and done_n >= story_n
    brown = has(out, "project-documentation.md")
    steps = []  # (group, step, mark, detail)

    def add(group, name, mark, detail=""):
        steps.append((group, name, mark, detail))

    G1, G2, G3, G4, G5 = "Start", "Requirements & design", "Breakdown", "Handoff", "After dev (dev tool codes)"
    add(G1, "init", "✓" if s.get("HAS_CTX") == "1" else "→", f"track {T}" if s.get("HAS_CTX") == "1" else "pick a track, scaffold the workspace")
    if brown or s.get("HAS_UI_CODE") == "1":
        add(G1, "document-project", "✓" if brown else "○", "existing code documented" if brown else "existing code: document it first")
        add(G1, "setup-map", "✓" if has(out, "system-setup.md") else "–",
            "system setup + flow catalog" if has(out, "system-setup.md") else "optional: setup order + named flows")
        add(G1, "bpm", "✓" if has(out, "business-processes/*.md") else "–", "business-process maps" if has(out, "business-processes/*.md") else "optional")
        add(G1, "refactor", "✓" if has(out, "refactor/refactor-plan.md") else "–",
            "refactor plan" if has(out, "refactor/refactor-plan.md") else "optional: when the code is hard to change")
    if s.get("SDD_ADOPTED") == "1":
        drift = i(s, "SDD_DRIFT")
        add(G1, "adopt-sdd", "⚠" if drift else "✓", f"{drift} status marker(s) drifted" if drift else "SDD adopted")
    add(G1, "product-brief", "✓" if s.get("HAS_BRIEF") == "1" else "–", "" if s.get("HAS_BRIEF") == "1" else "optional (analysis)")
    if quick:
        add(G2, "tech-spec", "✓" if s.get("HAS_SPEC") == "1" else "○")
    else:
        add(G2, "prd", "✓" if s.get("HAS_PRD") == "1" else "○")
    if cfg(out, "help", "skip_journeys").lower() == "true":
        add(G2, "journeys", "–", "no user-facing flow (help.skip_journeys)")
    else:
        add(G2, "journeys", "✓" if s.get("HAS_JOURNEYS") == "1" else "○",
            "user journeys: acceptance script, E2E, tour" if s.get("HAS_JOURNEYS") != "1" else "")
    ui = s.get("HAS_UI_CODE") == "1"
    skip_ux = cfg(out, "help", "skip_ux").lower() == "true"
    if skip_ux:
        add(G2, "ux", "–", "no UI (help.skip_ux)")
    elif ui and s.get("HAS_CURRENT_UI") != "1":
        add(G2, "ux", "⚠", "frontend exists but no current-ui.md → run Adopt")
    elif s.get("HAS_UX") == "1":
        add(G2, "ux", "✓", "DESIGN / EXPERIENCE" + (" · current-ui.md" if s.get("HAS_CURRENT_UI") == "1" else ""))
    else:
        add(G2, "ux", "○" if ui else "–", "" if ui else "only when the project has a UI")
    if not quick:
        add(G2, "architecture", "✓" if s.get("HAS_ARCH") == "1" else "○")
    if ent:
        add(G2, "devops", "✓" if s.get("HAS_DEVOPS") == "1" else "○")
        add(G2, "threat-model", "✓" if s.get("HAS_THREAT") == "1" else "○")
        add(G2, "cybersec", "✓" if s.get("HAS_CYBERSEC") == "1" else "○", "recommended")
    elif s.get("HAS_THREAT") == "1":
        add(G2, "threat-model", "✓")
    if not quick:
        add(G3, "epics", "✓" if s.get("HAS_EPICS") == "1" else "○")
    if story_n:
        issues = []
        if big:
            issues.append(f"{big} too big")
        if i(s, "WAITING_COUNT"):
            issues.append(f"{s['WAITING_COUNT']} wait on outside items")
        if i(s, "CQ_BLOCKED_COUNT"):
            issues.append(f"{s['CQ_BLOCKED_COUNT']} blocked by open CQs")
        done_all = ready >= story_n
        if all_done:
            add(G3, "stories", "✓", f"{story_n}/{story_n} done")
        else:
            add(G3, "stories", "✓" if done_all and not issues else "⚠" if issues else "→",
                f"{ready}/{story_n} ready-for-dev" + (f" · {done_n} done" if done_n else "")
                + (f" · {beyond - done_n} in progress" if beyond > done_n else "") + (" · " + " · ".join(issues) if issues else ""))
    else:
        add(G3, "stories", "○")
    cq = f"{s.get('CQ_OPEN', 0)} open ({s.get('CQ_PARKED', 0)} parked), {s.get('CQ_PROVISIONAL', 0)} provisional"
    add(G3, "cq", "⚠" if i(s, "CQ_OPEN") > i(s, "CQ_PARKED") else "✓" if has(out, "cq-log.md") else "–", cq if has(out, "cq-log.md") else "no questions logged")
    add(G4, "readiness-check", "✓" if has(out, "readiness-report*.md", "audit/readiness*.md") else "○", "gate before dev")
    add(G4, "sprint-planning", "✓" if has(out, "sprint-status.yaml") else "○")
    hot = i(s, "HOTSPOT_SAVES")
    if all_done and s.get("HAS_PARALLEL_PLAN") != "1":
        add(G4, "parallel-plan", "–", "not needed now — every story is done")
    elif s.get("HAS_PARALLEL_PLAN") == "1":
        add(G4, "parallel-plan", "⚠" if hot else "✓", f"{s.get('HOTSPOTS')} shared file(s) cost {hot} wave(s)" if hot else "waves planned")
    else:
        add(G4, "parallel-plan", "⚠" if hot else "○", f"none yet · {s.get('HOTSPOTS')} shared file(s), decoupling saves {hot} wave(s)" if hot else "none yet")
    add(G4, "dev-handoff", "✓" if has(out, "handoff-manifest.json") else "–" if all_done else "○",
        ("run: paste dev-run-prompt.md into a new dev session" if has(out, "dev-run-prompt.md") and not all_done
         else "no dev-run-prompt.md yet — re-run bmad:dev-handoff" if not all_done
         else "") if has(out, "handoff-manifest.json")
        else "not needed now — every story is done" if all_done else "")
    rep_due = [x for x in (s.get("REPORT_DUE") or "").split(",") if x]
    add(G5, "report", "⚠" if rep_due else "✓" if has(out, "reports/*.md") else "○",
        f"{len(rep_due)} done stor(ies) without a report" if rep_due else "")
    retro = s.get("RETRO_DUE") or ""
    add(G5, "retrospective", "⚠" if retro else "✓" if has(out, "retrospectives/*.md") else "○", f"due for epic {retro}" if retro else "when an epic is done")
    cons = s.get("CONSOLIDATE_DUE") or ""
    add(G5, "consolidate", "⚠" if cons else "✓" if has(out, "consolidation/consolidation-plan.md") else "○", f"due after epic {cons}" if cons else "after an epic")
    if not (brown or s.get("HAS_UI_CODE") == "1"):   # existing code shows it under Start
        add(G5, "refactor", "✓" if has(out, "refactor/refactor-plan.md") else "–",
            "refactor plan" if has(out, "refactor/refactor-plan.md") else "optional: when the code is hard to change")
    # a made artifact is ✓ only once a review passed; otherwise ◐ (made, not reviewed) or ⚠
    if cfg(out, "help", "require_review").lower() != "false":
        for k, (g, n, m, d) in enumerate(steps):
            if m == "✓" and n in REVIEW_KEYS:
                r = reviewed(out, n)
                if r:
                    steps[k] = (g, n, r[0], (d + " · " if d else "") + r[1])
        for k, (g, n, m, d) in enumerate(steps):
            if n == "readiness-check" and m == "✓":
                reps = glob.glob(os.path.join(ROOT, out, "readiness-report*.md")) + glob.glob(os.path.join(ROOT, out, "audit", "readiness*.md"))
                v = verdict_of(max(reps, key=os.path.getmtime)) if reps else ""
                steps[k] = (g, n, "✓" if v == "PASS" else "⚠" if v in ("CONCERNS", "FAIL") else "◐",
                            f"latest gate: {v or 'no verdict'}")
    # mark the router's step as current when it is not done
    nxt = (s.get("NEXT_SKILL") or "").replace("bmad:", "")
    steps = [(g, n, "→" if n == nxt and m in ("○", "⚠") else m, d) for g, n, m, d in steps]
    if not any(m == "→" for _, _, m, _ in steps):  # router step not on the map: first open step is current
        for k, (g, n, m, d) in enumerate(steps):
            if m == "○":
                steps[k] = (g, n, "→", d)
                break
    return T, steps, big


UNREVIEWED = []


def actions(s, big):
    acts = []
    nxt = s.get("NEXT_SKILL") or ""
    if nxt and not nxt.startswith("("):
        acts.append((nxt, s.get("NEXT_WHY", "")))
    if i(s, "CQ_OPEN") > i(s, "CQ_PARKED") or i(s, "WAITING_COUNT"):
        acts.append(("bmad:cq", f"decide {i(s, 'CQ_OPEN') - i(s, 'CQ_PARKED')} open CQ(s) / unblock {s.get('WAITING_COUNT', 0)} waiting stor(ies) — Provisional is enough; or a TMP ticket key"))
    if big or i(s, "HOTSPOT_SAVES"):
        parts = []
        if big:
            parts.append(f"split {big} oversized stor(ies)")
        if i(s, "HOTSPOT_SAVES"):
            parts.append(f"add a foundation story for {s.get('HOTSPOTS')} shared file(s) (saves {s.get('HOTSPOT_SAVES')} wave(s))")
        acts.append(("bmad:correct-course", " and ".join(parts)))
    if s.get("HAS_UI_CODE") == "1" and s.get("HAS_CURRENT_UI") != "1":
        acts.append(("bmad:ux (Adopt)", "inventory the current UI so new screens match it"))
    if s.get("REPORT_DUE"):
        acts.append(("bmad:report", f"report done stor(ies) {s.get('REPORT_DUE')}"))
    if UNREVIEWED:
        acts.append((f"Validate ({', '.join(UNREVIEWED[:4])})", "made but not reviewed (or changed since): the review runs on opus via readiness-auditor"))
    seen, outl = set(), []
    for a in acts:
        k = a[0].split()[0]
        if k not in seen:
            seen.add(k)
            outl.append(a)
    return outl[:3]


def render(T, phase, steps, acts, plain=False):
    name = (lambda n: n.replace("bmad:", "")) if plain else (lambda n: n)
    lines = [f"Workflow — track {T} · phase: {phase}", ""]
    group, n = None, 0
    for g, step, mark, detail in steps:
        if g != group:
            lines.append(f"  ── {g} ──")
            group = g
        num = "" if mark == "–" else str(n + 1)
        if mark != "–":
            n += 1
        lines.append(f"  {mark} {num:>2}  {step:<16} {detail}".rstrip())
    lines += ["", "Next actions (most blocking first):"]
    for k, (cmd, why) in enumerate(acts, 1):
        why = why if len(why) <= 150 else why[:147].rsplit(" ", 1)[0] + "…"
        label = name(cmd) if plain else ("/" + cmd if cmd.startswith("bmad:") else cmd)
        lines.append(f"  {k}. {label:<22} — {why}")
    if not acts:
        lines.append("  nothing to plan — hand the ready stories to the dev tool")
    lines += ["", "Marks: ✓ done (reviewed when a review applies) · ◐ made, not reviewed · → current · ⚠ needs attention · ○ to do · – skipped / optional"]
    return "\n".join(lines)


def main():
    a = [x for x in sys.argv[1:]]
    if "-h" in a or "--help" in a:
        print(__doc__)
        return 0
    write = "--write" in a
    a = [x for x in a if x != "--write"]
    out = a[0] if a else "bmad-output"
    s = state(out)
    out = s.get("OUT") or out  # the project root was passed, or the folder has another name
    if not os.path.isdir(os.path.join(ROOT, out)):
        print(f"workflow-map: no {out}/ here — start with bmad:init")
        return 2
    T, steps, big = build(out, s)
    UNREVIEWED.extend(n for _, n, m, _ in steps if m == "◐" and n in REVIEW_KEYS)
    acts = actions(s, big)
    print(render(T, s.get("PHASE", "?"), steps, acts))
    if write:
        plain = cfg(out, "publish", "mention_bmad").lower() == "false" or cfg(out, "brownfield", "publish") == "export"
        p = os.path.join(ROOT, out, "workflow-status.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write("# Workflow status\n\n```text\n" + render(T, s.get("PHASE", "?"), steps, acts, plain) + "\n```\n")
        print(f"\nwrote {os.path.relpath(p, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
