---
name: dev-runner-fix
description: "Fix one bug or failing test the user describes, on the dev run's integration branch: a sonnet fixer reproduces it with a test, finds the root cause and fixes it on a fix/… branch, an opus reviewer checks it, then it is merged locally. Use when the user types /dev-runner-fix <description> or says \"sửa bug …\", \"fix lỗi …\", \"test … bị đỏ, sửa giúp\". Reads an investigation case file when one is given. Never runs git push itself."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/fix/`; a relative path below means that folder.

# Fix a reported bug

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

Write every `R …` out in full, as its own shell call (for example `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py" next`). No shell function or alias for it and nothing chained after it except read-only look-arounds (`git log`, `git worktree list | grep …`): the permission hook approves it in exactly those forms.

1. **Get the problem in one line**: symptom, where it shows, and the failing test if any. A tour
   that stopped has a ready report: `evidence/tours/<slug>/failure.md` (`R tour failures` lists
   them). Pass it with `--report <path>` below; the fixer reproduces from it. If
   the user names an investigation case file (for example from `bmad-investigate`), read it
   and take the symptom, evidence and suspected components from it. Ask one question only if
   you cannot tell what is wrong.
2. **Where to fix.**
   - A dev run exists (`R status --line` works) → fix on its integration branch:
     `R fix <short-name> --bug "<one line>"` (add `--test "<test>"` if one fails, and
     `--story <id>` if the bug belongs to a story, `--report <failure.md>` for a stopped tour).
   - No run → tell the user the fix needs a run state for its integration branch, and
     suggest `/dev-runner-run`, or fixing directly in a normal session. Stop.
3. Spawn `subagent_type: "dev-runner-fixer"` (implement model, default sonnet / medium)
   with the printed `agent prompt:` line. The fixer must reproduce first. "Cannot reproduce" → report that
   with what was tried, and stop.
4. `R fix-review <short-name>`, then spawn `subagent_type: "dev-runner-reviewer"` (review
   model, default opus / medium) with its prompt line.
   - PASS → `R merge-fix <short-name>`.
   - BLOCKING → one more round via SendMessage to the same fixer, then re-review.
   - Still BLOCKING, or `NEEDS-DECISION` → `R fix-set <short-name> parked --note "…"` and show
     the question.
5. Re-run the reproducing test in the integration worktree (`cd` there, one command, `cd`
   back). Report:
   - the root cause, the files changed and the commit;
   - the test before and after;
   - the push: when the run's PR is open (`R next-step` shows `PR #N`), `R publish` pushes the change to it
   (`/dev-runner-finish`); otherwise the user pushes. Never `git push` yourself.
