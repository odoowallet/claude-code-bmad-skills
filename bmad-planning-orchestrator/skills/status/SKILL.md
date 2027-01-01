---
name: status
description: |
  Two views of the work. BOARD: every story in one column (done, running, stuck, handed off, ready,
  waiting, undecided, unfinished, not written), per epic and per wave, with the open questions and
  what to do next. RUNNING: every active Claude tab and its subagents (task, state, last action),
  the dev-runner run and the night run in %, and what looks stuck. Use when the user says
  "/bmad:status", "board", "which waves have not run", "which stories are ready", "what is not
  decided yet", "thống kê", "thống kê wave", "cái nào chưa chạy", "cái nào sẵn sàng", "cái nào chưa
  chốt", "còn bao nhiêu story", "what is running", "which agents", "is it stuck", "đang chạy gì",
  "agent nào đang chạy", "ai điều phối", "có bị treo không", "tiến độ", "bao nhiêu %",
  "chạy tới đâu rồi", "progress", "how far along". Read-only.
allowed-tools: Bash, Read
effort: medium
---

# BMAD Status — the board, and what is running right now

Questions about **stories or waves** (ready, not run, not decided, how many left) → Board.
Questions about **agents or tabs** (running, stuck) → Running. Plain `/bmad:status` → Board first,
then the running part in at most 3 lines.

## Board

1. Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/board.py"`.
   Add `--epics 2,3` or `--stories 2.1,2.4` when the user names a part. When their batches
   ("đợt 2") are in `<output>/batches.md`, pass `--batch 2` (or `2-12`); no such file → show the whole
   board and say that `bmad:parallel-plan` writes the batches down.
2. Show its tables in `languages.communication` with the column names translated, then the story ids
   per column, the questions to decide, and **Next**. Copy the numbers; never count by hand or from memory.
3. Stop there: one answer, no question back and no planning. The user picks from **Next**.
   A merged story counts as done even when its status file is late. Do not reopen it.

## Running

**Who orchestrates:** nothing runs in the background on its own. The Claude tab you talk to
is the orchestrator. It spawns subagents (`story-author`, `epic-scoper`, `readiness-auditor`,
dev-runner's `developer`, `reviewer` and others) and collects their results. A subagent run
in the background keeps working after the tab's turn ends. The tab then looks done when it
is not.

### Do

1. Run
   `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/activity.py"`.
   - Add `--minutes 30` for a shorter window, or `--minutes 600` for the whole day.
   - It reads Claude Code's own session logs for this project and changes nothing.
2. Answer in `languages.communication`, short:
   - per tab: its last request and busy / idle;
   - per agent: the task, the state, the time, and the last action. States:
     - `running`: wrote in the last 3 minutes;
     - `waiting`: between steps;
     - `quiet`: silent for 20+ minutes and not finished, so it may have stopped;
     - `finished`.
   - **dev run** (when there is one): `merged / total (%)`, per wave, `≈ time left` (count-based:
     time so far ÷ stories merged × stories left; no points, no velocity);
   - **night run** (when a charter is open): `queue finished / total (%)`, the item in
     progress and for how long, `% of the night used` and the wake time, last activity;
   - every `⚠` line, first, in plain words.
3. Say what to do:
   - **running / waiting**: nothing to do. The results come back to the tab that started
     them. Do not start the same work again from another tab.
   - **quiet**: the agent likely stopped (the tab was closed, the machine slept, or the
     quota ran out). Go back to that tab and ask it to re-run the step. For a dev run, use
     `/dev-runner:continue` in a new tab.
   - **⚠ dev run looks stuck** (a story marked running with no live agent on it, or the
     driving tab idle 20+ min with no dev-runner agent alive): open a new tab and run
     `/dev-runner:continue`; it picks the run up where it stopped.
   - **⚠ night run looks stuck** (nothing written for 30+ min, or one item 90+ min): go to the
     night's tab. A waiting dialog, a closed tab, a sleeping machine or the quota are the
     usual causes. If the night's time is over but the charter is still open, any message in
     that tab wakes it (the morning report follows).
   - **nothing running and the tab idle**: the work is done. `/bmad:next` gives the next
     step.
4. **Where to see agents in VS Code:** in the tab that started them, each subagent is a
   collapsed tool row (Agent / Task) that expands to show its steps. Background agents show
   no live progress, so this command is the way to check them.

## Never

Never stop, restart or message an agent from here, and never edit the logs. This skill only
reads.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow) for orchestration visibility. All methodology credit belongs to the BMAD Code Organization.
