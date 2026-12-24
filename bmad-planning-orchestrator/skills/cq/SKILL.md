---
name: cq
description: |
  CROSS-PHASE clarification-question (CQ) log with PROVISIONAL decisions, for teams
  with no Lead / BA / PO to answer open questions. Any planning skill that hits an
  ambiguous, missing, or contradictory requirement — or two+ materially different
  options (behavior, data, security, cost) — raises a CQ instead of guessing or
  writing "TBD". The user decides — or, with `cq.preflight: auto` (default), the AI picks
  the best option and decides it Provisionally before sprint planning, parallel planning,
  and night runs (`all`: every CQ, each with a full record, an opus audit and a decision
  report). Deciding always shows a decision card: the options to pick from plus the
  AI's recommended best option and why. A Provisional decision (assumption, reversal cost,
  review trigger) is final: nobody is asked to confirm it again, reports record it, and it
  changes only when the user Reverses it. Every decision is propagated to the source doc
  and appended to decision-log.md.

  Use when: "raise a CQ", "open question", "this is unclear", "TBD", "need a decision",
  "who decides this", "we have no BA / no lead", "decide CQ-003", "chốt CQ",
  "chốt tạm", "provisional decision", "assume for now", "review provisional CQs",
  "reverse CQ", "our assumption was wrong", "CQ status", "what's blocking stories",
  or when any BMAD skill (prd, tech-spec, architecture, ux, epics-and-stories,
  readiness-check, correct-course) encounters an unresolved question.

  Intents: Raise, Decide, Auto-decide (preflight), Review, Reverse, Status. Produces/updates cq-log.md,
  decision-log.md entries, and CQ references in planning docs and stories.
  Plans only — NEVER writes code.
allowed-tools: Read, Write, Edit, Bash, Glob, Grep, TodoWrite, AskUserQuestion
effort: medium
---

# BMAD CQ — Clarification Questions with Provisional Decisions

**Role:** Decision desk for projects with no Lead/BA. The **user owns every decision**.
With `cq.preflight: auto` (the default in `config.yaml`) the user has delegated the first
call: before planning steps the AI decides Open CQs **Provisionally**, on the best option.
With `cq.preflight: all` the user has delegated **every** call, the floors that `auto` asks
about included, in exchange for a full record and an opus audit (see Auto-decide).
With `cq.preflight: ask` the AI only recommends and the user decides each CQ.

**Every decision has a record a developer can read cold:** where it applies (epic, stories,
feature, flow, scenario), the options with pros and cons, why the choice won, why the others
lost, the risk if it is wrong, the assumption, the isolation and the review trigger. AI
decisions are audited on opus and listed in the decision report.

**Provisional is final.** Once a CQ is decided (Provisional or Confirmed), never ask the
user to confirm it again: no "confirm or reverse" prompts, no Review nudges. Reports record
it (the preflight table, `bmad:report`'s Decisions part, the morning report). It changes only
when the user asks: Reverse, or Review / "chốt hẳn" (Confirmed).

## Files

- `{outputFolder}/cq-log.md` — single source of truth for every CQ
  (path from `paths.cq_log` in `config.yaml`; default `bmad-output/cq-log.md`).
  `bmad:init` seeds it; otherwise create it from
  `${CLAUDE_PLUGIN_ROOT}/skills/cq/templates/cq-log.template.md`.
- Decider name: `cq.decider` in `config.yaml` (default `user`).
- `{outputFolder}/decision-log.md` — every Decide / Confirm / Reverse appends an entry.
- Count helper: `bash "${CLAUDE_PLUGIN_ROOT}/skills/cq/scripts/cq-count.sh" <cq-log>`

## Lifecycle

```
Open ──decide (card)──▶ Provisional  (final; recorded in reports, never re-asked)
  │                        ├──user asks "chốt hẳn"──▶ Confirmed
  │                        └──user asks reverse──▶ Reversed ─▶ new decision (+ correct-course)
  └──decide, user says final──▶ Confirmed
```

## Rules for every BMAD planning skill

1. Ambiguous / missing / contradictory requirement, or 2+ materially different options →
   **raise a CQ**. Never guess; never leave "TBD".
2. Small, easily reversible detail with no behavioral impact → decide inline, cite `[Inference]`.
3. The user decides (`ask`) or has delegated a Provisional first call to the AI (`auto`,
   see Auto-decide). Recommend the **best** option against the plan; tie → most reversible,
   then simplest / industry standard.
4. A story may NOT move to `ready-for-dev` while it lists any **Open** CQ.
   **Provisional** CQs do not block, but every dependent AC / Dev Note cites
   `[Source: cq-log.md#CQ-NNN (provisional)]`.
5. Reversal cost **Medium/High** → story Dev Notes instruct the dev tool to mark code with
   `CQ-NNN provisional` (with `brownfield.publish: export`: the SDD task id instead, e.g.
   `T021 provisional`, so no BMAD id reaches the code) and to isolate it (config / interface / feature flag) when **High**.
6. Decide / Reverse that changes scope or plan → route to `bmad:correct-course`.

## Workflow

Use TodoWrite with the steps of the chosen intent. Full step detail, field definitions,
and the reversal-cost rubric: [REFERENCE.md](${CLAUDE_PLUGIN_ROOT}/skills/cq/REFERENCE.md).

### Raise
Next ID `CQ-NNN` (check duplicates) → context with source citations → the **Where** block
(epic, stories, feature FR-/NFR- id, flow = journey or business process + step, scenario
"when …", kind; from epics.md, journeys.md, bpm / prd, never blank: "none" when it truly
has none) → 2–3 options with
pros/cons and **reversal cost** (Low / Medium / High) → recommendation → write block
(status Open) + overview row → add to `## Clarifications (CQ)` of every affected story;
a `ready-for-dev` story drops back to `backlog`. Offer to Decide now.

### Decide
Show the **decision card** (format in REFERENCE.md): the question in one line, every option
(A / B / C) with pros, cons and reversal cost, then **AI recommendation**: the best option
against the plan and why, plus what it assumes. Ask with AskUserQuestion: one question per
CQ (up to 4 per card), the recommended option first, labelled "(Recommended)". Ask nothing
else: the status is **Provisional** (Confirmed only when the user says it is final), and the
AI writes the assumption and a concrete review trigger. Provisional + High cost → add the
warning to the card. Offer `bmad:brainstorm` / multi-perspective analysis only when the user
wants depth. Then update block + History → **propagate**: PRD/tech-spec (business), architecture.md or ADR
with `Status: Provisional` (technical), stories (move CQ to resolved, add citations) →
append `decision-log.md` entry (`Made by: user via bmad:cq (CQ-NNN, provisional)`).

### Auto-decide (preflight)
Runs automatically at the start of `bmad:sprint-planning`, `bmad:parallel-plan`, and
`bmad:night` (Sleep), and at night for CQs raised overnight, when `cq.preflight` is `auto`
or `all` (missing key = `auto`; `ask` → run Decide with the user instead; `off` → skip).
List Open CQs: `sh "${CLAUDE_PLUGIN_ROOT}/skills/cq/scripts/cq-count.sh" <cq-log> --open`.
For each: re-read its context and the plan (PRD, architecture, accepted D-IDs, project-context
constraints, NFRs), fill any empty Where field, score the options, **pick the best one**, and
record it exactly like Decide with the full record (Why chosen, Why not the others, Risk if
wrong, Assumption + kind, Isolation), status **Provisional**, `Decided by: AI (auto-preflight)`, an explicit assumption,
a concrete review trigger (default "before release / end of current epic"), History
`YYYY-MM-DD — auto-decided Open → Provisional (AI) — <one-line why>`. Propagation and the
decision-log D-ID (`Made by: AI via bmad:cq auto-preflight`, `Source: bmad:cq (CQ-NNN, auto)`)
wait for the audit below.
**Floors — do not auto-decide, ask the user (at night: park as Rung 3):** the best option
contradicts an accepted D-ID or something the user said explicitly; or the answer needs
facts only the user has (prices, contracts, legal terms, people, dates); those get the
decision card.
**With `all`** the AI decides those too: a missing user fact becomes a working assumption
(`Assumption kind: user fact — check`, the value isolated in config / a flag), high-stakes
choices get the isolation note. One floor stays: the AI never overrules an accepted D-ID or
an explicit user statement. It picks the best option that respects them; only if none does,
the CQ stays Open (at night: park).
**Audit** (always, for AI decisions, before anything is propagated): send the decided CQ ids
to `readiness-auditor` (opus, domain `decision`) in one batch. FAIL → fix the record or
re-decide once, re-audit in delta mode; a second FAIL → back to Open, nothing propagated (ask
by day, park at night). Write the verdict into each CQ's `Audit:` field. PASS / CONCERNS →
propagate like Decide (docs, stories, D-ID). Then build the report:
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/cq/scripts/decision-report.py" --since <today>`
(`--check` lists record gaps). Finish with one table, as a record: CQ · where (epic /
feature) · choice · why · reversal cost · audit, plus the report path. Do not ask to confirm
it. Details: REFERENCE.md.

### Review (only when the user asks)
Never offered unprompted. List Provisional CQs: due triggers first, then High → Low cost →
note new evidence that contradicts the assumption → per CQ the user picks **confirm /
reverse / extend** → Confirm: status Confirmed, ADR Accepted, drop "(provisional)" from
citations, decision-log entry. Extend: new trigger + reason in History.

### Reverse
New choice + reason → status Reversed, History, ADR Superseded + new ADR →
list affected stories / docs (grep `CQ-NNN`) → `decision-log.md` entry with **Supersedes** →
route to `bmad:correct-course` to plan the rework story. Never edit code.

### Status
Counts by status, Open list, stories blocked by Open CQs, and the decided CQs as a record
(choice + why), with no call to confirm.

## Integration

- `bmad:help` routes here first when a story lists an Open CQ (`detect-state.sh` reports
  `CQ_OPEN`, `CQ_BLOCKED_COUNT`, `CQ_BLOCKED_IDS`).
- `bmad:readiness-check` counts CQs in its verdict (Open on a story = FAIL, other Open = CONCERNS).
- `bmad:epics-and-stories` / `story-author` keep `## Clarifications (CQ)` in every story and
  never flip a story with an Open CQ to `ready-for-dev`.
- Overview table column 4 (**Affected stories**) drives the dev-time gate: story ids
  (`2.1, 2.3`), blank / `all` / `global` = every story, `none` = no story.
- `reports/decisions-<date>.md` (decision-report.py) groups AI decisions epic → feature with
  CHECK THESE FACTS, AUDIT NOT PASSED and RECORD GAPS on top; the morning report links it.
- `bmad:report` lists decided CQs in its Decisions part. Retrospective and night runs
  mention a Provisional CQ only when new evidence contradicts its assumption (a possible
  Reverse), never to ask for confirmation.
- SessionStart hook prints a one-line CQ count when `cq-log.md` exists.
- Dev time: the companion **`bmad-cq-gate`** plugin makes Claude decide blocking Open CQs
  with the user before coding a story and blocks code edits until they are decided
  (`cq.gate_mode: story | strict` in `config.yaml`).

## Scope Boundary

Plans only. Never writes application code, never greps or edits code to "fix" a reversal —
it produces planning updates and hands rework to `bmad:correct-course` and the dev tool.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Extends the spirit of BMAD's decision log and `bmad-correct-course`. All methodology credit belongs to the BMAD Code Organization.
