---
name: parallel-plan
description: |
  Turns a sequential, ready-for-dev story backlog into conflict-free CONCURRENT WAVES.
  Sorts stories by their dependencies and Owned File/Module Scope into waves capped by maxParallel
  (parallelization-plan.md with branch names and merge order).
  ONE GO: counts what is missing, decides it, finishes the stories, plans the waves and hands off.
  Use when the user says "plan parallel", "parallelize the backlog", "build the wave plan",
  "what can run in parallel", "merge order", "lên plan parallel", "chia wave", "chốt đợt 2",
  "chốt đợt 2-12", "làm một mạch ra plan". PLANS only: never writes code, runs tests or git.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep, TodoWrite, Skill, Agent, AskUserQuestion
effort: medium
---

# BMAD Parallel Plan

Convert a linear backlog into **waves** of stories that can be developed at the same
time without colliding — then describe exactly how to merge them back together. This
skill produces a *plan*. Your external dev tools execute it.

**Persona flavor:** Winston (Architect) reasons about isolation; the workflow does the math.

## Scope (read first)

- This skill **plans** concurrency. It NEVER creates worktrees, runs dev agents, writes
  application code, runs tests, lints, or runs `git`.
- Inputs are planning artifacts. The only output is `parallelization-plan.md` (plus an
  optional `dependency-graph.json` / `waves.json` for traceability).
- Branch names and merge order are *recommendations* the dev tool/human carries out.

## One go (Create and Update)

Asking for the plan is the yes to everything it needs. In ONE turn, ask nothing and end with a
handoff the user starts with `/dev-runner:run`. Follow `${CLAUDE_PLUGIN_ROOT}/resources/decision-flow.md` §8.
`BOARD` = `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/board.py" <output>`.

1. **Scope.** The batch ("đợt"), epics or stories the user named. A batch is a row of `<output>/batches.md`:
   `| 2 | name | 2.1, 2.4, epic 5 |`. Missing → write the rows from the user's table and the plan. Its list
   is then fixed: new work goes to a later batch. Nothing named → the first batch with work left; no batches
   → everything not done, and above ~40 stories cut that into batches by epic first. Say the scope in one line.
2. **Count.** Run `BOARD` with `--batch N` / `--epics` / `--stories`; show its table once. `done` is done:
   never re-plan, re-check or reopen it. `check` stories stay out and are listed.
3. **Close the gaps, one pass each:** `undecided` → `bmad:cq` Decide all (`cq.preflight: ask` → one table, one
   answer); `unfinished` and `unwritten` → `bmad:epics-and-stories`, independent ones through parallel
   `story-author` agents. A story that still fails its checks is **left out** with its reason and stays `backlog`.
   Never hold the others back for it.
4. **Plan** the ids printed by `BOARD … --ids ready,queued,running,stuck`: pass them as `--only` to
   `build-dependency-graph.py`, then the four steps below. Hotspots: keep the current edges, name the cost.
5. **Hand off** with `bmad:dev-handoff`, no model card, only these ids. Integration branch of a batch:
   `integration/batch-N`. While the manifest still has unmerged stories, keep those and their branch.
6. **Several batches ("2-12")** go in order. Hand off the first one and say that coding can start; then do
   steps 2-3 for the next ones. One batch = one run = one PR, so the next is handed off when that run is
   merged: "plan parallel" again, and it only needs steps 4-5.
7. **End** with `BOARD` for the scope: handed off, left out and why, decisions made (one line each),
   then the one thing to type: `/dev-runner:run` in a new session. Nothing to hand off at all → name the exact
   missing facts and who has them. Never end with "shall I continue?".

## Inputs

| Artifact | Path (under output folder) | Used for |
|----------|---------------------------|----------|
| Sprint status | `sprint-status.yaml` | story ids, epic, status, dependency lists |
| Ready stories | `stories/{epic}.{story}.{slug}.story.md` | **Owned File/Module Scope** + **Dependency Maps** |
| Architecture | `architecture.md` | semantic-conflict prevention (boundaries, shared modules) |
| Config | `userConfig.maxParallel` (default `3`) | wave width cap |

Only stories at status `ready-for-dev` (or later) are eligible for a wave.

## The four steps

**Step 0 — CQ preflight (automatic; One go did it).** Before anything else, read `cq.preflight` in
`config.yaml` (missing = `auto`) and run `bmad:cq` **Auto-decide**: every Open CQ is decided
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
   - **Ordering edges** — each story's "Blocked by" line. Only a story without that line is
     chained behind the previous one of its epic.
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
   collision edges. The change goes through `bmad:correct-course`, since stories change.
   When one small story cannot decouple the hotspot (a god file, an import cycle), point
   to `bmad:refactor` Prep.
   Plan with the current edges meanwhile and say what it costs.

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

Both scripts are deterministic and read-only. Resolve paths via `${CLAUDE_PLUGIN_ROOT}`.

```bash
# 1) Build the dependency DAG (edges + conflict class) from status + story scopes
#    --architecture adds the "Shared Surfaces" paths; --epics plans one epic (final_pr_scope: epic)
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/parallel-plan/scripts/build-dependency-graph.py" \
  --status   "<output>/sprint-status.yaml" \
  --stories  "<output>/stories" \
  --architecture "<output>/architecture.md" \
  --epics    2 \
  --only     2.1,2.2,2.4 \
  --out      "<output>/dependency-graph.json"

# 2) Topologically sort into capped waves
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/parallel-plan/scripts/plan-parallel-waves.py" \
  --graph        "<output>/dependency-graph.json" \
  --max-parallel 3 \
  --full-suite   final-pr \
  --integration-branch integration/epic-2 \
  --own-tests    wave-1,critical \
  --e2e-scope    affected --e2e-when end-of-epic --e2e-full-on final-pr \
  --out          "<output>/waves.json"

# 0) Hotspots: shared files and collision-only "Blocked by" edges that serialise stories
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/parallel-plan/scripts/hotspot-check.py" \
  "<output>/stories" [--epic 2] [--max-parallel 3]

# 3) (Optional) cross-check two scope lists for overlap — shared orchestrator helper
bash "${CLAUDE_PLUGIN_ROOT}/scripts/scope-conflict-check.sh" \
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
  migrations — `bmad:consolidate` Pre-release" before the PR opens. Every final-PR checklist
  also has: real ticket keys resolved, or the stories marked `none` (`tickets.py status` /
  `resolve`); `tickets.py scan --base main` clean; the PR description written by `bmad:report`.
- **Consolidation batches** (`integration/consolidate-<date>`, from `bmad:consolidate`) are
  planned on their own, never mixed with feature waves: baseline story alone in wave 1, the
  migration squash story alone in its wave, and the batch test policy from the
  consolidation plan (full suite at baseline and at the final PR, Verify PASS before merge).
- **Refactor batches** (`integration/refactor-<date>`, from `bmad:refactor`) are planned on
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
  `bmad:night` triages its failures each morning.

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
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 2), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

If `brownfield.enabled` is `true` in `config.yaml`, read and follow
`${CLAUDE_PLUGIN_ROOT}/resources/brownfield-guide.md` before writing. It overrides this
skill's file names, layout, and templates for legacy work.

Only BMAD stories are planned. Say that legacy-format tasks are not in any wave, so their
file overlaps are unchecked.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Implements the spirit of `bmad-parallel-plan`. All methodology credit belongs to the BMAD Code Organization.
