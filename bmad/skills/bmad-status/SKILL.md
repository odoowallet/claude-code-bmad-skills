---
name: bmad-status
description: "Shows what is running right now in this project: every Claude tab (session) active recently, and per tab its subagents with their task, type, model, background or not, start time, last action, and whether each is running, finished or went quiet, plus the dev-runner run state. The tab itself is the orchestrator, and in the VS Code extension its background agents are nearly invisible, so this is how to see them, from any tab. Use when the user says \"/bmad-status\", \"what is running\", \"is anything running\", \"which agents\", \"who is orchestrating\", \"is it stuck\", \"đang chạy gì\", \"có gì đang chạy không\", \"agent nào đang chạy\", \"ai điều phối\", \"có bị treo không\", \"tiến trình\". Read-only."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/status/`; a relative path below means that folder.

# BMAD Status — what is running right now

**Who orchestrates:** nothing runs in the background on its own. The Claude tab you talk to
is the orchestrator. It spawns subagents (`story-author`, `epic-scoper`, `readiness-auditor`,
dev-runner's `developer`, `reviewer` and others) and collects their results. A subagent run
in the background keeps working after the tab's turn ends. The tab then looks done when it
is not.

## Do

1. Run
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/activity.py"`.
   - Add `--minutes 30` for a shorter window, or `--minutes 600` for the whole day.
   - It reads Claude Code's own session logs for this project and changes nothing.
2. Answer in `languages.communication`, short:
   - per tab: its last request and busy / idle;
   - per agent: the task, the state, the time, and the last action. States:
     - `running`: wrote in the last 3 minutes;
     - `waiting`: between steps;
     - `quiet`: silent for 20+ minutes and not finished, so it may have stopped;
     - `finished`.
   - the dev-runner line, when there is one.
3. Say what to do:
   - **running / waiting**: nothing to do. The results come back to the tab that started
     them. Do not start the same work again from another tab.
   - **quiet**: the agent likely stopped (the tab was closed, the machine slept, or the
     quota ran out). Go back to that tab and ask it to re-run the step. For a dev run, use
     `/dev-runner-continue` in a new tab.
   - **nothing running and the tab idle**: the work is done. `/bmad-next` gives the next
     step.
4. **Where to see agents in VS Code:** in the tab that started them, each subagent is a
   collapsed tool row (Agent / Task) that expands to show its steps. Background agents show
   no live progress, so this command is the way to check them.

## Never

Never stop, restart or message an agent from here, and never edit the logs. This skill only
reads.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow) for orchestration visibility. All methodology credit belongs to the BMAD Code Organization.
