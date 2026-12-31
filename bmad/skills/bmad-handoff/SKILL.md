---
name: bmad-handoff
description: "Emits handoff-manifest.json (ready-for-dev stories with file, owned scope, wave, dependencies, AC summary, schemaVersion) and dev-run-prompt.md, the exact text that starts the dev session, so an external dev plugin or runner can execute the plan. PLANS only: never writes code. Use when the user says \"generate a handoff\", \"create handoff manifest\", \"export stories for dev\", \"hand off to dev tool\", \"ready to hand off\", \"create the handoff package\", asks \"what stories are ready for dev?\" and wants an artifact, or asks how to START or CONTINUE the dev run: \"run the waves\", \"run all waves\", \"run the stories in parallel\", \"how do I start dev\", \"what do I tell the dev tool\", \"continue the run\", \"chạy nhiều wave\", \"chạy hết các wave\", \"chạy song song\", \"bắt đầu code thế nào\", \"nói gì để chạy dev\", \"chạy tiếp các wave\"."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/handoff/`; a relative path below means that folder.

# BMAD Handoff

**Purpose:** Scan the planning output folder for all stories at status `ready-for-dev`,
compile them into a single `handoff-manifest.json`, and leave it where any downstream
dev tool can read it — without coupling to any specific runner.

This is the last artifact the planning plugin produces. What happens next is owned by
the external dev tool, not by this skill.

## When to Run

Run this skill after the story-writing phase is complete and you (or the user) have
confirmed that at least one story carries status `ready-for-dev`. The manifest is a
point-in-time snapshot; re-run the skill to refresh it.

## Workflow

Use TodoWrite to track progress through these steps.

### 1. Locate the output folder

Look for `bmad-output/project-context.md` (the default output folder) or ask the
user for the output folder. Default: `bmad-output/`.

If `config.yaml` has `brownfield.publish: export`, run `bmad-adopt-sdd` **Export** first
(decided CQs, new stories as SDD tasks, docs) so the team's documents match what is
handed off. The manifest itself stays in the local workspace.

### 2. Discover story files

Glob for `**/{epic}.{story}.*.story.md` under the output folder.
Accept alternative flat layouts (`stories/*.story.md`) if the glob turns up nothing.

### 3. Filter to ready-for-dev

Read the `**Status:**` header field of each story file (in the story header block, not a
`## Status` heading). Include only stories whose status value is exactly `ready-for-dev`.

If none are found, report which statuses were seen and stop — do not produce an
empty manifest.

**Partial handoff is normal.** Other stories may still be in planning. Run
`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/help/scripts/ready_now.py" <output>`
and leave out the `READY_HELD_IDS` (waiting for a story still being planned, or an open CQ) and the
`READY_WORKED_IDS` (tasks already ticked: probably built, status outdated); name both in the report.
In a project that already has merged work, look each new id up in `git log --oneline` (read-only) first:
a story whose code commit or merge is there goes to the same "probably built" list, not into the manifest. When a manifest exists, keep its stories the dev tool has not finished and add the new ones.

### 4. Extract per-story fields

For each qualifying story file, extract:

| Field | Source in story file |
|---|---|
| `id` | Filename stem or `## Story` heading ID |
| `storyFilePath` | Relative path from project root |
| `status` | `**Status:**` header field value |
| `epic` | First segment of filename, e.g. `"2"` in `2.1.stripe.story.md` |
| `storyNumber` | Second segment, e.g. `"1"` |
| `title` | First H1 or `## Story` heading text |
| `ownedScope` | `## Owned File/Module Scope` — list every path verbatim |
| `wave` | `## Dependency Maps` → wave/parallel_set annotation (integer or null) |
| `parallelSet` | Same section — parallel set label if present (string or null) |
| `dependencies` | `## Dependency Maps` → blocked-by story IDs (array, may be empty) |
| `acceptanceCriteriaSummary` | First 3 AC items from `## Acceptance Criteria`, each ≤120 chars |
| `lockedSectionsNote` | Static string — see schema |
| `risk` | `**Risk:**` header line → `{score, tier, factors?}`; omit or null when the story has none |
| `decisionIds` | Every `D-NNN` cited in the story (Dev Notes / ACs), deduplicated; `[]` when none |
| `invariants` | `## Invariants & Boundaries` → `[{id: "INV-N", rule}]` for each bound invariant, plus `{id: "boundary", rule}` per "Must not change" line; `[]` when none (1.10) |
| `devAgentRecord` | Static null — placeholder for the dev tool to populate |

### 5. Compute wave order

If stories do not already carry explicit wave annotations:
- Stories with empty `dependencies` arrays are wave 1.
- A story whose every dependency is in wave N or lower is wave N+1.
- Add the computed `wave` value; leave `parallelSet` null when not annotated.

### 5b. Confirm implement & review models

Before writing the manifest, read the current defaults from `config.yaml`
(`delivery.dev_model` / `dev_effort`, default `sonnet` / `medium`; `delivery.review_model` /
`review_effort`, default `opus` / `medium`).

Unless running unattended (`bmad-night`) or straight to code (`decision-flow.md` §8: keep the current models), ask the user with one `AskUserQuestion` card to
confirm the **implement** (coding) and **review** models for this handoff:
- **Keep current models (Recommended)** — implement `<dev_model>` · review `<review_model>`
- **Change implement model** — pick a different coding model (`sonnet`, `opus`, `haiku`)
- **Change review model** — pick a different review model (`opus`, `sonnet`)
- **Change both** — pick both implement and review models

**On Copilot or Antigravity** those names do not exist and the list depends on the account. Run
`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/host_models.py" check`
first: it reads the live list behind `/model` (free), and saves the newest fitting model per role. Offer its models in the
card and save the answer with `set --implement … --review …`. `modelPolicy` in the manifest keeps the role
names `sonnet` / `opus`, so the same plan runs on every host. Auto-only account → no card; pass on
the script's line about the GitHub account (a paid plan is often on another login).

If the user changes either model, ask once whether to also save it to `config.yaml` as the
project default, then write the chosen pair into `modelPolicy` (`implement` and `review`) and
`modelHint` in `handoff-manifest.json` and `dev-run-prompt.md`. Any later model change before
or during a dev run must re-run `bmad-handoff` first so `handoff-manifest.json` stays the
single source of truth before switching models.

### 6. Write the manifest

Write to `{outputFolder}/handoff-manifest.json`.

Use the schema from
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/handoff/templates/handoff-manifest.schema.json`
as the structural contract. Populate `schemaVersion: "1.11"`, `testPolicy` (from `testing:` in `config.yaml` and each wave's `conflict_zone` in `waves.json`; `finalPrRequirements` = `testing.final_pr_requirements` plus "full test suite";
per wave `ownTests` (stories marked `run_own_tests_at_merge`) and `beforeWave`;
`finalPrScope`, `nightlyCi`; `e2e` (1.6) from `waves.json` `test_policy.e2e`: `scope`, `when`,
`fullOn`, `targets`, `noE2eStories`, and per wave `conflictZones[].e2e` when `when` is `per-wave`),
`securityPolicy` (1.7) from `security:` in `config.yaml` (`level`, `depCheck`; defaults standard / auto),
per story `security` (1.7) from its `**Security:**` line (`class` sensitive | standard, `trigger`),
`evidencePolicy` (1.8) from `evidence:` (`ui`, `before`; defaults auto) and per story `uiAffected` (1.8)
from its `UI affected` line (`app`, `route`, `states`, `ref`; empty for `none`), `modelHint` from `delivery.dev_model` (default `"sonnet"`), and
`testPolicy.targets` (1.9) from `testing.targets` and per story `verifyOn` (1.9) from its `Verify on`
line (`target`, `acs`, `steps`; empty for `none`),
`modelPolicy` (1.4): `implement` = `delivery.dev_model` / `dev_effort` (default sonnet /
medium), `review` = `delivery.review_model` / `review_effort` (default opus / medium). It is
one policy for every story, never tiered by risk. And `runPolicy` (1.5) from `parallel.run`
(default `roll`): `mode: roll`, `approval: once`, `startWhen: deps-merged-into-integration`,
`mergeBy: dev-tool`, `integrationBranch` (= `testPolicy.integrationBranch`), `maxParallel`
(`userConfig.maxParallel`, default 3), `onAskFirst: park-and-continue`, `push: false`.
`parallel.run: merge-gate` gives `approval: per-wave`, `startWhen: wave-complete`, `mergeBy: human`.
`runPolicy.lessons` (1.11) from `retrospective:`: `waveNotes` and `draw` = `wave_lessons`
(default true), `notesDir: run-notes`, `inFlight: lessons-in-flight.md`, `maxLines` = `in_flight_max`
(default 10). With `wave_lessons: false`, write `{"waveNotes": false, "draw": false}`.

Sort stories by `wave` ascending, then by `id` ascending within each wave.

### 6b. Write the run prompt

The user should never have to work out what to say to the dev tool. Fill
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/handoff/templates/dev-run-prompt.template.md` from the manifest
and write `{outputFolder}/dev-run-prompt.md`:
- `scope`: the epic(s) or "the backlog"; `base_branch` / `main_branch`: the project's main
  branch; `integration_branch`, `max_parallel`, models and efforts from `runPolicy` and
  `modelPolicy`;
- `runPolicy.mode: merge-gate` → swap in the merge-gate lines from the template comment;
- `e2e_step`: one plain sentence from `testPolicy.e2e` (scope, when, targets, fullOn), e.g.
  "When every story of the epic is merged, run once only these end-to-end tests: …; the whole
  end-to-end suite runs only with the final PR." Stories in `noE2eStories` add no E2E run;
- keep it plain: no planning-tool name, no CQ- / D- ids (it is pasted into another tool);
- when the user asks "continue the run" and the file exists, regenerate it only if the
  manifest changed, and point to it.

Then show the user the "How to use" lines and the path. With the **dev-runner** plugin the
user types `/dev-runner-run` in a new session instead of pasting: it reads the same manifest
(runPolicy, modelPolicy, testPolicy). Do not paste the prompt into a dev session yourself and
never start the run.

### 7. Report to the user

Print a compact summary:

```
Handoff manifest written → bmad-output/handoff-manifest.json
  schemaVersion : 1.11
  test policy   : conflict checks per wave; full suite on <integration branch> -> main
  models        : implement <dev_model>/<dev_effort> (default sonnet/medium) · review <review_model>/<review_effort> (default opus/medium)
  run           : roll — approve once; the dev tool merges reviewed stories into <integration branch> locally and keeps going; you merge only the final PR
  run           : new session in Auto mode → /dev-runner-run (dev-runner plugin), or paste bmad-output/dev-run-prompt.md
  critical risk : <K> stories (score 12-15 — the user approves their plan before dev starts)
  stories       : <N> ready-for-dev
  waves         : <W>  (wave 1 has <X> stories, can start immediately)
  output path   : bmad-output/handoff-manifest.json
```

If any story was missing required sections (e.g. no `## Owned File/Module Scope`),
list those as warnings — do not silently omit or fabricate data.

## Manifest Field Definitions (Quick Reference)

See REFERENCE.md for the full schema narrative and adapter notes.

| Field | Type | Required | Notes |
|---|---|---|---|
| `schemaVersion` | string | yes | Semver string; current = `"1.11"` |
| `runPolicy` | object | no | How the waves run (1.5): `roll` (default) = no human merge between waves, or `merge-gate`; `lessons` (1.11): wave run notes and in-flight lessons in later briefs |
| `testPolicy` | object | no | During-epic conflict checks, final-PR full run and its requirements, conflict zones per wave (1.3); `targets` (1.9): where ACs that need an emulator / device / browser build are verified |
| `modelHint` | string | no | Implementation model for all stories (1.2); default `"sonnet"` |
| `modelPolicy` | object | no | `implement` / `review` → `{model, effort}` (1.4); default sonnet·medium / opus·medium |
| `generatedAt` | string | yes | ISO-8601 UTC timestamp |
| `projectName` | string | yes | From project-context.md or user input |
| `outputFolder` | string | yes | Relative path used to find stories |
| `stories` | array | yes | One object per ready-for-dev story |
| `stories[].id` | string | yes | Unique story identifier |
| `stories[].storyFilePath` | string | yes | Relative path to the .story.md file |
| `stories[].status` | string | yes | Always `"ready-for-dev"` in this manifest |
| `stories[].epic` | string | yes | Epic identifier |
| `stories[].storyNumber` | string | yes | Story number within epic |
| `stories[].title` | string | yes | Human-readable story title |
| `stories[].ownedScope` | array | yes | File/module paths this story may modify |
| `stories[].wave` | integer | yes | Execution wave (1 = no dependencies) |
| `stories[].parallelSet` | string\|null | no | Label if explicitly grouped |
| `stories[].dependencies` | array | yes | Story IDs that must complete first |
| `stories[].acceptanceCriteriaSummary` | array | yes | First 3 AC items, ≤120 chars each |
| `stories[].lockedSectionsNote` | string | yes | Instruction to dev tools |
| `stories[].risk` | object\|null | no | `{score 5-15, tier standard\|elevated\|critical, factors?}` (1.1) |
| `stories[].decisionIds` | array | no | D-IDs the story cites (1.1) |
| `stories[].verifyOn` | array | no | `{target, acs, steps}` from the story's Verify on line (1.9) |
| `stories[].invariants` | array | no | `{id, rule}` the story must keep: bound `INV-N` + `boundary` lines (1.10) |
| `stories[].devAgentRecord` | null | yes | Dev tool populates; always null at emit time |

`lockedSectionsNote` is always the string:
> "Sections Acceptance Criteria, Dev Notes, and Testing are LOCKED. External dev tools
> must not edit them. Populate only the Dev Agent Record section."

## Subagent Strategy

For small backlogs (≤15 stories), this skill runs single-threaded — the extraction
loop is fast and context fits in one session.

For large backlogs (16+ stories), fan out story extraction in parallel:

| Agent | Task |
|---|---|
| Agent 1…N | Read story files in their assigned slice; extract fields; return JSON fragment |
| Coordinator | Merge fragments; compute wave order; write manifest |

Each agent receives the list of file paths for its slice plus the field extraction
table above. It returns a JSON array of story objects (no wave field yet).
The coordinator merges, computes waves, sorts, and writes the manifest.

## Model policy for the dev side

The manifest carries `modelPolicy` (confirmed in step 5b). Tell the user what it means for
their dev tool:
- implementation agents run on `modelPolicy.implement` (default `sonnet` at `medium` effort);
- every review, including the re-review of a fix, runs on `modelPolicy.review` (default `opus`
  at `medium` effort);
- the policy is the same for every story — a risky story gets a stricter review checklist,
  not a bigger dev model;
- to change the coding or review model later, re-run `bmad-handoff` first so
  `handoff-manifest.json` is updated before switching models on the dev side;
- a **fork** always inherits the main session's model, so implementation should use a named
  dev agent whose frontmatter sets `model` and `effort`, or the main session must itself run
  on `modelPolicy.implement`.

`bmad-preflight --for dev` checks the project's agent files and commands against this.

## Run policy for the dev side

The manifest carries `runPolicy`. With `roll` (default), tell the user what the dev tool
should do so the waves do not stop:
- the user approves the whole plan once, not every wave;
- a story whose review passed is merged by the dev tool into the integration branch
  (locally, never pushed), and every story whose dependencies are now merged there starts
  as soon as a slot frees — a rolling queue, not "wait for the whole wave";
- a story that needs a human decision is parked with a short brief; the others go on;
- the human merges only the final PR (integration branch → main).

A runner that waits for a human merge into the epic branch between waves stops after wave 1.
`bmad-preflight --for dev` reports that, and hooks or allow rules that would stall agents.

## Dev session permissions

When the stories run in parallel (worktrees), offer `bmad-preflight` with `--for dev`. It
proposes allow rules for the session that implements the stories, based on the project's
own tooling. The user reviews and applies them; this skill never runs them. Put the list in
the summary you give the user, not in the manifest (its schema is unchanged).

## Key Guidelines

1. Never fabricate field values — if a field is missing from a story file, emit `null`
   and add a warning to the summary.
2. Do not modify story files — this skill is read-only with respect to story content.
3. `ownedScope` is critical for parallel-conflict safety; never collapse or summarize it.
4. This manifest is a STABLE versioned interface. Increment `schemaVersion` (as a
   separate schema revision, not within this run) before adding or removing fields.
5. Do not filter out stories based on anything other than `ready-for-dev` status —
   dependency resolution is the dev tool's job.
6. If the user asks to "re-run" or "refresh" the manifest, overwrite the existing file.

## Existing projects (brownfield)

If `brownfield.enabled` is `true` in `config.yaml`, read and follow
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/brownfield-guide.md` before writing. It overrides this
skill's file names, layout, and templates for legacy work.

Run `sh "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/brownfield-check.sh" <output-folder>` first. Exit 1:
stop. Exit 2: leave each violating story out of the manifest and report it. Legacy-format
tasks are not in the manifest; say so.

---

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Implements the spirit of `bmad-handoff`. All methodology credit belongs to the BMAD Code Organization.
