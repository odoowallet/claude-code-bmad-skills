# User journeys — {{project_name}}

<!--
  The few end-to-end journeys that ARE the product, written so a person who never read the
  code can follow them and use the app. Each journey is three things at once:
    1. the acceptance script the user approves before any code (concrete people and data);
    2. the E2E test the dev side writes from it (e2e/journeys/<slug>.spec.ts);
    3. the guided tour (one screenshot per step) the developer walks through by hand at
       the end of the epic.
  Keep 3–7 main journeys, plus the setup journeys (Kind: setup) that make their Needs true.
  Needs are derived from the code's guards or the documents (skills/journeys/REFERENCE.md §1).
  Steps are what a person does and sees, never how the code works.
  Ids (J-NN) stay in planning files only: tests, code and PRs use the journey's title.
  Coverage: bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/journeys/scripts/journeys_check.py"
-->

**Status:** {{planned | as-built (from code at commit <sha>)}}
**Sources:** {{prd.md / tech-spec.md sections, EXPERIENCE.md flows, business-processes/…}}
**Demo data:** {{how the app gets the needs marked `seed`: the seed command (evidence.seed in config.yaml), or "to plan" → architecture Demo & test data}}

## Personas

| Persona | Role in the app | Scope | Demo account | Notes |
|---|---|---|---|---|
| {{Thu ngân Lan}} | {{cashier}} | {{branch "Central"; sells, cannot refund}} | `{{cashier@demo}}` (login state, never a password here) | {{what they care about}} |
| {{Quản trị Minh}} | {{system admin}} | {{all branches; creates accounts, cannot approve them}} | `{{admin@demo}}` | |
| {{Khách Nguyễn Văn A}} | {{walk-in customer}} | {{—}} | — (no login) | |

---

## J-00 · {{Set up the shop for its first sale}}

- **Kind:** setup
- **Persona:** {{Quản trị Minh; Chủ cửa hàng for step 3}}
- **Goal:** {{everything the main journeys need, made the way people will make it}}
- **Priority:** {{the highest priority of the journeys that need it}}
- **Slug:** {{setup-shop}}
- **Start:** {{fe-admin:/ · logged in as Quản trị Minh}}
- **Data:** {{branch "Central"; cashier Lan; product "Nhẫn 18K 2 chỉ"; price 12.500.000đ valid today; 3 pieces received}}

| # | The user does | The app shows | Screen |
|---|---|---|---|
| 1 | {{Creates branch "Central"}} | {{Branch in the list, status active}} | `{{fe-admin:/branches}}` |
| 2 | {{Creates Lan's account, role cashier at "Central"}} | {{Grant waiting for approval}} | `{{fe-admin:/staff}}` |
| 3 | {{Owner approves Lan's grant}} | {{Lan: cashier, active}} | `{{fe-admin:/approvals}}` |
| 4 | {{Adds product "Nhẫn 18K 2 chỉ"}} | {{Product in the catalog, no price yet}} | `{{fe-admin:/products}}` |
| 5 | {{Sets 12.500.000đ from today; the owner approves it}} | {{Price active, valid until tomorrow 08:00}} | `{{fe-admin:/prices}}` |
| 6 | {{Receives 3 pieces into "Central"}} | {{Stock 3}} | `{{fe-admin:/stock/receive}}` |
| 7 | {{Lan opens today's shift at "Central"}} | {{Shift open}} | `{{fe-pos:/shift}}` |

- **Done when:** {{J-01 can start: Lan logs in at "Central" and sees the ring in stock}}

---

## J-01 · {{Title in the user's words, e.g. "Sell a ring, paid in cash"}}

- **Persona:** {{persona}}
- **Goal:** {{what they want to get done, one sentence}}
- **Priority:** {{critical | important | nice}}
- **Slug:** {{sell-ring-cash}}   <!-- file names: e2e/journeys/<slug>.spec.ts, evidence/tours/<slug>.md -->
- **Start:** {{app (fe-pos) · route (/pos) · logged in as the persona}}
- **Kind:** main
- **Data:** {{the exact records the journey uses: product "Nhẫn 18K 2 chỉ", price 12.500.000đ, stock 3, customer "Nguyễn Văn A"}}

**Needs:**

| Need | Kind | Made by | Source |
|---|---|---|---|
| {{Lan may sell at "Central"}} | {{people}} | {{J-00 step 3}} | {{`[Source: src/sales/guard.ts:40]`}} |
| {{"Nhẫn 18K 2 chỉ" has a price valid today}} | {{time}} | {{J-00 step 5 · seed}} | {{`[Source: src/pricing/quote.ts:88]`}} |
| {{Today's shift is open at "Central"}} | {{state}} | {{J-00 step 7}} | {{`[Source: src/shift/guard.ts:21]`}} |
| {{Card terminal test account}} | {{outside}} | {{outside: terminal sandbox}} | {{`[Source: src/pay/client.ts:12]`}} |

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
