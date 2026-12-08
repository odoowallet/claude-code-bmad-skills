---
name: dev-runner-continue
description: "Resume an unfinished dev run after the tab was closed, the machine slept, the quota ran out, or parked stories were answered. Re-reads the run state, skips stories already merged into the integration branch, re-reviews branches whose agent is gone, and goes on with the same loop as /dev-runner-run, or the finish steps (PR, CI, review comments) after it. Started only by the user typing /dev-runner-continue."
disable-model-invocation: true
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/continue/`; a relative path below means that folder.

# Continue a dev run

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

`R` = `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py"`.

Write every `R …` out in full, as its own shell call (for example `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py" next`). No shell function or alias for it and nothing chained after it except read-only look-arounds (`git log`, `git worktree list | grep …`): the permission hook approves it in exactly those forms.

**Run to the end.** Follow the section "Run to the end" of `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-run/SKILL.md`
as if it were written here: an approved run is decided, so do not ask the user to confirm the
next step, its order or anything already recorded. Read `R next-step`, do what it says, read it
again, and stop only at the points that section lists.

0. **Another tab may be driving this run.** Agents belong to the tab that started them; this tab
   shows 0 agents. If `R init` triggers a permission question saying another tab drives the run, or
   `R status` prints `driven by tab … · work in flight`, tell the user in one line and let them decide
   (Allow takes over; otherwise watch with `/dev-runner-status`). Never override it yourself.
1. `R init`. It ends a pending hand-over (this tab drives the run from now on; `R next` starts
   stories again), keeps every story's status, marks branches already merged into the
   integration branch as merged, and turns stories whose agent is gone into `review` (the
   branch has commits) or `queued` (it has none).
2. Parked stories the user has just answered in this conversation: put their answer into
   the brief you give the developer, then `R set <id> queued --note "answered: <one line>"`.
   Parked stories nobody answered stay parked.
3. Stories in `review`: spawn the reviewer for them first (they already have code).
   Stories in `conflict`: `R resolve <id>` (Resolve flow). Stories in `resolving`: the
   resolve branch exists; spawn the reviewer on it. Fixes with status `fixing` (`R status`
   lists them): spawn the reviewer on their `fix/…` branch. A sync left in conflict:
   `R sync` says so; follow `/dev-runner-sync`.
4. If the run was approved before, do not ask again for the stories already approved: show
   `R status --line` and go on.
   - **New stories** (`R init` prints "NEW since the approval"): stories added to the handoff
     after the approval, for example through `bmad-epics-and-stories` or
     `bmad-correct-course`. Show only those: id, title, wave, dependencies, scope, risk. Ask
     ONE question.
     - OK → `R approve`; they join the queue.
     - No → leave them; they never start, and they are listed in the report.
     - Keep the approved stories running while you wait for the answer.
   - Never approved → follow step 1 of `/dev-runner-run` (one approval).
5. `R next-step` prints the card. When it is a wave step (`waves`, `conflicts`), follow
   `/dev-runner-run` from **2. The loop** to the end (`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-run/SKILL.md`).
   Any later step (final tests, report, PR, CI, review comments, merge): follow
   `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-finish/SKILL.md`. A card that stopped last time (for example
   `ci-failing` or `review` with `finish: pr`) is done once now, because the user chose to continue.
