#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — map nightly-CI failures to waves and stories (READ-ONLY).

  python3 -I test-signal-map.py --paths tests/auth/role.test.ts src/auth/role.ts \
      [--branch integration/next] [--waves <output>/waves.json] [--stories <output>/stories]

Give it the files named by failing tests (test files and source files from stack traces,
as read from `gh run view --log-failed`). For each path it reports:
  - stories whose Owned File/Module Scope covers the path (and their wave),
  - whether the path is in a wave's conflict zone,
  - the latest commits on the integration branch that touched it (merge commits are
    "merge story X.Y (wave N)" by plan convention), via read-only `git log`.
The skill turns this into investigations and draft fix stories. Never runs tests or git writes.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def norm(p):
    return p.strip().strip("`").lstrip("./").rstrip("/")


def covers(scope, path):
    s, p = norm(scope), norm(path)
    return p == s or p.startswith(s + "/") or (s.endswith("**") and p.startswith(s[:-2].rstrip("/")))


def scopes(stories_dir):
    out = {}
    for f in sorted(glob.glob(os.path.join(stories_dir, "*.story.md"))):
        m = re.match(r"^(\d+\.\d+)\.", os.path.basename(f))
        if not m:
            continue
        sc, inside = [], False
        for line in open(f, encoding="utf-8"):
            if re.match(r"^#{1,6}\s", line):
                inside = "owned file" in line.lower() or "module scope" in line.lower()
                continue
            if inside:
                t = re.match(r"^\s*[-*]\s+`?([^`\s]+)`?", line)
                if t and "{{" not in t.group(1) and not t.group(1).lower().startswith("none"):
                    sc.append(t.group(1))
        out[m.group(1)] = sc
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", nargs="+", required=True)
    ap.add_argument("--branch", default="integration/next")
    ap.add_argument("--waves", default=None)
    ap.add_argument("--stories", default=None)
    a = ap.parse_args()
    out_dir = None
    for c in [os.path.join(ROOT, "bmad-output")] + glob.glob(os.path.join(ROOT, "*")):
        if os.path.isfile(os.path.join(c, "config.yaml")):
            out_dir = c
            break
    stories_dir = a.stories or (os.path.join(out_dir, "stories") if out_dir else "stories")
    waves_path = a.waves or (os.path.join(out_dir, "waves.json") if out_dir else "waves.json")
    sc = scopes(stories_dir)
    wave_of, zones = {}, {}
    if os.path.isfile(waves_path):
        w = json.load(open(waves_path, encoding="utf-8"))
        for wv in w.get("waves", []):
            for s in wv.get("stories", []):
                wave_of[s["id"]] = wv["wave"]
            cz = wv.get("conflict_zone", {})
            zones[wv["wave"]] = cz.get("paths", []) + cz.get("modules", [])
    has_branch = subprocess.run(["git", "-C", ROOT, "rev-parse", "--verify", "--quiet", a.branch],
                                capture_output=True).returncode == 0
    print("# Test signal map — branch %s%s" % (a.branch, "" if has_branch else " (branch not found locally: commits skipped)"))
    for p in a.paths:
        hits = [sid for sid, s in sc.items() if any(covers(x, p) for x in s)]
        zone = [str(n) for n, z in zones.items() if any(covers(x, p) for x in z)]
        print("\n## %s" % norm(p))
        print("- stories: %s" % (", ".join("%s (wave %s)" % (h, wave_of.get(h, "?")) for h in hits) or "none (path outside every Owned Scope ⚠)"))
        print("- conflict zone of wave: %s" % (", ".join(zone) or "no"))
        if has_branch:
            r = subprocess.run(["git", "-C", ROOT, "log", "--format=%h %s", "-n", "4", a.branch, "--", norm(p)],
                               capture_output=True, text=True)
            lines = [l for l in r.stdout.splitlines() if l.strip()]
            print("- recent commits: %s" % ("; ".join(lines) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
