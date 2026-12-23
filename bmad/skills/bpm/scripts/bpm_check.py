#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — business-process map checker (advisory, read-only).

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/bpm/scripts/bpm_check.py" [file-or-folder ...]   default: <output>/business-processes/

Checks every BP-*.md / LC-*.md / INT-*.md:
  - header has Status (as-is / as-documented / to-be) and a "Mapped at" commit
  - BP: a "## BPMN model" JSON block that is structurally sound (bpmn_build.validate: lanes,
        ids, reachable nodes, end events, labeled gateway branches, message ends) and whose computed
        layout has no overlapping node / label boxes; every
        step number "n" has a Steps row and vice versa; every X-boundary has an Exceptions
        row; the generated .bpmn exists and is not older than the .md
  - LC / INT: a ```d2 block (main diagram) and a ```mermaid block (fallback for GitHub) of the
        right kind (stateDiagram-v2 / sequenceDiagram); both carry the same T# labels (LC) or
        the same number of messages (INT)
  - LC: every T# on a transition has a Transitions row and vice versa; [*] start and end
  - INT: autonumber on; table rows == number of messages in the diagram
  - every table row has a Source cell with path:line, a doc anchor, or [Inference]
  - cited files exist (path relative to the project root); [Broken: …] steps need a "(partial)" Status
    and a "## Code findings" section
Exit 0 always (advisory) unless no maps found (1). PLANNING ONLY.
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpmn_build  # noqa: E402  (same folder; works under python -I)

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def out_folder():
    cfg = os.path.join(ROOT, "bmad-output", "config.yaml")
    if not os.path.isfile(cfg):
        for c in glob.glob(os.path.join(ROOT, "*", "config.yaml")):
            if "bmad_version:" in open(c, encoding="utf-8").read():
                cfg = c
                break
    if os.path.isfile(cfg):
        m = re.search(r"^\s*output_folder:\s*[\"']?([^\"'\s#]+)", open(cfg, encoding="utf-8").read(), re.M)
        if m and "{{" not in m.group(1):
            return m.group(1)
        return os.path.basename(os.path.dirname(cfg))
    return "bmad-output"


def mermaid_blocks(text):
    return re.findall(r"```mermaid\s*\n(.*?)```", text, re.S)


def table_rows(text, heading):
    m = re.search(r"^##\s+" + heading + r".*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M | re.I)
    if not m:
        return None
    rows = []
    for line in m.group(1).splitlines():
        if line.strip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append(cells)
    return rows[1:] if rows else []  # drop header


SRC_RE = re.compile(r"`?([A-Za-z0-9_./@-]+\.[A-Za-z0-9]+)(?::(\d+)(?:-\d+)?)?`?")


def check_sources(rows, issues, label):
    for r in rows:
        if not r or r[0].startswith("{{"):
            continue
        src = r[-1]
        if "[Inference]" in src:
            continue
        m = SRC_RE.search(src)
        if not m and "[Broken" in src:  # a step that could not be traced (resources/reading-broken-code.md)
            continue
        if not m and "#" not in src:
            issues.append("%s row %s: no source (path:line, doc#anchor, or [Inference])" % (label, r[0]))
            continue
        if m and "/" in m.group(1):
            p = os.path.join(ROOT, m.group(1))
            if not os.path.exists(p):
                issues.append("%s row %s: cited file not found: %s" % (label, r[0], m.group(1)))
            elif m.group(2):
                try:
                    n = sum(1 for _ in open(p, encoding="utf-8", errors="ignore"))
                    if int(m.group(2)) > n:
                        issues.append("%s row %s: %s has %d lines, cited line %s" % (label, r[0], m.group(1), n, m.group(2)))
                except OSError:
                    pass


def check_file(path):
    text = open(path, encoding="utf-8").read()
    name = os.path.relpath(path, ROOT)
    base = os.path.basename(path)
    issues = []
    if re.search(r"\{\{[^}]+\}\}", text):
        issues.append("template placeholders {{…}} still present")
    if not re.search(r"\*\*Status\*\*\s*\|\s*(as-is|as-documented|to-be)", text, re.I):
        issues.append("header: Status (as-is / as-documented / to-be) missing")
    if not re.search(r"\*\*Mapped at\*\*\s*\|\s*commit\s*`?[0-9a-f]{7,40}", text, re.I):
        issues.append("header: 'Mapped at' commit missing")
    broken = len(re.findall(r"\[Broken:", re.sub(r"<!--.*?-->", "", text, flags=re.S)))
    if broken:
        if not re.search(r"\*\*Status\*\*\s*\|[^|\n]*\(partial\)", text, re.I):
            issues.append("%d [Broken: …] step(s) but the Status row does not say '(partial)', e.g. 'as-is (partial)'" % broken)
        if not re.search(r"^##\s+Code findings", text, re.M):
            issues.append("%d [Broken: …] step(s) but no '## Code findings' section" % broken)
    if base.startswith("BP-"):
        model, err = bpmn_build.model_of(text)
        if err:
            issues.append(err)
            return name, issues
        issues += ["BPMN model: " + e for e in bpmn_build.validate(model)]
        nodes = model.get("nodes", [])
        if not bpmn_build.validate(model):
            try:
                issues += ["layout: " + o for o in bpmn_build.overlaps(bpmn_build.layout(model))]
            except Exception as e:      # a model the layout cannot place is a model problem, not a crash
                issues.append("layout failed: %s" % e)
        if len(nodes) > 30:
            issues.append("BPMN model has %d nodes — split into sub-processes (call nodes)" % len(nodes))
        nums = {str(n["n"]) for n in nodes if n.get("n")}
        rows = table_rows(text, "Steps") or []
        rnums = {r[0] for r in rows if r and re.match(r"^\d+[a-z]?$", r[0])}
        for n in sorted(nums - rnums, key=lambda x: (len(x), x)):
            issues.append("step %s is in the BPMN model but has no Steps row" % n)
        for n in sorted(rnums - nums, key=lambda x: (len(x), x)):
            issues.append("Steps row %s has no node with \"n\": \"%s\" in the BPMN model" % (n, n))
        xs = {n["id"] for n in nodes if n.get("type") == "boundary" and re.match(r"^X\d+$", n.get("id", ""))}
        xrows = {r[0] for r in (table_rows(text, "Exceptions") or []) if r}
        for x in sorted(xs - xrows):
            issues.append("exception %s has no Exceptions row" % x)
        bpmn = path[:-3] + ".bpmn"
        if not os.path.isfile(bpmn):
            issues.append("%s not generated — run bpmn_build.py" % os.path.basename(bpmn))
        elif os.path.getmtime(bpmn) + 1 < os.path.getmtime(path):
            issues.append("%s is older than the .md — re-run bpmn_build.py" % os.path.basename(bpmn))
        check_sources(rows, issues, "Steps")
        check_sources(table_rows(text, "Exceptions") or [], issues, "Exceptions")
        return name, issues
    blocks = mermaid_blocks(text)
    if not blocks:
        issues.append("no ```mermaid block")
        return name, issues
    b = blocks[0]
    d2 = re.search(r"```d2\s*\n(.*?)```", text, re.S)
    d2 = d2.group(1) if d2 else ""
    if not d2:
        issues.append("no ```d2 block: D2 is the main diagram (bpmn-viewer.html), Mermaid the fallback")
    if base.startswith("LC-"):
        if not re.match(r"\s*stateDiagram(-v2)?", b):
            issues.append("LC diagram must be stateDiagram-v2")
        if "[*] -->" not in b:
            issues.append("no initial state ([*] --> …)")
        if not re.search(r"-->\s*\[\*\]", b):
            issues.append("no terminal state (… --> [*])")
        ts = set(re.findall(r":\s*(T\d+)\b", b))
        rows = table_rows(text, "Transitions") or []
        rts = {r[0] for r in rows if r and re.match(r"^T\d+$", r[0])}
        for t in sorted(ts - rts):
            issues.append("transition %s is in the diagram but has no Transitions row" % t)
        for t in sorted(rts - ts):
            issues.append("Transitions row %s is not labeled in the diagram" % t)
        if d2:
            dts = set(re.findall(r"[:\"]\s*\"?(T\d+)\b", d2))
            if dts != ts:
                issues.append("D2 and Mermaid differ in transitions: D2 %s, Mermaid %s"
                              % (",".join(sorted(dts)) or "none", ",".join(sorted(ts)) or "none"))
        check_sources(rows, issues, "Transitions")
    elif base.startswith("INT-"):
        if not re.match(r"\s*sequenceDiagram", b):
            issues.append("INT diagram must be a sequenceDiagram")
        if "autonumber" not in b:
            issues.append("sequenceDiagram without autonumber")
        msgs = len(re.findall(r"^\s*[A-Za-z0-9_]+\s*(-?->>|--?\)|-?->|--x|-x)\s*[+-]?[A-Za-z0-9_]+\s*:", b, re.M))
        rows = table_rows(text, "Messages") or []
        real = [r for r in rows if r and re.match(r"^\d+$", r[0])]
        if msgs and len(real) != msgs:
            issues.append("diagram has %d messages but the Messages table has %d numbered rows" % (msgs, len(real)))
        if d2:
            dn = len(re.findall(r"->\s*[A-Za-z0-9_]+\s*:\s*\"\d+\.", d2))
            if msgs and dn != msgs:
                issues.append("D2 has %d numbered messages, Mermaid %d — keep both in step" % (dn, msgs))
        check_sources(real, issues, "Messages")
    return name, issues


def main():
    targets = sys.argv[1:] or [os.path.join(ROOT, out_folder(), "business-processes")]
    files = []
    for t in targets:
        t = t if os.path.isabs(t) else os.path.join(ROOT, t)
        if os.path.isdir(t):
            for pat in ("BP-*.md", "LC-*.md", "INT-*.md"):
                files += sorted(glob.glob(os.path.join(t, pat)))
        elif os.path.isfile(t):
            files.append(t)
    if not files:
        print("bpm_check: no BP-/LC-/INT- maps found in %s" % ", ".join(targets))
        return 1
    total = 0
    for f in files:
        name, issues = check_file(f)
        total += len(issues)
        print(("✓ " if not issues else "⚠ ") + name + ("" if not issues else "  (%d)" % len(issues)))
        for i in issues:
            print("    - " + i)
    print("bpm_check: %d map(s), %d advisory issue(s)" % (len(files), total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
