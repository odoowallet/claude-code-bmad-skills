# UX research — {{PROJECT_NAME}}

> Planning notebook of `bmad:ux` steps 1–5: what the screens must serve, what we learned from
> sources and similar products, and the style we propose. The board and DESIGN.md cite it.

**Date:** {{DATE}} · **Depth:** {{Sketch | Full}} · **Language:** {{vi | en}}

---

## 1. Business flows and domain

**Sources:** {{journeys.md · system-setup.md / flow-catalog.md · business-processes/ · PRD §…}}

### Stages (in working order, setup first)

| # | Stage | Flows | When / where |
|---|---|---|---|
| 1 | {{Prepare master data}} | {{J-00}} | {{once, office web}} |
| 2 | {{Open the day}} | {{J-01}} | {{every morning, counter}} |
| 3 | {{Main work}} | {{J-02}} | {{all day, counter}} |
| 4 | {{Close the day}} | {{J-03}} | {{every evening, counter}} |

### Needs first

| Main flow | Needs | Made by |
|---|---|---|
| {{J-02 Sell at the counter}} | {{a cashier role at the store}} | {{J-00 step 2}} |
| {{J-02}} | {{products with today's price}} | {{J-00 step 3}} |
| {{J-02}} | {{an open shift}} | {{J-01 step 1}} |

### Domain rules that shape screens

- **Looked at first:** {{per key step: the amount, the stock, the customer…}}
- **Documents replaced:** {{forms, receipts, ledgers; their field order}}
- **Limits and approvals:** {{who may discount / refund / sign; thresholds}}
- **Environment:** {{standing, gloves, bright light, two screens, noisy}}
- **Frequency:** {{step → times per day; frequent steps get fewest touches}}

---

## 2. Design sources

| Id | Kind | Role | Link or file | Covers | What we take |
|---|---|---|---|---|---|
| DS-1 | {{figma / image / web / current-ui / domain}} | {{binding / reference}} | {{link or ../design-sources/…}} | {{screens / frames}} | {{…}} |

### Screen coverage

| Screen | Source (id · frame) | Flow steps | Status (from-source / drawn / missing) |
|---|---|---|---|
| {{S-01 Stores}} | {{DS-1 · "Stores / list"}} | {{J-00 step 1}} | {{from-source}} |

---

## 3. References (similar products and patterns)

| Ref | What it is | Take | Avoid | Informs |
|---|---|---|---|---|
| R-1 | {{…}} | {{…}} | {{…}} | {{S-05, S-06}} |

> Patterns only: never one product's look, logo or brand. Public pages and the user's sources.

---

## 4. Current UI evaluation

> Only when a UI exists (after Adopt). Scores 0 fine · 1 minor · 2 major · 3 blocks the job.

| Screen (route / shot) | H1 | H2 | H3 | H4 | H5 | H6 | H7 | H8 | H9 | H10 | V1 | V2 | V3 | V4 | V5 | Keep / improve |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| {{/orders}} | | | | | | | | | | | | | | | | {{…}} |

**Top findings:** {{3–5 lines, each with its evidence and whether it is a CQ}}

---

## 5. Style profile

| Aspect | Proposal | From |
|---|---|---|
| Personality | {{3 adjectives}} | {{DS / R ids}} |
| Colour | {{base, accent, status}} | |
| Type | {{families, scale, numbers}} | |
| Density | {{touch for the counter, office for admin}} | |
| Layout | {{shell, grid, where primary actions live}} | |
| Shape | {{radius, borders vs shadows}} | |
| Imagery / icons | {{…}} | |
| Copy tone | {{plain words, the users' terms}} | |

**Directions offered:** {{A · …, B · …, C · …}} → **chosen:** {{B}} ({{D-NNN}})

---

## 6. Self-look before the review

Shots read (`ux/shots/`): {{board--overview.png, board--flow-J-01.png, board--flow-J-01--2.png, S-05--cart.png, …}}

| Shot | What was off | Fixed how |
|---|---|---|
| {{S-05--cart.png}} | {{total hidden under the fold}} | {{moved the pay bar to the bottom}} |
