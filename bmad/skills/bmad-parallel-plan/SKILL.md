---
name: bmad-parallel-plan
description: "Turns a sequential, ready-for-dev story backlog into conflict-free CONCURRENT WAVES. Builds a dependency DAG from epic order, per-story dependency maps, and Owned File/Module Scope overlaps, then topologically sorts it into parallel waves of mutually disjoint, dependency-satisfied stories (capped by maxParallel), and emits a parallelization-plan.md with per-story git-worktree branch names and an ordered merge sequence. Use when the user says \"plan parallel work\", \"which stories can run in parallel\", \"parallelize the backlog\", \"build the wave plan\", \"parallelization plan\", \"conflict-free workstreams\", \"what can we run concurrently\", \"split into worktrees\", \"dependency graph for the stories\", \"merge order\", or \"how do I fan this backlog out to multiple dev agents\". Run AFTER stories are ready-for-dev (scrum-master) and an architecture exists. This skill PLANS parallelism only — it does NOT run agents, spawn worktrees, write code, run tests, or perform git operations."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/parallel-plan/`; a relative path below means that folder.

# BMAD Parallel Plan

Convert a linear backlog into **waves** of stories that can be developed at the same
time without colliding — then describe exactly how to merge them back together. This
skill produces a *plan*. Your external dev tools execute it.

**Persona flavor:** Winston (Architect) reasons about isolation; the workflow does the math.

## Scope (read first)

- This skill **plans** concurrency. It NEVER spawns worktrees, runs dev agents, writes
  application code, runs tests, lints, or runs `git`.
- Inputs are planning artifacts. The only output is `parallelization-plan.md` (plus an
  optional `dependency-graph.json` / `waves.json` for traceability).
- Branch names and merge order are *recommendations* the dev tool/human carries out.

## Inputs

| Artifact | Path (under output folder) | Used for |
|----------|---------------------------|----------|
| Sprint status | `sprint-status.yaml` | story ids, epic, status, dependency lists |
| Ready stories | `stories/{epic}.{story}.{slug}.story.md` | **Owned File/Module Scope** + **Dependency Maps** |
| Architecture | `architecture.md` | semantic-conflict prevention (boundaries, shared modules) |
| Config | `userConfig.maxParallel` (default `3`) | wave width cap |

Only stories at status `ready-for-dev` (or later) are eligible for a wave.

## The four steps

**Step 0 — CQ preflight (automatic).** Before anything else, read `cq.preflight` in
`config.yaml` (missing = `auto`) and run `bmad-cq` **Auto-decide**: every Open CQ is decided
Provisionally on the best option (`ask` → decide each with the user; `off` → skip). CQs a
floor keeps Open (contradicts an accepted D-ID / user statement, or needs facts only the
user has) are asked now. Show the result table, then continue — stories unblocked by the decisions may now be eligible.

1. **Lean on architecture for semantic safety.** Read `architecture.md`. Architecture is
   what makes parallelism *safe* — clean module boundaries mean two stories touching
   different components won't create a hidden semantic conflict even if the files differ.
   Note any shared/cross-cutting modules (auth, config, DB schema, shared types); stories
   that touch them are high-conflict and rarely parallelizable.

2. **Read each story's Owned File/Module Scope.** Every ready story declares the explicit
   list of paths it may touch. Collect `{story_id -> [paths]}`. A missing or empty scope
   is a **planning blocker** — flag it; do not guess.

3. **Build the dependency DAG, then topologically sort into waves.** Edges come from three
   conflict classes (see REFERENCE.md):
   - **Ordering edges** — epic order (stories within an epic are usually sequential) and
     each story's explicit Dependency Maps (`depends_on`).
   - **File-scope edges** — any two stories whose Owned File/Module Scopes intersect must
     not share a wave (an undirected conflict, resolved by lower story id first).
   - **Semantic edges** — both touch a shared/cross-cutting module from step 1.

   Topologically sort: wave *N* = all stories whose dependencies are already satisfied by
   waves `< N` AND that are pairwise file-disjoint AND pairwise semantically safe. Cap each
   wave at `maxParallel`; overflow rolls to the next wave (lowest id first).

   **Hotspots first:** before sorting, run `hotspot-check.py` (below). It names files in the
   Owned Scope of ≥3 stories (`parallel.hotspot_min`) and the "Blocked by" edges whose only
   reason is a shared file. It also simulates the waves now and after one decoupling
   **foundation story**. When that saves waves, do not serialise silently. Show the user
   the before/after ("7 waves → 3") and recommend the foundation story plus dropping the
   collision edges. The change goes through `bmad-correct-course`, since stories change.
   When one small story cannot decouple the hotspot (a god file, an import cycle), point
   to `bmad-refactor` Prep.
   The user decides; until then, plan with the current edges and say what it costs.

4. **Emit `parallelization-plan.md`.** For each wave, list the ready-for-dev stories; give
   each an isolated `git-worktree` branch name and its disjoint file scope. Then give the
   **ordered merge sequence**: lowest story id first into an `integration` branch, an
   integration review checkpoint, then a single PR `integration -> main`.

## Three intents

- **Create** — first wave plan from the current backlog.
- **Update** — re-plan after stories were added/finished/re-scoped (recompute the DAG;
  exclude `done`, re-sort remaining).
- **Validate** — re-check an existing plan: confirm every wave is still file-disjoint,
  dependency-satisfied, and within `maxParallel`; report drift.

State the intent, then proceed.

## Run the helper scripts

Both scripts are deterministic and read-only. Resolve paths via `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}`.

```bash
# 1) Build the dependency DAG (edges + conflict class) from status + story scopes
#    --architecture adds the "Shared Surfaces" paths; --epics plans one epic (final_pr_scope: epic)
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/parallel-plan/scripts/build-dependency-graph.py" \
  --status   "<output>/sprint-status.yaml" \
  --stories  "<output>/stories" \
  --architecture "<output>/architecture.md" \
  --epics    2 \
  --out      "<output>/dependency-graph.json"

# 2) Topologically sort into capped waves
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/parallel-plan/scripts/plan-parallel-waves.py" \
  --graph        "<output>/dependency-graph.json" \
  --max-parallel 3 \
  --full-suite   final-pr \
  --integration-branch integration/epic-2 \
  --own-tests    wave-1,critical \
  --e2e-scope    affected --e2e-when end-of-epic --e2e-full-on final-pr \
  --out          "<output>/waves.json"

# 0) Hotspots: shared files and collision-only "Blocked by" edges that serialise stories
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/parallel-plan/scripts/hotspot-check.py" \
  "<output>/stories" [--epic 2] [--max-parallel 3]

# 3) (Optional) cross-check two scope lists for overlap — shared orchestrator helper
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/scope-conflict-check.sh" \
  "<output>/stories/2.1.foo.story.md" "<output>/stories/2.2.bar.story.md"
```

Then render `waves.json` into the human-facing plan using
[`templates/parallelization-plan.template.md`](templates/parallelization-plan.template.md)
and write it to `<output>/parallelization-plan.md`.

## Branch, merge & test conventions

Read `testing:` from `config.yaml` (defaults: `during_epic: conflict`,
`full_suite: final-pr`, `integration_branch: integration/next`) and pass
`--full-suite` / `--integration-branch` to `plan-parallel-waves.py`, and `testing.e2e` as
`--e2e-scope` / `--e2e-when` / `--e2e-full-on` (defaults affected / end-of-epic / final-pr).
With `publish.mention_bmad: false` (or `brownfield.publish: export`), a configured branch
name that contains `bmad` is replaced by `integration/next` in the plan; tell the user to
update `testing.integration_branch`. Story branches and merge messages carry no tool name.

**`full_suite: final-pr` (default):**
- Branch per story: `story/{epic}.{story}-{slug}` (one worktree each), branched from the
  integration branch.
- Every wave merges, ascending story id, into **one** integration branch
  (`integration/next`). Wave *N+1* branches from it after wave *N* merged.
- **Who merges (`parallel.run`):** `roll` (default) — the dev tool merges each story whose
  review passed into the integration branch itself (locally, no push) and starts every
  story whose dependencies are merged there as soon as a slot frees, so the waves run back
  to back after ONE plan approval; the human merges only the final PR. `merge-gate` — the
  run stops after each wave until a human merges it. Write the mode in the plan's header
  ("Run: roll — approve once, no human merge between waves") so the dev tool and the user
  read the same thing; the handoff carries it as `runPolicy`.
- **After each wave merge — conflict check only:** merge is clean, then run only the
  tests that cover the wave's `conflict_zone` (paths and shared modules it shares with
  earlier waves) plus contract tests for shared surfaces the wave changes (API, schema,
  events, config). Wave 1 has no earlier wave: merge-clean check only. No full suite.
- **Final PR** `integration/next -> main`, opened once every story is done: the full
  test suite plus every item in `testing.final_pr_requirements` (the project's / SDD's
  own rules, e.g. a constitution that mandates full or e2e tests). With
  `consolidate.prerelease_squash: true` (default) and two or more stories in the batch adding
  migrations, the plan's final-PR checklist adds "collapse this batch's unreleased
  migrations — `bmad-consolidate` Pre-release" before the PR opens. Every final-PR checklist
  also has: real ticket keys resolved, or the stories marked `none` (`tickets.py status` /
  `resolve`); `tickets.py scan --base main` clean; the PR description written by `bmad-report`.
- **Consolidation batches** (`integration/consolidate-<date>`, from `bmad-consolidate`) are
  planned on their own, never mixed with feature waves: baseline story alone in wave 1, the
  migration squash story alone in its wave, and the batch test policy from the
  consolidation plan (full suite at baseline and at the final PR, Verify PASS before merge).
- **Refactor batches** (`integration/refactor-<date>`, from `bmad-refactor`) are planned on
  their own too: baseline + safety net in wave 1, expand, then migrate (parallel, shims keep
  callers working), contract alone in the last wave, and the batch test policy from the
  refactor plan. No in-flight feature story may own a path the batch owns.

**E2E tests (`testing.e2e`).** Each story's Testing › `E2E affected` line lists its E2E
specs / routes; the planner collects them (`waves.json` → `test_policy.e2e.targets`).
- `scope`: `affected` (default) only those targets; `epic` adds their folders (the whole
  feature flow); `full` the project's whole E2E suite.
- `when`: `end-of-epic` (default) once, after the batch's last wave merged and before the
  final PR — no E2E between waves, where unfinished features make them fail for nothing;
  `per-wave` each wave's list after its merge (`waves[].e2e`, slower); `final-pr` only in
  the final PR run.
- `full_on`: where the whole E2E suite runs — `final-pr` (default), `nightly` (needs
  `nightly_ci`), or `never`. A project / SDD rule in `final_pr_requirements` wins.
- Write the E2E line into each batch's plan and list `no_e2e_stories`. A UI story in that
  list is a gap: ask story-author to fill its line before handoff.

**Safeguards (defaults in `testing:`):**
- **Own tests at merge** (`own_tests_at_merge: [wave-1, critical]`): foundation stories
  (wave 1) and critical-risk stories (12–15) get their own tests scheduled for the dev tool
  at merge — only the tests that story wrote, never the full suite. `waves.json` marks them `run_own_tests_at_merge`.
- **Sync main each wave** (`sync_main_each_wave: true`): before wave *N* (N ≥ 2), merge
  `main` into the integration branch. Merge commits are kept (no squash) with the message
  `merge story X.Y (wave N)`, so a failing final PR can be bisected to a wave and a story.
- **Final PR per epic** (`final_pr_scope: epic`, default): plan one batch per epic
  (`--epics N`, branch `integration/epic-N`); epics that depend on another epic start
  after that epic's final PR merged. `release`: one batch for the epics the user names;
  `all`: every ready story.
- **Shared surfaces** come from `architecture.md` → "Shared Surfaces" (`--architecture`),
  so tables, events, config, and APIs count as conflicts even when no file overlaps.
- **Nightly CI** (`nightly_ci: true`): the plan includes the CI spec in REFERENCE.md §Nightly
  CI as a DevOps work item (the dev tool writes the workflow; this skill never does);
  `bmad-night` triages its failures each morning.

**`full_suite: per-wave` (legacy):** integration branch per wave `integration/wave-{N}`,
PR to `main` after every wave.

The plan states these rules; the dev tool runs the tests. This skill never runs them.

## Output

- `<output>/parallelization-plan.md` — the deliverable.
- `<output>/dependency-graph.json`, `<output>/waves.json` — traceability (optional).
- Append a one-line entry to `<output>/decision-log.md` noting `maxParallel`, wave count,
  and any stories deferred for missing scope.

## Guardrails

- Never place two stories with intersecting Owned File/Module Scope in the same wave.
- Never schedule a story before a story it `depends_on`.
- A story with no declared scope is **not** wave-eligible — surface it for the
  scrum-master to fix; do not invent paths.
- Honor `maxParallel`; the dev tool enforces real concurrency, the plan must not exceed it.
- Do not modify Acceptance Criteria, Dev Notes, or Testing in any story — those are LOCKED.

See [REFERENCE.md](REFERENCE.md) for the wave algorithm, conflict classes, and merge-order
rationale.

## Validate runs on a stronger model

The planning session runs on sonnet. **Validate** (and any "review / check this
artifact" request) is delegated to the `readiness-auditor` subagent, which runs on opus
in its own context: spawn it with domain `artifact`, the artifact path(s), this skill's
`SKILL.md` (and `REFERENCE.md` if it holds the checklist) as the checklist source, and a
report path `{outputFolder}/audit/validate-<artifact>-<date>.md`. Present its verdict and
findings; apply fixes only after the user agrees. Do not validate inline on the session
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 2), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

If `brownfield.enabled` is `true` in `config.yaml`, read and follow
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/brownfield-guide.md` before writing. It overrides this
skill's file names, layout, and templates for legacy work.

Only BMAD stories are planned. Say that legacy-format tasks are not in any wave, so their
file overlaps are unchecked.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Implements the spirit of `bmad-parallel-plan`. All methodology credit belongs to the BMAD Code Organization.
