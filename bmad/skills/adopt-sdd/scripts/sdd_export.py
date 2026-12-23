#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — export helper for `brownfield.publish: export`.

In export mode the BMAD workspace (<output>/) stays on this machine and is never
committed; what the team needs is written into the project's own locations and
formats. This script does the deterministic parts:

  python3 -I sdd_export.py setup                 # keep <output>/ and CLAUDE.local.md out of git
                                                 # (local .git/info/exclude, never .gitignore)
  python3 -I sdd_export.py docs                  # dry run: business-process maps + threat model → docs
  python3 -I sdd_export.py docs --apply          # write them (BMAD IDs replaced by readable text)
  python3 -I sdd_export.py leak-check [--all]    # staged changes (or all uncommitted with --all):
                                                 # fail on <output>/ files or BMAD IDs (CQ-/D-/R-/L-NNN)
  python3 -I sdd_export.py key CQ-012            # opaque marker for an exported block:
                                                 # <!-- sync:k1a2b3c4 --> (old <!-- bmad:k… --> still read)

Docs export (deterministic transform, nothing else in the repo is touched):
  <output>/business-processes/*.md → <export_docs_dir>/business-processes/
    (+ each BP's .bpmn rebuilt from the exported text, and bpmn-viewer.html)
  <output>/threat-model.md          → <export_docs_dir>/security/threat-model.md
  <output>/security/*.md (bmad:cybersec: security-review, compliance-matrix,
                                       abuse-cases) → <export_docs_dir>/security/
  - "## Claims" sections and inline [C-NNN] markers removed
  - CQ-NNN → «question title» (Status: choice) ; D-NNN → «decision title» ;
    R-NNN / L-NNN → «title» ; [Source: <BMAD-only file>…] citations removed
  - first line: <!-- generated:kXXXXXXXX — regenerate, do not edit by hand -->
Refuses unless config.yaml has brownfield.publish: export; refuses writes while a
bmad:night charter is open. Every applied change is appended to <output>/export-log.md.

PLANNING ONLY: writes planning documents; never touches code.
"""
import glob
import hashlib
import html
import os
import re
import subprocess
import sys
from datetime import datetime, timezone

# the BPMN builder of bmad:bpm (same plugin) rebuilds .bpmn diagrams for exported BP maps
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "bpm", "scripts"))
import bpmn_build  # noqa: E402

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
BMAD_ONLY = r"(decision-log|cq-log|advisory-log|lessons-learned|prd|addendum|architecture|tech-spec|project-context|project-brain|sdd-map|sprint-status|SPEC|epics)\.md|sprint-status\.yaml|handoff-manifest\.json"
ID_RE = re.compile(r"\b(?:(CQ|D|R|L)-(\d{3,})|INV-\d{1,3})\b")


def find_config():
    # set by the publish guard when the config lives in the main checkout of a git worktree
    env = os.environ.get("BMAD_CONFIG")
    if env and os.path.isfile(env):
        return env
    p = os.path.join(ROOT, "bmad-output", "config.yaml")
    if os.path.isfile(p):
        return p
    for c in sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            if "bmad_version:" in open(c, encoding="utf-8").read():
                return c
        except OSError:
            pass
    return None


def block(cfg, name):
    out, inside = {}, False
    for raw in open(cfg, encoding="utf-8"):
        line = raw.rstrip("\r\n")
        if re.match(r"^[^\s#]", line):
            inside = line.startswith(name + ":")
            continue
        if inside:
            m = re.match(r"^\s+([A-Za-z_]+):\s*(.*?)\s*(#.*)?$", line)
            if m:
                out[m.group(1)] = m.group(2).strip("\"'")
    return out


def out_rel(cfg):
    of = block(cfg, "paths").get("output_folder", "")
    if not of or "{{" in of:
        of = os.path.basename(os.path.dirname(cfg))
    return of.rstrip("/")


def key(bmad_id):
    return "k" + hashlib.sha1(bmad_id.encode()).hexdigest()[:8]


def git(*args):
    r = subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, text=True)
    return r.returncode, r.stdout


# ---------- titles of BMAD records (for readable replacement) ----------
def titles(out_dir):
    t = {}
    def scan(fname, pat, status_pat=None, choice_pat=None):
        p = os.path.join(out_dir, fname)
        if not os.path.isfile(p):
            return
        text = re.sub(r"<!--.*?-->", "", open(p, encoding="utf-8").read(), flags=re.S)
        cur = None
        for line in text.splitlines():
            m = re.match(pat, line)
            if m:
                cur = m.group(1)
                t[cur] = {"title": m.group(2).strip(), "status": "", "choice": ""}
                continue
            if cur and status_pat:
                s = re.match(status_pat, line)
                if s and not t[cur]["status"]:
                    t[cur]["status"] = s.group(1).strip()
            if cur and choice_pat:
                c = re.match(choice_pat, line)
                if c and not t[cur]["choice"]:
                    t[cur]["choice"] = c.group(1).strip()
    scan("cq-log.md", r"^##\s+(CQ-\d+):\s*(.+)$", r"^- \*\*Status:\*\*\s*(\w+)", r"^- \*\*Choice:\*\*\s*(.+)$")
    scan("decision-log.md", r"^###\s+(D-\d+)\s*·\s*[\d-]+\s*—\s*(.+)$")
    scan("advisory-log.md", r"^##\s+(R-\d+)\s*—\s*(.+)$", r"^- \*\*Status:\*\*\s*(\w+)")
    scan("lessons-learned.md", r"^#{2,4}\s+(L-\d+)\s*[—:·-]\s*(.+)$")
    return t


def readable(bmad_id, t):
    r = t.get(bmad_id)
    if not r:
        return "(internal reference)"
    s = "«%s»" % r["title"]
    if bmad_id.startswith("CQ-"):
        if r["status"] in ("Provisional", "Confirmed") and r["choice"]:
            s += " (%s: %s)" % ("provisional" if r["status"] == "Provisional" else "decided", r["choice"])
        elif r["status"] == "Open":
            s += " (open question)"
    return s


OUT_NAME = [""]  # output folder, set in main()


def transform(text, t, src_rel):
    text = re.sub(r"^##\s+Claims\b.*?(?=^##\s|\Z)", "", text, flags=re.S | re.M)
    text = re.sub(r"\s?\[C-\d+\]", "", text)
    text = re.sub(r"\[Source:\s*(?:%s)[^\]]*\]" % BMAD_ONLY, "", text)
    text = ID_RE.sub(lambda m: readable(m.group(0), t), text)
    # exported docs never reveal the planning tool: skill names and the workspace path go
    text = re.sub(r"`?/?bmad:[\w-]+`?", "planning", text)
    if OUT_NAME[0]:
        text = re.sub(r"(?:\./)?%s/" % re.escape(OUT_NAME[0]), "", text)
    header = "<!-- generated:%s — regenerate from the planning workspace, do not edit by hand -->\n" % key(src_rel)
    return header + text.rstrip() + "\n"


def main():
    a = sys.argv[1:]
    cmd = a[0] if a else ""
    if cmd == "key" and len(a) > 1:
        print("<!-- sync:%s -->" % key(a[1]))
        return 0
    cfg = find_config()
    if not cfg:
        print("No BMAD config.yaml found.", file=sys.stderr)
        return 1
    out = out_rel(cfg)
    OUT_NAME[0] = out
    out_dir = os.path.join(ROOT, out)
    bf = block(cfg, "brownfield")
    publish = bf.get("publish", "commit").lower()

    if cmd == "setup":
        rc, gd = git("rev-parse", "--git-dir")
        if rc != 0:
            print("Not a git repository — nothing to exclude.")
            return 0
        gd = gd.strip()
        excl = os.path.join(gd if os.path.isabs(gd) else os.path.join(ROOT, gd), "info", "exclude")
        os.makedirs(os.path.dirname(excl), exist_ok=True)
        cur = open(excl, encoding="utf-8").read() if os.path.isfile(excl) else ""
        want = ["/%s/" % out, "/CLAUDE.local.md"]
        add = [w for w in want if w not in cur.split("\n")]
        if add:
            with open(excl, "a", encoding="utf-8") as f:
                f.write(("\n" if cur and not cur.endswith("\n") else "") + "# BMAD planning workspace — local only (brownfield.publish: export)\n" + "\n".join(add) + "\n")
        print("local exclude: %s" % ", ".join(want) + (" (added)" if add else " (already present)"))
        rc, tracked = git("ls-files", "--", out)
        if tracked.strip():
            print("⚠ %d file(s) under %s/ are already committed. Untrack them yourself if you agree:\n    git rm -r --cached %s" % (len(tracked.split()), out, out))
        cm = os.path.join(ROOT, "CLAUDE.md")
        if os.path.isfile(cm) and re.search(r"bmad|%s" % re.escape(out), open(cm, encoding="utf-8").read(), re.I):
            print("⚠ CLAUDE.md mentions BMAD / %s. Move those lines to CLAUDE.local.md (local only)." % out)
        if publish != "export":
            print("note: config.yaml brownfield.publish is '%s' — set it to 'export'." % publish)
        return 0

    if cmd == "leak-check":
        problems = []
        rc, names = git("diff", "--cached", "--name-only")
        files = names.split()
        diffs = git("diff", "--cached", "-U0")[1]
        if "--all" in a:
            files += git("diff", "--name-only")[1].split()
            diffs += git("diff", "-U0")[1]
        for f in sorted(set(files)):
            if f == out or f.startswith(out + "/") or f == "CLAUDE.local.md":
                problems.append("planning workspace file staged: %s" % f)
        curfile = None
        for line in diffs.splitlines():
            if line.startswith("+++ "):
                curfile = line[6:] if line.startswith("+++ b/") else line[4:]
                continue
            if not line.startswith("+") or line.startswith("+++"):
                continue
            if curfile and (curfile.startswith(out + "/") or curfile == "CLAUDE.local.md"):
                continue
            body = re.sub(r"<!--.*?-->", "", line[1:])
            for m in ID_RE.finditer(body):
                problems.append("%s: BMAD id %s in an added line — use the SDD id or readable text" % (curfile, m.group(0)))
        if problems:
            print("leak-check: %d problem(s)" % len(problems))
            for p in problems[:40]:
                print("  - " + p)
            return 1
        print("leak-check: clean")
        return 0

    if cmd == "docs":
        if publish != "export":
            print("REFUSED: set brownfield.publish: export in config.yaml first.", file=sys.stderr)
            return 3
        apply = "--apply" in a
        if apply and os.path.exists(os.path.join(out_dir, "night", ".active")):
            print("REFUSED: a bmad:night charter is open — export waits for the morning.", file=sys.stderr)
            return 3
        docs = bf.get("export_docs_dir", "docs").strip("/") or "docs"
        pairs = []
        for f in sorted(glob.glob(os.path.join(out_dir, "business-processes", "*.md"))):
            pairs.append((f, os.path.join(docs, "business-processes", os.path.basename(f))))
        tm = os.path.join(out_dir, "threat-model.md")
        if os.path.isfile(tm):
            pairs.append((tm, os.path.join(docs, "security", "threat-model.md")))
        for name in ("security-review.md", "compliance-matrix.md", "abuse-cases.md"):
            f = os.path.join(out_dir, "security", name)
            if os.path.isfile(f):
                pairs.append((f, os.path.join(docs, "security", name)))
        if not pairs:
            print("Nothing to export (no business-processes/ maps, no threat-model.md, no security/ files).")
            return 0
        t = titles(out_dir)
        items, diagrams, texts = [], [], []
        for src, dst_rel in pairs:
            src_rel = os.path.relpath(src, ROOT)
            new = transform(open(src, encoding="utf-8").read(), t, src_rel)
            items.append((dst_rel, new))
            # LC / INT / index: their D2 (+ Mermaid fallback) blocks, from the exported text
            b = os.path.basename(src)
            if "business-processes" in dst_rel and (b == "index.md" or b.startswith(("LC-", "INT-"))):
                d = bpmn_build.text_diagram(os.path.basename(dst_rel), new)
                if d:
                    texts.append(d)
            # BP maps: the BPMN diagram is rebuilt from the exported (cleaned) text
            if os.path.basename(src).startswith("BP-") and "## BPMN model" in new:
                try:
                    xml, _ = bpmn_build.build_xml(new, declaration=False)
                except ValueError as e:
                    print("  ! %s: BPMN model has errors — .bpmn not exported (%s)" % (dst_rel, str(e)[:120]))
                    continue
                b_rel = dst_rel[:-3] + ".bpmn"
                items.append((b_rel, "<!-- generated:%s -->\n%s" % (key(src_rel[:-3] + ".bpmn"), xml)))
                diagrams.append((os.path.basename(b_rel), xml))
        if diagrams or texts:
            named = []
            for f, x in diagrams:
                m = re.search(r'<bpmn:participant id="Pool_[^"]*" name="([^"]*)"', x)
                named.append((f, html.unescape(m.group(1)) if m else f, x))
            items.append((os.path.join(docs, "business-processes", "bpmn-viewer.html"),
                          "<!-- generated:%s -->\n%s" % (key("business-processes/bpmn-viewer.html"),
                                                          bpmn_build.viewer_html(named + texts))))
        changes = []
        for dst_rel, new in items:
            dst = os.path.join(ROOT, dst_rel)
            old = open(dst, encoding="utf-8").read() if os.path.isfile(dst) else None
            if old is not None and not old.startswith("<!-- generated:"):
                print("  ! %s exists and was not generated — not overwritten (rename or remove it first)" % dst_rel)
                continue
            if old == new:
                continue
            left = [i for i, ln in enumerate(new.splitlines(), 1) if re.search(r"bmad", ln, re.I)]
            if left:
                print("  ! %s still mentions BMAD on line(s) %s — reword the source; not written" % (dst_rel, ", ".join(map(str, left[:8]))))
                continue
            changes.append((dst_rel, dst, new, "new" if old is None else "update"))
        print("Docs export — %s → %s/  (%s)" % (out, docs, "APPLY" if apply else "dry run"))
        for dst_rel, _, new, kind in changes:
            print("  %-6s %s" % (kind, dst_rel))
        if not changes:
            print("  ✓ docs already up to date")
            return 0
        if not apply:
            print("  (dry run — re-run with --apply to write)")
            return 0
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(os.path.join(out_dir, "export-log.md"), "a", encoding="utf-8") as log:
            for dst_rel, dst, new, kind in changes:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "w", encoding="utf-8") as fh:
                    fh.write(new)
                log.write("- %s · docs · %s · %s\n" % (stamp, kind, dst_rel))
        print("  wrote %d file(s); logged to %s/export-log.md" % (len(changes), out))
        return 0

    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
