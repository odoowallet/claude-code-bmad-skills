# Changelog — dev-runner

## [0.2.0] — 2026-12-03

### Added
- **Merge conflicts are resolved, not parked.**
  - `runner.py resolve` prepares `resolve/<id>` with the integration branch merged in.
  - The `resolver` agent (sonnet) keeps both stories' intent, the reviewer checks the
    resolution, then the story merges cleanly.
- **Failing tests are fixed.**
  - `runner.py fix` / `merge-fix` work on a `fix/<name>` branch from the integration branch.
  - The `fixer` agent (sonnet) reproduces the failure, names the root cause and fixes the
    code, never the test.
  - The story's dependents wait until the fix merges.
- **Sync with main** (`/dev-runner:sync`, also at the start and before the final tests):
  fetch, merge main into the integration branch, resolve conflicts with a review before the
  local commit.
- **Bug hunt** (`/dev-runner:bugs`): the `bug-hunter` agent (opus, read-only) looks for bugs
  between stories and inside them over `main...integration`; the chosen findings get a fixer
  and a review.
- **`/dev-runner:fix <description>`** fixes a bug you report, reading an investigation case
  file when given.
- `runner.py cleanup` removes merged resolve and fix worktrees.
- Status and the report show fixes, resolved conflicts and the sync result.
- Config: `fix_attempts`, `auto_fix_bugs`, `sync_main`.

## [0.1.0] — 2026-12-03

- First release:
  - `/dev-runner:run`, `:continue`, `:status`;
  - developer (sonnet) and reviewer (opus) agents;
  - a rolling wave queue with local `--no-ff` merges;
  - conflict-zone, E2E and full-suite test plan;
  - the opt-in `allow_all` hook with a safety floor and a permission log.
