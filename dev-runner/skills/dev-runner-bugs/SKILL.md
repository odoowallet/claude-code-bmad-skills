---
name: dev-runner-bugs
description: "Hunt for bugs in everything the dev run merged (main...integration branch): an opus bug-hunter looks for bugs between stories and inside them, then each chosen finding gets a sonnet fixer (reproduce, root cause, fix), an opus review and a local merge. Use when the user types /dev-runner-bugs or says \"tìm bug\", \"soi bug\", \"find bugs\", \"bug hunt\", \"kiểm tra lỗi trước khi mở PR\". /dev-runner-run calls it before its report. Never pushes."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/bugs/`; a relative path below means that folder.

# Bug hunt and fix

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

1. `R bugs` prints the range, the merged stories and the hunter brief. No run state → say
   `/dev-runner-run` comes first.
2. Spawn TWO `subagent_type: "dev-runner-bug-hunter"` agents in one message (review model,
   default opus / medium). `R bugs` printed one `agent prompt:` line for each:
   - the general pass;
   - the security pass, which also judges the changed dependencies from `R deps`.

   Their findings are in their report files.

   They return findings `B<n> · severity · file:line`. Number the security findings S<n>.
3. **Choose.**
   - `dev_runner.auto_fix_bugs: true` → fix every critical and high finding without
     asking, and list the rest.
   - Otherwise show the findings in a short table and ask ONE question: which to fix
     (default: critical + high).
   - Inside `/dev-runner-run` with auto-fix off → do not ask; put them in the report under
     "Needs you" and stop here.
4. **Fix each chosen finding.**
   - `R fix bug-<n> --bug "<what, one line>"` prepares `.worktrees/fix-bug-<n>` and prints
     the brief.
   - Spawn `subagent_type: "dev-runner-fixer"` (implement model, background). Findings
     whose `touches` files do not overlap run in parallel, up to the run's max parallel.
   - When a fixer is done, run `R fix-review bug-<n>` and spawn the reviewer with its prompt line.
     - PASS → `R merge-fix bug-<n>`.
     - BLOCKING → one more round via SendMessage to the same fixer, then
       `R fix-set bug-<n> parked --note "…"`.
     - `NEEDS-DECISION` → `R fix-set bug-<n> parked --note "<question>"`.
5. After the fixes, re-run the tests covering the fixed files in the integration worktree.
   Then `R cleanup`.
6. Report: findings, fixed (with commits), parked with their questions, and what was not
   fixed by choice.
