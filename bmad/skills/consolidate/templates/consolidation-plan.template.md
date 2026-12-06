# Consolidation Plan — {{PROJECT_NAME}}

**Version:** {{VERSION}} · **Date:** {{DATE}} · **Batch:** consolidate-{{DATE}}
**Epics covered:** {{EPIC_NUMBERS}}
**Scan:** consolidation/scan.json ({{MIGRATION_COUNT}} migrations, {{TEST_FILE_COUNT}} test files)

> This plan only decides what to clean up and how to prove nothing was lost. The dev tool
> does the cleanup, writes `baseline.json` and `after.json`, and `bmad:consolidate` Verify
> compares them. Planning edits, runs and migrates nothing.

## 1. Findings

| CF | Kind | Paths | Evidence | Action | AC impact | Risk | Decision | Story |
|----|------|-------|----------|--------|-----------|------|----------|-------|
| CF-01 | {{M1–M6 / T1–T5}} | {{PATHS}} | {{A/B/C}} | {{squash/remove/merge/parametrize/re-enable/replace/keep}} | {{1.3 AC2 or none}} | {{low/medium/high}} | {{D-NNN / tactical / CQ-NNN}} | {{STORY or -}} |

**Dropped as false positives:** {{CF or scan line → reason, or none}}

## 2. Migration cut-off

| Data-keeping environment | Last applied migration | Source |
|--------------------------|------------------------|--------|
| {{production}} | {{MIGRATION}} | {{user / devops-plan.md}} |

**Cut-off:** {{MIGRATION}} ({{D-NNN}}). Nothing after it is squashed.
**Data migrations:** {{CF → keep / move to one-off script, per file}}
**Archive of old migrations:** {{tag or folder}}, removed after {{period}} in production.

## 3. Approved removals

| Test | Reason | CF | Replacement | Decision |
|------|--------|----|-------------|----------|
| {{tests/test_x.py::test_y}} | {{feature removed in 3.2 / identical to …}} | {{CF-NN}} | {{test id or -}} | {{D-NNN / tactical}} |

## 4. Cleanup stories and waves

| Wave | Story | Owned scope | Risk | CF |
|------|-------|-------------|------|----|
| 1 | {{N.1 baseline snapshot}} | `<output>/consolidation/` | low | - |
| 2 | {{N.2 migration squash}} | {{migration folder}} | high | {{CF-…}} |
| 3 | {{N.3 test cleanup — area}} | {{test paths}} | {{low/medium}} | {{CF-…}} |

**Integration branch:** `integration/consolidate-{{DATE}}` — separate from feature batches.

## 5. Test policy for this batch

- Baseline: full suite once, before any change → `baseline.json`.
- Each story: the tests in its Owned Scope plus tests that import what it changes.
- Final PR: full suite + `testing.final_pr_requirements` → `after.json` → Verify must PASS.

## 6. Verification

| Date | Baseline | After | Verdict | Follow-up |
|------|----------|-------|---------|-----------|
| | | | {{PASS/FAIL}} | {{CQ / correct-course story}} |

## 7. Open questions

| CQ | Question | Affects |
|----|----------|---------|

## 8. Change log

| Version | Date | Change | Decision |
|---------|------|--------|----------|
| {{VERSION}} | {{DATE}} | Initial scan | {{D-NNN}} |
