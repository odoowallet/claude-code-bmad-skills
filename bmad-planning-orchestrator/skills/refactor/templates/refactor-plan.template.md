# Refactor Plan — {{PROJECT_NAME}}

**Version:** {{VERSION}} · **Date:** {{DATE}} · **Batch:** refactor-{{DATE}}
**Scope:** {{PATHS or whole repo}} · **Intent:** {{Scan / Target / Prep for epic N}}
**Scan:** refactor/scan.json ({{SOURCE_FILES}} source files, {{LOC}} code lines, {{MODULES}} modules)

> This plan decides what to restructure, where things go, and how to prove that behavior did
> not change. The dev tool does the refactor and writes `baseline.json` / `after.json`;
> `bmad:refactor` Verify re-scans and compares. Planning edits, moves and runs nothing.

## 1. Goal

**What hurts today:** {{slow changes in X, stories colliding on Y, bugs returning in Z}}
**Done means:** {{e.g. no import cycle; orders/ and billing/ change independently; no file over 500 lines in scope}}
**Out of scope:** {{what stays as it is, and why}}

## 2. Current structure

| Module | Files | Lines | Fan-in | Fan-out | Instability | Tests |
|--------|-------|-------|--------|---------|-------------|-------|
| {{src/app/orders}} | {{N}} | {{N}} | {{N}} | {{N}} | {{0.00}} | {{yes / partly / none}} |

```mermaid
{{MERMAID_FROM_SCAN}}
```

## 3. Findings

| RF | Kind | Paths | Evidence | Cost | Action | Tests | Risk | Decision | Story |
|----|------|-------|----------|------|--------|-------|------|----------|-------|
| RF-01 | {{R1–R11}} | {{PATHS}} | {{A/B/C}} | {{N commits / stories collided / bugs}} | {{refactoring from §5 / keep}} | {{covered / partly / none}} | {{low/medium/high}} | {{D-NNN / tactical / CQ-NNN}} | {{STORY or -}} |

**Dropped as false positives:** {{C-NNN → reason, or none}}

## 4. Target structure

### Options

| Option | Tree (short) | Pros | Cons | Resolves | Move cost |
|--------|--------------|------|------|----------|-----------|
| A {{by feature}} | {{orders/, billing/, shared/}} | {{…}} | {{…}} | {{RF-…}} | {{files, interfaces}} |
| B {{by layer}} | {{…}} | {{…}} | {{…}} | {{RF-…}} | {{…}} |

**Chosen:** {{A}} ({{D-NNN}}{{, ADR-NNN in architecture.md}}). **Why not the others:** {{…}}

### Target modules

| Module | Responsibility | Public API | May import |
|--------|----------------|------------|------------|
| {{src/app/orders}} | {{order lifecycle}} | {{orders/api.py}} | {{shared}} |

### Layer rules

| Layer | Paths | May import |
|-------|-------|------------|
| {{orders}} | {{`src/app/orders/**`}} | {{shared}} |
| {{shared}} | {{`src/app/shared/**`}} | - |

## 5. Move map

| From | To | Symbols | RF | Story | Shim |
|------|----|---------|----|-------|------|
| {{`src/app/utils.py`}} | {{`src/app/shared/text.py`}} | {{slugify, clean}} | {{RF-NN}} | {{N.M}} | {{keep / remove / none}} |

## 6. Approved API changes

| Interface / name | Change | Reason | Decision |
|------------------|--------|--------|----------|
| {{`path:name` or `GET /api/x`}} | {{renamed / signature / removed}} | {{RF-NN}} | {{D-NNN}} |

## 7. Approved removals

| Test | Reason | RF | Replacement | Decision |
|------|--------|----|-------------|----------|
| {{tests/test_x.py::test_y}} | {{tested the removed shim only}} | {{RF-NN}} | {{test id or -}} | {{D-NNN / tactical}} |

## 8. Safety net

| Area | Why (no / thin tests) | Characterization to record | Story |
|------|------------------------|----------------------------|-------|
| {{src/app/billing}} | {{no test imports it}} | {{invoice totals for 20 sample orders, CSV export}} | {{N.1}} |

## 9. Stories and waves

| Wave | Story | Kind | Owned scope | Risk | RF |
|------|-------|------|-------------|------|----|
| 1 | {{N.1 baseline + safety net}} | baseline | {{characterization test files, `<output>/refactor/`}} | low | - |
| 2 | {{N.2 split orders/service.py}} | expand | {{old file + new files}} | medium | {{RF-…}} |
| 3 | {{N.4 migrate callers — web}} | migrate | {{caller files}} | low | {{RF-…}} |
| {{last}} | {{N.9 remove shims + boundary guard}} | contract | {{shim files, guard config}} | medium | {{RF-…}} |

**Integration branch:** `integration/refactor-{{DATE}}`, separate from feature batches.
**In-flight collisions:** {{none / CQ-NNN: freeze / wait / re-scope}}

## 10. Test policy for this batch

- Baseline: full suite + characterization tests once, before any change → `baseline.json`.
- Each story: its Owned Scope tests, the tests that import what it changes, the
  characterization tests of its area.
- After each wave merge: conflict-zone tests + every characterization test.
- Final PR: full suite + `testing.final_pr_requirements` + boundary guard → `after.json` →
  Verify must PASS.

## 11. Verification

| Date | Structure (`diff`) | Behavior (`compare`) | Verdict | Follow-up |
|------|--------------------|----------------------|---------|-----------|
| | {{PASS/FAIL, n warn}} | {{PASS/FAIL}} | {{PASS/FAIL}} | {{CQ / correct-course story / RF follow-up}} |

## 12. Open questions

| CQ | Question | Affects |
|----|----------|---------|

## 13. Change log

| Version | Date | Change | Decision |
|---------|------|--------|----------|
| {{VERSION}} | {{DATE}} | Initial scan | {{D-NNN}} |
