---
name: status
description: |
  Show where the dev run stands: merged, running, queued, parked and failed stories, with
  commits and notes, and what to do next. Use when the user says "/dev-runner:status", "dev
  run status", "how is the run going", "tiến độ chạy dev", "đang chạy tới đâu". Read-only.
allowed-tools: Bash, Read
effort: low
---

# Dev run status

1. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py" status`.
   No run yet → say so, and that `/dev-runner:run` starts one once the planning handoff exists.
2. Show the table, then one line on what comes next:
   - stories still queued or running and no session is driving them → "type
     `/dev-runner:continue`";
   - parked stories → list each with its note; the user answers, then `/dev-runner:continue`;
   - stories in `conflict` / `test-failed`, or fixes `parked` → name them; resolving and
     fixing continue with `/dev-runner:continue`;
   - everything merged → "`/dev-runner:bugs` before the PR, then open the PR from the
     integration branch yourself".
3. With `dev_runner.allow_all: true`, offer to summarize the permission log
   (`<output>/.local/dev-run/permission-log.jsonl`): counts by decision, and every `ask`
   with its reason. Read it, never edit it.

Read-only: never start agents, merge or change the state here.
