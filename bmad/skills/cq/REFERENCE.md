# bmad-cq — Reference

## CQ block fields

| Field | Meaning |
|-------|---------|
| Status | `Open` · `Provisional` · `Confirmed` · `Reversed` |
| Parked | Only on a stuck Open CQ, right under Status: `YYYY-MM-DD — reason; needs: who / what`. Holds its own stories, never the router or the other stories (`resources/decision-flow.md` §6) |
| Raised by | Skill / persona that raised it (e.g. `bmad-prd`, `bmad-architecture`, story 2.1) |
| Context | The ambiguity, with `[Source: file#anchor]` citations |
| Where | Epic · Stories · Feature (FR-/NFR- id + name) · Flow (journey / business process + step) · Scenario ("when …") · Kind (business / data / UX / technical / security / cost). Taken from epics.md, journeys.md, bpm/, prd. Never blank: write `none` when it truly has none |
| Options | 2–3 options, each with pros / cons / reversal cost |
| Recommendation | The AI's best option against the plan + why (scoring order in Auto-decide step 4) |
| Choice | Option chosen (by the user or the AI), starting with its option id: `B — <option>` |
| Why chosen | What made it win, against the plan (PRD goal / NFR / D-ID / architecture) — cite them |
| Why not the others | One line per rejected option: the reason it lost |
| Risk if wrong | What breaks, for whom, and how it would show up |
| Assumption | What must be true for the choice to be right — the thing Review re-tests |
| Assumption kind | `plan` (follows from the documents) or `user fact — check` (a fact only the user has, assumed under `preflight: all`; listed under CHECK THESE FACTS) |
| Isolation | Where the choice is kept changeable: config value, interface, feature flag, or `none needed` (Low cost) |
| Decided by | `config.yaml → cq.decider` (or the user's name) + date |
| Reversal cost | Low / Medium / High (rubric below) |
| Review trigger | Concrete milestone or event: "before release v1", "end of epic 2", "first customer feedback", a date. Never blank for Provisional |
| Propagated to | Every doc / story updated with this decision |
| History | Append-only: `YYYY-MM-DD — From → To (who) — reason` |
| Audit | AI decisions only: `PASS \| CONCERNS \| FAIL · readiness-auditor (opus) · date · report path` |

## Reversal-cost rubric

- **Low** — config value, UI copy, logic inside one module, anything behind an existing flag.
- **Medium** — touches several modules, internal API contract, small data migration.
- **High** — DB schema, public API, auth / security model, money / billing, contracts with
  third parties, data retention / legal.

Provisional + High → warn the user and require an isolation note in the story Dev Notes
(config / interface / feature flag) so a later Reverse stays cheap.

## Raise — detailed steps

1. Read `cq-log.md` (create from template if missing). Next ID = max + 1, zero-padded to 3.
2. Duplicate check: same question already logged → reuse the ID, add the new affected story.
3. Collect context with citations. Quote the conflicting/missing passage.
4. Draft 2–3 options. Do not invent options outside the product's stated constraints.
5. Score reversal cost per option; recommend the best one (Auto-decide step 4 order).
6. Write the block + overview row (status Open).
7. For each affected story: add `- [ ] CQ-NNN — <title> (Open)` under `## Clarifications (CQ)`.
   If the story was `ready-for-dev`, set it back to `backlog` and tell the user.
8. Ask: "Decide now?" → Decide.

## Auto-decide (preflight) — detailed steps

`config.yaml` → `cq.preflight`: `auto` (default; missing key = auto) · `all` · `ask` · `off`.
`all` = the user lets the AI make every call, on the condition of a full record and an audit.

1. List Open CQs (`cq-count.sh <log> --open`). None → report "CQ preflight: nothing open" and continue.
2. For each CQ, load its block, every cited source, accepted D-IDs, and NFRs.
3. **Floor check** (any hit → do not auto-decide): the best option would contradict an
   accepted D-ID or an explicit user statement; or the question needs facts only the user
   has (pricing, contracts, legal / compliance commitments, named people, dates). By day,
   run Decide with the user for these. At night, leave them Open and park them (Rung 3).
   **With `all`:** only the first floor stays. Drop the options that contradict an accepted
   D-ID or an explicit user statement and decide among the rest (record the dropped ones
   under Why not the others); if nothing is left, the CQ stays Open. A fact only the user
   has → take the most likely / safest value as the assumption, `Assumption kind: user fact —
   check`, and keep it in one place (config value, constant behind an interface, flag) so
   correcting it is a one-line change. High stakes (security, data, money, legal) → decide,
   always with the isolation note and the Risk if wrong spelled out.
4. Score the options, in this order: fits the PRD goals and NFRs → consistent with the
   architecture and accepted decisions → lowest reversal cost → least new scope →
   simplest / industry standard. Pick the best. If two tie, take the more reversible.
5. Record the block in `cq-log.md` (Decide step 4, and its overview row) with: the Where block filled; Choice = picked option;
   Why chosen (cite the PRD goal / NFR / D-ID it serves); Why not the others (one line each);
   Risk if wrong; Assumption = what must hold for it to be right; Assumption kind; Isolation; Status **Provisional**; Decided by `AI (auto-preflight)`;
   Review trigger (concrete; default "end of the current epic"); History
   `YYYY-MM-DD — auto-decided Open → Provisional (AI) — <why>`. **Nothing is propagated yet**
   (no doc, story or D-ID change): an AI decision reaches the plan only after its audit.
6. **Audit.** Spawn one `readiness-auditor` (opus) with domain `decision`, the CQ ids decided
   in this pass, `cq-log.md`, and a report path of its own, `audit/decisions-<date>-<HHMM>.md`
   (one file per pass and per re-audit, so a later pass never overwrites the rows an earlier
   `Audit:` field cites); each `Audit:` field cites that exact path. It checks each
   record (checklist in the agent). Per CQ: PASS / CONCERNS → write `Audit:` and go on to
   step 7. FAIL → fix what it names (fill the record, or re-decide when it shows the choice
   breaks the plan) and re-audit those CQs once in delta mode. Still FAIL → status back to
   Open (block and overview row), History `audit failed twice — <top finding>`; since nothing
   was propagated, the stories keep `- [ ] CQ-NNN (Open)` and no D-ID exists. Then park it
   (`- **Parked:** …`, `resources/decision-flow.md` §6), by day and at night: a third round or a
   replacement CQ on the same story only starts the loop again. The Audit field is written by this skill from the
   auditor's report, never left blank.
7. **Propagate the audited ones** exactly as Decide steps 5–6: docs, stories (`- [x] CQ-NNN …
   (Provisional)`, citations), D-ID with `Made by: AI via bmad-cq auto-preflight` and
   `Source: bmad-cq (CQ-NNN, auto)`; fill `Propagated to`. Reversal cost High → also the
   isolation note in story Dev Notes (rule 5). Decision changes scope or plan → also route to
   `bmad-correct-course` before continuing.
8. **Decision report:** run `decision-report.py --since <date of this pass>` (via `py.sh`);
   it writes `reports/decisions-<date>.md`, grouped epic → feature, each CQ with Where,
   options (pros / cons / cost), decision record, history and audit, and on top CHECK THESE
   FACTS, AUDIT NOT PASSED and RECORD GAPS. `--check` first: a gap it lists is fixed before
   the report is built.
9. Report one table as a record: CQ · epic / feature · choice · why (one line) · reversal
   cost · audit, then the report path. Show any CQ left Open by a floor as a decision card.
   Do not ask the user to confirm the table: the decisions stand until the user asks to
   Reverse one.

## Decision card

Shown by Decide, by the cq-gate, and for every floor CQ. In `languages.communication`:

```
CQ-007 · How long does a login session last?
Where: E2 Sign-in · stories 2.1, 2.3 · FR-012 Stay signed in · J-1 "Log in" step 3
  · when the user leaves a shared counter PC without signing out · security
Context: PRD FR-012 says "stay signed in"; NFR-004 asks for bank-grade security.

  A. 30 minutes idle, then sign in again
     + safe for shared devices   − users sign in more often      reversal: Low
  B. 7 days, remember this device
     + smooth for daily users    − a stolen device stays signed in  reversal: Medium
  C. Never expire
     + simplest                  − fails NFR-004                  reversal: High

AI recommendation: A — fits NFR-004 and is the cheapest to change later.
  Why not B: a stolen device stays signed in, against NFR-004. Why not C: fails NFR-004.
  Risk if wrong: daily users sign in more often (support calls, not data loss).
  Assumes: users mostly sign in on shared counter PCs.
  Recorded as Provisional, review trigger: end of epic 2. No later confirmation needed.
```

With 3 or more open CQs, first one table (number · question · recommendation · why · cost to
change), then the cards; "ok" / "chốt hết" accepts every recommendation. Then AskUserQuestion, one question per CQ (up to 4 per call): the options as choices, the
recommended one first with "(Recommended)" in its label, each description = the pros / cons
and reversal cost. The user's free-text "Other" answer is recorded as a new option. Saying
"final" / "chốt hẳn" makes it Confirmed.

## Decide — detailed steps

1. Show the decision card. Offer deeper analysis (brainstorm / multiple perspectives: PM,
   Architect, Dev, QA) only when the user wants it.
2. Ask only the choice (AskUserQuestion as above). Status = Provisional unless the user says
   final. The AI writes the assumption and a concrete review trigger and shows them in the
   one-line confirmation of what was recorded.
3. Provisional + High → warning on the card + isolation requirement.
4. Update block fields + History line.
5. Propagate:
   - Business / scope → `prd.md` or `tech-spec.md` (cite `[Source: cq-log.md#CQ-NNN (provisional)]`).
   - Technical → `architecture.md`; architectural choice → new ADR (`Status: Provisional` or `Accepted`).
   - Stories → move to resolved: `- [x] CQ-NNN — <outcome> (Provisional, review: <trigger>)`;
     add citations to dependent ACs / Dev Notes; add the code-marker / isolation Dev Note when
     cost ≥ Medium. Stories are LOCKED sections owned by planning — edit them here via this
     explicit decision, never via the dev tool.
   - Plan / scope changes → recommend `bmad-correct-course`.
6. Append to `decision-log.md` (newest first):
   ```
   ### D-NNN · YYYY-MM-DD — CQ-NNN: <title> (Provisional)
   - **Class:** strategic
   - **Decision:** <choice>
   - **Rationale:** <assumption>; alternatives: <others>; reversal cost: <cost>; review: <trigger>
   - **Affects:** <PRD:FR-..., ARCH:..., Stories:...>
   - **Status:** accepted
   - **Made by:** <decider> via bmad-cq
   - **Source:** bmad-cq (CQ-NNN)
   - **Supersedes:** none | D-NNN
   ```
   Next D-ID = highest `D-NNN` in the log + 1. Write the D-ID back into the CQ block's
   History (`decided → D-NNN`) so the CQ and the decision point at each other. Rules:
   `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/decision-traceability.md`.
7. If a story now has no Open CQ and is otherwise complete → tell the user it can return to
   `ready-for-dev` (via `bmad-epics-and-stories` validate).

## Review — detailed steps (only when the user asks)

Never offered by a hook, a report, `bmad-help`, a retrospective or a night run. A Provisional
decision stands without it.

1. Filter Provisional. Sort: trigger reached / overdue → High → Medium → Low.
2. For each: show assumption, propagated-to list, and any new evidence (changed PRD,
   investigation case files, feedback the user mentions) that contradicts the assumption.
3. Ask confirm / reverse / extend.
   - Confirm → Confirmed; ADR → Accepted; remove "(provisional)" from citations;
     decision-log entry "(Confirmed)" superseding the provisional one.
   - Reverse → Reverse steps.
   - Extend → new trigger + reason in History.

## Reverse — detailed steps

1. Ask new choice + reason.
2. Old status → Reversed; History line; note the replacement option.
3. ADR → Superseded; write new ADR.
4. Find every doc/story citing `CQ-NNN` (Grep in the output folder) and update them.
5. decision-log entry with **Supersedes** pointing at the earlier CQ entry.
6. Route to `bmad-correct-course` to create the rework story. Its Dev Notes tell the dev tool
   to search code for the `CQ-NNN provisional` marker. This skill never searches or edits code.
7. Set the new state (Provisional or Confirmed) per the user.

## Status output

```
CQ status — bmad-output/cq-log.md
  Open: N (parked: N)   Provisional: N   Confirmed: N   Reversed: N
  Open:            CQ-004 <title> → blocks 2.1, 2.3
  Blocked stories: 2.1, 2.3
  Decided (record): CQ-001 <title> → A, 30-min timeout (Provisional, AI) — fits NFR-004
```

## Story section (added to the story template)

```
## Clarifications (CQ)
- [ ] CQ-004 — <title> (Open)                     ← blocks ready-for-dev
- [x] CQ-001 — 30-min session timeout (Provisional, review: before release v1)
```
