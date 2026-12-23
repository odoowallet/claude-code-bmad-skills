#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — requirement trace check (read-only).

Follows every requirement id from the requirements document down to the stories, and every
story citation back up, so a gap is found before stories go ready-for-dev.

Usage (through the wrapper, never a bare python call):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/trace_check.py" \
      [--output <folder>] [--json] [--strict]

Reads <output>/prd*.md, tech-spec*.md, architecture*.md, epics.md (also under planning/ and
solutioning/), and every *.story.md under <output>/. Writes nothing.

Errors (exit 1):
  uncovered      a FR-NNN that no live story covers (a WON'T requirement is skipped)
  unknown-id     a story names a FR-/NFR-/INV- id that no planning document declares
  bad-source     a [Source: path#…] in a story or epics.md points to a missing file
  unknown-inv    a story binds an INV-N that no planning document declares
Warnings (exit 0, or 1 with --strict):
  nfr-unplaced   a NFR-NNN that neither a story nor the architecture addresses
  no-epic        a FR-NNN that epics.md does not map to any epic
  inv-unbound    an INV-N that no story binds
Exit 2: no requirements document found (nothing to trace).

A story counts as live unless its **Status:** is cancelled / superseded / dropped.
Planning only: it reads planning documents; it never reads code, runs tests or writes files.
"""
import argparse
import json
import os
import re
import sys

FR_HEAD = re.compile(r"^\s{0,3}#{2,5}\s+\**((?:N?FR)-\d{2,4})\b(.*)$", re.M)
ID_ANY = re.compile(r"\b((?:N?FR)-\d{2,4}|INV-\d{1,3})\b")
INV_DECL = re.compile(r"^\s{0,3}(?:#{2,5}\s+|[-*]\s+|\|\s*)\**`?(INV-\d{1,3})\b", re.M)
SOURCE = re.compile(r"\[Source:\s*([^\]#\s|]+)(?:#([^\]\s]*))?[^\]]*\]")
STATUS = re.compile(r"^\*\*Status:\*\*\s*([A-Za-z-]+)", re.M)
DEAD = {"cancelled", "canceled", "superseded", "dropped", "obsolete"}
WONT = re.compile(r"WON['’]?T|\bdropped\b|out of scope", re.I)


def read(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.read().replace("\r\n", "\n")
    except OSError:
        return ""


def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def find_docs(out, prefixes):
    found = []
    for sub in ("", "planning", "solutioning", "analysis"):
        d = os.path.join(out, sub) if sub else out
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            low = name.lower()
            if low.endswith(".md") and any(low.startswith(p) for p in prefixes) and ".template" not in low:
                found.append(os.path.join(d, name))
    return found


def find_stories(out):
    res = []
    for base, dirs, files in os.walk(out):
        dirs[:] = [x for x in dirs if not x.startswith(".") and x not in ("archive", "night")]
        for fn in files:
            if fn.endswith(".story.md"):
                res.append(os.path.join(base, fn))
    return sorted(res)


def resolve_config_out(given):
    if given:
        return given
    env = os.environ.get("BMAD_CONFIG")
    if env and os.path.isfile(env):
        return os.path.dirname(env)
    return "bmad-output"


def main():
    ap = argparse.ArgumentParser(description="Requirement trace check (planning only).")
    ap.add_argument("--output", help="planning output folder (default: bmad-output)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="warnings fail too")
    a = ap.parse_args()

    out = resolve_config_out(a.output)
    root = os.path.dirname(os.path.abspath(out))
    req_docs = find_docs(out, ("prd", "tech-spec"))
    if not req_docs:
        msg = "trace: no prd*.md or tech-spec*.md under %s/ — nothing to trace." % out
        print(json.dumps({"status": "skip", "reason": msg}) if a.json else msg)
        return 2
    arch_docs = find_docs(out, ("architecture",))
    epics = [p for p in find_docs(out, ("epics",)) if os.path.basename(p).lower().startswith("epics")]

    # declared requirements
    reqs = {}  # id -> {"doc", "title", "wont"}
    for p in req_docs:
        for m in FR_HEAD.finditer(strip_comments(read(p))):
            rid, rest = m.group(1), m.group(2)
            if "{{" in rest:
                continue
            reqs.setdefault(rid, {"doc": os.path.relpath(p, out), "title": rest.strip(" :—-*"),
                                  "wont": bool(WONT.search(rest))})
    plan_text = "\n".join(strip_comments(read(p)) for p in req_docs + arch_docs + epics)
    invs = set(INV_DECL.findall(plan_text))
    arch_text = "\n".join(strip_comments(read(p)) for p in arch_docs)
    epics_text = "\n".join(strip_comments(read(p)) for p in epics)

    errors, warns = [], []
    covered, bound = {}, {}
    stories = find_stories(out)
    live = 0
    for sp in stories:
        text = strip_comments(read(sp))
        rel = os.path.relpath(sp, out)
        st = STATUS.search(text)
        if st and st.group(1).lower() in DEAD:
            continue
        live += 1
        ids = set(ID_ANY.findall(text))
        for rid in sorted(ids):
            if rid.startswith("INV-"):
                if rid in invs:
                    bound.setdefault(rid, []).append(rel)
                else:
                    errors.append({"kind": "unknown-inv", "id": rid, "where": rel,
                                   "fix": "declare %s in the PRD / architecture / epics.md, or drop it from the story" % rid})
            elif rid in reqs:
                covered.setdefault(rid, []).append(rel)
            else:
                errors.append({"kind": "unknown-id", "id": rid, "where": rel,
                               "fix": "no planning document declares %s — fix the id or add the requirement" % rid})
        for m in SOURCE.finditer(text):
            check_source(m, out, root, rel, reqs, errors)
    for m in SOURCE.finditer(epics_text):
        check_source(m, out, root, "epics.md", reqs, errors)

    for rid, info in sorted(reqs.items()):
        if rid.startswith("FR-"):
            if info["wont"]:
                continue
            if rid not in covered:
                errors.append({"kind": "uncovered", "id": rid, "where": info["doc"],
                               "fix": "no live story covers %s (%s) — add or extend a story, or mark it WON'T" % (rid, info["title"][:60])})
            if epics and not re.search(r"\b%s\b" % re.escape(rid), epics_text):
                warns.append({"kind": "no-epic", "id": rid, "where": "epics.md",
                              "fix": "map %s to an epic in epics.md" % rid})
        elif rid not in covered and not re.search(r"\b%s\b" % re.escape(rid), arch_text):
            warns.append({"kind": "nfr-unplaced", "id": rid, "where": info["doc"],
                          "fix": "address %s in architecture.md or in a story" % rid})
    for inv in sorted(invs):
        if inv not in bound:
            warns.append({"kind": "inv-unbound", "id": inv, "where": "planning documents",
                          "fix": "bind %s in the Invariants & Boundaries section of every story it governs" % inv})

    errors = dedupe(errors)
    warns = dedupe(warns)
    frs = [r for r, i in reqs.items() if r.startswith("FR-") and not i["wont"]]
    summary = {"requirements": len(reqs), "fr_live": len(frs),
               "fr_covered": sum(1 for r in frs if r in covered),
               "invariants": len(invs), "stories": live}
    failed = bool(errors) or (a.strict and bool(warns))
    if a.json:
        print(json.dumps({"status": "fail" if failed else "pass", "summary": summary,
                          "errors": errors, "warnings": warns,
                          "coverage": {k: v for k, v in sorted(covered.items())}}, ensure_ascii=False, indent=2))
    else:
        pct = (100 * summary["fr_covered"] // summary["fr_live"]) if summary["fr_live"] else 100
        print("trace: %d requirement(s), %d/%d FR covered (%d%%), %d invariant(s), %d live stor%s"
              % (summary["requirements"], summary["fr_covered"], summary["fr_live"], pct,
                 summary["invariants"], live, "y" if live == 1 else "ies"))
        for e in errors:
            print("  ✗ %-12s %-8s %s — %s" % (e["kind"], e["id"], e["where"], e["fix"]))
        for w in warns:
            print("  ⚠ %-12s %-8s %s — %s" % (w["kind"], w["id"], w["where"], w["fix"]))
        print("trace: %s" % ("FAIL" if failed else ("PASS" if not warns else "PASS with warnings")))
    return 1 if failed else 0


def dedupe(items):
    seen, res = set(), []
    for i in items:
        k = (i["kind"], i["id"], i["where"])
        if k not in seen:
            seen.add(k)
            res.append(i)
    return res


def check_source(m, out, root, rel, reqs, errors):
    path, anchor = m.group(1), m.group(2) or ""
    if "{{" in path or "://" in path:
        return
    path = path.strip("`'\"")
    cands = [os.path.join(out, path), os.path.join(root, path), path]
    if not any(os.path.exists(c) for c in cands):
        errors.append({"kind": "bad-source", "id": path, "where": rel,
                       "fix": "the cited file does not exist — fix the path in the citation"})
        return
    am = re.match(r"((?:N?FR)-\d{2,4})\b", anchor)
    if am and am.group(1) not in reqs and os.path.basename(path).lower().startswith(("prd", "tech-spec")):
        errors.append({"kind": "unknown-id", "id": am.group(1), "where": rel,
                       "fix": "[Source: %s#%s] names a requirement the document does not declare" % (path, anchor)})


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
