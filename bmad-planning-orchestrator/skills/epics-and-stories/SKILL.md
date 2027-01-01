---
name: epics-and-stories
description: |
  Solutioning flagship — shards a PRD + architecture into epics.md and individual
  {epic}.{story}.{slug}.story.md context objects, the LAST planning artifact before
  external dev handoff. Each story is a self-contained ~8K-token compiled context object:
  Dev Notes with SOURCE CITATIONS back to prd.md/architecture.md, Acceptance Criteria,
  Tasks/Subtasks mapped to ACs, Testing strategy, Dependency Maps, an explicit Owned
  File/Module Scope list (the lever for parallel-conflict-free scheduling), and Learnings
  from Previous Stories. Sized to one dev-day; split if larger; NO story points.
  Use when the user says "shard the PRD", "create epics", "break the PRD into epics",
  "break this epic into stories", "create stories", "create a story", "draft story files",
  "generate the story for X", "prepare stories for dev", "mark the story ready for dev",
  "validate this story", or "what stories are in this epic". Three intents: Create new
  epics/stories, Update an existing story, or Validate a draft against the contract.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep, TodoWrite, Skill, Agent, AskUserQuestion
effort: medium
---

# BMAD Epics & Stories

**Track-adaptive sharding.** Turn approved planning docs into the executable backlog: one
`epics.md` map plus per-story context objects. This is the final planning step — the next
thing that touches a story is an **external dev tool**, not this plugin.

**Persona flavor:** the Architect (Winston) shards; the PM (John) confirms scope. Lightweight
flavor only — this is a workflow.

## Scope Law (read first)

This skill PLANS. It NEVER writes application code, runs tests, lints, checks coverage, or
builds. The last artifact it emits is a story file marked `status: ready-for-dev`. Acceptance
Criteria, a Testing **strategy**, and Dev Notes are planning outputs you author. Executing
tests or writing implementation is out of scope — plan it and hand it off. If tempted to
"implement" or "run the suite", STOP.

## The audited go: stories end ready, not as drafts

A draft is worth nothing to the dev tool. As soon as `epics.md` names the stories, every request to write or
finish **more than one** of them runs through a script that holds the plan. `GO` =
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/parallel-plan/scripts/plan_go.py"`.

1. A hook usually opened it ("audited go is OPEN" in your context): do its NEXT. Else **`GO start --audit <output>
   --batch 2`** (or `--epics 3`, `--stories 2.1,2.4`): one batch or epic at a time, the whole backlog never at once.
2. **Do NEXT, then `GO next`, and again**, in the same turn, until **FINISHED**: write up to 8 → free checks →
   independent audit → fix → one re-check → the script itself makes those that PASS `ready-for-dev`. Nothing new is
   written while written stories still wait for their audit. Never set the status by hand.
3. Needs the user's fact, or breaks an accepted decision: `GO skip <id> --why "<question; recommendation>"`, go on.
4. **FINISHED** → say first "N ready, M not ready", then one table of what needs the user. Details: REFERENCE.md §8.

The user wants to stop or asks for something else → `GO end`.

## Inputs (load these first)

| File | Why |
|------|-----|
| `bmad-output/project-context.md` | Project constitution — load every run |
| `bmad-output/prd.md` | Functional requirements, epic intent |
| `bmad-output/devops-plan.md` (if present) | DevOps work items and artifact catalog (`ART-NN`): story requirements, acceptance criteria, owned paths |
| `bmad-output/threat-model.md` (if present) | Security work items (`SWI-NN`) → stories or ACs on the owning story |
| `bmad-output/security/` (if present, `bmad:cybersec`) | Abuse cases (`ABU-NN`) → ACs + planned security tests on the owning story; compliance evidence (`OBL-NN`) → Dev Notes; ASVS level |
| `bmad-output/architecture.md` | Tech stack, components, module boundaries |
| `bmad-output/ux-design.md` (if present) | UI acceptance details |
| `bmad-output/journeys.md` (if present) | The user journeys: every story names the steps it makes work (`**Journey:**`), ACs reuse their data, and each journey gets a planned E2E (`journey:<slug>`) |
| `bmad-output/decision-log.md` | Threaded decisions to honor |
| existing `bmad-output/stories/*.story.md` | Learnings + ID continuity |

Output folder default: `bmad-output/` (honor user override). Stories go in
`bmad-output/stories/`, the map in `bmad-output/epics.md`.

## Three Intents

- **Create** — shard PRD+architecture into `epics.md`, then compile story files.
- **Update** — revise an existing story (scope, ACs, learnings). Respect LOCKED sections.
- **Validate** — check a draft story against the Context Object contract; report gaps.

Ask which intent if ambiguous. Do not silently regenerate existing stories.

## Tracks (never numbered levels)

Pick interactively; the heuristic suggests, the user confirms.

- **Quick Flow** (1-15 stories) — tech-spec only; shard straight to stories, thin `epics.md`.
- **BMad Method** (10-50+) — PRD + Architecture (+ optional UX); full epic map then stories.
- **Enterprise** (30+) — adds Security + DevOps story streams.

## Sizing Rule (count-based, no points)

A story must be **small enough for one agent session — roughly 2-8h, one dev-day max.**
If a story is larger, **split it**; never inflate scope to fill a sprint. There are NO
Fibonacci points, NO velocity, NO burndown. Delivery is tracked by COUNT: stories remaining
vs. completion rate. See [REFERENCE.md](REFERENCE.md) for the split heuristics.

## Workflow — Create

1. **Load context** — read the inputs above; note the chosen track.
2. **Derive epics** — group PRD requirements into epics (each a shippable slice of value).
   Write `bmad-output/epics.md` from [templates/epic.template.md](templates/epic.template.md):
   epic goal, in-scope requirements (cited), ordered story list, cross-epic dependencies.
3. **Confirm** the epic map with the user before compiling stories.
4. **Generate IDs** — `bash ${CLAUDE_PLUGIN_ROOT}/skills/epics-and-stories/scripts/generate-story-id.sh <epic-number>`
   gives the next `{epic}.{story}` and a slug stub. Filename: `{epic}.{story}.{slug}.story.md`.
5. **Compile each story** as a CONTEXT OBJECT from
   [templates/story.template.md](templates/story.template.md). It MUST be self-contained
   (~8K tokens) so a dev agent needs no other file. Fill every section:
   - **Story** — as-a / I-want / so-that.
   - **Acceptance Criteria** — numbered, testable. **LOCKED.**
   - **Tasks/Subtasks** — checkboxes, each mapped to an AC via `(AC: #N)`.
   - **Dev Notes** — concrete guidance WITH SOURCE CITATIONS (e.g.
     `[Source: architecture.md#auth-service]`, `[Source: prd.md#FR-12]`). **LOCKED.**
   - **Testing** — strategy only (what to verify, test types, fixtures). No execution. **LOCKED.**
   - **Invariants & Boundaries** — the `INV-N` rules (PRD / architecture / epic) this story
     must keep, and adjacent behavior it must not change; "none" when nothing applies.
   - **Dependency Maps** — Blocked-by / Blocks other story IDs.
   - ACs follow `stories.ac_style` in `config.yaml`: `gwt` (default) or `ears` (one `WHEN … shall …`
     / `IF … THEN … shall …` clause each). Both use real values; no vague words.
   - **Owned File/Module Scope** — explicit list of paths this story may touch. This is the
     lever for conflict-free parallel scheduling; declare it precisely. See REFERENCE.md.
   - **Learnings from Previous Stories** — carried forward from completed siblings.
   - **Dev Agent Record** — leave EMPTY for the external dev tool.
6. **Scope-conflict check** — run the shared checker over the new/edited stories:
   `bash ${CLAUDE_PLUGIN_ROOT}/scripts/scope-conflict-check.sh bmad-output/stories/`
   Resolve any overlapping Owned Scope before marking stories parallel-safe. Then the size
   check: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/story_size_check.py" bmad-output/stories/`.
   A story flagged SPLIT (too many routes, owned paths or ACs for one dev session) is split while you
   write it. One already written is held back only above twice a limit. Then the hotspot check
   (`skills/parallel-plan/scripts/hotspot-check.py bmad-output/stories/`). A file in ≥3
   stories' scope gets a small foundation story that decouples it, rather than a
   1→2→3→4 "Blocked by" chain. A "Blocked by" link must name what is produced and read,
   never just "shared file".
   Journeys: run `skills/journeys/scripts/journeys_check.py`. Every step of every journey
   needs a story, and every journey needs a story that plans its E2E. When journeys.md says
   **Demo data: to plan** (or architecture has a Demo & test data section not built yet),
   epic 1 gets a story for the demo data and persona accounts, because the walkthrough and the
   E2E both depend on it. Setup journeys (`Kind: setup`) are covered like any journey: their
   steps come first in the order, because every main journey's Needs point at them, and the
   seed story creates every need marked `seed`. A need with no maker or a needs cycle stops
   `ready-for-dev` for the stories of that journey.
   Trace: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/trace_check.py" --output <output> --partial`
   (`--partial`: an FR of an epic with no story yet is only a warning; readiness-check runs it without).
   Only errors that name this story hold it; those of other stories are listed, not waited for.
   Every live FR needs a story, every id a story names must exist, every `[Source: …]` file
   must exist, every `INV-N` a story binds must be declared. Fix errors before `ready-for-dev`;
   one that needs the user (an FR nobody should build yet, a missing rule) is a CQ, and an
   error still there after two fixes is a CQ too: the story stays `backlog`.
7. **Set status** — the audited go does steps 5–7 for more than one story. `backlog` while drafting;
   `ready-for-dev` only after an independent audit says PASS, every section is complete, ACs are testable, scope is declared, the conflict and trace checks are clean, and
   `## Clarifications (CQ)` lists **no Open CQ** (Provisional is fine — cite it). Open CQ →
   stay `backlog` and route to `bmad:cq` to have the user decide (all of them in one go). A gate the user
   accepted (D-ID, `resources/decision-flow.md` §4) does not hold a story back.
8. **Log + hand off** — append decisions to `decision-log.md`; tell the user how many stories are
   `ready-for-dev`, how many are still drafts and why, then `bmad:parallel-plan`. Do NOT implement.

**Test targets.** A project whose ACs can need an emulator, simulator, browser build or device
(mobile, desktop, embedded…) plans where each is verified: see REFERENCE.md "Test targets".

## Workflow — Update / Validate

- **Update:** locate the file by ID, edit non-locked sections freely. Changing a LOCKED
  section (AC/Dev Notes/Testing) of a story that is `ready-for-dev` or later requires explicit user
  confirmation and a decision-log entry. A `backlog` draft is planning's own: fix it, one log line.
  **Several drafts to finish** ("hoàn thiện các story backlog") → the audited go; never one story per turn.
  Re-run the scope-conflict check if Owned Scope changed.
- **Validate:** for each story confirm all required sections exist, every Task cites an AC,
  Dev Notes carry source citations, Owned Scope is non-empty and conflict-free, the size
  check and trace check pass, Invariants & Boundaries is filled, Testing has a Dev run line, every Verify on target is a name in `testing.targets`, and status is legal. Report a checklist of pass/fail — do not edit unless asked.

## Status Lifecycle

`backlog → ready-for-dev → in-progress → review → done`. This skill only owns
`backlog` and `ready-for-dev`. Everything past handoff belongs to external dev tooling.

## LOCKED Sections — contract

Acceptance Criteria, Dev Notes, and Testing are LOCKED. The story template states that
external dev tools MUST NOT edit them. They are the compiled, cited source of truth.

## Subagent Strategy

**Pattern:** one `story-author` agent per story, at most 8 at a time, in the order the audited go names
them. Auditors are other agents: nobody audits their own story.

Before fanning out, run `bmad:preflight` with `--for parallel`, so no background
agent stalls on a permission prompt. Fix any ✗ with the user first.

Coordination: write shared context (PRD/architecture/track/sizing rule) to
`bmad-output/context/sharding-context.md`; on return, the main context runs the scope-conflict check across ALL stories and resolves overlaps before any
story is marked `ready-for-dev`.

Example prompt:
```
Task: Compile story 2.1 (Payments, slug stripe-integration) as a context object.
Context: read bmad-output/context/sharding-context.md.
Number AC, map every Task to an AC (AC: #N), cite Dev Notes to
prd.md/architecture.md sections, declare an explicit Owned File/Module Scope, leave
Dev Agent Record empty. Size to one dev-day; split anything larger. NO story points.
Output: bmad-output/stories/2.1.stripe-integration.story.md, status: backlog.
```

## Reference

- [REFERENCE.md](REFERENCE.md) — sharding method, sizing/split rule, scope-declaration discipline.
- [templates/epic.template.md](templates/epic.template.md)
- [templates/story.template.md](templates/story.template.md)
- `${CLAUDE_PLUGIN_ROOT}/skills/epics-and-stories/scripts/generate-story-id.sh` — next `{epic}.{story}` ID + slug.
- `${CLAUDE_PLUGIN_ROOT}/scripts/scope-conflict-check.sh` — shared Owned-Scope overlap checker.
- `${CLAUDE_PLUGIN_ROOT}/scripts/trace_check.py` — requirement / invariant / citation trace (via `py.sh`).

## Open questions → CQ

Ambiguous, missing or contradictory requirement — or two+ materially different options
(behavior, data, security, cost)? Do **not** guess and do not write "TBD": raise a CQ with
`bmad:cq` (options, reversal cost, recommendation) and let the user decide, Provisional or
Confirmed. Cite the decision as `[Source: cq-log.md#CQ-NNN (provisional)]`. Small, easily
reversible details with no behavioral impact may be decided inline and labelled `[Inference]`.

## Validate runs on a stronger model

The planning session runs on sonnet. **Validate** (and any "review / check this
artifact" request) is delegated to the `readiness-auditor` subagent, which runs on opus
in its own context: spawn it with domain `artifact`, the artifact path(s), this skill's
`SKILL.md` (and `REFERENCE.md` if it holds the checklist) as the checklist source, and a
report path `{outputFolder}/audit/validate-<artifact>-<date>.md`. Present its verdict and
findings. A `backlog` draft: fix and re-check without asking; a story that is `ready-for-dev` or later: after the user agrees. Do not validate inline on the session
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 2), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

If `brownfield.enabled` is `true` in `config.yaml`, read and follow
`${CLAUDE_PLUGIN_ROOT}/resources/brownfield-guide.md` before writing. It overrides this
skill's file names, layout, and templates for legacy work.

Epics and story files are for new work; legacy-only tasks follow the existing convention.
Fill `## Legacy Touchpoints`, and before marking any story `ready-for-dev` run
`sh "${CLAUDE_PLUGIN_ROOT}/scripts/brownfield-check.sh" <output-folder>`. A story with a
violation stays `backlog`.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Implements the spirit of `bmad-create-epics-and-stories`. All methodology credit belongs to the BMAD Code Organization.
