---
name: bmad-refactor
description: "Refactor PLANNING from a read-only analysis of the source (files, imports, git history) → refactor/refactor-plan.md with graded findings (RF-NN): large files, long functions, god files, import cycles, duplicated blocks, layer violations, churn hotspots, change coupling, misplaced files, Odoo addons missing a dependency. Proposes a target structure (modules, layer rules, Move map) for the user to pick, then behavior-preserving stories in expand → migrate → contract waves (shims keep callers working, so they run in parallel) with a before/after contract. Prep plans only what an upcoming epic needs. Use when the user says \"refactor\", \"/refactor\", \"restructure the code\", \"reorganize modules\", \"split this file\", \"god class\", \"circular imports\", \"tech debt\", \"module boundaries\", \"tái cấu trúc\", \"chia lại module\", \"tách file\", \"code rối\", \"phụ thuộc vòng\", \"nợ kỹ thuật\", \"sắp xếp lại source\". Intents: Scan, Target, Prep, Verify, Validate. PLANS only - never edits or moves code, or runs tests."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/refactor/`; a relative path below means that folder.

# BMAD Refactor (analyze the source, plan the reorganization)

**When:** the code is hard to change, many stories keep colliding on the same files, a
module has grown into everything, or before an epic that lands in a tangled area (**Prep**).
On an existing project run `bmad-document-project` first.

**Function:** read the source as it is, find where its structure costs the most, agree a
target structure with the user, and plan the move there as normal stories that **change no
behavior**. The plan is built so the refactor itself runs in parallel waves without merge
conflicts, and a before/after contract proves nothing changed.

## Scope Law (PLAN, never execute)

This skill does not:
- edit, move, rename, split or delete a source file, or add a shim;
- run code, tests, a build, a linter, a codemod or an import-graph tool of the project;
- check out branches or write anything to git (read-only `git log` is fine).

If tempted to "just split this file" or "quickly break the cycle", STOP. Write the finding,
the Move map row and the story, and hand it off. The dev tool does the work and writes the
behavior reports; this skill reads code, scans and reports only (**Verify**).

## Inputs

1. The repository, read-only: source files, `git log` (churn, change coupling). Paths from
   `refactor.paths` / `exclude` in `config.yaml`, else the whole repo minus vendored,
   generated and migration files.
2. `project-documentation.md`, `architecture.md` (components, ADRs, Shared Surfaces),
   `project-context.md`, `decision-log.md`, `cq-log.md`.
3. `stories/*.story.md`, `epics.md`, `sprint-status.yaml`, `parallelization-plan.md` (Owned
   Scope, what is in flight), `lessons-learned.md`.
4. What hurts, from the user: slow changes, bugs that keep returning, files every story
   touches. Ask once if not given; it sets the priority.

Output: `<output>/refactor/refactor-plan.md` (+ `scan.json`, `scan-after.json`, and the dev
tool's `baseline.json` / `after.json`). Prose in the user's language.

## Intents

### Scan → findings
Use TodoWrite with these steps.
1. **Scan:** `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/refactor/scripts/refactor_check.py" scan --json <output>/refactor/scan.json`
   It reads files and `git log` only. Rules and thresholds: REFERENCE.md §2. When stories
   exist, also run `hotspot-check.py` (`bmad-parallel-plan`); its hotspots are R10 findings.
2. **Confirm by reading the code.** Every candidate you keep, you opened. Grade honestly
   (A = the user or a report confirmed it, B = read from the files / git, C = heuristic); never
   promote C to A. Drop false positives with the reason (REFERENCE.md §3: generated code,
   framework conventions, type-only cycles, boilerplate).
3. **Findings `RF-NN`** (REFERENCE.md §1): kind, paths, grade, the cost it causes (churn,
   collisions, bugs, a cycle that blocks splitting), proposed refactoring (§5), risk, and
   whether tests cover it (`summary.noTestModules`, the stories' Testing sections).
4. Write the plan's §1–3 (goal, current structure with the scan's Mermaid module graph,
   findings) and rank by **cost × ease**: hotspots and cycles first, cosmetic last. Then go on
   to Target unless the user only wanted the analysis.

### Target → target structure, Move map, stories
1. **Options.** When the reorganization is not obvious, offer 2–3 target structures
   (REFERENCE.md §4: by layer, by feature, ports and adapters, modular monolith), each with
   pros / cons, what it costs to get there, and which RFs it resolves. Recommend one. The
   choice is **strategic**: the user decides (D-ID). Where `architecture.md` exists, the
   chosen structure is an ADR there too (`bmad-architecture` Update).
2. **Target modules** (responsibility, public API, may import) and **Layer rules** (machine-
   read by the scanner, R6). Re-run the scan with the rules to count today's violations.
3. **Move map:** every file or symbol that moves, `From → To`, with the RF, the story and the
   shim policy. **Approved API changes:** every public name or interface that changes on
   purpose, with its D-ID. Anything not in these two tables must not change.
4. **Safety net first.** In-scope code with no test gets a characterization story before any
   move: it records current outputs, it does not judge them.
5. **Plan the stories** (REFERENCE.md §6) as an epic "Refactor <date>" in `epics.md`, then
   hand to `bmad-epics-and-stories`:
   - wave 1: **baseline + safety net** (characterization tests, `baseline.json`);
   - **expand**: each new module created, the old path left as a shim that re-exports it;
     a file being split is owned by exactly one story;
   - **migrate**: callers switched to the new path, one story per area, disjoint Owned Scope;
   - **contract**: shims removed and a boundary guard added (import rules in CI), last
     wave, alone.
   Every story carries the behavior contract (REFERENCE.md §7) as LOCKED ACs and never mixes
   a refactor with a feature or a bug fix.
6. **Batch and tests:** its own batch (`integration/refactor-<date>`), not mixed with feature
   waves; no in-flight feature story may own a path in the batch (check
   `scripts/scope-conflict-check.sh`; a collision is a CQ: freeze, wait or re-scope). Test
   policy in REFERENCE.md §8. Route `bmad-epics-and-stories` → `bmad-sprint-planning` →
   `bmad-parallel-plan` → `bmad-handoff`.

### Prep (preparatory refactoring for an upcoming epic)
"Make the change easy, then make the easy change" (Kent Beck). For the next epic's stories (or its PRD
slice): scan only their Owned Scope and what it imports (`--paths`), plus `hotspot-check.py`.
Plan only the refactors that let those stories have disjoint scope or remove a cycle or god
file they would all edit. They become foundation stories in wave 1 of **that** feature batch,
with the same behavior contract. Everything else waits for a full Scan.

### Verify
After the batch's last merge, with the integration branch checked out (by the user or the
dev tool; this skill never checks out):
1. `… refactor_check.py scan --json <output>/refactor/scan-after.json`, then
   `… refactor_check.py diff <output>/refactor/scan.json <output>/refactor/scan-after.json --plan <output>/refactor/refactor-plan.md`
   Structure: targeted RFs resolved, no new cycle or layer violation, no public name lost
   outside the Move map / Approved API changes, no importer left on a removed shim.
2. `… refactor_check.py compare <output>/refactor/baseline.json <output>/refactor/after.json --plan …`
   Behavior: every baseline-passing test passes, characterization outputs and interfaces are
   unchanged. Failures at baseline are pre-existing, never blamed on the refactor.
Record both verdicts in the plan. **PASS** → the batch may go to its final PR. **FAIL** → a
lost name or changed output is a CQ (approve it, or a fix story via `bmad-correct-course`);
a RF still reported is a follow-up row, not a failure.

### Validate
Delegate to the `readiness-auditor` (see below) with REFERENCE.md §10 as the checklist.

## Decisions → decision-log.md

**Strategic** (the user decides, `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/update-status.sh" decision`,
Affects: `RF-NN`, story IDs): the target structure; every row of Approved API changes; a
move without a shim (big-bang); deleting code believed dead; refactoring the legacy zone;
freezing feature work on the batch's paths. **Tactical** (one line): extracting functions
inside one file, merging identical helpers inside one module, moving a misplaced file behind
a shim, breaking a type-only cycle, naming new internal modules. With `cq.preflight: auto`
the AI may decide tactical ones Provisionally; strategic ones never.

## Open questions → CQ

Whether code is really unused, which callers outside the repo use a public name (other
services, plugins, scripts), whether a behavior the characterization records is a bug or a
feature: raise a CQ with `bmad-cq`, cite `[Source: cq-log.md#CQ-NNN (provisional)]`. A story
with an Open CQ stays `backlog`.

## Prevention (planning rules other skills follow)

- `bmad-architecture`: the Layer rules and the boundary guard of the last refactor are part
  of the architecture; new modules follow them.
- `story-author`: a story adding a file in a module named by Layer rules imports only what
  the rules allow; a story that would break one raises a CQ.
- `bmad-parallel-plan`: when decoupling a hotspot needs more than one small foundation story,
  point to `bmad-refactor` Prep.

## Night mode (`bmad-night`)

Scan, Prep and Verify are night-safe: the scanner reads files and `git log` and writes only
`<output>/refactor/`. At night findings, options and draft stories are written as `backlog`;
the target structure, every Approved API change, deleting code and anything in the legacy
zone are **parked** as Open CQs with a brief, never decided; a Verify FAIL becomes morning
items. Queue it as "refactor scan" or "verify the refactor".

## Validate runs on a stronger model

The planning session runs on sonnet. **Validate** (and any "review / check this
artifact" request) is delegated to the `readiness-auditor` subagent, which runs on opus
in its own context: spawn it with domain `artifact`, the artifact path(s), this skill's
`SKILL.md` (and `REFERENCE.md` if it holds the checklist) as the checklist source, and a
report path `{outputFolder}/audit/validate-<artifact>-<date>.md`. Present its verdict and
findings; apply fixes only after the user agrees. Do not validate inline on the session
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 2), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

If `brownfield.enabled` is `true`, read `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/brownfield-guide.md`
first. In protect mode the scanner leaves the legacy zone out. Refactoring it needs
`refactor.legacy: true` AND a decided CQ that names the legacy paths; each is then a Legacy
Touchpoint. When the user asks to refactor legacy code, raise that CQ first. With
`brownfield.publish: export` or `publish.mention_bmad: false`, no RF / CQ / D id and no BMAD
name reaches code, shim comments, branch names or commit messages: shims say "moved to
`<new path>`" in plain words.

## Reference

- [REFERENCE.md](REFERENCE.md): finding record, detection rules, false positives, target
  structure options and table formats, refactoring catalog, story shapes and waves, behavior
  contract and report schema, batch test policy, boundary tools per stack, validate checklist
- [templates/refactor-plan.template.md](templates/refactor-plan.template.md) ·
  [templates/behavior-report.template.json](templates/behavior-report.template.json)
- `bmad-document-project` · `bmad-architecture` · `bmad-epics-and-stories` · `bmad-parallel-plan` · `bmad-cq` · `bmad-correct-course`

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow; it builds on `bmad-document-project` and the architect's role); it plans the refactor and hands it off, in the BMAD spirit of planning before implementation. All methodology credit belongs to the BMAD Code Organization.
