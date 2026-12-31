---
name: cq-gate
description: |
  Dev-time gate: decide Open CQs (clarification questions) BEFORE writing code. Use when
  starting or continuing implementation of a BMAD story (dev-story, "implement story 2.1",
  "làm story", "code tiếp", "bắt đầu dev"), when a code edit is blocked by bmad-cq-gate,
  or when the user says "chốt CQ trước", "decide CQs before coding".
allowed-tools: Read, Edit, Write, Grep, Glob, AskUserQuestion
---

# CQ gate — chốt trước, code sau

## Before the first code edit of a story
1. Read the story file: `## Clarifications (CQ)`; read the CQ log (`paths.cq_log` in the
   BMAD `config.yaml`, default `bmad-output/cq-log.md`).
2. For every **Open** CQ that lists this story (or no story = global):
   - Show the **decision card**: the question in one line, every option (A / B / C) with
     pros, cons and reversal cost, then **AI recommendation**: the best option against the
     plan, why, and what it assumes. (Format: the planning plugin's `bmad:cq` REFERENCE.md.)
   - **Ask the user** to pick: one question per CQ (AskUserQuestion when available;
     recommended option first, labelled "(Recommended)"). Batch up to 4 CQs per card. Ask
     nothing else: record it as **Provisional**, unless the user says it is final. You write
     the assumption and a concrete review trigger.
   - Never pick for the user, even if they are away — wait. Exception: the user said to decide
     for them ("chốt hết", "duyệt hết", "you decide", or `cq.preflight: all`): then take every
     recommended option at once, record it as `Decided by: user (delegated)`, and go on coding.
   - A decided CQ (Provisional or Confirmed) is final. Never ask to confirm it again.
3. Record each decision exactly as the `bmad:cq` Decide step does: CQ block + History,
   overview row, `decision-log.md` entry, story `## Clarifications (CQ)` → resolved,
   citations `[Source: cq-log.md#CQ-NNN (provisional)]` in dependent ACs/Dev Notes.
   (If the planning plugin is installed, follow its `bmad:cq` skill.)
4. Then implement. For code that depends on a Provisional CQ with reversal cost ≥ Medium,
   add a comment `CQ-NNN provisional`; for High, isolate behind config / interface / flag.
   If `config.yaml` has `publish.mention_bmad: false` (or `brownfield.publish: export`),
   the comment is plain words instead — `provisional: <the question in a few words>` — and
   nothing in code, commits, branches or PRs mentions BMAD, a CQ id or the planning folder.

## New ambiguity found while coding
Stop, add a new CQ (status Open, this story listed), ask the user to decide, then continue.

## Gate behaviour
- Code edits are blocked while a blocking Open CQ exists; planning files (`bmad-output/`,
  `docs/`, `.claude/`, `*.md`) stay editable so the decision can be recorded.
- Mode `story` (default): blocks on Open CQs that affect an in-progress/review story, or
  list no story (blank / `all` / `global`; `none` = no story). Mode `strict`: any Open CQ.
  Set `cq.gate_mode: strict` in the BMAD `config.yaml` or env `CQ_GATE_MODE`.
- Files outside the project are never blocked.
- Off for a project: `.claude/cq-gate.off` (or env `CQ_GATE=off`).

> ---
> Companion to the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Extends the spirit of BMAD's decision log and `bmad-correct-course`. All methodology credit belongs to the BMAD Code Organization.
