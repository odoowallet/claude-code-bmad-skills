#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — story size check (read-only, advisory).

A story must fit ONE dev agent session (~one dev-day). A story that is too big makes the
dev agent read and change too much, and its context grows past a few hundred thousand
tokens. This flags stories to split.

Usage (from the project root):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/story_size_check.py" <stories-dir-or-files…>

Signals (limits from config.yaml delivery.story_limits, defaults in brackets):
  endpoints  distinct HTTP routes named in the story, or "N routes / endpoints / handlers /
             screens / pages / jobs" claims                                  [max_endpoints: 8]
  scope      paths in ## Owned File/Module Scope                             [max_owned_paths: 10]
  acs        numbered Acceptance Criteria                                    [max_acs: 7]
  words      story length; the story is compiled to ~8K tokens               [max_words: 4000]
Exit 0 = all within limits, 1 = at least one story to split, 2 = nothing found.
It reads files only.
"""
import glob
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
DEFAULTS = {"max_endpoints": 8, "max_owned_paths": 10, "max_acs": 7, "max_words": 4000}
ROUTE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+`?(/[A-Za-z0-9_/:{}.\-]+)")
CLAIM = re.compile(r"\b(\d{1,3})\s+(?:\w+\s+)?(routes?|endpoints?|handlers?|screens?|pages?|jobs?|APIs?)\b", re.I)


def limits():
    lim = dict(DEFAULTS)
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        if not os.path.isfile(c):
            continue
        t = open(c, encoding="utf-8", errors="replace").read()
        for k in lim:
            m = re.search(r"^\s+" + k + r":\s*(\d+)", t, re.M)
            if m:
                lim[k] = int(m.group(1))
        break
    return lim


def section(text, title):
    m = re.search(r"^##\s+" + title + r"[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return m.group(1) if m else ""


def check(path, lim):
    t = open(path, encoding="utf-8", errors="replace").read()
    body = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    routes = {(m.group(1), m.group(2).rstrip(".`")) for m in ROUTE.finditer(body)}
    claims = [int(m.group(1)) for m in CLAIM.finditer(body.split("## Dependency Maps")[0])]
    endpoints = max([len(routes)] + claims)
    scope = [ln for ln in section(body, r"Owned File/Module Scope").splitlines()
             if re.match(r"^\s*[-*]\s+`?[\w./{}*-]", ln) and not re.match(r"^\s*[-*]\s+Shared/contended", ln)]
    acs = [ln for ln in section(body, r"Acceptance Criteria").splitlines() if re.match(r"^\s*\d+[.)]\s", ln)]
    words = len(body.split())
    hits = []
    if endpoints > lim["max_endpoints"]:
        hits.append(f"{endpoints} endpoints/routes (max {lim['max_endpoints']}) — split by route group / handler package")
    if len(scope) > lim["max_owned_paths"]:
        hits.append(f"{len(scope)} owned paths (max {lim['max_owned_paths']}) — split by module")
    if len(acs) > lim["max_acs"]:
        hits.append(f"{len(acs)} ACs (max {lim['max_acs']}) — split by capability")
    if words > lim["max_words"]:
        hits.append(f"{words} words (max {lim['max_words']}) — Dev Notes cannot stay ~8K tokens")
    return endpoints, len(scope), len(acs), words, hits


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if args else 2
    files = []
    for a in args:
        p = a if os.path.isabs(a) else os.path.join(ROOT, a)
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.story.md")))
        elif os.path.isfile(p):
            files.append(p)
    if not files:
        print("story-size-check: no *.story.md found")
        return 2
    lim = limits()
    bad = 0
    print(f"story-size-check — {len(files)} stor{'y' if len(files) == 1 else 'ies'} "
          f"(limits: endpoints {lim['max_endpoints']}, owned paths {lim['max_owned_paths']}, "
          f"ACs {lim['max_acs']}, words {lim['max_words']})")
    for f in files:
        head = open(f, encoding="utf-8", errors="replace").read(4000)
        st = re.search(r"\*\*Status:\*\*\s*([\w-]+)|^status:\s*([\w-]+)", head, re.M | re.I)
        st = (st.group(1) or st.group(2)).lower() if st else ""
        if st in ("split", "done", "cancelled", "canceled", "dropped"):
            continue  # a split parent or finished story is not handed to a dev agent
        e, s, a, w, hits = check(f, lim)
        name = os.path.basename(f)
        if hits:
            bad += 1
            print(f"  SPLIT {name}  (endpoints {e} · paths {s} · ACs {a} · words {w})")
            for h in hits:
                print(f"        - {h}")
    if not bad:
        print("  all within limits")
    else:
        print(f"{bad} stor{'y' if bad == 1 else 'ies'} too big for one dev session — split before ready-for-dev "
              "(bmad:epics-and-stories Update, or bmad:correct-course once handed off)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
