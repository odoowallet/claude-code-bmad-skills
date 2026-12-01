#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — parallel hotspot check (bmad:parallel-plan). Read-only.

Finds the shared files that force stories to run one after another, and how much
parallelism a small "decouple" foundation story would win back.

Usage (from the project root):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" hotspot-check.py <stories-dir> [--min 3] [--epic N] [--max-parallel 0] [--summary]
      --summary prints one line "HOTSPOTS=<n> SAVES=<waves>" (used by bmad:help)

A HOTSPOT is a path listed in the Owned File/Module Scope of >= --min stories
(default: config parallel.hotspot_min, else 3). For each hotspot it reports the stories
it serialises and a decoupling pattern that fits the file kind (append-only list, route /
DI registry, i18n bundle, barrel index, dependency manifest, shared fixture…).
It then simulates waves (Blocked by edges + file conflicts, level by level, like
plan-parallel-waves.py): now, versus after one foundation story removes the hotspots
(every story then also depends on it). Exit 0 = no hotspot, 1 = hotspots found.
It reads story files only.
"""
import glob
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
SKIP_STATUS = {"split", "done", "cancelled", "canceled", "dropped", "superseded"}

PATTERNS = [
    (r"(testdata|fixtures?)/.*\.(txt|csv|json|ya?ml)$|_list\.(txt|json)$|routes?\.(txt|json)$",
     "append-only list",
     "split it into one file per story / route group in a folder (e.g. testdata/write_routes/<group>.txt) and "
     "make the reader load the whole folder; each story then owns its own file"),
    (r"(^|/)(main|app|server|index|bootstrap|routes?|router|urls|wire|module|container|providers?)\.(go|ts|tsx|js|py|rb|java|kt|cs|php)$",
     "registration / wiring entry point",
     "move registrations into one file per group (e.g. routes_money.go, routes_kyc.go) that registers itself, "
     "or wire the shared hook / middleware once in the foundation story; later stories touch only their group file"),
    (r"(locales?|i18n|lang|messages)/",
     "translation bundle",
     "split the bundle per namespace / feature (one JSON per screen group) so each story adds its own file"),
    (r"(^|/)index\.(ts|tsx|js)$|__init__\.py$",
     "barrel / package index",
     "import modules directly instead of re-exporting through the barrel, or add all exports in the foundation story"),
    (r"(^|/)(package\.json|pnpm-lock\.yaml|package-lock\.json|yarn\.lock|go\.mod|go\.sum|pixi\.toml|pyproject\.toml|Cargo\.toml)$",
     "dependency manifest",
     "add every needed dependency in the foundation story; feature stories do not touch the manifest"),
    (r"(^|/)(schema\.prisma|schema\.graphql|openapi\.ya?ml|swagger\.json)$",
     "shared schema",
     "split the schema by domain file if the tool supports it, or land all schema changes in the foundation story"),
    (r"(^|/)(config|settings)\.|\.env",
     "shared configuration",
     "give each feature its own config section file, or add all keys in the foundation story"),
]


COLLISION = re.compile(r"shared\s+(file|files|testdata|`|scope|module|path)|collision|same file|merge conflict|conflict", re.I)
REAL = re.compile(r"\b(reads?|uses?|needs?|calls?|produces?|creates?|schema|api|table|column|endpoint|contract|decision)\b", re.I)


def kind_of(path):
    for rx, kind, fix in PATTERNS:
        if re.search(rx, path, re.I):
            return kind, fix
    return "shared module", ("extract the part each story changes into its own file, or make this change once in "
                             "the foundation story so later stories only call it")


def cfg_min():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            m = re.search(r"^\s+hotspot_min:\s*(\d+)", open(c, encoding="utf-8").read(), re.M)
            if m:
                return int(m.group(1))
        except OSError:
            pass
    return 3


def section(text, title):
    m = re.search(r"^##\s+" + title + r"[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S) if m else ""


def load(d, epic):
    stories = {}
    for p in sorted(glob.glob(os.path.join(d, "*.story.md"))):
        t = open(p, encoding="utf-8", errors="replace").read()
        sid = ".".join(os.path.basename(p).split(".")[:2])
        if epic and not sid.startswith(epic + "."):
            continue
        st = re.search(r"^\*\*Status:\*\*\s*([\w-]+)", t, re.M)
        if st and st.group(1).lower() in SKIP_STATUS:
            continue
        scope = set()
        for ln in section(t, r"Owned File/Module Scope").splitlines():
            m = re.match(r"^\s*[-*]\s+(?:Shared/contended[^:]*:\s*)?`?([^`\s]+)`?", ln)
            if m and not m.group(1).startswith("{{"):
                scope.add(m.group(1).rstrip("/"))
        deps, coll = set(), set()
        dm = section(t, r"Dependency Maps")
        for ln in dm.splitlines():
            if re.search(r"Blocked[- ]by", ln, re.I):
                ids = set(re.findall(r"\b(\d+\.\d+[a-z]?)\b", ln))
                # an edge whose only reason is a shared file is a collision, not a dependency
                if COLLISION.search(ln) and not REAL.search(ln):
                    coll |= ids
                else:
                    deps |= ids
        stories[sid] = {"scope": scope, "deps": (deps | coll) - {sid}, "coll": coll - {sid}}
    return stories


def key(sid):
    a, b = sid.split(".", 1)
    m = re.match(r"(\d+)([a-z]*)", b)
    return (int(a), int(m.group(1)) if m else 0, m.group(2) if m else b)


def waves(stories, ignore=frozenset(), extra_dep=None, cap=0):
    rem = set(stories)
    done, out = set(), []
    while rem:
        ready = sorted([s for s in rem if (stories[s]["deps"] & set(stories)) <= done
                        and (extra_dep is None or s == extra_dep or extra_dep in done)], key=key)
        wave, used = [], set()
        for s in ready:
            if cap and len(wave) >= cap:
                break
            files = stories[s]["scope"] - ignore
            if files & used:
                continue
            wave.append(s)
            used |= files
        if not wave:
            out.append(sorted(rem, key=key))  # cycle or unresolved: dump the rest
            break
        out.append(wave)
        done |= set(wave)
        rem -= set(wave)
    return out


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if a else 2
    d = a[0] if os.path.isabs(a[0]) else os.path.join(ROOT, a[0])
    mn = int(a[a.index("--min") + 1]) if "--min" in a else cfg_min()
    epic = a[a.index("--epic") + 1] if "--epic" in a else None
    cap = int(a[a.index("--max-parallel") + 1]) if "--max-parallel" in a else 0
    summary = "--summary" in a
    if summary:
        import io
        real, sys.stdout = sys.stdout, io.StringIO()
    try:
        rc, hot_n, saves = run(d, mn, epic, cap)
    finally:
        if summary:
            sys.stdout = real
    if summary:
        print(f"HOTSPOTS={hot_n} SAVES={saves}")
        return 0
    return rc


def run(d, mn, epic, cap):
    stories = load(d, epic)
    if not stories:
        print("hotspot-check: no open stories found")
        return 0, 0, 0
    owners = defaultdict(list)
    for s, v in stories.items():
        for f in v["scope"]:
            owners[f].append(s)
    hot = {f: sorted(ss, key=key) for f, ss in owners.items() if len(ss) >= mn}
    now = waves(stories, cap=cap)
    print(f"hotspot-check — {len(stories)} open stor{'y' if len(stories) == 1 else 'ies'}"
          f"{' in epic ' + epic if epic else ''}; hotspot = a path in >= {mn} stories' Owned Scope")
    print(f"now: {len(now)} wave(s), widest {max(len(w) for w in now)} — " + " | ".join(",".join(w) for w in now))
    if not hot:
        print("no hotspot — the waves are limited by dependencies, not by shared files")
        return 0, 0, 0
    print(f"\n{len(hot)} hotspot(s):")
    for f, ss in sorted(hot.items(), key=lambda x: -len(x[1])):
        kind, fix = kind_of(f)
        print(f"- `{f}` ({kind}) — in {len(ss)} stories: {', '.join(ss)}")
        print(f"    decouple: {fix}")
    fid = "F.0"
    colls = [(s, d) for s, v in stories.items() for d in sorted(v["coll"], key=key)]
    if colls:
        print(f"\n{len(colls)} 'Blocked by' edge(s) name only a shared file — a collision, not a dependency "
              "(nothing is produced and read). They serialise stories; once the files are decoupled, drop them:")
        print("  " + ", ".join(f"{s} ← {d}" for s, d in colls))
    fake = {s: {"scope": set(v["scope"]), "deps": set(v["deps"]) - v["coll"]} for s, v in stories.items()}
    touched = sorted({s for ss in hot.values() for s in ss}, key=key)
    fake[fid] = {"scope": set(hot), "deps": set()}
    for s in touched:
        fake[s]["deps"].add(fid)
    def k2(x):
        return (-1, 0, "") if x == fid else key(x)
    after = []
    rem, done = set(fake), set()
    while rem:
        ready = sorted([s for s in rem if (fake[s]["deps"] & set(fake)) <= done], key=k2)
        wave, used = [], set()
        for s in ready:
            if cap and len(wave) >= cap:
                break
            files = fake[s]["scope"] - (set(hot) if s != fid else set())
            if files & used:
                continue
            wave.append(s)
            used |= files
        if not wave:
            after.append(sorted(rem, key=k2))
            break
        after.append(wave)
        done |= set(wave)
        rem -= set(wave)
    print(f"\nafter one foundation story ({fid}: decouple the hotspots, then the {len(touched)} stories that use them "
          f"depend on it): {len(after)} wave(s), widest {max(len(w) for w in after)} — "
          + " | ".join(",".join(w) for w in after))
    gain = len(now) - len(after)
    print(f"→ {'saves ' + str(gain) + ' wave(s)' if gain > 0 else 'no wave saved'}; widest wave "
          f"{max(len(w) for w in now)} → {max(len(w) for w in after)}. Recommend the foundation story to the user "
          "(it is small, runs alone, and owns the hotspots); never serialise silently.")
    return 1, len(hot), max(gain, 0)


if __name__ == "__main__":
    sys.exit(main())
