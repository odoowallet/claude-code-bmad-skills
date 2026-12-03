---
name: run
description: |
  Run the stories of a planning handoff wave after wave until the queue is empty: one
  developer agent (sonnet) per story in its own worktree, an opus review, a local --no-ff
  merge into the integration branch, conflict-zone tests after each merge, E2E and the full
  suite once at the end. The user approves ONCE; the run never stops between waves, never
  asks mid-run (stories needing a decision are parked) and never pushes or opens a PR.
  Started only by the user typing /dev-runner:run.
disable-model-invocation: true
allowed-tools: Bash, Read, Edit, Agent, SendMessage
effort: medium
---

# Dev run — every wave, back to back

`R` below means
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py"`.
Run each `R …` as ONE shell call. Speak the user's language; keep your own messages short.

## 0. Before anything

- Run `R init`. It reads `<output>/handoff-manifest.json`, resumes any earlier run, and
  prints the plan. Missing manifest → tell the user to run `bmad:parallel-plan` then
  `bmad:handoff` in the planning session, and stop.
- Permission prompts stall a run. Say once, in one line, how to avoid them for their
  surface: **VS Code extension** → pick **Auto** in the mode indicator under the prompt box
  (the project's defaultMode is ignored there); **terminal** → `claude --permission-mode
  auto`. Or turn on `dev_runner.allow_all: true` in config.yaml (approves everything except a
  safety floor, and logs every command).

## 1. One approval

Show the plan `R init` printed: waves, stories with their dependencies, models
(implement / review), the test policy, and the test commands. If a test command shows `?`,
read the project's own task runner (pixi.toml tasks, package.json scripts, Makefile,
CLAUDE.md) and propose `focused`, `e2e`, `full` commands in the same message. Ask for ONE
OK. On the OK: `R approve --focused "<cmd>" --e2e "<cmd>" --full "<cmd>"`. From here on do
not ask the user anything until the end.

## 2. The loop

Repeat until `R next` prints `[]` and no agent is running:

1. **Start what can start.** `R next` prints the stories whose dependencies are merged, up
   to the free slots. For each: `R start <id>`, `R brief <id>`, then spawn ONE agent per
   story, all in one message: `subagent_type: "dev-runner:developer"`, `model` and `effort`
   from the brief's last line (implement policy, default sonnet / medium),
   `run_in_background: true`, prompt = the brief text. Never pick a bigger model because a
   story looks risky.
2. **Wait** for task notifications. Do not poll and do not sleep.
3. **Developer finished:**
   - reply starts with `NEEDS-DECISION` → `R set <id> parked --note "<one line>"`; keep the
     brief for the report;
   - failed or no commit → `R set <id> failed --note "<why>"`;
   - otherwise `R set <id> review --sha <sha>`, run `R scope <id>`, and spawn
     `subagent_type: "dev-runner:reviewer"` with the review policy model / effort (default
     opus / medium), `run_in_background: true`, prompt = story file path, branch,
     integration branch, and the `outside_scope` list.
4. **Reviewer finished:**
   - `PASS` → `R merge <id>`. It merges `--no-ff` into the integration branch in its own
     worktree and prints the tests to run. Exit 3 = merge conflict: the story is parked
     already; go on. Run the listed conflict-zone tests: `cd` into the integration
     worktree, one command per call, then `cd` back to the project root. A failure →
     `R set <id> test-failed --note "<test>"` (its dependents then wait).
   - `BLOCKING`, first time → `R set <id> fixing`, then SendMessage the findings to that
     story's developer agent (same agent, same worktree), and review again when it replies.
   - `BLOCKING` after one fix round → `R set <id> parked --note "review failed twice: <top finding>"`.
5. After every event print the progress line (`R set` and `R merge` print it) and go to 1.
   A slot that frees starts the next story at once. Do not wait for the rest of a wave.

## 3. The end

When nothing is running and `R next` is empty:

1. `R tests final`, then run what it lists in the integration worktree: the E2E targets once
   (testPolicy.e2e), then the full suite once, then any extra final-PR requirement.
2. `R report` writes the report. Fill in its Tests section with the E2E and full-suite
   results, then show it: the story table, the merge order, parked stories with their
   questions, test results.
3. End with: "Review `<integration>`, push it and open the PR `<integration> → <main>`
   yourself. Parked stories: answer the questions, then `/dev-runner:continue`."

## Never

Push, open or merge a PR, merge into any branch other than the integration branch, delete
branches, rewrite history, run the full suite between waves, edit a story's locked sections,
or ask the user anything between the approval and the report.
