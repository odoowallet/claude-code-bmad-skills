---
name: fix
description: |
  Fix one bug or failing test the user describes, on the dev run's integration branch: a
  sonnet fixer reproduces it with a test, finds the root cause and fixes it on a fix/…
  branch, an opus reviewer checks it, then it is merged locally. Use when the user types
  /dev-runner:fix <description> or says "sửa bug …", "fix lỗi …", "test … bị đỏ, sửa giúp".
  Reads an investigation case file when one is given. Never pushes.
allowed-tools: Bash, Read, Agent, SendMessage
effort: medium
---

# Fix a reported bug

Talk to the user in `languages.communication` from the project's config.yaml (`R init` and the
session hint print it, for example Vietnamese): every progress line, question, summary and report you
write for the user. Runner output and agent replies are English; translate them when you relay
them. Commands, paths, branch names and commit messages stay as they are.

`R` = `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py"`.

Write every `R …` out in full, as its own shell call (for example `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py" next`). No shell function or alias for it and nothing chained after it except read-only look-arounds (`git log`, `git worktree list | grep …`): the permission hook approves it in exactly those forms.

1. **Get the problem in one line**: symptom, where it shows, and the failing test if any. If
   the user names an investigation case file (for example from `bmad:investigate`), read it
   and take the symptom, evidence and suspected components from it. Ask one question only if
   you cannot tell what is wrong.
2. **Where to fix.**
   - A dev run exists (`R status --line` works) → fix on its integration branch:
     `R fix <short-name> --bug "<one line>"` (add `--test "<test>"` if one fails, and
     `--story <id>` if the bug belongs to a story).
   - No run → tell the user the fix needs a run state for its integration branch, and
     suggest `/dev-runner:run`, or fixing directly in a normal session. Stop.
3. Spawn `subagent_type: "dev-runner:fixer"` (implement model, default sonnet / medium)
   with the printed brief. The fixer must reproduce first. "Cannot reproduce" → report that
   with what was tried, and stop.
4. Spawn `subagent_type: "dev-runner:reviewer"` (review model, default opus / medium) with
   the fix focus on `fix/<short-name>` vs the integration branch.
   - PASS → `R merge-fix <short-name>`.
   - BLOCKING → one more round via SendMessage to the same fixer, then re-review.
   - Still BLOCKING, or `NEEDS-DECISION` → `R fix-set <short-name> parked --note "…"` and show
     the question.
5. Re-run the reproducing test in the integration worktree (`cd` there, one command, `cd`
   back). Report:
   - the root cause, the files changed and the commit;
   - the test before and after;
   - "push the integration branch yourself". Never push.
