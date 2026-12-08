# User journeys — {{project_name}}

<!--
  The few end-to-end journeys that ARE the product, written so a person who never read the
  code can follow them and use the app. Each journey is three things at once:
    1. the acceptance script the user approves before any code (concrete people and data);
    2. the E2E test the dev side writes from it (e2e/journeys/<slug>.spec.ts);
    3. the guided tour (one screenshot per step) the developer walks through by hand at
       the end of the epic.
  Keep 3–7 journeys. Steps are what a person does and sees, never how the code works.
  Ids (J-NN) stay in planning files only: tests, code and PRs use the journey's title.
  Coverage: bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/journeys/scripts/journeys_check.py"
-->

**Status:** {{planned | as-built (from code at commit <sha>)}}
**Sources:** {{prd.md / tech-spec.md sections, EXPERIENCE.md flows, business-processes/…}}
**Demo data:** {{how the app gets the people and data below: the seed command (evidence.seed in config.yaml), or "to plan" → architecture Demo & test data}}

## Personas

| Persona | Role in the app | Demo account | Notes |
|---|---|---|---|
| {{Thu ngân}} | {{cashier}} | `{{cashier@demo}}` (login state, never a password here) | {{what they care about}} |

---

## J-01 · {{Title in the user's words, e.g. "Sell a ring, paid in cash"}}

- **Persona:** {{persona}}
- **Goal:** {{what they want to get done, one sentence}}
- **Priority:** {{critical | important | nice}}
- **Slug:** {{sell-ring-cash}}   <!-- file names: e2e/journeys/<slug>.spec.ts, evidence/tours/<slug>.md -->
- **Start:** {{app (fe-pos) · route (/pos) · logged in as the persona}}
- **Data:** {{the exact records the journey uses: product "Nhẫn 18K 2 chỉ", price 12.500.000đ, stock 3, customer "Nguyễn Văn A"}}

| # | The user does | The app shows | Screen |
|---|---|---|---|
| 1 | {{Opens the sales screen}} | {{Product list with "Nhẫn 18K 2 chỉ", stock 3}} | `{{fe-pos:/pos}}` |
| 2 | {{Adds the ring to the cart}} | {{Cart total 12.500.000đ}} | `{{fe-pos:/pos}}` |
| 3 | {{Pays 13.000.000đ in cash}} | {{Change 500.000đ; receipt ready}} | `{{fe-pos:/pos/checkout}}` |

- **Branches:**
  - **J-01a · {{Out of stock}}:** at step 2, {{stock 0}} → {{"Hết hàng", the button is disabled}}
- **Done when:** {{the sale is in today's list, stock is 2, the receipt prints}}

<!-- Filled by journeys_check.py / epics-and-stories, not by hand:
     Stories: which story covers which step.  E2E: the planned spec. -->
