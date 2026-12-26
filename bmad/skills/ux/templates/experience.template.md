# EXPERIENCE.md — User Experience Plan

> **LOCKED PLANNING ARTIFACT.** The dev tool reads this document but must not edit it. UX
> changes go through `bmad:ux` and are recorded in `decision-log.md`.
>
> This is the short contract. The screens themselves are in the UX board
> (`ux/ux-board.html`, data in `ux/board.json`): open it to see every flow step by step.
> The board and this file use the same flow and screen ids; `ux_board.py check` keeps them in step.

**Project:** {{PROJECT_NAME}} · **Track:** {{TRACK}} · **Date:** {{DATE}} · **Version:** {{VERSION}}
**Board review:** {{PASS / CONCERNS / FAIL / not reviewed}} ({{audit report path}}) · **Change history:** `decision-log.md`

**Sources:** `ux-research.md` (flows, domain, sources, references, style), `journeys.md`, `prd.md`, `DESIGN.md`

---

## 1. Flow map (in working order)

| Stage | Flow | Kind | Persona | App | Screens | Needs first (made by) |
|---|---|---|---|---|---|---|
| {{1 Prepare master data}} | {{J-00 Set up the shop}} | setup | {{owner}} | {{admin}} | {{S-01…S-04}} | — |
| {{2 Open the day}} | {{J-01 Open the shift}} | main | {{cashier}} | {{pos}} | {{S-07}} | {{cashier role (J-00 step 2)}} |
| {{3 Sell}} | {{J-02 Sell at the counter}} | main | {{cashier}} | {{pos}} | {{S-05, S-06}} | {{open shift (J-01 step 1); price (J-00 step 3)}} |

---

## 2. Rules per flow

> Only what the board cannot show: business rules, limits, timing, permissions, copy rules.
> One short block per flow, in the order of the map. Steps live on the board.

### {{J-02 · Sell at the counter}}

- **Done when:** {{…}}
- **Rules:** {{cashier discounts ≤ 10%; above → manager PIN on the same screen (J-02b)}}
- **Branches:** {{J-02a out of stock (S-05 out-of-stock) · J-02b approval (S-06 approval)}}
- **Decisions:** {{D-NNN, CQ-NNN (provisional)}}

---

## 3. Screen catalogue

| Screen | Name | App · route | Viewport · density | States | Status | Source |
|---|---|---|---|---|---|---|
| {{S-05}} | {{Sell}} | {{pos /sell}} | {{tablet · touch}} | {{default, cart, out-of-stock}} | {{approved}} | {{DS-2 reference}} |

---

## 4. Errors and edge cases across flows

| Case | Where (flow · step · screen state) | What the user sees | Way out |
|---|---|---|---|
| {{Network lost}} | {{all pos screens}} | {{banner "Offline — sales are kept"}} | {{auto resend}} |

---

## 5. Interaction notes

- Motion: {{transitions ≤ 200ms; none with prefers-reduced-motion}}
- Keyboard / scanner: {{…}}
- Accessibility: {{focus order, announcements for totals and errors}} — contract in `DESIGN.md §3`.

## 6. Open questions

- {{CQ-NNN — …}}
