#!/usr/bin/env python3
"""
plan-parallel-waves.py  -  BMAD Parallel Plan

Consume the dependency DAG from build-dependency-graph.py and topologically sort it
into conflict-free, dependency-satisfied WAVES, each capped at --max-parallel.

Algorithm (level-by-level, deterministic):
  remaining = eligible nodes
  while remaining:
    ready  = nodes whose every directed prerequisite is already scheduled
    sort ready by ascending story id
    wave   = []
    for s in ready:
      stop at max_parallel
      skip s if it has an undirected conflict (file/semantic) with anyone in wave
    if wave empty while nodes remain -> dependency cycle (error)
    schedule wave, remove from remaining

Output waves.json:
  { max_parallel, test_policy, waves: [ { wave, stories:[{id,slug,branch,scope}],
                             integration_branch, merge_order, conflict_zone } ], deferred }

Test policy (--full-suite):
  final-pr (default) : every wave merges into ONE integration branch (--integration-branch,
                       default integration/next); after each wave merge only the
                       conflict_zone is tested; the full suite + project-required checks run
                       once, on the final PR integration branch -> main.
  per-wave           : legacy behaviour, integration/wave-N -> main after every wave.
E2E policy (--e2e-scope / --e2e-when / --e2e-full-on, config testing.e2e):
  scope   affected (default) : only the specs / routes stories list under Testing > E2E affected
          epic               : those plus every spec in the same folders (the whole feature flow)
          full               : the project's whole E2E suite
  when    end-of-epic (default): once, after the batch's last wave merged, before the final PR
          per-wave           : after each wave merge, that wave's list only
          final-pr           : only inside the final PR run
  full_on final-pr (default) | nightly | never : where the whole E2E suite runs
waves[].e2e and test_policy.e2e carry the lists; the dev tool runs them.
conflict_zone of wave N = what wave N shares with stories merged in EARLIER waves:
  paths   : overlapping Owned-Scope paths (file conflicts that forced separate waves)
  modules : shared / cross-cutting modules both touch (semantic conflicts)
  pairs   : the story pairs behind them
Wave 1 has no earlier wave: merge-clean check only.

PLANS ONLY. Read-only. Does not create worktrees, branches, or run git.

Usage:
  plan-parallel-waves.py --graph dependency-graph.json [--max-parallel 3] \
      --out waves.json
"""

import argparse
import json
import sys
from pathlib import Path


def id_key(sid):
    """Sort key: numeric (epic, story) when possible, else string."""
    try:
        e, s = sid.split(".", 1)
        return (0, int(e), int(s))
    except Exception:
        return (1, 0, sid)


def slugify(sid, slug):
    return f"story/{sid}-{slug}" if slug else f"story/{sid}"


def e2e_list(items, scope):
    """Deduplicated E2E targets for `scope`: affected = as listed; epic = plus their folders."""
    out = list(dict.fromkeys(items))
    if scope == "epic":
        dirs = [t.rsplit("/", 1)[0] + "/" for t in out if "/" in t and not t.startswith("route:")]
        out = list(dict.fromkeys(out + dirs))
    return out


def plan(graph, full_suite="final-pr", integration_branch="integration/next",
         own_tests=("wave-1", "critical"), e2e=None):
    e2e = dict({"scope": "affected", "when": "end-of-epic", "full_on": "final-pr"}, **(e2e or {}))
    max_parallel = int(graph.get("max_parallel", 3) or 3)
    nodes = {n["id"]: n for n in graph.get("nodes", [])}

    # directed prerequisites: edge from -> to means "to depends on from"
    prereqs = {nid: set() for nid in nodes}
    for e in graph.get("ordering_edges", []):
        frm, to = e.get("from"), e.get("to")
        if frm in nodes and to in nodes:
            prereqs[to].add(frm)

    # undirected conflict adjacency
    conflict = {nid: set() for nid in nodes}
    conflict_rows = []
    for c in graph.get("conflicts", []):
        a, b = c.get("a"), c.get("b")
        if a in nodes and b in nodes:
            conflict[a].add(b)
            conflict[b].add(a)
            conflict_rows.append(c)

    remaining = set(nodes)
    scheduled = set()
    waves = []
    wave_index = 0

    while remaining:
        ready = sorted(
            [s for s in remaining if prereqs[s] <= scheduled],
            key=id_key,
        )
        wave = []
        for s in ready:
            if len(wave) >= max_parallel:
                break
            if any(t in conflict[s] for t in wave):
                continue
            wave.append(s)

        if not wave:
            cyc = ", ".join(sorted(remaining, key=id_key))
            raise SystemExit(f"error: dependency cycle or unsatisfiable deps among: {cyc}")

        wave_index += 1
        members = []
        for sid in wave:
            n = nodes[sid]
            reasons = []
            if "wave-1" in own_tests and wave_index == 1:
                reasons.append("foundation (wave 1)")
            r = n.get("risk")
            if "critical" in own_tests and isinstance(r, int) and r >= 12:
                reasons.append(f"critical risk {r}")
            members.append({
                "id": sid,
                "slug": n.get("slug", ""),
                "branch": slugify(sid, n.get("slug", "")),
                "scope": n.get("scope", []),
                "risk": r,
                "e2e": n.get("e2e", []),
                "run_own_tests_at_merge": bool(reasons),
                "own_tests_reason": ", ".join(reasons),
                "merge_message": f"merge story {sid} (wave {wave_index})",
            })
        # conflict zone: what this wave shares with stories merged in earlier waves
        paths, modules, pairs = set(), set(), []
        for c in conflict_rows:
            a, b = c.get("a"), c.get("b")
            if (a in wave and b in scheduled) or (b in wave and a in scheduled):
                pairs.append({"a": a, "b": b, "class": c.get("class"), "detail": c.get("detail", "")})
                det = c.get("detail", "")
                if c.get("class") == "file":
                    for p_ in det.split(" / "):
                        if p_.strip():
                            paths.add(p_.strip())
                elif det.startswith("shared:"):
                    for m_ in det[len("shared:"):].split(","):
                        if m_.strip():
                            modules.add(m_.strip())
        waves.append({
            "wave": wave_index,
            "stories": members,
            "integration_branch": integration_branch if full_suite == "final-pr" else f"integration/wave-{wave_index}",
            "merge_order": sorted(wave, key=id_key),
            "conflict_zone": {"paths": sorted(paths), "modules": sorted(modules), "pairs": pairs},
            "e2e": (e2e_list([t for m_ in members for t in m_["e2e"]], e2e["scope"])
                    if e2e["when"] == "per-wave" and e2e["scope"] != "full" else
                    ("full suite" if e2e["when"] == "per-wave" else None)),
            "before_wave": ("merge main into " + integration_branch + " (keep merge commits, no squash)")
                           if full_suite == "final-pr" and wave_index > 1 else None,
        })

        scheduled |= set(wave)
        remaining -= set(wave)

    deferred = list(graph.get("blocked", []))
    all_e2e = [t for w in waves for m_ in w["stories"] for t in m_["e2e"]]
    e2e_policy = {
        "scope": e2e["scope"], "when": e2e["when"], "full_on": e2e["full_on"],
        "targets": "full suite" if e2e["scope"] == "full" else e2e_list(all_e2e, e2e["scope"]),
        "no_e2e_stories": [m_["id"] for w in waves for m_ in w["stories"] if not m_["e2e"]],
    }
    if full_suite == "final-pr":
        policy = {"during_epic": "conflict", "full_suite": "final-pr",
                  "integration_branch": integration_branch,
                  "final_pr": f"{integration_branch} -> main",
                  "own_tests_at_merge": list(own_tests),
                  "shared": graph.get("shared", []),
                  "e2e": e2e_policy,
                  "epics": graph.get("epics")}
    else:
        policy = {"during_epic": "conflict", "full_suite": "per-wave",
                  "integration_branch": "integration/wave-N", "final_pr": None, "e2e": e2e_policy}
    return {"max_parallel": max_parallel, "test_policy": policy, "waves": waves, "deferred": deferred}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Topologically sort the DAG into capped waves.")
    ap.add_argument("--graph", default="dependency-graph.json")
    ap.add_argument("--max-parallel", type=int, default=None,
                    help="Override max_parallel from the graph file.")
    ap.add_argument("--out", default="waves.json")
    ap.add_argument("--full-suite", choices=["final-pr", "per-wave"], default="final-pr",
                    help="When the full test suite runs (config testing.full_suite).")
    ap.add_argument("--integration-branch", default="integration/next",
                    help="Single integration branch for final-pr mode (config testing.integration_branch).")
    ap.add_argument("--own-tests", default="wave-1,critical",
                    help="Stories that run their OWN tests at merge: wave-1, critical (risk>=12), none.")
    ap.add_argument("--e2e-scope", choices=["affected", "epic", "full"], default="affected",
                    help="Which E2E specs run (config testing.e2e.scope).")
    ap.add_argument("--e2e-when", choices=["end-of-epic", "per-wave", "final-pr"], default="end-of-epic",
                    help="When they run (config testing.e2e.when).")
    ap.add_argument("--e2e-full-on", choices=["final-pr", "nightly", "never"], default="final-pr",
                    help="Where the whole E2E suite runs (config testing.e2e.full_on).")
    args = ap.parse_args(argv)

    gpath = Path(args.graph)
    if not gpath.is_file():
        print(f"error: graph file not found: {gpath}", file=sys.stderr)
        return 2

    graph = json.loads(gpath.read_text(encoding="utf-8"))
    if args.max_parallel is not None:
        graph["max_parallel"] = args.max_parallel

    own = tuple(x.strip() for x in args.own_tests.split(",") if x.strip() and x.strip() != "none")
    result = plan(graph, args.full_suite, args.integration_branch, own,
                  {"scope": args.e2e_scope, "when": args.e2e_when, "full_on": args.e2e_full_on})
    text = json.dumps(result, indent=2)
    Path(args.out).write_text(text + "\n", encoding="utf-8")
    print(text)
    print(f"\n[plan-parallel-waves] {len(result['waves'])} waves "
          f"(cap {result['max_parallel']}), "
          f"{len(result['deferred'])} deferred -> {args.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
