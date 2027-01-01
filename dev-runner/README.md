# dev-runner

Runs the stories of a planning handoff wave after wave, until the queue is empty. It is the
dev-side companion of the `bmad` planning plugin: `bmad` plans and writes
`handoff-manifest.json`; `dev-runner` executes it.

## What a run does

1. `/dev-runner:run` reads `<output>/handoff-manifest.json` and shows the plan: waves,
   dependencies, models, test policy and test commands. You approve **once**.
2. Rolling queue: each story whose dependencies are merged starts at once, in its own git
   worktree, with one **developer** agent (sonnet / medium). At most `maxParallel` at a time.
   A wave does not wait for the previous one to finish completely.
3. Each finished story is reviewed by a **reviewer** agent (opus / medium, read-only). A
   blocking finding gets one fix round and a re-review.
4. Passed stories are merged `--no-ff` into the integration branch (local, in
   `.worktrees/<branch>`). Then only the wave's conflict-zone tests run.
5. **Merge conflict.** A **resolver** agent (sonnet) merges the integration branch into a
   `resolve/<id>` branch and resolves the conflict, keeping both stories' intent. The
   reviewer checks it, then it merges cleanly.
6. **Failing test** after a merge or at the end: a **fixer** agent (sonnet) reproduces it,
   finds the root cause and fixes it on `fix/<name>`. Reviewed, then merged. The story's
   dependents wait until the fix lands.
7. **Main moved:** `sync` merges main into the integration branch at the start and before
   the final tests. Conflicts get the resolver and a review before the local commit, so the
   final PR has no conflicts.
8. A story that still fails after `fix_attempts`, needs a human decision, or fails review
   twice is **parked** with a short note. The other stories go on and nobody is asked
   mid-run.
9. **Lessons while it runs.** When every story of a wave is merged, parked or failed:
   - the runner writes `<output>/run-notes/wave-<n>.json`: blocking review findings (kept
     before the next round overwrites the report), conflicts, test failures, fix causes,
     parked stories, files outside scope;
   - with handoff 1.11 (`runPolicy.lessons`), a background agent runs `bmad:retrospective`
     Wave. It writes how-to lessons to `<output>/lessons-in-flight.md`;
   - every later developer and reviewer brief carries the ones that touch its Owned Scope (at
     most 10). Repeating one is BLOCKING in review;
   - lessons never edit a story or the plan; `runner.py lessons` shows them.
10. **UI evidence.** Every screen a story lists under `UI affected` is screenshotted:
   - before (base branch) and after (integration branch), in each listed state and
     viewport, with the project's own Playwright or Cypress;
   - how each app starts (command, URL / port, login state, viewports) is **detected** from
     the project's configs and shown in the plan for one confirmation;
   - the images go to `<output>/evidence/`, with `index.md` per story;
   - `runner.py evidence set APP start|url|login VALUE` fixes a wrong guess.
11. At the end:
   - the E2E targets once (`testPolicy.e2e`), then the full suite once;
   - a **bug hunt**: an opus **bug-hunter** reads the whole batch for bugs between stories,
     and the chosen findings get a fixer and a review;
   - a report.

   Then **finish** (`dev_runner.finish`):
   - `pr` (default): no card and no extra question: the runner pushes behind Claude Code's one permission prompt (that prompt is the one OK, already named in the approval) and pushes the integration branch
     (never forced) and opens the PR with a written description;
   - `merged`: it also handles CI failures, review comments and conflicts with the base
     until the PR is merged, by you, or by itself with `auto_merge: true`;
   - `report`: it stops at the report and you push.

   The PR's branch and target come from each epic's handoff, so nothing changes in
   config.yaml from one epic to the next. To change them for one run, add `--pr-base`,
   `--pr-branch` or `--finish` to the approval, or use `runner.py pr-config`.

   **Tours and your walkthrough.** For each user journey the run touched (`journeys.md` from
   planning), the evidence step also captures a **tour**: one screenshot per step, after the
   demo data loads (`evidence.seed`). It writes `evidence/tours/<slug>.md` with a checkbox per
   step. The card then stops on **walkthrough**, and you follow the tours by hand on the
   running app. Tell Claude what surprised you: bugs get a fix, questions go back to planning.
   `dev_runner.walkthrough` sets when this happens: `before-merge` (default), `before-pr` or
   `off`. Developers write each journey's E2E at `e2e/journeys/<slug>.spec.ts` from its steps.

   **One run = one epic.** A run touches only its own stories, integration branch, worktrees and
   test data, so several epics can run at once in different tabs. The plan's **Isolation** line
   warns when tests would share the project's database; `dev_runner.test_env` with `{run}` gives
   each epic its own (`runner.py test-env detect` proposes it).

   **Faster after a failure.** `runner.py test failed` re-runs only the packages / tests that
   failed in the last full run (`dev_runner.test_failed`, a command with `{targets}`). Called again, it
   runs only what still failed in the re-run (`--all` = the whole first list); the full
   suite runs once more before the PR. Merges refuse planning ids on added lines (plain mode), so
   the story's own developer fixes them in minutes.

   **Test guard.** While a run exists, a hook denies a hand-typed whole-suite run (the full
   suite goes through `runner.py test full`, which reuses a pass on the same commit) and any
   background command without a `description`, so every long task in the list has a name.
   `dev_runner.test_guard: off` turns it off.

   **Film the main flows: `/dev-runner:tour`.** Any time, with or without a run (an app that
   already exists too): it starts the app, loads the demo data, walks each journey with the
   project's Playwright and records a **video with a caption per step**, plus one screenshot
   per step. Open `evidence/tours/index.html`: the video beside the step list, click a step to
   jump there. No journeys yet on an existing app → planning tab: `bmad:journeys` **From code**.
   `evidence.video: always` films the end-of-epic tours too. Each journey's **Needs** (what must
   be true first: accounts and grants, catalog, an open period…) say which journey or seed makes
   them; the tour films those **setup journeys** first, on the same data, and skips a tour whose
   setup stopped. `--only` films just the ones you name. Before filming, the plan warns when a
   journey has no Needs (the setup data was never scanned: `bmad:journeys` Update first), so a
   tour does not stop on missing data that looks like a bug.

   **Redo it by hand with the same data.** At each step the evidence agent records the exact
   values it typed or chose (field → value) and what the step created ("Đơn SO-0012"), and the
   login it used (account, password, OTP) as step 0. The `.md` checklist lists them under each
   step. `evidence.secrets: show` (default: local / dev data, the evidence folder is git-ignored)
   shows passwords and OTPs as typed; set `mask` before sharing a report.

   **Sub-flows.** Each branch of a journey (`J-01a · Out of stock: at step 2, …`) is a tour too:
   the main steps up to the branch point, the condition made true on the app, then the branch's
   result. `/dev-runner:tour J-01 --branches` films the main flow and then its branches (a branch
   runs only if the main flow passed); `J-01a` films one branch after its main flow; `J-01a --only`
   films the branch alone; an independent sub-flow written as its own journey: `J-05 --only`.

   **A user guide: `/dev-runner:tour --guide`.** For people learning the app, not for testing:
   it starts from an empty database plus `evidence.bootstrap` (never the seed), so every record
   is made on screen; the app runs in the guide's language (`evidence.ui_locale`); actions are
   slow, fields highlighted, and each step has a voice-over from the journey's **Say** column
   (macOS `say`, `espeak-ng`, or `evidence.tts`; else the browser's voice). A step repeated for many
   records is filmed once and handed over as a **Repeat** table. `evidence/tours/guide.html` has one
   page per step (clip, voice, who logs in, the fields and values to enter, what you should see) and
   a role picker. With `ffmpeg` (pixi: `pixi add ffmpeg`) each step gets its own clip with the
   voice in it. `--steps 5-7` films part of a journey; the report merges runs per step.

   **One report at the end.** `evidence/tours/index.html` opens from disk:
   - a **Summary**: when and which commit, how each app starts, the demo data command, the run
     order, every journey's result (passed / stopped at step N and why / blocked / not run) with
     the next step, the setup data needed and what makes it, warnings, how to run it again;
   - a **page per journey**: the stop (expected / seen, failed requests, next step, trace), the
     video beside the steps, each step's screenshot and values entered, Needs and branches.

   **A tour that gets stuck or stops** never hangs: each step and tour has a time limit. The
   evidence agent keeps the failed requests (with their error codes), console errors and a
   Playwright trace, plus what each failed request sent and answered and its request id;
   `runner.py tour index` turns them into `failure.md` (server log lines by request id, where in the
   code, how to reproduce), and `runner.py tour triage` has an opus **tour-triage** agent write the
   fix hint (cause, fix, file:line, test, confidence, who acts) into each. `failure.md`
   also has the matching lines of the app's log (`evidence.server_log`: a path or glob) and names the
   journey **Need** the error code points to. `runner.py tour failures` lists every stopped tour
   with what to do: make the Need true, `/dev-runner:fix … --report <failure.md>`, or update the
   journey.

   Every stop shows one card: done, missing, next step, continue or stop.
   `/dev-runner:status` shows it too.

Interrupted? Open a new session and type `/dev-runner:continue`. Merged stories are skipped.

| Command | What it does |
|---|---|
| `/dev-runner:run` | the whole run, one approval |
| `/dev-runner:continue` | resume after an interruption or after answering parked stories; act on the card |
| `/dev-runner:finish` | from the report to the PR (and to the merge with `finish: merged`) |
| `/dev-runner:status` | the table: stories, fixes, sync |
| `/dev-runner:sync [branch]` | merge main, or the branch you name (`develop`, `release/x`), into the integration branch, resolving conflicts |
| `/dev-runner:pr-fix <number>` | read a PR's open review comments, triage them once, fix the chosen ones, and draft replies (you push and post) |
| `/dev-runner:bugs` | bug hunt over the batch, then fix the findings you pick |
| `/dev-runner:ui [S-05 …]` | screens already built, design made or changed later: picture the app, compare with the UX board, fix the differences you pick |
| `/dev-runner:fix <description>` | reproduce, root-cause and fix one bug you report |
| `/dev-runner:fix-list <folder or file>` | a whole list of bug reports (QA folder, one big `.md`): read all, look at each in the code, one question, fix the real bugs in parallel |
| `/dev-runner:tour [J-01 …]` | film the journeys on the running app with demo data: video with a caption per step, screenshots, a checklist |

## A folder of bug reports

`/dev-runner:fix-list ~/Documents/qa-bugs` takes a folder with one file per bug, one big file with a heading per
bug, or both (the same bug is counted once). Opus agents read each report against the code and the plan,
and sort it: a real bug, a missing feature (goes to planning), a rule somebody must decide, already right, or data
only. Bugs with one cause become one fix. You answer one question; then the bugs are fixed in parallel (no two fixes on one
file), each with a failing test first, an opus review and a local merge. The table is in `<output>/reports/bugs-<list>.md`.
When the run's PR is already merged, the fixes go to a new branch `bugfix/<list>` for you to push.

## Does it look like the design?

When the plan has a UX board (`bmad:ux`) or a style document, a story that changes a screen passes a
picture check before it is merged:

1. the developer's brief names the drawn picture, the size, the state and the style documents;
2. the developer pictures its own screen, compares, and fixes what is off (3 rounds at most);
3. an opus **look-reviewer** opens both pictures. `BLOCKING` sends it back once, together with the
   code review. Still different after that: it merges and the report and the PR list it.

A screen nobody could picture, or a host whose model cannot open images, is reported as *not
checked*, never as passed. `evidence.look: off` turns the check off.

**The design came later?** Stories not started yet take the new drawing by themselves. For screens
already built, `/dev-runner:ui` (`--changed` = only what was redrawn since the last comparison).

## Start it

| | VS Code extension | Terminal (CLI) |
|---|---|---|
| Install | `/plugins` → Marketplaces: `bmad-method-harness` → Plugins: `dev-runner` | `/plugin install dev-runner@bmad-method-harness` |
| New session | Command Palette → *Open in New Tab* | a new terminal, `claude` |
| No prompts | pick **Auto** in the mode indicator under the prompt box | `claude --permission-mode auto` |
| Run | `/dev-runner:run` | `/dev-runner:run` |

## Configuration (`<output>/config.yaml`)

```yaml
dev_runner:
  allow_all:            # empty = follow the machine file; true = approve every tool call without a
                        #   prompt, except the safety floor; false = off here even if the machine says true
  log: true             # log every allow_all decision to <output>/.local/dev-run/permission-log.jsonl
  test_focused: ""      # e.g. "pixi run test {paths}" — asked once at approval when empty
  test_e2e: ""          # e.g. "pixi run e2e"
  test_full: ""         # e.g. "pixi run test"
  test_build: ""        # compile / type check that runs before the full suite, e.g. "go vet ./..."
  test_go_timeout: ""   # Go stops a package after 10 minutes by default; e.g. "40m" for a big one
  test_go_split: ""     # a big Go package as several processes, e.g. "cmd/app=4" (see "A big Go package")
  test_env: ""          # isolated test environments, e.g. "TEST_DB=app_{run}_test API_PORT={port:8092} REDIS_DB={lane}"
                        #   {run} = this run's name, {lane} = the slot, {port:N} = N + lane × test_port_step
  test_env_cleanup: ""  # drops this run's own test resources once the PR is merged; must name {run}
  test_port_step: 100   # port offset between lanes
  fix_attempts: 1       # automatic tries for a conflict or a failing test before parking
  auto_fix_bugs: false  # true = fix critical / high bug-hunt findings without asking
  sync_main: true       # merge main in at the start and before the final tests
  sync_from: ""         # sync from this branch instead, e.g. develop
  sync_base: before-pr  # after-pr = open the PR for review first, then sync the target, re-test, update the PR
  post_pr_replies: false  # true = pr-fix may post the drafted replies after your OK
  walkthrough: before-merge  # your hands-on walkthrough of the tours: before-merge | before-pr | off
  finish: pr            # report | pr (one OK → push + open the PR) | merged (… until the PR is merged)
  pr_base: ""           # empty (recommended): each epic's handoff names the PR target
  pr_branch: ""         # empty: the handoff's integration branch, spelled as on the remote
  pr_draft: false
  auto_merge: false     # finish: merged only — merge when approved (or no review needed) and green
  merge_method: merge   # merge | squash | rebase
```

**Test runs side by side.** `R test full|e2e` runs one long test at a time on the machine,
across projects and tabs. To let several run at once, each run needs its own databases,
ports and cache, or two epics would migrate and truncate the same database:

1. `runner.py test-env detect` lists the variables the project's test setup reads. The AI
   reads those files once, proposes a template, and lists names the project hard-codes. Those
   are a project fix (a story or `runner.py fix`), never edited by the plugin.
2. `runner.py test-env set '<template>'` writes `dev_runner.test_env` after your OK.
   `runner.py test-env` shows it filled in for each lane.
3. Set `test_parallel: 2` (or more) in `~/.claude/dev-runner.yaml`.

`R test` fills the template in per run: `{run}` keeps each epic's databases apart, and
`{lane}` / `{port:N}` keep the runs that go at the same time apart. It waits instead of
starting when a value would match a running test, or when a port is held by another run's
process. It warns about any other process on a port. A project without `test_env` keeps
using slot 0 only, one run at a time. Only runs started through `R test` are isolated: the
tests after each merge use the project's defaults.

**A big Go package.** Go runs the packages side by side, but the tests inside one package one
after the other (unless they call `t.Parallel()`), and stops a package after 10 minutes. One
package with most of the tests decides how long the whole suite takes, and past 10 minutes it
can never pass. `R test` names such a stop (`TIME LIMIT, not a failing test`). Two settings:

- `test_go_timeout: "40m"` gives it room to finish.
- `test_go_split: "cmd/app=4"` deals its tests out over 4 processes. Every test still runs once.
  Use it only when the tests can run side by side: each with its own database, no fixed port, no
  shared file. Go keeps no test cache in such a run, so the other packages run again too; a
  `R test failed` without a split package keeps the cache.

Both go in through `GOFLAGS`, for `R test full|failed` only; the project's files stay as they are.
Not on Windows (the package runs whole there).

**How far is it?** `runner.py test status` (and `/dev-runner:status`) prints a `progress:` line for a
running test: packages or files done, failed so far, what is left, and the tests done inside a
split package. For a whole suite the total is "about", taken from the last runs.

**Test targets.** Some acceptance criteria need more than the normal tests: an emulator, a
simulator, a browser build, a real device. Planning lists the project's targets cheapest first
(`testing.targets`) and gives each such AC the cheapest target that can prove it (the story's
**Verify on** line). At the end `R test targets` runs the ones the merged stories need. A target
with no command, or whose `check` fails here, is recorded as unverified: the PR still opens,
with a **Not verified** checklist. A cheaper target is never run in its place.

**On for the whole machine.** `runner.py allow-all on --machine` (or the
`~/.claude/dev-runner.yaml` file with `allow_all: true`) turns allow_all on for every project.
A project that sets `dev_runner.allow_all: false` in its config.yaml stays off; leave the value
empty to follow the machine. Configs made before bmad 0.33.2 wrote `false` by default; blank it or
run `runner.py allow-all on`. The session-start hook points this out when it happens. Projects
without the planning plugin log to `~/.claude/dev-runner/logs/`. Check what applies where you
are with `runner.py allow-all status`.

allow_all also approves WebFetch / WebSearch and reads (Read / Glob / Grep) outside the project,
so research and planning do not stall.

**allow_all safety floor.** These are always asked, even in Auto mode:
- `git push`, `reset --hard`, `clean -f`, branch deletion, history rewrites;
- `rm -r` outside the project, `sudo`, `curl … | sh`, `dd`, `mkfs`, `chmod -R 777`;
- `kubectl`, `terraform apply|destroy`, `helm` changes, `docker push`, package publish;
- anything that posts to GitHub: `gh pr` / `gh issue` comment, review, create, merge, edit
  or close; `gh api` with a write method or fields; `gh release`;
- edits outside the project or the temp folder, and edits in `.git/` or
  `.claude/settings*.json`;
  To open one more folder for edits (say, a plan kept in another worktree), list it in
  `~/.claude/dev-runner.yaml`; a project's own config cannot do this. `handoff-manifest.json`,
  `.local/`, `.git/` and `.claude/settings*.json` in it still ask:
  ```yaml
  edit_dirs:
    - /absolute/path/to/the/folder
  ```
- reads of credential folders: `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.kube`, `~/.docker`,
  `~/.config/gh`, `.netrc`, Keychains.

Deny and ask rules in your settings still win. The runner's own state script is always
approved.

## Files

- `<output>/.local/dev-run/state.json` holds the run state.
- `report-<date>.md` is the end-of-run report. Its Decisions section records the planning
  decisions (from `cq-log.md`) the run's stories cite or that apply to every story: the choice, who
  chose it (you or the AI), why, the other options. Provisional ones are final; nothing to confirm.
  In plain mode it has no planning ids.
- `permission-log.jsonl` is the allow_all log.

All three are local and git-ignored through `.git/info/exclude`. `sprint-status.yaml` story
statuses follow the run: `in-progress` while a story runs, `review` once it is merged into
the integration branch, `done` after your final PR.

## License

MIT. See `LICENSE`.
