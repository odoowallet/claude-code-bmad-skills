---
name: fix-list
description: |
  Take a whole list of bug reports (a QA folder with one file per bug, or one file with many
  bugs), look at every one in the code, and fix the real bugs: opus agents tell bugs from
  missing features, open questions and things already right, join reports with one cause, then
  after ONE question sonnet fixers work in parallel, each with a failing test, an opus review
  and a local merge. Use when the user types /dev-runner:fix-list <path>, or gives a folder or
  a file of bugs: "phân tích bug trong <thư mục> rồi fix", "bmad fix bug <đường dẫn>", "sửa hết
  bug trong folder này", "danh sách bug của QA", "triage tất cả bug", "fix all bugs in this
  folder", "here is the QA bug list". One bug only → /dev-runner:fix. Never pushes.
allowed-tools: Bash, Read, Agent, SendMessage
effort: medium
---

# Fix a list of bug reports

Talk to the user in `languages.communication` from the project's config.yaml (`R init` and the
session hint print it, for example Vietnamese): every progress line, question, summary and report you
write for the user. Runner output and agent replies are English; translate them when you relay
them. Commands, paths, branch names and commit messages stay as they are.

**Keep this session's context small.**
- Never open the reports yourself: the runner reads them, the agents study them.
- Between events, write ONE progress line. Agents reply in at most 5 lines; open their report files
  only when you must decide something from them.
- Spawn every agent with the `agent prompt:` line `R` printed. Never paste a brief's text.

`R` = `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py"`.

Write every `R …` out in full, as its own shell call (for example `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py" bug-list plan`). No shell function or alias for it and nothing chained after it: the permission hook approves it in exactly that form.

**Three things never to do here:** ask the user which bug to start with (the list is the job); fix a
report before its triage (some describe rules the plan chose on purpose); edit code in this checkout
(every fix has its own worktree and branch, so nothing gets lost).

1. **Read.** `R bug-list read <path>`. It prints how many bugs it found and what it could not read. A count
   that looks wrong, or files it skipped → tell the user in one line and go on with the rest.
2. **Look at each bug.** `R bug-list triage` prints one `agent prompt:` line per group. Spawn
   `subagent_type: "dev-runner:bug-triage"` (review model, default opus / medium) for each, at most 5 at a time,
   in the background. This needs no dev run.
3. **Plan.** When all are done: `R bug-list plan`. It refuses incomplete results: run `triage` again for those (one
   more round; what is still missing stays "not looked at" and is reported).
4. **One question.** Show, in one short table: how many bugs per group, the questions with the recommended
   answers, and the path of the full table. Then ask once: fix all of "To fix" and take the recommended answers?
   - Yes, or the user already said "fix them all" / "you decide": `R bug-list answer --recommended`, then `R bug-list ok`.
     An answer that changes money, permissions or an accepted decision is named in your message first.
   - Only a part: `R bug-list ok --only <ids>` / `--skip <ids>` / `--severity high` (that level and worse).
   - Another answer: `R bug-list answer <id> --route fix|story|skip --note "<the user's words>"`.

   `ok` says there is no run yet → the analysis is saved; tell the user the fixes need a run's branch
   (`/dev-runner:run`), and stop.
5. **Fix.** Repeat until `R bug-list next` says the list is done:
   - `R bug-list next` prints one `runner.py fix …` line per bug that can start now (free slots, no shared files). Run each
     as printed with `R`, and spawn `subagent_type: "dev-runner:fixer"` (implement model, default sonnet / medium, background)
     with its `agent prompt:` line.
   - A fixer is done → `R fix-review <name>`, then `subagent_type: "dev-runner:reviewer"` (review model) with its prompt line.
     PASS → `R merge-fix <name>`. BLOCKING → one more round via SendMessage to the same fixer, then
     the SAME reviewer by SendMessage ("Round 2: new head <sha>, was <sha>").
   - Still BLOCKING, "cannot reproduce" or `NEEDS-DECISION` → `R fix-set <name> parked --note "<the question or what was tried>"`.
     Ask nothing now; go on with the next bug.
   - A merge frees a slot and its files: call `R bug-list next` again right away.
6. **Check.** In the worktree of the branch the fixes went to, run the tests covering the changed files (focused, in the
   background, with a `description`), never the whole suite. A red one → `R fix …` as in `/dev-runner:fix`. Then `R cleanup`.
7. **Report**, from `R bug-list plan` and the table file:
   - fixed (with commits), parked (each with its question and your recommendation, in one table), already right, data only;
   - **missing features**: the command for the planning tab, `/bmad:correct-course <table file>`. They are not fixed here;
   - the push: the run's PR is open → `R publish` (`/dev-runner:finish`); the fixes are on `bugfix/<list>` → the user pushes it and opens
     its PR. Never `git push` yourself.

The user sends the folder again later (new or edited reports): start at step 1. Only new and changed reports are
looked at again; fixed ones stay fixed. An answer to a parked bug: `R bug-list answer <id> --route fix --note "…"`, then step 5.
