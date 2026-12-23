#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — bmad:cybersec checker (advisory, read-only).

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" cybersec_check.py

Reads <output>/security/{security-review,compliance-matrix,abuse-cases}.md and
<output>/threat-model.md (or <output>/solutioning/threat-model.md):
  - security-review: 8 domain rows A-H each with a status; SREC IDs unique; every
    SREC has priority P0-P3, a standard, a component and a hand-off (SWI-NN / ADR /
    devops / Rejected (D-NNN)); hand-off SWIs exist in threat-model.md; P0/P1
    rejected without a D-ID is flagged
  - generic control wording ("use encryption", "best practices", ...) in SREC choices
    and threat-model SWI requirements
  - compliance-matrix: OBL IDs unique; gap type valid; priority matches Risk x Audit;
    a non-Covered obligation names a planned control; evidence and owner present
  - abuse-cases: ABU IDs unique; expected behavior, OWASP category, owner present;
    critical cases left unassigned are flagged
Exit 0 always (advisory) unless no security files are found (1). PLANNING ONLY.
"""
import glob
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())

GENERIC = [
    r"\buse encryption\b", r"\bencrypt (the )?data\b", r"\bbest practices?\b",
    r"\bsecure the (api|app|application|system|server)\b", r"\bharden(ed)? the server\b",
    r"\bproper (validation|authentication|authori[sz]ation)\b", r"\bimplement security\b",
    r"\bindustry standard\b", r"\bas needed\b", r"\bappropriate controls?\b",
]
PRIO = {("H", "H"): "P0", ("H", "M"): "P1", ("H", "L"): "P2",
        ("M", "H"): "P1", ("M", "M"): "P2", ("M", "L"): "P3",
        ("L", "H"): "P2", ("L", "M"): "P3", ("L", "L"): "P4"}


def out_folder():
    for cfg in [os.path.join(ROOT, "bmad-output", "config.yaml")] + glob.glob(os.path.join(ROOT, "*", "config.yaml")):
        if os.path.isfile(cfg):
            with open(cfg, encoding="utf-8", errors="replace") as f:
                for line in f:
                    m = re.match(r"\s*output_folder:\s*['\"]?([^'\"#\s]+)", line)
                    if m and "{{" not in m.group(1):
                        return os.path.join(ROOT, m.group(1))
    return os.path.join(ROOT, "bmad-output")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def tables(text):
    """Yield (header_cells, [row_cells, ...]) for every markdown table."""
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            head = [c.strip() for c in lines[i].strip().strip("|").split("|")]
            rows, j = [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            yield head, rows
            i = j
        else:
            i += 1


def col(head, row, *names):
    for n in names:
        for k, h in enumerate(head):
            if h.lower().startswith(n.lower()) and k < len(row):
                return row[k]
    return ""


def placeholder(cells):
    return any("{{" in c for c in cells)


def generic(text):
    return ["'" + re.sub(r"\\b|\(|\)|\?|\[sz\]", "", p) + "'" for p in GENERIC if re.search(p, text, re.I)]


def main():
    out = out_folder()
    sec = os.path.join(out, "security")
    review = read(os.path.join(sec, "security-review.md"))
    matrix = read(os.path.join(sec, "compliance-matrix.md"))
    abuse = read(os.path.join(sec, "abuse-cases.md"))
    tm_path = next((p for p in (os.path.join(out, "threat-model.md"), os.path.join(out, "solutioning", "threat-model.md")) if os.path.isfile(p)), None)
    tm = read(tm_path) if tm_path else None
    if review is None and matrix is None and abuse is None:
        print(f"cybersec_check: no files in {os.path.relpath(sec, ROOT)}/")
        return 1

    issues, notes = [], []
    swis = set(re.findall(r"\bSWI-\d+\b", tm or ""))

    if tm is None:
        issues.append("threat-model.md not found — run bmad:threat-model first; SRECs hand off into its SWI table")
    else:
        for head, rows in tables(tm):
            if head and head[0].upper().startswith("SWI"):
                for r in rows:
                    if placeholder(r):
                        continue
                    g = generic(col(head, r, "Requirement"))
                    if g:
                        issues.append(f"threat-model {r[0]}: generic requirement wording ({', '.join(g)}) — name mechanism, parameter, owner")

    if review is not None:
        domains, srec_ids = {}, []
        for head, rows in tables(review):
            h0 = head[0] if head else ""
            if h0 == "#" and any(h.lower().startswith("domain") for h in head):
                for r in rows:
                    if r and re.fullmatch(r"[A-H]", r[0]):
                        domains[r[0]] = col(head, r, "Status")
            if h0.upper().startswith("SREC"):
                for r in rows:
                    if placeholder(r) or not re.match(r"SREC-\d+", r[0]):
                        continue
                    sid = r[0]
                    srec_ids.append(sid)
                    pr = col(head, r, "Priority")
                    if not re.fullmatch(r"P[0-3]", pr):
                        issues.append(f"{sid}: priority must be P0-P3 (got '{pr}')")
                    for f in ("Standard", "Component", "Choice"):
                        if not col(head, r, f):
                            issues.append(f"{sid}: missing {f}")
                    ho = col(head, r, "Hand-off")
                    if not re.search(r"SWI-\d+|ADR|devops|Rejected", ho, re.I):
                        issues.append(f"{sid}: hand-off must be SWI-NN, ADR, devops section, or Rejected (D-NNN)")
                    for s in re.findall(r"SWI-\d+", ho):
                        if tm is not None and s not in swis:
                            issues.append(f"{sid}: {s} not found in threat-model.md — append it to §7")
                    if re.search(r"Rejected", ho, re.I) and pr in ("P0", "P1") and not re.search(r"D-\d+", ho):
                        issues.append(f"{sid}: rejected {pr} needs the user's decision (D-NNN)")
                    g = generic(col(head, r, "Choice") + " " + col(head, r, "Options"))
                    if g:
                        issues.append(f"{sid}: generic wording ({', '.join(g)}) — be specific")
        missing = [d for d in "ABCDEFGH" if d not in domains]
        if missing:
            issues.append(f"security-review: control baseline lacks domain rows {', '.join(missing)}")
        for d, st in sorted(domains.items()):
            if not st or "{{" in st:
                issues.append(f"security-review: domain {d} has no status")
            elif st.lower().startswith("n/a") and "—" not in st and "-" not in st[3:]:
                issues.append(f"security-review: domain {d} is N/A without a reason")
        dup = {x for x in srec_ids if srec_ids.count(x) > 1}
        if dup:
            issues.append(f"security-review: duplicate IDs {', '.join(sorted(dup))}")
        if not re.search(r"ASVS level:\*\*\s*L[123]", review):
            issues.append("security-review: project ASVS level (L1/L2/L3) not recorded")
        notes.append(f"security-review: {len(srec_ids)} SREC, {len(domains)}/8 domains")

    if matrix is not None:
        ids = []
        for head, rows in tables(matrix):
            if not head or not head[0].upper().startswith("OBL") or not any(h.lower().startswith("gap") for h in head):
                continue
            for r in rows:
                if placeholder(r) or not re.match(r"OBL-\d+", r[0]):
                    continue
                oid = r[0]
                ids.append(oid)
                gap = col(head, r, "Gap")
                if gap not in ("Covered", "Missing", "Insufficient", "Outdated"):
                    issues.append(f"{oid}: gap must be Covered/Missing/Insufficient/Outdated (got '{gap}')")
                risk, aud, pr = col(head, r, "Risk")[:1].upper(), col(head, r, "Audit")[:1].upper(), col(head, r, "Priority")
                exp = PRIO.get((risk, aud))
                if exp is None:
                    issues.append(f"{oid}: Risk and Audit must be H/M/L")
                elif pr != exp:
                    issues.append(f"{oid}: priority {pr or '-'} but Risk {risk} x Audit {aud} = {exp}")
                if gap != "Covered" and not re.search(r"SWI-\d+|NFR-\d+|ADR", col(head, r, "Planned")):
                    issues.append(f"{oid}: {gap} obligation needs a planned control (SWI / NFR / ADR)")
                if not col(head, r, "Evidence"):
                    issues.append(f"{oid}: no evidence by design")
                if not col(head, r, "Owning"):
                    issues.append(f"{oid}: no owning story")
        dup = {x for x in ids if ids.count(x) > 1}
        if dup:
            issues.append(f"compliance-matrix: duplicate IDs {', '.join(sorted(dup))}")
        notes.append(f"compliance-matrix: {len(ids)} software OBL")

    if abuse is not None:
        ids = []
        for head, rows in tables(abuse):
            if not head or not head[0].upper().startswith("ABU"):
                continue
            for r in rows:
                if placeholder(r) or not re.match(r"ABU-\d+", r[0]):
                    continue
                aid = r[0]
                ids.append(aid)
                if not col(head, r, "Expected"):
                    issues.append(f"{aid}: no expected safe behavior (AC)")
                if not re.search(r"\b(A(0[1-9]|10)|API(10|[1-9])|LLM(0[1-9]|10))\b", col(head, r, "OWASP")):
                    issues.append(f"{aid}: OWASP category missing (A01-A10 / API1-API10 / LLM01-LLM10)")
                owner = col(head, r, "Owning")
                if not owner:
                    issues.append(f"{aid}: no owning story (write 'unassigned' until stories exist)")
                elif owner.lower() == "unassigned" and col(head, r, "Critical").lower().startswith("y"):
                    issues.append(f"{aid}: critical abuse case has no owning story")
                if not col(head, r, "Test level"):
                    issues.append(f"{aid}: no planned test level")
        dup = {x for x in ids if ids.count(x) > 1}
        if dup:
            issues.append(f"abuse-cases: duplicate IDs {', '.join(sorted(dup))}")
        notes.append(f"abuse-cases: {len(ids)} ABU")

    for n in notes:
        print(n)
    if issues:
        print(f"{len(issues)} issue(s):")
        for i in issues:
            print(f"  - {i}")
    else:
        print("OK — no issues")
    return 0


if __name__ == "__main__":
    sys.exit(main())
