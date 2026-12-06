---
name: dev-runner-status
description: "Show where the dev run stands: merged, running, queued, parked and failed stories, with commits and notes, and what to do next. Use when the user says \"/dev-runner-status\", \"dev run status\", \"how is the run going\", \"tiến độ chạy dev\", \"đang chạy tới đâu\". Read-only."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/status/`; a relative path below means that folder.

# Dev run status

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

1. Run `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py" status`.
   No run yet → say so, and that `/dev-runner-run` starts one once the planning handoff exists.
2. Show the table, then the card from
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py" next-step`
   (it reads the PR's checks and reviews when one is open; add `--offline` to skip GitHub):
   Done, Missing, PR, Next, and the choice. Translate it; do not reword the steps. To act on
   it, the user types `/dev-runner-continue`.
3. With `dev_runner.allow_all: true`, offer to summarize the permission log
   (`<output>/.local/dev-run/permission-log.jsonl`, one JSON object per line):
   - counts by decision and tool;
   - every `ask` with its reason;
   - per `branch` (story / fix / resolve; `agent_id` when the branch is empty): the number of
     calls, the files edited, and the test / build commands run;
   - rule breaks worth telling the user about: files rewritten from the shell (`sed -i`, a
     Python or Node heredoc), a bare `python3` / `node` / `npx` in a pixi project, and `&&`
     chains around writes or tests.

   Read it, never edit it.

Read-only: never start agents, merge or change the state here.
