# bmad-bpm — Reference

## 1. Which diagram for what

| Question the reader has | Diagram | File |
|---|---|---|
| "Who does what, in which order, and what decides the path?" | `flowchart LR` with one `subgraph` per actor (swimlanes) | `BP-NNN-<slug>.md` |
| "What states can an order be in, and what moves it?" | `stateDiagram-v2` | `LC-NNN-<entity>.md` |
| "What exactly is exchanged with the payment gateway / ERP, and what if it fails?" | `sequenceDiagram` with `autonumber` | `INT-NNN-<slug>.md` |
| "How do all the processes fit together?" | `flowchart LR` of BP nodes (landscape) | `index.md` |

A business process usually needs one BP map, links to the LC maps of the entities it
changes, and the INT maps of the systems it calls. Do not repeat a lifecycle inside a
flowchart — reference it (`see LC-002`).

## 2. Mermaid rules (so every diagram renders on GitHub / VS Code)

- **Quote every label**: `A1["1. Đặt hàng"]`, `D1{"3. Tổng > 10tr?"}`. Unquoted labels
  break on `( ) : ; # > <` and non-ASCII in some renderers.
- Node IDs are ASCII and stable: `S1, S2…` for steps, `D1…` for decisions, `E1…` for ends.
  Lanes: `subgraph L_CUST["Khách hàng"]`. Never reuse an ID across lanes.
- Start / end: `S1(["1. …"])` (stadium) for triggers, `E1((" "))` or `E1(["Kết thúc: approved"])` for ends.
- Decisions are diamonds; every outgoing edge is labeled: `D1 -- "Có" --> S5`.
- Exceptions use a dashed edge: `S6 -. "Thanh toán lỗi" .-> X1`; exception nodes `X1…`,
  styled with `classDef exc stroke-dasharray: 4 3` and `class X1,X2 exc`.
- External systems in their own lane with `classDef ext fill:#eef` (keep colors light; GitHub dark mode must stay readable).
- **Size:** ≤ ~25 nodes per diagram. Bigger → split into sub-processes (`BP-003a`) and
  draw a call node `S7[["7. Kiểm tra tín dụng (BP-003a)"]]` (subroutine shape).
- `stateDiagram-v2`: states in English or ASCII IDs with a description line:
  `state "Chờ duyệt" as PENDING_APPROVAL`; transitions labeled `event [guard] / action`:
  `PENDING_APPROVAL --> APPROVED : approve [role=manager] / notify customer`.
  Mark initial `[*] --> NEW` and every terminal `CANCELLED --> [*]`. Note timers:
  `HOLD --> CANCELLED : after 24h (cron release-holds)`.
- `sequenceDiagram`: `autonumber` on; `participant` aliases for every system; solid `->>`
  for sync calls, `-)` for async messages, `-->>` for replies; `alt / else / end` for
  success vs failure, `loop` for retries, `opt` for optional steps, `Note over` for
  idempotency keys, timeouts, signatures.
- No HTML in labels except `<br/>` for a line break.

## 3. Numbering and the explanation tables

- Every flowchart step / decision carries its number in the label (`"3. …"`); the steps
  table has one row per number, same order. Sub-steps `3a, 3b` are allowed.
- LC: one table row per transition (from · to · event · guard · action · who/what · source).
- INT: one table row per `autonumber` message (n · from → to · message · sync/async ·
  payload essentials · on failure · source).
- Every row has a **Source**: `path:line` (or `path:start-end`), a doc anchor, or
  `[Inference]` with a one-line why. Inferences on business rules → raise a CQ.

## 4. Writing the explanations

- Plain language for a business reader: what happens and why it matters, not how the
  code is structured. One or two sentences per row.
- Name rules as **BR-NN** with the exact value and where it lives:
  "BR-03 — orders over 10,000,000 VND need manager approval (hardcoded,
  `src/order/approve.ts:42`) [C-004]".
- Data: name the business object and the field that changes, not the table schema.
- Mark surprises with ⚠ and say what the risk is ("cancel does not release stock").

## 5. Discovery heuristics (what `bpm-discover.sh` looks for)

| Signal | Typical patterns |
|---|---|
| HTTP entry points | `@Get/@Post/@Controller`, `router.(get|post|put|delete)`, `app.(get|post)`, `@app.route`, `@RequestMapping`, `[HttpPost]`, Rails `routes.rb` |
| Jobs / timers | `cron`, `@Scheduled`, `schedule(`, `BullMQ/Queue(`, `celery`, `sidekiq`, `setInterval` |
| Events | `.publish(`, `.emit(`, `@EventPattern`, `@KafkaListener`, `subscribe(`, `consumer`, `on('…')` |
| States | `enum .*Status`, `status:`, `state:` fields, `transition`, `xstate`, `aasm`, state machine libs |
| Workflows | `saga`, `workflow`, `step(`, Temporal / Camunda / Step Functions definitions |
| Integrations | `axios`, `fetch(`, `HttpClient`, `requests.`, SDK clients (`stripe`, `paypal`, `vnpay`, `momo`, `zalo`, `sap`…), webhooks |

The script only lists candidates with `path:line`; you decide what is a business process.

## 6. Validate checklist (used by readiness-auditor, domain `artifact`)

- [ ] Every BP / LC / INT file has a header: status (as-is / to-be), mapped-at commit, scope.
- [ ] Each Mermaid block follows §2 (quoted labels, labeled decision edges, ≤ ~25 nodes, initial/terminal states).
- [ ] Every diagram number has a table row and vice versa (`bpm_check.py`).
- [ ] Every row cites a source or is marked `[Inference]`; inferred business rules have a CQ.
- [ ] Every decision has a named business rule (BR-NN) with its value and location.
- [ ] Exception paths are drawn: failure, cancel, timeout / expiry, retry, compensation (or "none found" stated).
- [ ] Every entity whose status changes in a BP has an LC map; every external call has an INT map.
- [ ] Gap table compares with PRD / SDD / UX where they exist; each gap is a CQ or an FR proposal.
- [ ] `index.md` lists every map, the landscape, and the process × module × FR matrix.
- [ ] Load-bearing facts carry C-IDs (3–7 per map) checked at the mapped commit.
- [ ] Explanations are readable by a non-developer.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). All methodology credit belongs to the BMAD Code Organization.
