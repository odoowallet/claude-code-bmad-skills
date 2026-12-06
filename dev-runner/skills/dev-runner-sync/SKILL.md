---
name: dev-runner-sync
description: "Bring the main branch, or a branch the user names (/dev-runner-sync develop), into the dev run's integration branch so the final PR has no conflicts. Fetches, merges main into the integration branch in its worktree, has the resolver keep both sides on conflict, gets an opus review, then commits locally and runs the affected tests. Never runs git push itself. Started by the user typing /dev-runner-sync, or by /dev-runner-run at the start and before the final tests. Use when the user says \"PR bị conflict\", \"sync main\", \"cập nhật nhánh tích hợp với main\", \"final PR has conflicts\"."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/sync/`; a relative path below means that folder.

# Sync the integration branch with main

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

Long commands follow "Long commands" in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-run/SKILL.md`: a clear `description`, `run_in_background`, no `&`.

`R` = `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py"`.
Run each `R …` as ONE shell call.

Write every `R …` out in full, as its own shell call (for example `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py" next`). No shell function or alias for it and nothing chained after it except read-only look-arounds (`git log`, `git worktree list | grep …`): the permission hook approves it in exactly those forms.

1. No run yet (no state): say `/dev-runner-run` comes first, and stop.
2. Story merges in flight (`R status --line` shows reviews about to merge)? Wait for them, so
   two merges never overlap in the integration worktree.
3. `R sync`, or `R sync --from <branch>` when the user named one (`/dev-runner-sync develop`,
   "sync với release/2.3"). Without a name: `dev_runner.sync_from` in config.yaml, else the
   final PR's target. `--commit` and `--abort` reuse the branch of the sync in progress.
   - `already contains` → say so and stop.
   - `synced cleanly` → run the tests covering the files main changed, in the integration
     worktree (`cd` there, one command per call, `cd` back).
   - Exit 3 `SYNC CONFLICT` → spawn `subagent_type: "dev-runner-resolver"` (implement model /
     effort from the plan, default sonnet / medium) with the printed `agent prompt:` line. It stages the
     resolution and does not commit. Then spawn `subagent_type: "dev-runner-reviewer"` (review
     model, default opus / medium) with the conflict-resolution focus on `git -C <integration
     worktree> diff --cached`.
     - PASS → `R sync --commit`, then the tests covering the resolved files.
     - BLOCKING or `NEEDS-DECISION` → `R sync --abort` and tell the user which files and why.
       The final PR will conflict until they decide.
4. Report in 5 lines: what main brought in, the conflicts resolved and the test results.
   When the run's PR is open (`R next-step` shows `PR #N`), `R publish` pushes the change to it
   (`/dev-runner-finish`); otherwise the user pushes. Never `git push` yourself.
