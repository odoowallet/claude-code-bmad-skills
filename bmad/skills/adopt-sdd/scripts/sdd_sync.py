#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — SDD adoption helper (coverage + status write-back).

Usage (run from the project root, or set CLAUDE_PROJECT_DIR):
  python3 -I sdd_sync.py coverage            # what in the SDD docs is not mapped yet
  python3 -I sdd_sync.py sync                # dry run: SDD status markers that differ
  python3 -I sdd_sync.py sync --apply        # write the BMAD story status back to SDD
  python3 -I sdd_sync.py sync --count        # print only the number of drifted items
  python3 -I sdd_sync.py sync --apply --final-pr-passed
                                             # after the final PR passed: done → done in the SDD

With testing.full_suite: final-pr (config.yaml), a story that is `done` is written to the
SDD as `review` (checkbox stays [ ]) until --final-pr-passed: nothing looks finished in
the SDD before the full suite and the project's required checks have passed.

Reads <output>/sdd-map.md (see templates/sdd-map.template.md):
  ## Status vocabulary   | BMAD status | SDD word |
  ## Items               | SDD item | Kind | Locator | BMAD target | Status style |

Write-back rules (the ONLY edits this script ever makes to SDD files):
  - Only rows of Kind `task` whose BMAD target names a story (e.g. `Story 2.3` / `2.3`).
  - Only when config.yaml has brownfield.legacy_docs_mode: adopt AND sdd_writeback: true.
  - `checkbox`    : the single line containing Locator gets `[x]` when the story is done,
                    `[ ]` otherwise. Nothing else on the line changes.
  - `status-line` : the first `Status: ...` line in the Locator's block (up to the next
                    heading) gets the SDD word mapped from the story status.
  - Locator found zero or several times → reported, never guessed.
  - Files must be inside the project root and listed in the map.
  - Refuses --apply while a bmad:night charter is open.
Every applied change is appended to <output>/sdd-sync.log.

PLANNING ONLY: edits status markers in planning documents; never touches code.
"""
import glob
import os
import re
import sys
from datetime import datetime, timezone

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def find_config():
    p = os.path.join(ROOT, "bmad-output", "config.yaml")
    if os.path.isfile(p):
        return p
    for c in sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            with open(c, encoding="utf-8") as f:
                if any(l.startswith("bmad_version:") for l in f):
                    return c
        except OSError:
            pass
    return None


def read_block(cfg, block):
    """key -> value or list, for the top-level `block:` of a simple YAML file."""
    out, inside, key = {}, False, None
    with open(cfg, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if re.match(r"^[^\s#]", line):
                inside = line.startswith(block + ":")
                continue
            if not inside:
                continue
            line = re.sub(r"(^|\s)#.*$", "", line)
            m = re.match(r"^\s*-\s+(.*)$", line)
            if m and key:
                out.setdefault(key, [])
                if isinstance(out[key], list):
                    out[key].append(m.group(1).strip().strip("\"'"))
                continue
            m = re.match(r"^\s+([A-Za-z_]+):\s*(.*)$", line)
            if m:
                key, v = m.group(1), m.group(2).strip()
                if v.startswith("[") and v.endswith("]"):
                    out[key] = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
                elif v:
                    out[key] = v.strip("\"'")
                else:
                    out[key] = []
    return out


def output_folder(cfg):
    paths = read_block(cfg, "paths")
    of = paths.get("output_folder") if isinstance(paths.get("output_folder"), str) else ""
    if not of or "{{" in of:
        of = os.path.basename(os.path.dirname(cfg))
    return of.rstrip("/")


def cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def strip_code(s):
    return s.strip().strip("`").strip()


def read_map(path):
    vocab, items, section = {}, [], None
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    for line in text.splitlines():
        h = re.match(r"^##\s+(.*)$", line)
        if h:
            t = h.group(1).lower()
            section = "vocab" if "vocabulary" in t else "items" if "items" in t else None
            continue
        if not line.strip().startswith("|") or re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            continue
        c = cells(line)
        if section == "vocab" and len(c) >= 2 and c[0].lower() not in ("bmad status", ""):
            vocab[c[0].strip("`").lower()] = c[1].strip("`")
        elif section == "items" and len(c) >= 5 and c[0].lower() not in ("sdd item", ""):
            if strip_code(c[0]).startswith(("{{", "_(")):
                continue
            items.append({
                "item": strip_code(c[0]), "kind": c[1].lower(), "locator": strip_code(c[2]),
                "target": c[3], "style": c[4].lower().strip("`"),
            })
    return vocab, items


def safe_path(rel):
    p = os.path.realpath(os.path.join(ROOT, rel))
    if p != ROOT and not p.startswith(ROOT + os.sep):
        return None
    return p


def story_status(out_dir, target):
    m = re.search(r"\b(\d+\.\d+)\b", target)
    if not m:
        return None, None
    sid = m.group(1)
    for d in (os.path.join(out_dir, "stories"), os.path.join(out_dir, "implementation", "stories"), out_dir):
        for f in sorted(glob.glob(os.path.join(d, sid + ".*.story.md"))):
            with open(f, encoding="utf-8") as fh:
                for l in fh:
                    s = re.match(r"^\*\*Status:\*\*\s*([a-z-]+)", l.strip(), re.I)
                    if s:
                        return sid, s.group(1).lower()
            return sid, None
    return sid, None


STATUS_RE = re.compile(r"^(\s*[-*]?\s*\**\s*status\s*\**\s*:\s*\**\s*)([^*|]+?)(\s*\**\s*)$", re.I)


def plan_change(lines, locator, style, bmad_status, vocab):
    """Return (index, new_line, old_line) or (None, reason, None)."""
    hits = [i for i, l in enumerate(lines) if locator and locator in l]
    if len(hits) == 0:
        return None, "locator not found", None
    if len(hits) > 1:
        return None, "locator found %d times (make it unique)" % len(hits), None
    i = hits[0]
    if style == "checkbox":
        l = lines[i]
        m = re.search(r"\[( |x|X)\]", l)
        if not m:
            return None, "no [ ] / [x] checkbox on the locator line", None
        want = "x" if bmad_status == "done" else " "
        cur = "x" if m.group(1) in "xX" else " "
        if cur == want:
            return i, None, None
        return i, l[:m.start()] + "[" + want + "]" + l[m.end():], l
    if style == "status-line":
        word = vocab.get(bmad_status)
        if not word:
            return None, "no SDD word for status '%s' in the vocabulary table" % bmad_status, None
        level = None
        hm = re.match(r"^(#+)\s", lines[i])
        if hm:
            level = len(hm.group(1))
        j = i if not hm else i + 1
        while j < len(lines):
            nh = re.match(r"^(#+)\s", lines[j])
            if nh and j != i and (level is None or len(nh.group(1)) <= level):
                break
            sm = STATUS_RE.match(lines[j])
            if sm:
                if sm.group(2).strip().lower() == word.lower():
                    return j, None, None
                return j, sm.group(1) + word + sm.group(3), lines[j]
            j += 1
        return None, "no 'Status:' line in the locator's block", None
    return None, "status style '%s' does not write back" % style, None


def main():
    args = sys.argv[1:]
    cmd = args[0] if args else ""
    if cmd not in ("coverage", "sync"):
        print(__doc__)
        return 1
    cfg = find_config()
    if not cfg:
        print("No BMAD config.yaml found — run bmad:init first.", file=sys.stderr)
        return 1
    out_rel = output_folder(cfg)
    out_dir = os.path.join(ROOT, out_rel)
    bf = read_block(cfg, "brownfield")
    map_path = os.path.join(out_dir, "sdd-map.md")
    if not os.path.isfile(map_path):
        print("No %s/sdd-map.md — run bmad:adopt-sdd (Adopt) first." % out_rel, file=sys.stderr)
        return 1
    vocab, items = read_map(map_path)

    if cmd == "coverage":
        globs = bf.get("legacy_docs") or []
        if isinstance(globs, str):
            globs = [globs]
        sdd_files = set()
        for g in globs:
            g = g.rstrip("/")
            pats = [g] if any(ch in g for ch in "*?[") else [g, g + "/**/*"]
            for pat in pats:
                for f in glob.glob(os.path.join(ROOT, pat), recursive=True):
                    if os.path.isfile(f) and f.lower().endswith((".md", ".markdown", ".txt", ".yaml", ".yml")):
                        sdd_files.add(os.path.relpath(f, ROOT))
        mapped = {it["item"].split("#")[0] for it in items}
        print("SDD coverage — %s/sdd-map.md" % out_rel)
        unmapped = sorted(f for f in sdd_files if f not in mapped)
        print("  SDD files found: %d · mapped: %d · unmapped: %d" % (len(sdd_files), len(sdd_files) - len(unmapped), len(unmapped)))
        for f in unmapped[:50]:
            print("    - unmapped file: %s" % f)
        # checkbox task lines not mapped to any locator
        for f in sorted(mapped):
            p = safe_path(f)
            if not p or not os.path.isfile(p):
                print("    - map lists a missing file: %s" % f)
                continue
            locs = [it["locator"] for it in items if it["item"].split("#")[0] == f and it["locator"] not in ("", "—", "-")]
            with open(p, encoding="utf-8") as fh:
                boxes = [l.strip() for l in fh if re.match(r"^\s*[-*]\s+\[( |x|X)\]", l)]
            loose = [b for b in boxes if not any(loc in b for loc in locs)]
            if boxes and loose and any(it["kind"] == "task" for it in items if it["item"].split("#")[0] == f):
                print("    - %s: %d task line(s) not mapped, e.g. %s" % (f, len(loose), loose[0][:90]))
        # targets that do not exist
        prd = os.path.join(out_dir, "prd.md")
        prd_text = open(prd, encoding="utf-8").read() if os.path.isfile(prd) else ""
        for it in items:
            for fr in re.findall(r"\b(N?FR-\d+)\b", it["target"]):
                if prd_text and fr not in prd_text:
                    print("    - %s → %s not found in prd.md" % (it["item"], fr))
            if it["kind"] == "task" and re.search(r"\b\d+\.\d+\b", it["target"]):
                sid, st = story_status(out_dir, it["target"])
                if st is None:
                    print("    - %s → story %s has no story file (or no Status line)" % (it["item"], sid))
        return 0

    # sync
    apply = "--apply" in args
    count_only = "--count" in args
    testing = read_block(cfg, "testing")
    hold_done = str(testing.get("full_suite", "final-pr")).lower() == "final-pr" and "--final-pr-passed" not in args
    mode = str(bf.get("legacy_docs_mode", "protect")).lower()
    wb = str(bf.get("sdd_writeback", "false")).lower() in ("true", "yes")
    if apply and not (mode == "adopt" and wb):
        print("REFUSED: write-back needs brownfield.legacy_docs_mode: adopt and sdd_writeback: true in config.yaml.", file=sys.stderr)
        return 3
    if apply and os.path.exists(os.path.join(out_dir, "night", ".active")):
        print("REFUSED: a bmad:night charter is open — SDD write-back waits for the morning.", file=sys.stderr)
        return 3

    changes, problems = [], []
    by_file = {}
    for it in items:
        if it["kind"] != "task" or it["style"] not in ("checkbox", "status-line"):
            continue
        sid, st = story_status(out_dir, it["target"])
        if not sid:
            continue
        if not st:
            problems.append("%s → story %s: no story file / Status line" % (it["item"], sid))
            continue
        if st == "done" and hold_done:
            st = "review"   # final-pr policy: not "done" in the SDD until the final PR passed
        rel = it["item"].split("#")[0]
        p = safe_path(rel)
        if not p or not os.path.isfile(p):
            problems.append("%s: file missing or outside the project" % rel)
            continue
        if p not in by_file:
            with open(p, encoding="utf-8") as fh:
                by_file[p] = fh.read().split("\n")
        idx, new, old = plan_change(by_file[p], it["locator"], it["style"], st, vocab)
        if idx is None:
            problems.append("%s [%s] → %s: %s" % (rel, it["locator"], sid, new))
        elif new is not None:
            by_file[p][idx] = new
            changes.append((rel, idx + 1, old.strip(), new.strip(), sid, st))

    if count_only:
        print(len(changes))
        return 0
    print("SDD status sync — %s (%s)" % ("APPLY" if apply else "dry run", out_rel + "/sdd-map.md"))
    for rel, ln, old, new, sid, st in changes:
        print("  %s:%d  story %s is %s\n      - %s\n      + %s" % (rel, ln, sid, st, old, new))
    for pr in problems:
        print("  ! %s" % pr)
    if not changes:
        print("  ✓ SDD status markers already match the BMAD stories")
    if apply and changes:
        touched = {os.path.realpath(os.path.join(ROOT, c[0])) for c in changes}
        for p in touched:
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("\n".join(by_file[p]))
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(os.path.join(out_dir, "sdd-sync.log"), "a", encoding="utf-8") as log:
            for rel, ln, old, new, sid, st in changes:
                log.write("%s\t%s:%d\tstory %s=%s\t%s\t->\t%s\n" % (stamp, rel, ln, sid, st, old, new))
        print("  applied %d change(s); logged to %s/sdd-sync.log" % (len(changes), out_rel))
    elif changes:
        print("  (dry run — re-run with --apply to write)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
