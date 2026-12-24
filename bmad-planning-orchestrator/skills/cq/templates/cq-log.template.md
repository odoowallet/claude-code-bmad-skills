# CQ Log — {{PROJECT_NAME}}

Clarification questions that need a decision. No Lead/BA on this project: the user
(`cq.decider` in `config.yaml`) decides, often **provisionally**.
Lifecycle: `Open` → `Provisional` (final; never re-confirmed) → `Confirmed` | `Reversed` only
when the user asks. Managed by `bmad:cq`. Every AI decision is audited and listed in the
decision report (`reports/decisions-<date>.md`).

## Overview

| ID | Title | Status | Affected stories | Reversal cost | Review trigger |
|----|-------|--------|------------------|---------------|----------------|

---

<!-- Copy this block for each new CQ (newest at the bottom):

## CQ-NNN: <title>

- **Status:** Open
- **Raised by:**
- **Raised on:**
- **Context:**

### Where
- **Epic:** E<n> — <epic title>
- **Stories:** <ids, e.g. 2.1, 2.3 · none · all>
- **Feature:** <FR-/NFR- id and name>
- **Flow:** <journey / business process and step, e.g. J-2 "Pay an order" step 4>
- **Scenario:** <when … — the situation the plan leaves undecided>
- **Kind:** business | data | UX | technical | security | cost

### Options
| # | Option | Pros | Cons | Reversal cost |
|---|--------|------|------|---------------|
| A | | | | |
| B | | | | |

- **Recommendation:** <option> — <why it is the best against the plan>

### Decision
- **Choice:** <option id, e.g. B> — <the option>
- **Why chosen:**
- **Why not the others:**
- **Risk if wrong:**
- **Assumption:**
- **Assumption kind:** plan | user fact — check
- **Isolation:** <config / interface / feature flag, or none needed>
- **Decided by:**
- **Reversal cost:** Low / Medium / High
- **Review trigger:**
- **Propagated to:**
- **Audit:** <PASS | CONCERNS | FAIL · readiness-auditor (opus) · date · report path>

### History
- YYYY-MM-DD — raised (Open)

-->
