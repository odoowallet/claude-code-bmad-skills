---
name: consolidate
description: |
  Consolidation PLANNING for migrations and tests that piled up over many sprints and coding
  rounds. Read-only scan → consolidation-plan.md with graded findings (CF-NN): columns added
  then dropped, tables changed in many migrations, data migrations, migration count over the
  threshold, skipped tests, duplicate or identical tests, tests of removed code, tests with
  no assertion. Accepted findings become cleanup stories with a before/after verification
  contract (schema equality, every baseline-passing test still passes or is an approved
  removal, no AC loses its test, upgrade from the production head is a no-op), run in their
  own consolidation batch. Also plans the pre-release collapse of migrations an integration
  batch created before its final PR, and checks the before/after reports the dev tool writes.
  Use when the user says "consolidate", "/consolidate", "squash migrations", "too many
  migrations", "clean up migrations", "clean up tests", "redundant tests", "duplicate tests",
  "dead tests", "skipped tests", "test debt", "migration debt", "hardening sprint", "dọn
  migration", "gộp migration", "dọn test", "test dư", "test trùng", "migration dư".
  Intents: Scan, Pre-release, Verify, Validate.
  PLANS only - never edits, squashes or deletes migrations or tests, migrates a database, or runs tests.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, TodoWrite
effort: medium
---

# BMAD Consolidate (migration and test hygiene)

**When:** after an epic (or a release) is done and no feature wave is in flight; before a
milestone such as GA; when `bmad:help` suggests it. **Pre-release** runs before the final PR
of an integration batch.

**Function:** every sprint adds migrations and tests. Over many rounds some cancel out (a
column added then dropped), some pile on one table, and some tests protect code that no
longer exists, are skipped, or duplicate each other. This skill finds them, lets the user
decide what goes, and plans the cleanup as normal stories with a **before/after contract**,
so nothing is lost on the way.

## Scope Law (PLAN, never execute)

This skill does not:
- edit, squash, rename, archive or delete a migration or a test file;
- connect to a database, migrate one, dump a schema, or run tests;
- touch application code or git.

If tempted to "just squash it" or "check whether the tests still pass", STOP. Write the story
and the verification contract, and hand it off. The dev tool does the work, produces the
before/after reports, and this skill only reads them (**Verify**).

## Inputs

1. The repository, read-only: migration and test folders (auto-detected, or
   `consolidate.migration_dirs` / `test_dirs` in `config.yaml`).
2. `stories/*.story.md` (ACs, Owned Scope, status), `epics.md`, `sprint-status.yaml`,
   `parallelization-plan.md`, `retrospectives/`.
3. `architecture.md` (data model, Shared Surfaces), `devops-plan.md` (environments and how
   migrations are applied: which environments keep their data).
4. `project-context.md`, `decision-log.md`, `cq-log.md`, `config.yaml` (`testing:`,
   `consolidate:`, `brownfield:`).

Output: `<output>/consolidation/consolidation-plan.md` (+ `scan.json`, and the dev tool's
reports). Prose in the user's language.

## Intents

### Scan → `consolidation/consolidation-plan.md`
Use TodoWrite with these steps.
1. **Inventory:** run the read-only scanner
   `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/consolidate/scripts/consolidate_check.py" scan --json <output>/consolidation/scan.json`
   It reads files only. Detection rules are in REFERENCE.md §2–3.
2. **Confirm each candidate by reading the files.** Keep the evidence grade honest (A = the
   user or a report confirmed it, B = read from the files, C = heuristic). Never promote a C
   to an A. Drop false positives and say why.
3. **Findings `CF-NN`:** kind (M1–M6, T1–T5), paths, grade, proposed action (squash, remove,
   merge, parametrize, re-enable, replace, keep), the **AC impact** (which story ACs the
   test protects, from the story files), and the risk.
4. **Migration cut-off.** A migration may be squashed only if every environment that keeps
   data (production, staging, long-lived dev) has applied it. Only the user knows that:
   raise a CQ naming the candidate cut-off migration and the environments from
   `devops-plan.md`. Data migrations (M4) are never dropped silently.
5. **Removals the user decides.** A test that is the only protector of an AC is removed only
   with a replacement, or by the user's decision. Every removal goes in the plan's
   **Approved removals** table (test id, reason, CF, replacement, D-ID).
6. **Plan the cleanup stories** (REFERENCE.md §5) as a new epic "Consolidation <date>" in
   `epics.md`, then hand to `bmad:epics-and-stories` to compile them:
   - **Baseline story (wave 1):** the dev tool records `baseline.json` before any change.
   - **Migration squash story:** alone in its wave, `Risk: high` or above, owns the whole
     migration folder, keeps the old files archived until production is stable.
   - **Test cleanup stories:** one per area, disjoint Owned Scope.
   - Every story carries the verification contract as LOCKED ACs (REFERENCE.md §4).
7. **Batch and tests:** the stories run as their own batch (integration branch
   `integration/consolidate-<date>`), never mixed with feature waves. Test policy for this
   batch: full suite at baseline, each story runs the tests in its own Owned Scope, full
   suite + `after.json` + Verify at the final PR. Write this into the plan and the stories.
8. Log decisions; route to `bmad:epics-and-stories` → `bmad:sprint-planning` →
   `bmad:parallel-plan` → `bmad:dev-handoff`.

### Pre-release (collapse a batch's own migrations)
Before the final PR of an integration batch (`testing.integration_branch`, per epic or
release), list the migrations the batch added that **no shared environment has applied
yet** (user confirms via CQ if unsure). If several touch the same table, or cancel out,
plan ONE story in the final wave: collapse them into one migration per table group, same
verification contract, no change to migrations already on `main`. `bmad:parallel-plan`
points here when `consolidate.prerelease_squash` is true.

### Verify (read the dev tool's reports)
After the dev tool wrote `baseline.json` and `after.json` (schema in REFERENCE.md §6):
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/consolidate/scripts/consolidate_check.py" compare <baseline.json> <after.json> --plan <output>/consolidation/consolidation-plan.md`
It compares files only. Record the verdict in the plan's Verification section:
- **PASS** → the batch may go to its final PR.
- **FAIL** → for each line: a missing approved removal is a CQ; a lost AC or schema
  difference is a fix story via `bmad:correct-course`. Tests already failing at baseline are
  listed as pre-existing and never blamed on the cleanup.

### Validate
Delegate to the `readiness-auditor` (see below) with REFERENCE.md §8 as the checklist.

## Decisions → decision-log.md

The migration cut-off, squashing anything in production, removing a test that is an AC's
only protector, dropping or moving a data migration, and including the legacy zone are
**strategic**: the user decides (`bash "${CLAUDE_PLUGIN_ROOT}/scripts/update-status.sh" decision`,
Affects: `CF-NN`, story IDs). Merging identical tests, deleting tests of removed code with a
cited deletion, and re-enabling a skipped test are tactical. With `cq.preflight: auto` the AI
may decide tactical ones Provisionally; strategic ones are never decided for the user.

## Open questions → CQ

Which environments applied which migrations, whether a skipped test is still wanted, whether
a feature behind a dangling test was removed on purpose: raise a CQ with `bmad:cq`, cite
`[Source: cq-log.md#CQ-NNN (provisional)]`. A story with an Open CQ stays `backlog`.

## Prevention (planning rules other skills follow)

- `story-author`: when a story's migration changes a table that an unreleased migration in the
  same batch already changes, the Dev Notes say so, so the Pre-release collapse finds it.
- `bmad:parallel-plan`: the final-PR checklist includes "collapse this batch's unreleased
  migrations (bmad:consolidate Pre-release)" when `consolidate.prerelease_squash` is true.
- `bmad:help`: suggests Scan after `consolidate.every_epics` epics are done since the last plan.

## Night mode (`bmad:night`)

Scan and Verify are night-safe: the scanner and `compare` read files only and write only
`<output>/consolidation/`, which the night floor allows. Queue them ("consolidation scan",
"verify the consolidation reports"), or let `night.initiative: planning` pick them
(`skills/night/REFERENCE.md` §3 item 8b). At night:
- tactical calls (merge identical tests, delete tests of removed code with a cited
  removal, re-enable a skip) follow the normal rules;
- the migration cut-off, any squash of applied migrations, removing an AC's only test and
  data-migration handling are **parked** as Open CQs with a brief, never decided;
- every cleanup story stays `backlog`, and a Verify FAIL becomes morning items (CQ or a
  `backlog` fix story), never a re-run.
Pre-release needs the user to confirm which environments applied what, so it waits for the
morning unless that is already a decided CQ.

## Validate runs on a stronger model

The planning session runs on sonnet. **Validate** (and any "review / check this
artifact" request) is delegated to the `readiness-auditor` subagent, which runs on opus
in its own context: spawn it with domain `artifact`, the artifact path(s), this skill's
`SKILL.md` (and `REFERENCE.md` if it holds the checklist) as the checklist source, and a
report path `{outputFolder}/audit/validate-<artifact>-<date>.md`. Present its verdict and
findings; apply fixes only after the user agrees. Do not validate inline on the session
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 2), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

If `brownfield.enabled` is `true`, read `${CLAUDE_PLUGIN_ROOT}/resources/brownfield-guide.md`
first. In protect mode, Scan covers only paths created by BMAD stories; the legacy zone is
included only with `consolidate.legacy: true` AND a decided CQ, and each legacy path is a
Legacy Touchpoint. With `brownfield.publish: export`, nothing under the output folder is
committed and no CF/CQ/D id may reach code, migration names or commit messages.

## Reference

- [REFERENCE.md](REFERENCE.md): detection rules (migrations, tests), verification contract,
  story shapes, framework squash notes for the dev tool, report schema, test policy for the
  batch, validate checklist
- [templates/consolidation-plan.template.md](templates/consolidation-plan.template.md) ·
  [templates/verification-report.template.json](templates/verification-report.template.json)
- `bmad:epics-and-stories` · `bmad:parallel-plan` · `bmad:cq` · `bmad:correct-course` · `bmad:retrospective`

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow); it plans consolidation and hands it off, in the BMAD spirit of planning before implementation. All methodology credit belongs to the BMAD Code Organization.
