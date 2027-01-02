---
name: run
description: |
  Run the stories of a planning handoff wave after wave until the queue is empty: one
  developer agent (sonnet) per story in its own worktree, an opus review, a local --no-ff
  merge into the integration branch, conflict-zone tests after each merge, E2E and the full
  suite once at the end. Merge conflicts are resolved, failing tests are root-caused and
  fixed, main is synced in, and an opus bug hunt runs before the report. The user approves ONCE and that approval settles everything; the run never stops between waves, never
  asks mid-run (stories needing a decision are parked) and goes on by itself to the PR. Then
  /dev-runner:finish pushes behind Claude Code's one permission prompt (dev_runner.finish: pr, the
  default), or follows the PR until it is merged (merged). One epic = one PR.
  Started only by the user typing /dev-runner:run.
disable-model-invocation: true
allowed-tools: Bash, Read, Edit, Agent, SendMessage
effort: medium
---

# Dev run — every wave, back to back

Talk to the user in `languages.communication` from the project's config.yaml (`R init` and the
session hint print it, for example Vietnamese): every progress line, question, summary and report you
write for the user. Runner output and agent replies are English; translate them when you relay
them. Commands, paths, branch names and commit messages stay as they are.

**Keep this session's context small.** It runs for hours.
- Between events, write ONE progress line: the status line `R` prints. Do not recap what an
  agent did and do not paste diffs or logs.
- Agents reply in at most 5 lines; their full reports are files. Open a report only when you
  must decide something from it, and read only the part you need.
- Give a full summary only at the end (the report), or when the user asks.
- Spawn every agent with the `agent prompt:` line `R` printed: `Read your brief at <file>`.
  Never paste a brief's text into the prompt.

`R` below means
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py"`.
Run each `R …` as ONE shell call. Keep your own messages short.

Write every `R …` out in full, as its own shell call (for example `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py" next`). No shell function or alias for it and nothing chained after it except read-only look-arounds (`git log`, `git worktree list | grep …`): the permission hook approves it in exactly those forms.

## Run to the end (overrides every softer wording below)

Once the plan is approved, **everything is decided**. Run on, without stopping, to the PR.

- Do not ask the user anything, do not ask "shall I continue", do not ask to confirm an
  order of steps, a choice the plan or `config.yaml` already makes, or a decision already
  recorded (a CQ, a D-ID). If a rule here and a habit disagree, this section wins.
- After every step read `R next-step`: its first line says `go on` or `stop`. `go on` → do
  that step and read it again. Never write a plan of the remaining steps and wait for an answer;
  the card is the plan.
- **End your turn only while an agent or background command is working, or at a stop card.** A turn
  that ends with a status report and nothing running leaves the run dead until someone types
  "next". A Stop hook (`R keep-going`) sends you back to work then; do what it says.
- The user asks something mid-run ("how far?", "bao nhiêu %")? Answer in a few lines from `R status`, then go
  on in the same turn. The user says stop / pause ("dừng lại") → `R pause`, and stop.
- Do not wait "for a go-ahead" between steps. Waiting is only for background agents and
  `R pr-wait`, and you wake on their notification.
- Stop ONLY at these points, each one a card or a single question:
  1. a story is parked, and only after everything else that can run has run;
  2. the walkthrough, when `dev_runner.walkthrough` needs the person's hands;
  3. Claude Code's permission prompt on `R publish --yes` (the one OK to push, see section 1);
  4. the PR is ready and the user merges it (or `auto_merge` merges it);
  5. the quota ran out, or (`dev_runner.auto_handoff: true` only) the `handoff` card: see step 6 of
     the loop.
  6. `nothing-merged`: no story could be merged; one table of what each parked story needs.
- One epic = one PR: the integration branch of this handoff goes to its target in one PR. Stories
  are never pushed or opened as PRs of their own.

## Long commands (tests, builds, `R pr-wait`)

The person sees only a task's name and its running time, so both must make sense.

- Give every shell call that can take over a minute a `description` that says what, which
  epic or story, and where: `Full test suite, epic ABC-12, backend`. In the conversation's
  language.
- Run it with `run_in_background: true` on the call itself. Never detach it with `&`, `nohup`
  or `( … ) &`, and never start the command with variable assignments such as `S=/tmp/…`: the
  task then shows as raw shell text, and its end is not reported.
- Before it starts, write one line: what runs, why, the log file, and roughly how long when an
  earlier run tells you.
- **Never write a wait loop** (`until …; do sleep …; done`, `while pgrep …`, `tail -f`): it has
  no end when the file or process it waits for never comes, and it runs for hours as a
  background task. A background `R test …` call reports its own end. To wait for a test run
  another call started: `R test wait --minutes 30` (capped, prints the result).
- **After a test fix, re-run only what failed**: `R test failed` (it reads the last full / E2E
  log and runs `dev_runner.test_failed` with the failing packages / tests). Minutes, not
  hours. Called again it runs only what still fails. `TIME LIMIT, not a failing test` in the
  output → no fixer and no second run: propose the settings it prints. The full suite runs **once**, after the last fix, before the PR; never after each fix.
- The final E2E and full suite go through `R test e2e` / `R test full`, in the background,
  never as the raw command. It runs one long run at a time on the machine (the others wait
  in line), reuses a pass on the same commit, builds first when `dev_runner.test_build` is
  set, and keeps the log. `R test status` shows what is running or waiting, and how far:
  while a test runs, quote its `progress:` line to the user, never just "waiting for the result". Never stop a run
  this session did not start.

## 0. Before anything

- Run `R init`. It reads `<output>/handoff-manifest.json`, resumes any earlier run, and
  prints the plan. Missing manifest → tell the user to run `bmad:parallel-plan` then
  `bmad:dev-handoff` in the planning session, and stop.
- **One run = one epic, and only that epic.** Other epics or tasks may run at the same time in
  other tabs or checkouts. This run works only on its own stories, its integration branch, its
  worktrees and its own test data. Never touch another run's branch, worktree, database or
  running server; never "fix" a failure that comes from another epic (report it).
  - The plan's **Isolation** line says whether tests get a database of their own. `! NO
    dev_runner.test_env` → with the approval, propose one: `R test-env detect` lists what the
    project reads (DATABASE_URL, TEST_DATABASE_URL, ports…); suggest a database named with
    `{run}` (one per epic, e.g. `app_test_{run}`) and a cleanup that drops only `{run}`'s
    database; `R test-env set …` on the user's OK. With it, tests of two epics never collide,
    and `test_parallel` can run packages side by side.
  - The plan's **Orchestrator** line: this tab should run on sonnet; say it once if the
    session shows opus.
- Permission prompts stall a run. Say once, in one line, how to avoid them for their
  surface: **VS Code extension** → pick **Auto** in the mode indicator under the prompt box
  (the project's defaultMode is ignored there); **terminal** → `claude --permission-mode
  auto`. Or turn on allow_all, which approves everything except a safety floor and logs every
  command, in one of two ways:
  - `R allow-all on` for this project;
  - `R allow-all on --machine` for every project on this machine, through
    `~/.claude/dev-runner.yaml`. A project's own `false` still wins.

  Turn it on only when the user asks.

## 1. One approval

Show the plan `R init` printed: waves, stories with their dependencies, **models
(implement / review)** from `handoff-manifest.json`, the test policy, the test commands, and
the detected app settings for UI evidence (start command, URL, login, viewports, and where each
was found).

**Confirm coding & review models before starting (handoff-first rule):**
- Explicitly ask the user in this approval message to confirm the **implement** (coding) and
  **review** models shown from `handoff-manifest.json` (`modelPolicy`), or say if they want to
  change them.
- On Copilot / Antigravity show the `Models on …` line of the plan instead: those are the models this
  account can use. Nothing saved or a wrong one → `/bmad:dev-handoff` step 5b sets it.
- **If the user wants to change either model, do NOT switch models directly or override them
  silently.** Stop before `R approve`, tell the user to re-run `/bmad:dev-handoff` first to update
  `modelPolicy` in `handoff-manifest.json` (and `dev-run-prompt.md`), and then run `R init`
  again so the dev run picks up the new models cleanly.
- **If the user requests a model change mid-run** (e.g. quota exhaustion), never cut off an
  in-flight agent: finish or park every running story first so nothing is in flight, re-run
  `/bmad:dev-handoff` to update `handoff-manifest.json`, and then continue with `/dev-runner:continue`
  using the new model policy.

A `?` or a wrong value: ask in the same message and record the answer with
`R evidence set <app> start|url|login "<value>"`. If a test command shows `?`,
read the project's own task runner (pixi.toml tasks, package.json scripts, Makefile,
CLAUDE.md) and propose `focused`, `e2e`, `full` commands in the same message. Ask for ONE
OK, and say in the same message that this OK also covers pushing the integration branch (never
forced) and opening ONE PR for the epic; Claude Code still raises one permission prompt for the
push, and that prompt is the same OK, not a second question. The plan's `PR:` line shows where the PR goes for this epic: the branch and target come
from the handoff, and a remote branch with the same name in another case is reused. When the
user wants something else for this run only, add `--pr-base <branch>`, `--pr-branch <name>` or
`--finish report|pr|merged` to the approval. The next epic's handoff starts fresh. On the OK:
`R approve --focused "<cmd>" --e2e "<cmd>" --full "<cmd>"`. From here on do
not ask the user anything until the end.

Then, when `dev_runner.sync_main` is not `false` and `dev_runner.sync_base` is not `after-pr`, sync once before the first story:
`R sync` (see **Sync with main** below).

## 2. The loop

Repeat until `R next` prints `[]` and no agent is running:

1. **Start what can start.** `R next` prints the stories whose dependencies are merged, up
   to the free slots. For each: `R start <id>`, `R brief <id>`, then spawn ONE agent per
   story, all in one message: `subagent_type: "dev-runner:developer"`, `model` and `effort`
   from the brief's last line (implement policy, default sonnet / medium),
   `run_in_background: true`, prompt = the `agent prompt:` line (the brief stays in its file). Never pick a bigger model because a
   story looks risky.
2. **Wait** for task notifications. Do not poll and do not sleep.
3. **Developer finished:**
   - reply starts with `NEEDS-DECISION` → `R set <id> parked --note "<one line>"`; keep the
     brief for the report;
   - failed or no commit → `R set <id> failed --note "<why>"`;
   - otherwise:
     - run `R set <id> review --sha <sha>`, `R scope <id>` and `R secrets <id>`;
     - exit 4 from `R secrets` (a likely secret): send it back to the developer once to remove
       it, then re-scan;
     - `R brief <id> --role reviewer` writes the reviewer's brief: story file, branch,
       files outside scope, secret lines to confirm, and the security pass when sensitive;
     - spawn `subagent_type: "dev-runner:reviewer"` with the review policy model / effort
       (default opus / medium), `run_in_background: true`, prompt = its `agent prompt:` line;
     - a story with screens also prints a **look** brief: spawn `dev-runner:look-reviewer` in the same
       message. It opens the developer's pictures beside the drawn ones. Both must pass; findings
       of both go back in one round.
4. **Reviewer finished:**
   - `PASS` → `R merge <id>`. It merges `--no-ff` into the integration branch in its own
     worktree and prints the tests to run. Run them: `cd` into the integration worktree,
     one command per call, then `cd` back to the project root. Record the result with
     `R tested <id> pass --command "<what ran>"`, so the PR can say which tests passed.
     When the wave has no conflict zone, `R merge` records the clean merge itself.
   - Exit 3 with `CONFLICT … Next: runner.py resolve` → **Resolve** below. Exit 3 with
     `parked` → the resolve attempt is used up; go on.
   - Exit 5 `PLANNING IDS` → not merged, nothing parked: SendMessage the listed lines to the
     same developer ("write these in plain words, commit"), then `R merge <id>` again. It
     costs minutes now; at the PR it costs a cleanup agent over the whole epic.
   - Exit 6 `LOOK` → do what the line says. Only the look still differs after the fix round → never
     park the story for it: `R look <id> later --reason "…"`, then merge.
   - Exit 4 `SECRET` → the story is parked before merge. Go on; the report lists it for the
     user. A confirmed false positive is merged with `R merge <id> --skip-secrets` only on the
     user's word.
   - A listed test fails → **Fix** below (its dependents wait until the fix is merged).
   - `BLOCKING`, first time → `R set <id> fixing`, then SendMessage the findings to that
     story's developer agent (same agent, same worktree). When it replies, run `R set <id> review --sha <sha>`,
     `R scope <id>` and `R secrets <id>` again, then message the SAME reviewer by SendMessage ("Round 2: new head <sha>, was <sha>").
   - `BLOCKING` after one fix round → `R set <id> parked --note "review failed twice: <top finding>"`.
   **One agent, one unit.** A merged story's or fix's agent gets no new work: its conversation is long and every call
   pays for it. A new bug or follow-up = `R fix …` and a new fixer. A story always goes to a `developer` through
   `R start`, never to a `fixer`, and never before `R next` lists it.
5. After every event print the progress line (`R set` and `R merge` print it) and go to 1.
   A slot that frees starts the next story at once. Do not wait for the rest of a wave.
   **Wave closed** (`R merge`, `R tested` or `R set` prints `WAVE <n> CLOSED — run notes …`):
   the runner wrote `<output>/run-notes/wave-<n>.json`. These facts are already in it:
   - blocking review findings, before the next round overwrote them;
   - conflicts, test failures, fixes and their causes;
   - parked stories, files outside the scope, planning ids.

   When it also prints a `Then:` line, do exactly that, once: spawn the background agent it
   names, which runs `bmad:retrospective` intent Wave. Do not wait for it, and go on with the
   loop. That agent writes the how-to lessons into `<output>/lessons-in-flight.md`. From then
   on, `R brief` adds the ones that match a story's Owned Scope to its developer and reviewer
   briefs. Never write lessons yourself, and never edit a story because of one.
6. **Hand-over pending** (only with `dev_runner.auto_handoff: true`; `R next` prints `[]` with `hand-over pending`, or the progress line
   says `hand-over`): this tab's conversation got large. Start no new story. Finish what is in
   flight here (developer → review → merge → tests, and their fixes and resolves), because agents
   belong to this tab and a new tab cannot see them. When nothing is in flight, `R next-step`
   shows the `handoff` card: show it, tell the user in one line to open a new tab, choose Auto
   and type `/dev-runner:continue`, and stop.

### Resolve (merge conflict)

`R resolve <id>` prepares `.worktrees/resolve-<id>` (branch `resolve/<id>`, with the
integration branch merged in and the conflicts left) and prints the resolver brief file. Spawn
`subagent_type: "dev-runner:resolver"` (implement model / effort, background) with its
`agent prompt:` line. When it is done, run `R brief <id> --role reviewer` (it now points at
`resolve/<id>`, conflict focus) and spawn the reviewer with that prompt line. On PASS, run `R merge <id>`: it is clean now and merges the
resolve branch. On BLOCKING or `NEEDS-DECISION`, run `R set <id> parked --note "…"`.

### Fix (failing test)

`R tested <id> fail --command "<what ran>" --test "<test>"` (it records the failure and
marks the story test-failed), then `R fix test-<id> --story <id> --test "<test>"`. It prepares `.worktrees/fix-test-<id>` and
writes the fixer brief. Spawn `subagent_type: "dev-runner:fixer"` (implement model / effort,
background) with its prompt line. When it is done, run `R fix-review test-<id>` and spawn the
reviewer with that prompt line. On
PASS, run `R merge-fix test-<id>`: the story becomes merged again and its dependents start.
Re-run the failing test in the integration worktree and record it with `R tested <id> pass|fail …`.
Still failing, or BLOCKING twice:
`R fix-set test-<id> parked --note "…"` and go on. A test that fails at the end (E2E / full)
gets the same flow without `--story`.

### Sync with main

`R sync` fetches and merges the main branch into the integration branch.
- **Clean:** run the tests covering the files main changed.
- **Exit 3:** spawn the resolver with the printed brief. It stages and does not commit. Then
  spawn the reviewer on `git -C <integration worktree> diff --cached`. On PASS, run
  `R sync --commit` and the conflict-zone tests. Otherwise run `R sync --abort` and report
  it.
- Run it when the run starts and again before the final tests. Never while a story merge is
  in progress.

## 3. The end

When nothing is running and `R next` is empty. After each step below, record it with
`R finish-set <step> …` so `R next-step` (and a later `/dev-runner:continue`) knows where the
run stands:

1. `R sync` (main may have moved; skip it with `sync_base: after-pr`, where the sync with the PR's target comes after the PR opens), then `R tests final`, then do what it lists: `R test e2e` (testPolicy.e2e),
   then `R test full`, then any extra final-PR requirement in the integration worktree. Exit 1 is
   a failure, 124 a timeout (say so; do not start it again by yourself). It waits in line when
   another long test runs on the machine. If the user asks to run tests side by side, and the
   project has no `dev_runner.test_env`, offer `R test-env detect` (README, "Test runs side by
   side"). Never raise `test_parallel` without one. A failure → **Fix** (one fixer per failing
   area, not per test), then `R test failed` until it passes, then `R test full` once more.
   Then, when `R tests final` lists test targets, `R test targets`. A target it records as
   `unverified` is not a failure: go on, it is listed in the PR for a person to check. Never run
   a cheaper target in its place, and never change the app so that it runs somewhere else.
   `R finish-set tests pass` (or `fail` while a fix is open).

   **Extra final-PR requirements** (a project rule's PR gate: builds, a smoke re-run, chosen E2E
   specs, evidence): do exactly what the rule lists at that level, no more. Run each step
   yourself, in the background with a `description` that names it. Do not hand the gate to one
   general-purpose agent. Reuse results already recorded on the same commit (`R test status`).
   The full suite is never re-run by hand, and never run on the base branch "to compare": to
   check whether a failure is new, re-run only the failing packages there. The test guard hook
   denies a hand-typed whole-suite run and a background command without a description.
2. **Security**:
   - `R secrets final` scans the whole batch.
   - `R deps` names the project's dependency audit command: run it in the integration
     worktree. If the tool is missing, it prints the changed dependencies; hand that list to
     a reviewer (review model) to judge. Install nothing; quote the one-line install hint in
     the report.
   - The bug hunt below runs its security pass too.
   - A high or critical vulnerability, or a likely secret → **Fix**, or park it for the user.
3. **UI evidence**, when stories list `UI affected` screens and `evidence.ui` is not `off`:
   - `R evidence plan` writes the shot list and prepares the base worktree for the "before"
     side;
   - spawn `subagent_type: "dev-runner:evidence"` (implement model, in the background) with
     the `agent prompt:` line it printed;
   - the plan also holds the **tours**: one per journey this run touched (`journeys.md`),
     with one screenshot per step and the demo data loaded first (`evidence.seed`);
   - then `R evidence index` writes `<output>/evidence/index.md` and
     `<output>/evidence/tours/<slug>.md` (a checklist per tour, for the developer's
     walkthrough);
   - shots it reports missing go into the report with their reason. They never block the run.
4. **Bug hunt**: follow `${CLAUDE_PLUGIN_ROOT}/skills/bugs/SKILL.md`. Fix the
   critical / high findings without asking only when `dev_runner.auto_fix_bugs: true`.
   Otherwise list them in the report for the user to pick (`/dev-runner:bugs`).
   `R cleanup` afterwards removes merged resolve / fix worktrees.
5. `R report` writes the report, with its Security, UI evidence and Decisions sections. Decisions
   is a record of the planning decisions (CQs) the stories rely on: never ask the user to confirm them. Its Tests section
   comes from the runs `R test` recorded; fill in only a result it marks as missing. Then show it: the story table, the merge order, parked stories with their
   questions, test results.
   `R finish-set report <path>`. Steps 2–4 end with `R finish-set security done`,
   `R finish-set evidence done|skip` and `R finish-set bugs done`.
6. **Finish**: follow `${CLAUDE_PLUGIN_ROOT}/skills/finish/SKILL.md`. It shows the card from
   `R next-step` and, with `dev_runner.finish: pr` (the default), runs `R publish --yes` (Claude Code's permission prompt is the one OK) to push and
   open the PR. With `merged` it then handles CI failures, review comments and conflicts until
   the PR is merged (by the user, or by `R land` with `auto_merge: true`). With `report` it
   ends here: the user pushes. Parked stories stay on the card under Missing.

## Never

Run `git push`, `gh pr create` or `gh pr merge` yourself (only `R publish` / `R land`, as
`/dev-runner:finish` says), merge into any branch other than the integration branch, delete
branches, rewrite history, weaken or skip a test to make it pass, take one side of a
conflict wholesale, run the full suite between waves, edit a story's locked sections,
or ask the user anything between the approval and the report.
