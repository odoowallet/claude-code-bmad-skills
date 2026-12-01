# bmad:consolidate — Reference

Planning reference. Everything here is a requirement or guidance written into stories; the
dev tool executes it. Nothing in this file is run by the plugin.

## 1. Finding record (`CF-NN`)

| Field | Content |
|-------|---------|
| Kind | M1–M6 (migrations) or T1–T5 (tests), see §2–3 |
| Paths | exact files and lines |
| Evidence | A confirmed (user, report) · B read from the files · C heuristic |
| Action | squash · remove · merge · parametrize · re-enable · replace · keep (with reason) |
| AC impact | story ACs protected by the test (`1.3 AC2`), or `none` |
| Risk | low / medium / high; migration squash in production is always high |
| Decision | tactical (one line) or strategic D-ID; CQ while open |
| Story | owning cleanup story once compiled |

## 2. Migration detection

| Kind | Signal | Typical action |
|------|--------|----------------|
| M1 | column added in one migration, dropped in a later one | both disappear in the squash |
| M2 | table created, later dropped | both disappear in the squash |
| M3 | one table changed in ≥ `consolidate.table_change_threshold` (default 4) migrations | squash into one per table group |
| M4 | data migration (RunPython, RunSQL, `op.execute`, INSERT/UPDATE/DELETE, `execute`) | keep, or move to a one-off script that already ran everywhere; never drop silently |
| M5 | more than `consolidate.migration_threshold` (default 50) files | baseline squash up to the cut-off |
| M6 | same column altered in ≥ 3 migrations | squash |

The scanner understands SQL, Django, Rails, Alembic, Laravel and Knex patterns by text. It is
evidence B at best: generated SQL, ORM auto-migrations and raw strings can hide operations.
Rollback halves are ignored: `*.down.sql` files (golang-migrate style pairs), Alembic
`downgrade()`, Rails `def down`, Knex/Laravel `down`, and `-- +migrate Down` sections.
Constraint and index clauses (`ADD CONSTRAINT`, `DROP INDEX` …) are not columns.

**Cut-off rule.** Squash only migrations that every data-keeping environment has applied.
Migrations after the cut-off stay untouched. The cut-off is a strategic user decision.

## 3. Test detection

| Kind | Signal | Typical action |
|------|--------|----------------|
| T1 | skip / xfail / `it.skip` / `xit` / `@Disabled` (B); a runtime `t.Skip` / `pytest.skip` / `test.skip` not visibly guarded (C). Skips guarded by a condition (missing env var, short mode, platform, missing tool, `skipif`) are deliberate and only counted | re-enable, delete with reason, or keep with owner + re-enable trigger |
| T2 | same test name twice in one file (Python: only the last runs) | rename or merge |
| T3 | test imports a local module or relative file that no longer exists | delete if the feature was removed on purpose (cite the story / D-ID); else a bug → `bmad:investigate` |
| T4 | identical test bodies (Python AST, ≥ 3 statements) | keep one, or parametrize |
| T5 | test with no assertion (Python) | add an assertion or delete |

Also look (by reading, not the scanner) for: fixtures and factories copied between files;
several stories that wrote tests for the same AC at different levels with no added value;
e2e tests that duplicate an integration test of the same behavior.

## 4. Verification contract (LOCKED ACs on every cleanup story)

Before (the baseline story, once per batch, before any change):
1. The dev tool records `consolidation/baseline.json` (§6) on the batch's start commit:
   full test inventory with status, schema dump hash of a fresh DB built from the current
   migrations, and AC coverage (story, AC → test ids) taken from the stories' Testing sections.

After (each story, and again for the whole batch at its final PR):
1. **Schema equality:** a fresh DB built from the new migration set has the same schema as
   the baseline (normalized dump, hash equal). Seeds and reference data are equal too.
2. **Upgrade path:** on a copy of production (or the oldest data-keeping environment) at the
   current head, applying the new migration set is a no-op and the framework's migration
   history marks the replaced migrations as applied.
3. **Tests:** every test that passed at baseline passes after, or is in Approved removals.
   Tests failing at baseline are pre-existing and listed, not blamed.
4. **AC protection:** every story AC that had a passing test at baseline still has one.
5. **Rollback:** the old migration files stay archived (tag or folder named in the plan)
   until production ran the new set for the period the user set; the rollback step is
   written in the story.
6. The dev tool writes `consolidation/after.json`; `bmad:consolidate` Verify compares.

## 5. Story shapes

| Story | Wave | Owned scope | Risk | Notes |
|-------|------|-------------|------|-------|
| Baseline snapshot | 1, alone | `<output>/consolidation/` reports only | low | no code change; full suite once |
| Migration squash | own wave, alone | the whole migration folder + migration history config | high or critical | cut-off D-ID cited; data migrations handled per CF |
| Test cleanup (per area) | parallel | the test files of that area | low–medium | Approved removals cited per test |
| Fixture merge | after test cleanup | shared fixture files | medium | conflicts with any story touching those fixtures |
| Pre-release collapse | last wave of a feature batch | the batch's new migrations only | high | §7 |

Each story still follows the story contract (`bmad:epics-and-stories`): cited Dev Notes
(`[Source: consolidation/consolidation-plan.md#CF-NN]`), Tasks mapped to ACs, Testing with the
batch run policy, Owned Scope. Size: one dev-day; split a big test cleanup by area.

**Test policy for a consolidation batch** (overrides `testing:` for this batch only, written
into the plan): full suite at baseline; each story runs the tests in its own Owned Scope plus
the tests that import what it changes; the final PR runs the full suite, writes `after.json`,
and waits for Verify PASS.

## 6. Report schema (written by the dev tool)

See [templates/verification-report.template.json](templates/verification-report.template.json).

| Field | Meaning |
|-------|---------|
| `schemaVersion` | 1 |
| `kind` | `baseline` or `after` |
| `batch` | `consolidate-<date>` |
| `commit` | commit the report describes |
| `schema.sha256`, `schema.dumpFile` | hash and path of the normalized schema dump of a fresh DB |
| `migrationsChanged` | `after` only: true when migration files changed |
| `upgradeFromCurrent.result` | `after` only: `no-op` when applying the new set on a production copy changed nothing |
| `tests[]` | `{id, status: passed/failed/skipped, file}` for every test |
| `acCoverage[]` | `{story, ac, tests[]}` |

`compare` exit codes: 0 PASS · 2 FAIL · 1 unreadable input.

## 7. Framework notes for the dev tool (cite in Dev Notes, never run here)

| Framework | Squash approach to plan | Production history |
|-----------|-------------------------|--------------------|
| Django | `squashmigrations` → new migration with `replaces`; keep old until all envs applied the squash, then remove | `replaces` marks it applied |
| Rails | load from `schema.rb`/`structure.sql`; new baseline migration; delete old ones after the cut-off | `schema_migrations` keeps versions |
| Alembic | new base revision with the full schema; `down_revision = None`; old chain archived | `alembic stamp` the new head on existing DBs |
| Flyway | `baselineVersion` at the cut-off; new `B`/`V` script for fresh installs | `baselineOnMigrate` for existing DBs |
| Prisma | `migrate diff` → one baseline migration | `migrate resolve --applied` on existing DBs |
| Laravel | `schema:dump --prune` | dump + `migrations` table |
| Odoo / module upgrades | collapse `migrations/<version>/` scripts only below the oldest supported version | module version in `ir_module_module` |

## 8. Validate checklist

- [ ] Scan output and confirmed findings agree; false positives are dropped with a reason.
- [ ] Every CF has kind, paths, grade, action, AC impact, risk and a decision or open CQ.
- [ ] The migration cut-off is a strategic D-ID naming the environments; nothing after it is squashed.
- [ ] Data migrations (M4) each have an explicit plan.
- [ ] Approved removals lists every test to delete, with reason, CF, replacement or D-ID.
- [ ] No AC loses its only test without a replacement or a user decision.
- [ ] Stories: baseline story in wave 1; squash story alone in its wave with Risk high+;
      disjoint Owned Scope; verification contract present as LOCKED ACs.
- [ ] Batch is separate from feature waves; its test policy is written.
- [ ] Brownfield: no legacy path without `consolidate.legacy: true` and a decided CQ;
      export mode keeps ids out of code and migration names.
