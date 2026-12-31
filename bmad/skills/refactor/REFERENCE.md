# bmad-refactor — Reference

Planning reference. Everything here is a requirement or guidance written into the plan and
the stories; the dev tool executes it. Nothing in this file is run by the plugin except the
read-only `refactor_check.py`.

## 1. Finding record (`RF-NN`)

| Field | Content |
|-------|---------|
| Kind | R1–R11, see §2 |
| Paths | exact files (and `file:line` for functions and blocks) |
| Evidence | A confirmed (user, report) · B read from the files / git · C heuristic |
| Cost | what it costs today: churn (commits / 6 months), stories that collided on it, bugs or CQs that came from it, a cycle that blocks a split |
| Refactoring | from the catalog (§5): extract function, split file, move behind shim, break cycle, extract shared helper, introduce boundary, merge modules, keep |
| Tests | covered (which tests) · partly · none → safety-net story first |
| Risk | low / medium / high; public-interface changes and moves without a shim are at least high |
| Decision | tactical (one line) or strategic D-ID; CQ while open |
| Story | owning story once compiled |

Scanner candidates are numbered `C-NNN` in `scan.json`. Only confirmed ones become `RF-NN`;
note the `C-NNN` it came from, so a re-scan can be compared.

## 2. Detection (`refactor_check.py scan`)

| Kind | Signal (default threshold, `config.yaml` → `refactor:`) | Grade | Typical refactoring |
|------|--------------------------------------------------------|-------|---------------------|
| R1 | file over `file_lines` code lines (500); a data / translation / constants file is grade C with a "often fine large" note | B | split by responsibility |
| R2 | function / method over `function_lines` (80). Python by AST; brace languages by header + brace matching | B / C | extract functions |
| R3 | god file: over `top_level_defs` definitions (30) in a file over 60 % of `file_lines`, or fan-in AND fan-out ≥ `fan` (10; not for Go, whose edges are per package) | C | split into cohesive modules |
| R4 | import cycle: files (static imports; `TYPE_CHECKING`, type-only and function-local imports ignored), modules (names the **weakest edge**: the hop with fewest file links, the cheapest cut), Odoo addon `depends` | B | break cycle |
| R5 | the same block (≥ `dup_lines` normalized lines, 8) in two or more places; copies of one block are one finding | B | extract shared helper, or keep |
| R6 | import that breaks the plan's **Layer rules** (§4) | B | invert the dependency, or move code |
| R7 | hotspot: among the 10 files with most `churn × size` in `churn_months` (6), and also R1 / R2 / R3. A shared data file (i18n, constants) here is a collision point: split it per feature | B | refactor here first |
| R8 | change coupling: two files in different modules changed together in ≥ `cochange_min` commits (5) and in ≥ 50 % of the rarer one's commits; commits touching > 30 files and shared data files ignored | C | merge into one module, or make the contract explicit |
| R9 | misplaced file: ≥ 70 % of its imports and importers (≥ 4) are in one other module, ≤ 1 in its own, it imports from that module AND ≥ 2 files there use it (a shared library used everywhere is not misplaced; Go skipped) | C | move behind shim |
| R10 | parallel hotspot: a path in the Owned Scope of ≥ `parallel.hotspot_min` stories (`hotspot-check.py`, not the scanner) | B | split the file so each story owns a part, or a registry pattern |
| R11 | Odoo: a file imports `odoo.addons.<x>` while its addon does not depend on `<x>` (directly or through its depends) | B | add the dependency, or move the shared code to a base addon |

Imports resolved: Python (absolute, relative, `odoo.addons.*`), JS / TS (relative, each app's
`tsconfig` / `jsconfig` `paths`, `@/` → the app's `src/`), Go (`go.mod` module path → package
folder), Dart (`package:<pubspec name>/…`, relative, `export` as re-export). Other languages
get R1, R2 (grade C), R5, R7, R8 only.

**Apps** of a monorepo are folders (up to 4 deep) with their own manifest (`package.json`,
`go.mod`, `pubspec.yaml`, `pyproject.toml`, `Cargo.toml`, `pom.xml`, `build.gradle(.kts)`,
`composer.json`, `Gemfile`, `__manifest__.py`). **Modules** are named inside each app: the
folder just below where the tree branches (single-child folders and `src`, `lib`,
`packages`, `internal`, `addons`, … are walked through; a module with > 40 % of the files is
split one level deeper); an Odoo addon is one module. `refactor.module_depth: N` uses the
first N folders instead.

**Tests** (kept out of R1–R3, R5, R9, used for "tested"): `tests/`, `__tests__/`, `spec/`,
`e2e/`, `smoke/`, `playwright/`, `cypress/`, mocks, fixtures, `testdata/`, `integration_test/`,
`test_*.py`, `*_test.*`, `*.test.*`, `*.spec.*`, `*.stories.*`. A module is tested when a test
lives in it or imports it (Go: a `_test.go` in the package). Left out entirely:
`node_modules`, virtualenvs, build output, migrations, minified, `*_pb2.py`, `*.g.dart`,
`*.pb.go`, `*.d.ts`, files marked generated, the output folder, and (brownfield protect) the
legacy zone. In `scan.json`, Go edges point at the package folder (`dir/`).

`scan.json` also holds per file: lines, definitions, fan-in / fan-out, churn, public names
(Python top-level names or `__all__`, names a shim re-imports, `export`s), re-exports; per
module: files, lines, fan-in, fan-out, instability (fan-out ÷ (fan-in + fan-out)); a
Mermaid module graph; `summary.noTestModules` (modules no test file imports).

## 3. Confirming candidates (read before you keep one)

Typical false positives, drop them with the reason:
- generated or vendored code the filters missed; schema, fixtures, translations, constants;
- files that are large **by framework convention** and fine that way (Django `models.py` with
  many small models, an Odoo model file per business object, a route table, a DTO file);
- long functions that are a flat `switch` / mapping table, or a test's data setup;
- cycles through type hints only, or through a plugin registry the framework resolves late;
- duplicates that are boilerplate (license header, CLI argument setup), or copies meant to
  diverge (two plugins that ship separately, generated editions): keep, with the reason;
- churn from mass renames, formatting runs or dependency bumps.

Also look, by reading (not the scanner), for: dead code (no caller, no route, no entry point:
deleting it is strategic, raise a CQ when unsure), business rules copied into several layers,
one concept named three ways, configuration read in many places, and a "utils" module that
everything imports.

## 4. Target structure

**Options to offer** (pick the 2–3 that fit; show what the tree would look like):

| Option | Fits when | Costs |
|--------|-----------|-------|
| By layer (presentation / application / domain / infrastructure) | a small app, one team, few features | features spread over every layer |
| By feature (vertical slices: `billing/`, `orders/`, each with its own layers) | many features, parallel work per feature (best for disjoint Owned Scope) | shared code needs a clear `shared/` with rules |
| Ports and adapters (domain in the middle, adapters at the edge) | heavy integrations, a domain worth protecting | more files, interfaces to maintain |
| Modular monolith (feature modules with a public API each, no reaching inside) | a large codebase several teams change | strict boundaries, a guard in CI |
| Framework units (Odoo addons, Django apps, Nx / workspace packages) | the framework already has a unit of modularity | the unit's own rules (`depends`, app registry) |

Choose against the RFs it resolves, the move cost (files touched, interfaces changed), and
how well it gives future stories disjoint scope. Record the choice as a strategic D-ID and,
when `architecture.md` exists, as an ADR.

**Machine-read tables** in `refactor-plan.md` (keep the headers exactly):

`## Layer rules` — each source file belongs to the first layer whose paths match it.
```
| Layer | Paths | May import |
|-------|-------|------------|
| web | `src/app/web/**` | application, domain |
| application | `src/app/application/**` | domain |
| domain | `src/app/domain/**` | - |
| infra | `src/app/infra/**` | domain, application |
```
`May import`: layer names, `-` for none, `*` for any. A layer may always import itself.

`## Move map` — what moves; anything not listed keeps its path.
```
| From | To | Symbols | RF | Story | Shim |
|------|----|---------|----|-------|------|
| `src/app/utils.py` | `src/app/shared/text.py` | slugify, clean | RF-04 | 9.3 | keep |
| `src/app/legacy/` | `src/app/orders/` | all | RF-02 | 9.4 | remove |
```
`Shim`: `keep` (the old path re-exports and stays after this batch, for callers outside the
repo; a later batch removes it), `remove` (this batch's contract story deletes it once no
caller is left), `none` (big-bang, strategic). A folder row moves everything below it.
`diff` fails when a `remove` shim still exists, and warns while a shim still has importers.

`## Approved API changes` — public names or interfaces that change on purpose.
```
| Interface / name | Change | Reason | Decision |
|------------------|--------|--------|----------|
| `src/app/orders/api.py:place_order` | signature: adds `channel` | RF-07 | D-012 |
```

## 5. Refactoring catalog → what the story says

| Refactoring | Story content (Dev Notes) | Owned Scope |
|-------------|---------------------------|-------------|
| Extract function | the function, the parts to extract, names; no signature change | the one file |
| Split file | the target files and what goes where (by responsibility, list the symbols); the old file becomes a shim that re-exports them | the old file + the new files |
| Move behind shim | Move map rows; old path re-exports (`from new import *` / `export * from`), with a "moved to" comment and a deprecation warning only if the project already uses them | old + new path |
| Migrate callers | the callers of one area switch to the new path; no other edit | those callers only |
| Break cycle | which edge to cut and how: move the shared part down into a lower module, dependency inversion (an interface in the lower module, implemented above), or merge the two when they are one concept | the files on the cut edge + the new interface file |
| Extract shared helper | one implementation in `shared/` (or the lower module), each copy replaced by a call; copies that differ in behavior are not merged | the new helper + each copy's file |
| Introduce boundary | the boundary guard (§9) configured with the Layer rules, in the project's existing lint / CI config, failing on new violations only | the guard config file |
| Merge modules | two modules that always change together become one (R8), with shims | both modules |
| Rename / move package (big-bang) | one mechanical change with the language's refactoring tool or a codemod, described exactly; no shim possible or wanted (strategic) | every file touched: alone in its wave |

Never in a refactor story: a feature, a bug fix, a dependency upgrade, a formatting run over
unrelated files. A bug found while refactoring goes into the Dev Agent Record and becomes a
`bmad-investigate` case; the refactor keeps the current behavior.

## 6. Story shapes and waves (expand → migrate → contract)

| Story | Wave | Owned Scope | Risk | Notes |
|-------|------|-------------|------|-------|
| Baseline + safety net | 1 | new characterization test files + `<output>/refactor/` reports | low | records current outputs as they are; writes `baseline.json` |
| Expand: split / extract / move (one per target module) | 2 | the files it splits or creates, and the shim | medium | a file being split is owned by exactly one story; split a big one over sequential waves, one part each |
| Break cycle | 2 (or before the expand that needs it) | the files on the cut edge | medium | |
| Migrate callers (one per area) | 3 | the caller files of that area | low | parallel: shims keep the rest working |
| Contract: remove shims + boundary guard | last, alone | the shim files + guard config | medium | only when `diff` shows no importer left on the shims |
| Big-bang rename | own wave, alone | everything it touches | high | strategic D-ID; no other story in flight |

Why this is parallel-safe: after expand, the old path still works, so every migrate story
compiles and passes on its own, and no two stories own the same file. Size: one dev-day per
story; a migrate area that touches many files is split by folder.

Each story follows the story contract (`bmad-epics-and-stories`): cited Dev Notes
(`[Source: refactor/refactor-plan.md#RF-NN]`, the Move map rows it carries), Tasks mapped to
ACs, Testing with the batch run policy, Owned Scope listing both From and To paths.

## 7. Behavior contract (LOCKED ACs on every refactor story)

1. **No behavior change:** every test that passed at baseline passes after (a test that moved
   keeps its name under the new path through the Move map), or is in Approved removals.
2. **Characterization outputs equal:** every characterization output recorded at baseline
   has the same hash after.
3. **Interfaces equal:** public names (`diff`) and external interfaces the dev tool records
   (HTTP routes with request / response shape, CLI commands, events, DB schema, config keys)
   are unchanged, except the Approved API changes rows this story carries.
4. **Structure:** the RFs this story targets are no longer reported; it adds no import cycle
   and no Layer rules violation.
5. **Shims:** each Move map row with `keep` leaves a working shim; with `remove`, no importer
   is left.
6. The dev tool writes `refactor/after.json` at the batch's last merge; Verify compares.

**Report schema** (written by the dev tool; see
[templates/behavior-report.template.json](templates/behavior-report.template.json)):

| Field | Meaning |
|-------|---------|
| `schemaVersion` | 1 |
| `kind` | `baseline` or `after` |
| `batch` | `refactor-<date>` |
| `commit` | the commit the report describes |
| `tests[]` | `{id, status: passed/failed/skipped, file}` for every test |
| `characterization[]` | `{id, sha256, file}`: hash of each recorded output |
| `interfaces[]` | `{kind: http/cli/event/db/config, id, sha256}`: hash of each interface's normalized description |

`diff` and `compare` exit codes: 0 PASS · 2 FAIL · 1 unreadable input.

## 8. Test policy for a refactor batch

Written into the plan and every story's Run policy (overrides `testing:` for this batch):
- baseline: full suite once on the batch's start commit, plus the characterization tests →
  `baseline.json`;
- each story: the tests in its Owned Scope, the tests that import what it changes, and the
  characterization tests of its area;
- after each wave merge: the conflict-zone tests (`bmad-parallel-plan`) plus every
  characterization test;
- final PR: full suite + `testing.final_pr_requirements` + boundary guard → `after.json` →
  Verify (`diff` and `compare`) must PASS.

## 9. Boundary guards per stack (cite in the contract story, never run here)

| Stack | Guard | Rule source |
|-------|-------|-------------|
| Python | import-linter (`layers`, `forbidden` contracts) | Layer rules |
| JS / TS | dependency-cruiser, or eslint-plugin-boundaries / `no-restricted-imports` | Layer rules |
| Java / Kotlin | ArchUnit tests, or Gradle / Maven modules | Layer rules |
| Go | `internal/` packages, depguard (golangci-lint) | Layer rules |
| .NET | NetArchTest, or separate projects | Layer rules |
| PHP | deptrac | Layer rules |
| Ruby | packwerk | Layer rules |
| Odoo | the addon's `depends` in `__manifest__.py` | R11 / addon graph |

Install the guard the project's way (`pixi add` in a pixi project, the lockfile's package
manager otherwise). It fails on new violations only; existing ones are listed with their RF.

## 10. Validate checklist

- [ ] Scan output and findings agree; every kept RF was read in the code; false positives
      dropped with a reason; grades honest (no C promoted).
- [ ] Every RF has kind, paths, grade, cost, refactoring, tests, risk, and a decision or CQ.
- [ ] Ranking puts hotspots and cycles before cosmetic items; the goal names what hurts.
- [ ] Target structure: options with pros / cons when not obvious; the choice is a strategic
      D-ID (and an ADR when `architecture.md` exists).
- [ ] Layer rules, Move map and Approved API changes are tables in the machine-read format;
      every public change is in Approved API changes with a D-ID.
- [ ] Untested in-scope code has a safety-net story in wave 1.
- [ ] Stories: expand → migrate → contract; a split file owned by one story; disjoint Owned
      Scope listing From and To paths; contract alone in the last wave; behavior contract as
      LOCKED ACs; no feature or fix mixed in.
- [ ] Batch separate from feature waves; collisions with in-flight stories resolved by a CQ;
      its test policy written.
- [ ] Brownfield: no legacy path without `refactor.legacy: true` and a decided CQ; export /
      `mention_bmad: false` keep ids and BMAD names out of code, shims and commits.
