# Changelog — dev-runner

## [0.36.0] — 2027-01-02

### Added: agents go straight to the code that matters
In two measured runs agents already read by `grep` and ranges (looking around before the first edit was about 6% of the cost), but they
searched for the same places again and again: about 39% of a reviewer's files had been read by its fixer.
- **Code map in the brief** (`scripts/codemap.py`, git only, no model call). Fixer: where the functions and types named by the bug, its
  triage or the failing test are defined, used and tested. Reviewer: what uses the changed code outside the diff. At most 12 names;
  documents, data, generated files and names that are everywhere are left out. Nothing found = no map.
- **Reading rule** for developer, fixer and reviewer: read the function, not the module; widen for a reason such as a caller or a shared type;
  nothing twice.
- **Hand-over.** Developers and fixers report `Looked at: <file>:<lines> — <why>`.

### Fixed
- The reviewer was told to check the `Swept:` lines, but its brief did not say where that report is. It does now.

## [0.35.0] — 2027-01-02

### Changed: bug-fix runs cost less
From two long runs, at list prices: the agents were about 87% of the cost (fixers 46%, reviewers 28%, developers 11%), the
orchestrating tab about 13%. Savings below are estimates from those runs, they overlap, and a subscription may count differently.
- **Longer prompt cache** (`cacheTtl: 1h` for developer, fixer, resolver, reviewer). Fixers came back after more than 5 minutes (a test, a
  review) 424 times within the hour and paid for their whole conversation again. Together with the next point about 13%. Claude Code
  ignores it while a subscription runs on usage credits; the user's own `subagentPromptCacheTtl` or `FORCE_PROMPT_CACHING_5M` wins over it.
- **No skill list** for developer, fixer and resolver (`disallowedTools: Skill`, about 19k tokens per agent). MCP tools stay. An agent can no
  longer call a skill; in the runs looked at, one fixer had used a Figma skill.
- **Project rules once** (`omitClaudeMd` for the same four agents). In a worktree inside another checkout they were loaded two or three
  times. The brief now names each rule file once: CLAUDE.md, its imports, AGENTS.md, rules without `paths:`, a parent workspace's and the
  user's own. About 7% where they were doubled.
- **No polling.** The test guard denies a bare `sleep` of 30 seconds or more inside an agent; its command's end wakes it. About 3%.
- **Round 2 goes to the same reviewer**, with the old and the new commit, for the difference only. About 2-4%.
- **Sweep before the commit.** 52% of first reviews were blocking, about half of them for a sibling path, caller or state next to the fixed
  one. Developers and fixers now check those and report `Swept:` lines, which the reviewer checks.
- **One agent, one unit.** A merged unit's agent gets no new work, and a story never goes to a fixer.
- No earlier compaction on purpose: an agent still holds about 105k after compacting, so a lower window hardly helps or costs more.

### Fixed
- `reviewer` and `bug-hunter` were told to write their report with the Write tool but did not have it, so the text landed in the
  orchestrating tab.

The agent settings need Claude Code 2.1.271 or later (older versions ignore them) and do not exist on Antigravity and Copilot (see their
READMEs). The other changes apply on all three, except the `sleep` rule where the host does not tell the hook which agent is calling.

## [0.34.0] — 2027-01-02

### Added: a whole folder of bug reports
Given a QA folder with 111 bugs, a session asked which one to start with, fixed that one in the planning checkout
without a branch or a commit, and stopped. The change is in no commit, and it went against a rule the code follows on purpose.
- `/dev-runner:fix-list <folder or file>`: one file per bug, one big file with a heading per bug, or both (counted once).
  `/dev-runner:fix` hands over to it when it gets more than one bug.
- New agent `bug-triage` (review model, read-only): a bug, a missing feature, a question, already right, or data only, from the
  code and the plan. Reports with one cause become one fix. Incomplete results are refused and asked for again.
- `runner.py bug-list read | triage | plan | ok | answer | next` and `fix --bugs`: one approval, then fixes in parallel that never share
  a file with another fix or a running story. Reading and triage need no run. The table is `<output>/reports/bugs-<list>.md`.
- The run's PR is already merged → the fixes go to a new branch `bugfix/<list>`, which the user pushes.
- `R next-step` and the keep-going hook know an approved list (`bug-list`). Reading the folder again looks only at new and changed reports.

## [0.33.0] — 2027-01-02

### Added
- `edit_dirs:` in `~/.claude/dev-runner.yaml`: folders outside the project that allow_all may edit without
  asking, for a plan that lives in another worktree or repository. Empty by default and read from the
  machine-wide file only. `handoff-manifest.json`, `.local/`, `.git/` and `.claude/settings*.json` in such a
  folder still ask, and the disk root or the home folder is ignored.

## [0.32.2] — 2027-01-01

### Fixed
- A story branch without commits counted as merged, so stories that need it could start too early. `R init`
  now looks for the merge commit that brought the story in, and `R merge` refuses an empty branch
  (`NOTHING TO MERGE`).
- `sprint-status.yaml` was never updated when its ids carry a slug (`12.1.closing-permissions`) and the
  manifest's do not (`12.1`), or the other way round.
- A dependency that is `done` in `sprint-status.yaml` no longer parks a story as "waits for planning", even
  when its story file still says `ready-for-dev`.

## [0.32.1] — 2027-01-01

### Changed
- Messages and skills name the planning skill by its new name, `bmad:dev-handoff` (bmad 0.58.0). The manifest is the same.

## [0.32.0] — 2026-12-31

### Added: screens that look like the design
- A story with screens gets the UX board's drawings in its brief (picture, size, state, tokens). The
  developer pictures its own screens and compares before it reports.
- New agent `look-reviewer` (review model): opens the built and the drawn picture of each screen.
  `R merge` / `R merge-fix` wait for it (exit 6). A PASS from an agent that opened no picture counts as not
  verified. `R look <id> skip|later --reason` records an honest way past it; the report and the PR list it.
- `/dev-runner:ui`: apply a design made or changed after the code. `R ui plan [--changed|--app|--all]`,
  `R ui review`, `R ui done`, then `R fix <name> --screens …`.
- `evidence.look: auto | off`. Projects without a UX board or style document are not affected.

## [0.31.0] — 2026-12-31

### Added
- `R test status`, `R test wait` and `/dev-runner:status` say how far a running test is:
  `progress: 32/35 packages or files done · 0 failed · left: app/cmd/app (1204/1834 tests), …`.

## [0.30.0] — 2026-12-31

### Added: big Go packages finish, and faster
- `dev_runner.test_go_split: "cmd/app=4"`: `R test full|failed` runs that package's tests in 4
  processes, each test once. Only for tests that can run side by side.
- `dev_runner.test_go_timeout: "40m"`: replaces Go's own limit of 10 minutes per package.

### Fixed
- `R test failed`, called again, ran everything the full suite had failed, even what the last re-run
  had passed. It now runs what still fails, and nothing when all of it passes on the same commit
  (`--all` = the whole list).
- A package stopped by Go's time limit was reported like a failing test, so fixers went after
  whichever test was running. `R test` now says `TIME LIMIT` and what to set.

## [0.29.0] — 2026-12-31

### Fixed
- Briefs name the model this host and account can use (`Models on copilot: …`), with what to pass when it is
  refused. On Copilot without a saved choice: pass no model.
- The orchestrator advice for Copilot / Antigravity never showed, because only hooks set `BMAD_HOST`; the
  builds now add `host.txt`.

## [0.28.0] — 2026-12-31

### Fixed: the run stopped between steps until someone typed "next"
- New Stop hook `R keep-going` on Claude Code, Antigravity and Copilot. In the tab that drives an approved
  run it sends the agent back to work when stories can start, or when the next step is the run's own and nothing is
  working. It knows real work from the host (Claude Code `background_tasks`, the Copilot CLI
  transcript); where the host does not say, stories in flight count as work. It gives up after
  the same state twice. `dev_runner.keep_going: false` turns it off.
- `R pause` holds a run at the user's word; `/dev-runner:continue` goes on.
- `R next-step` no longer sends a run with no merged story to the final tests: it stops with
  `nothing-merged`.

### Fixed: partial handoffs
- `R init` parks a story whose dependency is outside the batch and not built yet (`waits for
  planning: 2.1`) and queues it again once that story is handed off. It used to count as merged.

### Changed
- `dev_runner.auto_handoff` now defaults to `false`: a long conversation no longer makes the run
  stop and ask for a new tab. Set `true` for the old behaviour (it saves quota on long runs).

## [0.27.0] — 2026-12-28

### Added: lessons while the run goes on (handoff 1.11 `runPolicy.lessons`)
- The run keeps the facts lessons are drawn from, per story, as they happen (`events`):
  - blocking review findings of each round, read from the reviewer's report before the next
    round overwrites it;
  - merge conflicts and their files, test failures after a merge, fixes with the fixer's
    cause;
  - parked / failed stories, files outside the Owned Scope, planning ids and likely secrets
    caught at merge.
- When every story of a wave is merged (with its conflict-zone tests recorded), parked or
  failed, `R merge`, `R tested` or `R set` prints `WAVE <n> CLOSED` and writes
  `<output>/run-notes/wave-<n>.json` once.
- With `runPolicy.lessons.draw`, a `Then:` line tells the orchestrator to spawn a background
  agent that runs `bmad:retrospective` Wave. A wave with nothing to learn skips it. The run
  never waits for it.
- `R brief` adds the in-flight how-to lessons that touch the story's Owned Scope (then the
  general ones, at most `maxLines`) to the developer brief. They never override the story's
  ACs. The reviewer brief makes repeating one BLOCKING. The ` — L-NNN` tail is stripped, so no
  planning id reaches a brief or code.
- New `R lessons [--wave N]`, a line in the plan, and a "Lessons during the run" section in
  the report (waves noted, active lessons, repeats for the epic retro).
- Older manifests: wave notes on, no lesson step.

## [0.26.0] — 2026-12-23

### Added: story invariants
- Reads `stories[].invariants` (handoff 1.10), or the story file's `## Invariants & Boundaries`
  for older manifests (`story_invariants()`). The developer brief lists the rules the change must
  keep (one it cannot keep → `NEEDS-DECISION`); the review brief lists them and a path that can break
  one, or a changed "Must not change" boundary, is BLOCKING. `agents/reviewer.md` and
  `agents/developer.md` read the new section. `- **Binds:** INV-1, INV-3` lists (no rule text) are read
  too. The brief asks for tests named after the rule; plain mode's id check (`ID_RX`) now includes
  `INV-N`, so the ids never reach committed code.

## [0.25.1] — 2026-12-13

### Fixed: tour video clips, multi-part runs, secrets masking, batch fix & polished HTML pages
- **ffmpeg discovery & fallback (`guide.py`, `runner.py`):** auto-detects Playwright's bundled `ffmpeg`
  when `ffmpeg` is not on `PATH` (macOS default); fixes fallback `guide.html` audio/video sync,
  browser `speechSynthesis` sync + `## Pronunciation` support, and last-step voice truncation.
- **Multi-part runs (`--steps`) & checklists (`evidence.py`, `runner.py`):** collects **all** unresolved
  failures per journey across runs (`failure_runs()`), fixes `index.html` multi-run video seeking and
  `ontimeupdate`, keeps `--steps` from slicing auto-added setup journeys (`J-00`), and fixes `tour_md()`
  / `cmd_evidence index` screenshot paths for the `runs/<stamp>/` layout.
- **Triage & security:** adds `runner.py tour fix-all` for one-OK batch fixes of triaged app bugs;
  masks secrets by default (`evidence.secrets: mask`); ships reusable `scripts/tour_helpers.mjs` for
  awaited failure capture and learner-pace Playwright visuals; reads `UI language` & `Bootstrap`
  fallbacks from `system-setup.md`; checks both `127.0.0.1` and `::1` in `port_busy()`; separates
  `skipped` steps from `passed`.
- **Polished `guide.html` & `index.html`:** upgraded overview KPIs, sticky 16:9 video player, progress
  bars, cross-links (`guide.html` ↔ `index.html` ↔ `map.html`), auto-refresh of `map.html` on `tour index`,
  Vietnamese role picker fix, and keyboard navigation guard on `<video>`/`<select>`.
- **Antigravity:** shortened `skills/tour/SKILL.md` description under 1,024 chars so all EN/VI trigger
  phrases survive build.

## [0.25.0] — 2026-12-12

### Added: the tours become a user guide, and a stuck step tells how to fix it
- `runner.py tour plan --guide`: films a user guide, not a test run. It starts from an empty
  database plus `evidence.bootstrap` (only what the app has no screen for) and never runs
  `evidence.seed`, so the setup journeys make every record on screen. The app runs in the guide's
  language (`evidence.ui_locale`, switched at step 0 as `evidence.ui_language` says). Actions are slow
  (900 ms), fields are highlighted before typing, typing is visible, a cursor is drawn, and each step
  waits as long as its voice line.
- Voice-over per step from the journey's **Say** column (no Say → a draft line, flagged), made at plan
  time with macOS `say` (a voice for the language, e.g. Linh), `espeak-ng`, or `evidence.tts`;
  `## Pronunciation` in journeys.md fixes how abbreviations are read. No voice tool → the page reads
  the line with the browser's voice. With `ffmpeg`, `tour index` cuts one clip per step with its voice;
  without it the page plays that part of the run video.
- `evidence/tours/guide.html` (new, `scripts/guide.py`): overview (start, journeys in order, links to
  the BPMN viewer, setup map, flow catalog and project map when present), a role picker, and one page
  per step: clip, voice, who logs in, the screen, a table of the fields and values, the **Repeat**
  table (a step written once and handed over as data), what you should see; a stuck step shows its
  error card and fix hint. Vietnamese and English labels.
- `tour plan J-00 --steps 5-7`: film part of a journey on the data the earlier steps left. Every run
  writes into `tours/<slug>/runs/<stamp>/`; `tour index` takes each step from the newest run that has
  it, so a report never has to be assembled by hand.
- Step records (`steps.json`) carry `as`, `screen`, `t_end`, `note` and `skipped`; a "Note" field is
  moved out of the inputs; a step that did nothing because the data was already there is `skipped`,
  not passed.
- Stuck steps: `failure.json` keeps what each failed request sent and answered (4 KB), its request
  id, browser errors with location and stack. `failure.md` matches server log lines by request id
  first (with their stack lines), drops noise (`evidence.log_noise`, default: cancelled requests), lists
  where in the code the route, error code and browser stack point ([Inference]), and how to reproduce.
  New kinds: `cors`, `tour-script` (the agent's own locator, after it rechecked it once).
- `runner.py tour triage` + new agent `tour-triage` (opus, read-only on code): writes `fix.json` per
  stuck step: cause, fix steps, file:line, the test that proves it, confidence (high / medium / low)
  and who acts (`fix`, `setup`, `planning` → a CQ or story, never a code "fix", `script`). Shown in
  failure.md, index.html and guide.html.

## [0.24.1] — 2026-12-11

- `runner.py tour plan` prints `· no setup map` on an existing, documented app
  (`project-documentation.md` present) when `<output>/system-setup.md` is missing
  (bmad 0.47.0 `bmad:setup-map`); the tour skill recommends it on an existing app. Information
  only: filming goes on.
- `evidence.py parse_journeys`: a journey ends at any `## ` heading, so a `## Code findings` or
  `## Open questions` section after the last journey is no longer read as its steps.

## [0.24.0] — 2026-12-10

### Added: tours check the setup first, record the values entered, end in one full report
- `runner.py tour plan` prints `! setup not scanned` for every main journey with no **Needs** table,
  and when there is neither a setup journey nor `evidence.seed`. The plan carries `gaps`. The tour
  skill recommends `bmad:journeys` Update before filming.
- The evidence agent writes `tours/<slug>/steps.json` for every tour (with or without video), in a
  `finally`: per step `t`, `ok`, `inputs` (field label → exact value typed or chosen) and `made`
  (what the step created). `times_file` is always set in the plans.
- `tours/<slug>.md` lists the values to enter and what each step creates.
- `tours/index.html` is now the full report: a Summary (when, commit, app start commands, demo data
  command, run order, each journey's result: passed / stopped at step N / blocked / incomplete /
  not run, why it stopped and the next step, the setup data needed and its maker, warnings, how to
  run it again) and one page per journey (the stop with expected / seen, failed requests, console
  errors, failure.md and trace; video beside the steps; values entered per step; Needs; branches).
- Sub-flows: each journey branch (`J-01a · …: at step N, condition → result`) is a tour of its own:
  the main steps before N, the condition made true on the app, then the branch's result.
  `tour plan J-01 --branches` films every branch after its main journey (blocked if it stopped);
  `tour plan J-01a` films one branch after its main journey; `--only` films it alone. A condition
  the agent cannot make on the app stops with `arrange: failed`, classified as a planning gap.
  The report links each branch from its main journey, with its result.
- `evidence.secrets: show` (default) keeps the login (step 0: account, password, OTP) and every
  value as typed in steps.json, the checklists, failure reports and index.html: local / dev data,
  and the evidence folder is git-ignored. `mask` hides them before a report is shared.

## [0.23.0] — 2026-12-08

### Added: a stuck or stopped tour leaves a report to fix from
- Time limits: every tour step (`evidence.step_timeout_ms`, default 30 s) and every tour
  (`evidence.tour_timeout_ms`, default 15 min). A stuck tour ends as a failure, never a hang. The
  plans carry `timeouts`.
- The evidence agent records the failed requests (method, URL, status, start of the body; never
  for auth endpoints), console and page errors and a Playwright trace, and writes
  `tours/<slug>/failure.json` when a step cannot be done or times out.
- `runner.py tour index` writes `tours/<slug>/failure.md`: step, expected / seen, screenshot,
  failed requests, console errors, the matching lines of the app's own log
  (`evidence.server_log`, a path or glob; secrets masked), the trace command, and the journey
  **Need** whose cited source file checks the error code. It classifies the stop: `needs`,
  `app-bug`, `check` or `journey`, with the next step for each.
- `runner.py tour failures` lists every stopped tour. `runner.py fix NAME --report <failure.md>`
  hands the report to the fixer, which reproduces from it.

## [0.22.0] — 2026-12-08

### Added: tours run what a journey needs first
- `runner.py tour plan` (and the end-of-epic tours) read each journey's **Needs** table from
  `journeys.md` (bmad 0.45.0): a need made by another journey (a setup journey such as
  "create accounts, approve grants, add the catalog, open the period", or a refund needing a
  sale) puts that journey first in the plan, unless the need is also marked `seed` and
  `evidence.seed` exists. Cycles are reported and the written order kept. `--only` films just
  the journeys named.
- The plan lists the journeys added and the needs nothing makes (a planning gap). Each tour in
  the plan carries `kind`, `needs` and `after`.
- The evidence agent runs tours in order on the same data, never resets it between tours, and
  skips a tour whose setup tour stopped ("blocked by J-NN step N").
- `evidence/tours/<slug>.md` lists the needs to check before starting by hand.

## [0.21.0] — 2026-12-08

### Added: no stale "not done" on an open PR
Seen on a real PR: a review item was fixed and pushed, but the evidence comment written before
the fix still said "not done, see R05", because `publish` only pushed new commits.
- `runner.py publish`, PR already open, new commits pushed: reads the description and your own
  comments, and prints `STALE:` for each "pending / not verified / out of scope / chưa kiểm /
  chưa làm" line that the new commits touch (same review-item key, id or code name).
- `runner.py publish --body-file F` on an open PR replaces its description (TODO and leak checks
  as when opening).
- `finish`: on `STALE:`, update the description and draft a short evidence update to post with
  the user's OK.

## [0.20.0] — 2026-12-08

### Added: test guard — no hour-long nameless runs
Seen on a real epic: after PR fixes, one general-purpose "PR gate" agent ran the whole backend
suite by hand twice (once on the base branch "to compare", once on the epic, `-p 1`), 58 min and
322k tokens, while the task list showed only `cd /Users/…`.
- New PreToolUse hook `test_guard.py` (Bash / PowerShell, main tab and agents), active only while
  the project has a dev run:
  - a background command without a `description` is denied, so every long task shows its name;
  - a hand-typed whole-suite run is denied: the configured `dev_runner.test_full` command, or
    `go test ./...`, bare `pytest`, `cargo test`, `flutter test`, `mvn test`, `gradle test`,
    `npm test`, `dotnet test` with no package / file / filter. Named packages and files pass. The
    reason points to `runner.py test full` (reuses a pass on the same commit) or
    `runner.py test failed`.
  - `dev_runner.test_guard: off` turns it off.
- `run` and `pr-fix`: a project's extra PR-gate rule is done step by step in the session, only
  what the rule lists, reusing results on the same commit. Never a full "baseline" run on the
  base branch; after PR fixes only the touched packages / specs.

## [0.19.0] — 2026-12-08

### Changed: shorter runs, same checks
- `runner.py test failed`: after a fix, re-run only what failed in the last full / E2E log (Go
  packages, pytest ids, jest / vitest / Playwright specs) with `dev_runner.test_failed` (a command
  with `{targets}`). The full suite still runs once, after the last fix, before the PR. On a real
  epic the full backend suite took 5 h; its 27 failing packages are a small part of that.
- Merges (`merge`, `merge-fix`) refuse planning ids / the tool name / the output folder on added
  lines in plain mode (exit 5): the story's own developer rewrites them in minutes, instead of a
  cleanup agent over the whole epic at the PR (45 min, 233k tokens on that epic).
- `runner.py test wait [--minutes N]`: a capped wait for a long test run. The skills forbid shell
  wait loops (`until … sleep`): two of them had run for 10 hours.
- `/dev-runner:pr-fix`: small review items are grouped per app, aiming at 2–3 fixers per round.
- **One run = one epic.** The plan shows an **Isolation** line: the run touches only its own
  stories, branch, worktrees and test data; with no `dev_runner.test_env` it warns that tests
  share the project's database with other runs and proposes a database per epic (`{run}`).
- The plan reminds that the orchestrator tab should run on sonnet (agents keep their models).
- The context hand-over hook stays quiet in a project with no dev run.

## [0.18.0] — 2026-12-07

### Added: `/dev-runner:tour` — film the main flows with demo data
- Films each journey of `journeys.md` on the running app, no dev run needed: the evidence agent
  starts the app (or reuses one already running), runs `evidence.seed` once, walks the steps
  with the project's Playwright and records a video with a caption per step (`Bước 2/5: …`),
  the step times and one screenshot per step.
- `runner.py tour plan [J-01 …] [--no-video] [--slow MS] [--dir PATH]` writes the plan;
  `runner.py tour index` converts the video to mp4 when ffmpeg is installed (else keeps the
  .webm) and writes `evidence/tours/<slug>.md` (Video section added; ticks kept) and
  `evidence/tours/index.html` (video beside the steps; click a step to jump there; works from disk).
- `evidence.video`: `tour` (default) · `always` (the end-of-epic tours are filmed too) · `off`.
- The evidence agent installs Playwright's own ffmpeg inside the project when video needs it.

## [0.17.0] — 2026-12-06

### Changed: a large tab finishes its agents before it hands the run over
- Agents belong to the tab that started them, so a new tab could not see them. The hand-over
  waited for a moment with nothing in flight, which a rolling wave run almost never has: users
  opened a new tab while agents ran and lost sight of them.
- Now, past `dev_runner.context_warn` with agents running, the Stop hook **drains** the tab: it writes
  `<output>/.local/dev-run/handoff.json`, `runner.py next` starts no new story, and the work in flight
  (review, merge, tests, their fixes) finishes in that tab. When nothing is in flight, `runner.py
  next-step` shows the new `handoff` card and the session tells the user to open a new tab.
- `runner.py init` in the next tab (`/dev-runner:continue`) ends the hand-over. `runner.py status`
  shows `hand-over: waiting for N agent(s)`.
- The hand-over now comes as soon as the agents are done, not 50k tokens later.
- `dev_runner.auto_handoff: false` keeps the old plain message.

## [0.16.2] — 2026-12-06

### Fixed: Windows (Git Bash)
- Test runs (`runner.py test full|e2e`) work on Windows: msvcrt locks instead of `fcntl`, a
  process check that no longer KILLS the process (`os.kill(pid, 0)` terminates it on Windows),
  `taskkill /T` instead of process groups, no `SIGHUP`.
- Test commands run in Git Bash, never WSL's `System32\bash.exe` (Windows finds that one first).
- allow_all: paths compared case-insensitively with `/`, so edits inside the project are no
  longer floored as "outside the project". PowerShell gets the floor (git push still asks) but is
  never auto-approved; the tab guard covers it too. Session start says to use the Bash tool.
- `py.sh` also finds the `py -3` launcher.

## [0.16.1] — 2026-12-06

### Changed: UI evidence spends fewer tokens
- The evidence agent never opens a screenshot, installs and runs Playwright with quiet flags
  (`--loglevel=error`, `--reporter=line --quiet`), reads an API cut short for real ids, and on a
  failure re-runs that one test instead of reading logs. Command output was where the tokens went,
  not the screenshots. Same screenshots, same report.

## [0.16.0] — 2026-12-06

### Added: test targets (emulator, browser, device) with a "Not verified" list
- Reads `testPolicy.targets` and each story's `verifyOn` (handoff schema 1.9). The run plan
  shows the target commands before the approval.
- `R test targets` (or `R test target NAME`) runs the targets the merged stories need. They pass
  the same safety floor as other test commands, and are approved without a prompt only under
  allow_all.
- A target with no command, or whose `check` fails, is recorded as unverified. It does not block
  the PR: the PR description and the report get a **Not verified** checklist with the manual steps.
- A cheaper target is never run in its place, and developers do not add platform support only to
  make a test run.
- A target's pass proves only the ACs a test was written for. The developer writes that test (it
  does not run it) and lists it in a `Targets:` PR note; the reviewer blocks a missing one. An AC
  with no test on its target goes to **Not verified**, never into the pass.
- An older manifest without `verifyOn` falls back to the story file's Verify on line.
- `check` only looks (60 s limit, no pipes held), so a check that starts something cannot hang it.

## [0.15.0] — 2026-12-05

### Added: isolated test environments, so test runs can go side by side
- **Why.** Long test runs waited for each other, even on a strong machine. Two epics shared one
  database, its ports and its cache, so running them together broke migrations ("dirty
  database version") and could point tests at the other epic's server.
- `dev_runner.test_env` is a template of KEY=value pairs. `{run}` is this run's name (keeps each
  epic's databases apart), `{lane}` is the slot number, and `{port:N}` is N + lane ×
  `test_port_step` (the lane and port values keep runs that go at the same time apart).
  `R test full|e2e` fills the template in and passes the values to the test command. It writes
  them at the top of the log and records them with the result. It works with any database or
  stack: database / schema names, ports, cache index or key prefix, bucket / index names, a
  compose project name.
- The checks run before a lane starts. A lane that would share a value with a running test,
  or a port held by another run's process, waits instead of starting. Any other process on a
  port gives a warning.
- `test_parallel` > 1 now applies only to projects with a `test_env`. A project without one
  keeps using slot 0, one run at a time.
- New `R test-env`:
  - `show` (each lane filled in, with the ports in use);
  - `detect` (the variables the test setup reads, with file:line, for the AI to propose a
    template once per project; hard-coded names are listed as a project fix);
  - `set` / `set-cleanup` (write to config.yaml; the permission hook always asks);
  - `cleanup` (the command that drops this run's own resources; it must name `{run}`).
    `R cleanup` prints it after the PR is merged.
- Limit: only runs through `R test` are isolated. The tests after each merge use the project's
  defaults.

## [0.14.0] — 2026-12-05

### Added: test results after each merge are recorded
- **Why.** The tests after each merge ran from the orchestrator's shell. Only a failure left a
  trace, so the PR could not say which tests had passed.
- New `R tested <id> pass|fail --command "<what ran>" [--test T]` records the command, the
  integration commit and the result on the story. `fail` also marks the story
  `test-failed`, which replaces `R set … test-failed`. The test re-run after a fix is
  recorded the same way.
- When a wave has no conflict zone, `R merge` records the clean merge itself.
- `R pr-draft` and the run report show one line based on the records, for example "After each
  merge (3 stories): 2 pass; 1 clean merge only; failed then fixed: 1.2". A story with no
  record is listed as "not recorded" and is never counted as a pass.

## [0.13.0] — 2026-12-05

### Added: the PR description is gathered during the run, not written at the end
- **Why.** Every run ends in a PR. Writing its description at the end meant reading the
  reports, stories and diffs again, which cost tokens and lost the "why" that was known when
  the code was written.
- Developer reports end with `## PR notes` (Change / Why / Risk / Check), fixer reports with
  Fix / Cause / Check. These are plain words written while the change is fresh. After a
  review fix the developer rewrites them.
- `R merge` and `R merge-fix` copy those notes and the review verdict into the run state.
  `R test full|e2e` records each result (pass / fail / timeout, commit, command).
- New `R pr-draft` writes `pr-body.md` from the state: changes per story, fixes, tests,
  security, screenshots, decisions and follow-ups. A missing part is marked
  `<!-- TODO … -->`, and so is a test that ran on an earlier commit. It also lists planning
  ids to remove. The `pr-body` step now only fills those gaps and trims the text.
- `R publish` refuses a PR description that still has a `<!-- TODO` gap.
- The run report's Tests section is filled from the recorded results.

## [0.12.0] — 2026-12-05

### Added: `R test full|e2e`, long test runs that cannot pile up
- **Why.** Several full suites ran at once, two of them for the same epic, sharing one machine
  and database for hours; a package that did not build was only seen in the log.
- One long run at a time on the machine, across projects and tabs; the rest wait in line.
  A pass on the same commit and command (clean worktree) is reused, not run again.
- `dev_runner.test_build` (or `approve --build`) runs first and stops the run when it fails.
- Total time limit (360 min) that stops only the run's own processes; a warning after 20 min
  without output; failing lines are printed at the end. `R test status` and `R status` show
  what runs and what waits. Machine settings in `~/.claude/dev-runner.yaml`: `test_parallel`,
  `test_timeout_minutes`, `test_stall_minutes`.
- Limit: only runs started through `R test`. A command typed by hand, or a tab on an older
  plugin, is not seen.
- A run that waited for the same run (same commit, same command) takes its result, pass or
  fail, instead of running it again. Untracked files do not count as changes.
- `R test` runs project commands, so the permission hook approves it only with allow_all on.
  With allow_all off it gets the normal prompt.

### Fixed (review of the Python helpers)
- **The final secret scan never blocked the push.** `R secrets final` stored its result under
  `batch` and `R publish` read `final`. Both use `final` now.
- **`R next-step` crashed on the `land` step** (finish: merged + auto_merge: true): the step
  had no text.
- **A story or fix merge during a sync conflict threw the sync away.** The failed merge was
  followed by `git merge --abort`, which aborted the resolver's staged sync. `R merge` and
  `R merge-fix` now refuse while a merge is in progress or tracked files are modified, and a
  merge git refuses for another reason is no longer reported as a conflict.
- **`runner.py allow-all on` was approved without a prompt**, so a session could turn
  allow_all on by itself. The hook now always asks.
- Safety floor: GitHub writes through `gh repo / secret / variable / workflow / run / label …`
  (not only `gh pr / issue / api`), and `rm -r` of `.git`.
- `R fix` kept no story link on a second attempt. A journey's `Slug` is cleaned before it
  becomes a file name.

## [0.11.1] — 2026-12-05

### Fixed: long background commands have readable names
- **Why.** A full test run showed in the task list as raw shell text (`S=/private/tmp/…`), so
  nobody could tell what had been running for hours.
- `run` has a **Long commands** section: a plain `description` (what, which epic or story,
  where), `run_in_background` instead of `&` / `nohup`, one line before it starts (with the
  log), and no second full suite in the same worktree. `sync`, `fix`, `finish` and the
  developer, fixer and resolver agents follow it.

## [0.11.0] — 2026-12-05

### Changed: an approved run is decided, runs to the end and asks nothing more
- **Why.** Runs kept stopping to ask again: whether to go on, in which order to do the final
  steps, and a card that asked the push OK in a second turn right before Claude Code's own
  permission prompt for the same push.
- **"Run to the end"** is now its own section at the top of `run` (and `continue` points to it). After the
  approval everything is decided: no "shall I continue", no confirming the order of steps or a
  choice the plan, `config.yaml` or a recorded decision already makes. It overrides any softer
  wording below it. The run reads `R next-step` after each step and goes on; it may stop only
  for a parked story (last), the walkthrough, the push permission prompt, the ready PR, and
  quota or tab hand-over.
- **One OK, not two.** The approval message now says it covers the push and ONE PR. The
  `publish-ok` step is `go on`: the run calls `R publish --yes` directly, and Claude Code's permission
  prompt (the safety floor, unchanged) is the one OK. Denying it ends the run at the report; the
  run does not retry.
- **One epic = one PR**, written into `run` and `finish`: stories are merged into the integration
  branch locally and never pushed or opened as PRs of their own.

## [0.10.0] — 2026-12-04

### Added: a tab guard, and an automatic hand-over when the context is large
- **Why.** Agents belong to the tab that started them. A new tab shows "0 agents" and cannot see
  a run in flight elsewhere, so typing `/dev-runner:run` or `:continue` there could merge and test
  over the running tab.
- **Tab guard** (`hooks/scripts/run_lease.py`). The run keeps `<output>/.local/dev-run/lease.json`
  (which tab, last activity). The tab that drives the run refreshes it on every tool call. When
  another tab is about to run a state-changing `runner.py` command (`init`, `start`, `set`,
  `merge`, `approve`, …) while the lease is live and work is in flight, it gets ONE permission
  question naming the other tab and how long ago it was active. Allow takes the run over; Deny
  leaves it, and `/dev-runner:status` shows progress. Read-only commands never ask. A tab that
  stopped at its card with nothing in flight never blocks a new tab.
- **Where it shows.** `runner.py status` prints `driven by tab … · last active N min ago`; the session
  hint says so when a new tab opens on a run that is in flight.
- **Hand-over.** When the conversation passes `dev_runner.context_warn` and nothing is in flight, the
  Stop hook makes the session hand the run over itself: print the stop card and tell the user to open
  a new tab and type `/dev-runner:continue`. With work in flight it only says to wait for the card first
  (the old message told users to open a tab "when the current step ends", which they read as "now").
- **Config** (`dev_runner:`): `tab_guard: ask | off` (default `ask`), `tab_guard_minutes: 15`,
  `auto_handoff: true | false` (default `true`).

## [0.9.0] — 2026-12-04

### Added: a Decisions section in the run report
- `runner.py report` adds **Decisions**: the planning decisions (`cq-log.md`) the run relies
  on, meaning those the stories cite, those listed for a story of the run, and global ones. Per decision:
  the choice, provisional or confirmed, who chose it (you or the AI), the AI's reason, the
  assumption, the other options and the reversal cost. A still-Open one says so.
- It is a record. Provisional decisions are final (bmad 0.37.0), so the report never asks to
  confirm them. In plain mode the ids are dropped.
- The PR description built from the report carries the decisions too.

## [0.8.0] — 2026-12-04

### Added: open the PR first, sync the target branch while it is in review
- `dev_runner.sync_base: after-pr` changes the order of the end of a run. The PR opens without
  syncing its target (for example `develop`) first: no sync at the start, and none before the
  final tests. The reviewer can start at once.
  - The card's next step is then `sync-base`: `sync --from <target>`, resolve conflicts with
    review, re-run the affected tests, publish.
  - The PR updates itself. "Sync with develop" stays under Missing until it is done.
  - The default stays `before-pr`.
- Commits added after the PR opened (a sync, a fix) are published to it automatically, in
  both `pr` and `merged` modes.
- A sync from the PR's target after the PR opened is recorded (`finish.base_synced`).

## [0.7.0] — 2026-12-03

### Added: tours of the user journeys and the developer's own walkthrough
When AI writes the code, the people who own it lose sight of how it is used. The run now ends
with them using it.
- **Journey E2E.** A story whose E2E affected names `journey:<slug>` gets that journey's spec
  from the developer agent: one test, a `test.step` per row of `journeys.md`, branches as their
  own tests, and the journey's title (never its id) as the test name.
- **Tours.** `evidence plan` adds one tour per journey the run touched: one screenshot per step,
  after the demo data loads (`evidence.seed`), with no mocks. `evidence index` writes
  `evidence/tours/<slug>.md` (start command, demo data, persona, data, then per step "I see …"
  with a checkbox and the screenshot) and `tours/index.md`. It never overwrites a tour the user
  has already ticked.
- **Walkthrough gate.** `runner.py walkthrough` shows the start commands, the seed, each tour's
  ticks and the notes. `walkthrough note "…" --kind bug|question|ok`, `walkthrough done` and
  `walkthrough skip --reason …` record what happened.
  - `dev_runner.walkthrough`: `before-merge` (default) lets the PR open but keeps it from
    "ready"; `before-pr` stops before the push; `off` skips the gate.
  - Only the person can mark it done.
  - Notes: a bug gets the fix flow, and a question goes back to planning.
- The report has a Walkthrough section, and the card lists the walkthrough under Missing until
  it is done.

## [0.6.1] — 2026-12-03

### Changed: the PR's branch and target follow each epic
- `pr_base` and `pr_branch` no longer need to be set per epic. By default they come from the
  handoff: the integration branch and the final-PR target.
- When the remote already has the branch in another case (local `epic-abc-1`, remote
  `epic-ABC-1`), the remote's spelling is used. This avoids a second branch on the remote.
- Per-run settings:
  - `approve --pr-base B --pr-branch NAME --finish report|pr|merged`;
  - `runner.py pr-config` with the same flags, or with no flags to show them and where each
    comes from.
  - Precedence: this run, then config.yaml, then the handoff. The next epic starts fresh.
- The plan shows the `PR:` line.

## [0.6.0] — 2026-12-03

### Added: from the report to the PR, and on to the merge
A run used to stop at its report. The user then pushed, opened the PR, merged fix branches into
it and kept asking what was missing. Now `dev_runner.finish` sets how far it goes:
- **`report`** stops there, as before.
- **`pr`** (default): one OK, then the runner pushes the integration branch and opens the PR.
  - The push goes to `dev_runner.pr_branch`, and is never forced.
  - The PR targets `dev_runner.pr_base`. Its description is written first.
- **`merged`** does the same, then follows the PR until it is merged: CI failures get a fixer,
  review comments the pr-fix flow, a moved base branch a sync. Each change is pushed again.
  - With **`auto_merge: true`** it merges the PR itself (`merge_method`). That needs an
    approval (or no review required), every check green, no open thread, and the head being
    exactly what was pushed.
  - Otherwise the card says "ready to merge" and the user merges.

New runner commands:
- `next-step`: the **stop card**, with Done, Missing, PR, Next, and continue or stop. It
  replaces "what now?"; the session-start hint names the next step too.
- `finish-set` records the final steps (tests, security, evidence, bugs, report).
- `publish [--yes]` pushes and opens the PR. It refuses:
  - a remote that moved (sync first);
  - a likely secret;
  - planning ids or tool names in the branch, commits or PR text in plain mode;
  - temporary ticket keys in a PR into main.
- `pr-state`, `pr-wait` (wait while CI runs) and `land` (auto-merge).

Other changes:
- New skill `/dev-runner:finish`. `run`, `continue` and `status` use the card. `fix`, `sync`
  and `pr-fix` push to the run's own PR through `runner.py publish`.
- Permission hook: `runner.py publish --yes` always asks, and that prompt is the user's one
  OK. Later pushes of the same run do not ask. Agents still never run `git push` or `gh pr`
  writes; those stay on the safety floor.
- A re-`init` keeps the finish state, read PRs and the evidence counts.

## [0.5.2] — 2026-12-03

### Fixed
- **Planning sessions kept asking for permission** although allow_all was on for the machine. The
  project config from `bmad:init` said `allow_all: false`, which wins. The session-start hint now
  says so when the project's `false` overrides a machine-wide `true`, and suggests blanking it or
  running `runner.py allow-all on`.
- An empty `allow_all:` with only a comment is read as unset, not as the comment text.
  `runner.py allow-all on|off` now writes `key: value   # comment` (it used to write `true# …`).

### Added
- allow_all also covers WebFetch / WebSearch (research) and Read / Glob / Grep outside the project.
  Reads inside the project never prompt and are not logged. Credential folders (`~/.ssh`, `~/.aws`,
  `~/.gnupg`, `~/.kube`, `~/.docker`, `~/.config/gh`, `.netrc`, Keychains) still ask.

## [0.5.1] — 2026-12-03

### Changed: a much smaller orchestrator context
Measured on a real run: agent replies about 30k tokens, briefs pasted twice about 23k, and
long orchestrator recaps about 45k.
- **Briefs are files.** `runner.py brief|resolve|fix|sync|bugs|evidence` write each agent's
  brief to `<output>/.local/dev-run/briefs/` and print two lines: the paths, and
  `agent prompt: Read your brief at <file>`.
  - New `runner.py brief ID --role reviewer` and `runner.py fix-review NAME` write the
    reviewer's brief: files outside scope, secret lines to confirm, and the security or
    conflict focus.
- **Reports are files.** Every agent writes its full report to
  `<output>/.local/dev-run/reports/` and replies in at most 5 lines: verdict, commit, path.
- **One progress line per event.** Skills forbid recaps, pasted diffs and logs, and pasted
  briefs. A full summary comes only at the end or on request.

### Added
- **Context watch** (Stop hook `context_watch.py`).
  - In a session that drives a dev run, it estimates the conversation size since the last
    compaction, at about 3.5 characters per token. On a real 204k session it estimated 210k
    and took about 50 ms.
  - Past `dev_runner.context_warn` (default 150000) it suggests a fresh tab plus
    `/dev-runner:continue`, in the configured language, then again every further 50k.

## [0.5.0] — 2026-12-03

### Added
- **UI evidence: before / after screenshots** of every screen a merged story lists under
  `UI affected`, in each listed state and viewport.
  - `scripts/evidence.py` detects how each front-end app runs, reading files only:
    - start command: Playwright `webServer.command`, a pixi task, or the package.json script;
    - URL / port: `baseURL` (including the `env || 'literal'` form), `webServer.url` / `port`,
      the Cypress `baseUrl`, `--port` in the dev script, the Vite `server.port`, `PORT` in
      `.env*`, or the framework's default port;
    - login: `storageState`, `.auth/*.json` or an auth setup file;
    - viewports: Playwright `devices`, else desktop 1440×900 and mobile 390×844.

    Multi-app repos are handled.
  - The run plan shows what was detected, and where, for one confirmation.
    `runner.py evidence set APP start|url|login VALUE` fixes it. The fix is stored on this
    machine only.
  - `runner.py evidence plan` writes the shot list and prepares a detached worktree of the
    base branch for the before side. `runner.py evidence index` writes
    `<output>/evidence/index.md` per story and counts missing images.
  - New `evidence` agent (sonnet) writes a capture spec plus config under
    `<app>/.dev-runner-evidence/` (git-ignored) and lets Playwright's `webServer` start and
    stop the app. It reaches empty / error / loading states by mocking the API in the spec,
    never in app code. When the app prints another port, it uses the real URL. When an app
    has no browser tool, it borrows another app's or installs nothing.
  - `/dev-runner:run` captures evidence after the final tests. The report has a UI evidence
    section. Evidence never blocks the run.

## [0.4.2] — 2026-12-03

### Fixed
- **Dev runs talked English to Vietnamese teams.** Every skill now speaks
  `languages.communication` from the project's config.yaml. That covers progress lines,
  questions, summaries and reports. Runner output and agent replies are translated when
  relayed; commands, paths and commits are unchanged.
- `runner.py init` (the plan) and the session hint print the language to use.

## [0.4.1] — 2026-12-03

### Added
- **allow_all for the whole machine.** `~/.claude/dev-runner.yaml` with `allow_all: true`
  turns it on for every project; the hook reads it at every call.
  - A project's own `dev_runner.allow_all` (true or false) in its config.yaml wins.
  - Projects without the planning plugin are covered too. They log to
    `~/.claude/dev-runner/logs/<project>-<hash>/`.
- `runner.py allow-all on|off|status [--machine]` sets it for the project or for the machine,
  and says which setting applies here. The session hint says where allow_all comes from.

## [0.4.0] — 2026-12-03

### Added
- **`/dev-runner:sync [branch]`** syncs from any branch (`develop`, `release/x`). Its
  default comes from `dev_runner.sync_from`, else the final PR's target. `runner.py sync
  --from BRANCH`; `--commit` and `--abort` reuse the branch in progress.
- **`/dev-runner:pr-fix <number>`** handles a PR's review comments:
  - `runner.py pr N` reads the open review threads (skipping resolved or outdated ones),
    review summaries and comments, through gh, read-only;
  - one triage approval: fix, question, disagree, done or skip;
  - fixes run on `fix/pr-N-K` branches cut from the PR's branch (`runner.py fix --base
    --pr --item`), with a sonnet fixer and an opus review, then merge locally into the PR
    branch (its own worktree, or the integration worktree);
  - `runner.py pr-replies N` drafts one reply per item, flags replies that leak a tool name
    or planning id, and notes the exact post command;
  - posting is the user's call (`dev_runner.post_pr_replies`); a comment that asks to change
    a locked AC or a decision goes back to planning.
- Test hook: `DEV_RUNNER_GH` points the runner at another gh binary.

### Changed
- **Safety floor covers every GitHub write.** `gh pr` / `gh issue` comment, review, edit,
  close, reopen, ready, lock, delete, create and merge always ask. So does `gh api` with a
  write method or with fields, except a GraphQL query that is not a mutation.

## [0.3.0] — 2026-12-03

### Added
- **Secret scan before every merge** (`runner.py secrets`, also run inside `merge`).
  - Only the lines a change adds are scanned.
  - High-confidence hits park the story before it merges: private keys, AWS, GitHub, Slack,
    Stripe live and Google keys, JWTs, credentials in non-local URLs, and committed `.env` or
    key files. A false positive merges only with `--skip-secrets`, on the user's word.
  - Secret-like assignments go to the reviewer to confirm. Placeholder and test values are
    skipped.
- **Security per story.**
  - The run reads each story's `security` (manifest 1.7, or the story's Security line) and
    `securityPolicy` (or config `security:`). The plan lists the sensitive stories.
  - Sensitive stories get a SECURITY block in the developer brief.
  - The reviewer runs a security pass on them: authorization / IDOR, input and injection,
    data exposure, sessions and crypto, security tests. A security defect is BLOCKING.
- **Dependency check at the end** (`runner.py deps`).
  - It lists the dependency lines the batch changed, from manifests.
  - `dep_check: auto` picks the project's tool: pnpm, yarn, npm or composer audit,
    govulncheck, cargo audit, bundle audit, pip-audit. In pixi projects it runs through
    `pixi run`.
  - Missing tool: nothing is installed. The changed list goes to the reviewer, the result is
    reported as "not scanned for CVEs", and a one-line install hint is shown.
  - `osv-online` is opt-in, because it sends package names out.
- **Bug hunt has a security pass**: a second bug-hunter that looks only for security defects
  across the batch.
- The report gains a Security section.

## [0.2.5] — 2026-12-03

### Changed
- **Stories added after the approval wait for their own OK.** Examples are a story from
  `bmad:epics-and-stories` or `bmad:correct-course` that reaches the manifest mid-run.
  - The run state keeps `approved_ids`. `runner.py init` lists new stories as
    "NEW since the approval", with wave, dependencies, scope and risk.
  - `next` never starts them. The approved stories keep running.
  - `approve` lets them in. Without an OK they are listed in the report under "Needs you".
- `/dev-runner:continue` shows only the new stories and asks one question.
- Older run states count every known story as approved, so a resumed run is not asked
  again.

## [0.2.4] — 2026-12-03

### Changed
- **Permission log says who did what.** Each line now carries `agent_id`, plus the
  `worktree` and `branch` (story/…, fix/…, resolve/…) the call ran in. All developers
  previously logged the same `dev-runner:developer`.
- `/dev-runner:status` summarizes the log per branch: calls, files edited, test and build
  commands. It also flags rule breaks.
- The developer, fixer and resolver agents, and the developer brief, now say:
  - change files only with the Edit / Write tools: no `sed -i`, and no Python or Node script
    rewriting files;
  - no bare `python3` / `node` / `npx` in a pixi project;
  - no `&&` chains around writes or tests.

  A first real run showed an agent doing all three.

## [0.2.3] — 2026-12-03

### Fixed
- **`bash -c "…"` look-arounds prompted.** Dev agents wrapped read-only chains in
  `bash -c "cd …; git ls-files …; grep … | head"`.
  - The read-only checker now checks the script inside `bash|sh|zsh -c` with the same rules,
    nested at most 3 deep. Anything that writes still prompts.
  - The planning hook also considers single `sed`, `cd` and `bash -c` commands.
- developer, fixer and resolver are told never to wrap commands in `bash -c`.

## [0.2.2] — 2026-12-03

### Fixed
- **Read-only look-arounds still prompted**, for example
  `cd <repo>; B=story/1.6-…; git show $B:file | sed -n 30,60p; git grep -n "…" $B -- dir | head`.
  `readonly_cmd.py` now also accepts these, still only when every part reads:
  - `cd DIR`;
  - lone `NAME=value` assignments;
  - `sed -n` in print-only form (`N,Mp`, `$p`, `/re/p`);
  - `git grep` (never `-O`).
- **Security:** variables set inside the command (assignments and `for` loop words) are now
  substituted before each part is checked. `B=--output=x; git diff $B` and
  `for o in --output=x; do git diff $o; done` are rejected; earlier versions let a loop
  variable through.
- The dev-runner hook approves read-only inspection by itself too, so it works in projects
  without the planning plugin.

## [0.2.1] — 2026-12-03

### Fixed
- **Runner calls still prompted in VS Code.** The orchestrator wrapped the runner in a
  shell function (`R() { bash …/runner.py "$@"; }; R next; git worktree list | grep …`). The
  hook approved the runner only as a lone direct call, so this form fell through to a prompt
  when `allow_all` was off.
  - The hook now also approves:
    - that function form, when it points at this plugin's own `runner.py`;
    - direct runner calls chained with read-only look-arounds, checked by a bundled
      `readonly_cmd.py`.
  - Anything else in the chain still prompts: `rm`, `push`, `$(…)`, or a function that
    points elsewhere.
- Every skill now says: write each runner call out in full, with no function or alias, and
  chain only read-only commands after it.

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
