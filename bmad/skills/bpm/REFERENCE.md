# bmad-bpm — Reference

## 1. Which diagram for what

| Question the reader has | Diagram | File |
|---|---|---|
| "Who does what, in which order, and what decides the path?" | **BPMN 2.0** collaboration: one pool, a lane per actor, black-box pools for external systems | `BP-NNN-<slug>.md` (model) → `.bpmn` |
| "What states can an order be in, and what moves it?" | **D2** state diagram + `stateDiagram-v2` fallback | `LC-NNN-<entity>.md` |
| "What exactly is exchanged with the payment gateway / ERP, and what if it fails?" | **D2** `sequence_diagram` + `sequenceDiagram` (`autonumber`) fallback | `INT-NNN-<slug>.md` |
| "How do all the processes fit together?" | **D2** landscape of BP nodes + `flowchart LR` fallback | `index.md` |

D2 is the main picture (cleaner layout, shown in `bpmn-viewer.html`); the Mermaid block
right after it is what GitHub, IDE Markdown previews and a `file://` page show. Both carry
the same states and numbers (`bpm_check.py` compares them).

A business process usually needs one BP map, links to the LC maps of the entities it
changes, and the INT maps of the systems it calls. Do not repeat a lifecycle inside a
process — reference it (`see LC-002` in the step explanation).

## 2. BPMN model rules (BP maps)

The `## BPMN model` JSON block in each BP file is the single source; `bpmn_build.py`
turns it into `BP-NNN-<slug>.bpmn` (BPMN 2.0 XML + layout) and `bpmn-viewer.html`.
Never hand-edit the `.bpmn`: the next build overwrites it. The model format is in the
docstring of `scripts/bpmn_build.py`.

| Business fact | BPMN element (model `type` / kind) |
|---|---|
| Actor / role / internal system doing work | lane (`lanes[]`) |
| External system (payment gateway, ERP, SMS) | participant (`participants[]`) + message flows — not a lane |
| What starts it: user action / API call / incoming webhook / cron | `start` with `event`: none / message / message / timer |
| Person does it on a screen | `task` · `user` |
| System does it (code, API) | `task` · `service`; calls a rule table / engine → `rule` |
| Sends / waits for a message (email, SMS, webhook) | `task` · `send` / `receive`, or `throw` / `catch` · message |
| Wait N hours / until a date | `catch` · timer (`"timer": "PT24H"`) |
| If / switch (one path) | `xor` — every branch labeled with its condition (BR-NN) |
| Do things in parallel / wait for all | `and` (split and join) |
| One or more paths | `or` |
| First event wins (paid vs. 15-min timeout) | `eventgw` → `catch` events |
| Failure / timeout / cancel while a step runs | `boundary` on that task: `error`, `timer`, `message`, `escalation`; `"interrupting": false` for reminders |
| Reused sub-process | `call` with `"calls": "BP-003a"` |
| Outcome | `end` · none; failed / rejected → `error`; kill everything → `terminate` |

- IDs: ASCII, stable: `S1…` steps, `D1…` gateways, `X1…` exception boundaries, `W1…`
  waits, `E1…` ends, `L_…` lanes, `P_…` participants. Never reuse an ID.
- `"n"` is the step number shown in the label (`"3. Total > 10M?"`) and matches the Steps
  table row; X-boundaries show their X-id and match the Exceptions table.
- Each node gets its `<documentation>` from its Steps / Exceptions row (explanation, rule,
  source), so the viewer and modelers show it on click. `"doc"` overrides it.
- Every non-end node has an outgoing flow; every non-start node is reachable; loops are
  fine (drawn over the top). Message flows connect a node and a participant.
- **Size:** ≤ ~25 nodes per model. Bigger → split into sub-processes (`BP-003a`) and use a
  `call` node.
- Layout: computed from the text. Labels wrap at ~180 px, boxes / columns / lanes grow to fit, gateway
  conditions get their own label box on the edge, loops run over the top or under the bottom of a
  lane. The same positions go into the `.bpmn` (with label bounds) and the HTML. Keep labels short
  anyway: a 90-character label makes a tall box.
- Viewing: `bpmn-viewer.html` (own SVG swimlane drawing, works offline from `file://`; click a step
  for its explanation; zoom + / − / Fit; prints cleanly; optional "bpmn-js view" button loads
  bpmn-js from unpkg.com and needs internet), Camunda Modeler,
  VS Code "BPMN Editor" (bpmn-io), or drag the `.bpmn` onto demo.bpmn.io. GitHub does not
  render `.bpmn`; the BP `.md` tables stay readable there.

## 2a. D2 rules (LC, INT and the index landscape — main diagram)

- One ```` ```d2 ```` block per file, placed before the Mermaid fallback. Start from the
  template; keep its `classes` (light fills, readable in dark mode).
- **Quote every label**: `PENDING_APPROVAL: "Chờ duyệt" {class: state}`. IDs are ASCII and
  the same as in the Mermaid block.
- LC: `direction: down`; a `start` and a `done` dot; transitions
  `NEW -> PENDING_APPROVAL: "T1 submit [total > limit]"` — the label begins with its `T#`
  (the Transitions table row). Timers / crons dashed: `{style.stroke-dash: 4}`.
- INT: `shape: sequence_diagram`; actors declared first in reading order; every message
  label begins with its number: `U -> API: "1. Pay order"`. Replies
  `{style.stroke-dash: 3}`, async messages / webhooks `{style.stroke-dash: 6}`. Success /
  failure branches are groups: `success: "Paid" { … }`, `failure: "Declined" { … }`. Put
  idempotency keys, timeouts and signatures in the message label.
- Index: `direction: right`, one node per BP, edges labeled with what is handed off;
  rejected / exception hand-offs dashed.
- No HTML in labels; `\n` for a line break. Size limit as Mermaid: ≤ ~25 nodes.
- Rendering: `bpmn-viewer.html` uses D2.js (WebAssembly, from esm.sh) which needs the page
  served over http — `bpmn_build.py --serve [folder] [port]` (127.0.0.1:8765) or VS Code
  "Live Preview". From `file://` the viewer shows the Mermaid fallback with a note. The
  `d2` CLI (`d2 LC-001.d2 out.svg`) is optional and never required.

## 2b. Mermaid fallback rules (same diagrams, for GitHub / file://)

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

- Every BPMN model step / gateway carries its number (`"n": "3"`); the steps table has one
  row per number, same order. Sub-steps `3a, 3b` are allowed.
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

- [ ] Every BP / LC / INT file has a header: status (as-is / as-documented / to-be), mapped-at commit, scope.
- [ ] Each BP has a BPMN model that follows §2 (right element per fact, labeled gateway branches, exceptions as boundary events, external systems as participants, ≤ ~25 nodes) and a current `.bpmn` (`bpm_check.py`).
- [ ] Each LC / INT has a D2 block (§2a) and a Mermaid fallback (§2b) with the same states / `T#` / message numbers (`bpm_check.py`).
- [ ] Every diagram number has a table row and vice versa (`bpm_check.py`).
- [ ] Every row cites a source or is marked `[Inference]`; inferred business rules have a CQ.
- [ ] Every decision has a named business rule (BR-NN) with its value and location.
- [ ] Exception paths are drawn: failure, cancel, timeout / expiry, retry, compensation (or "none found" stated).
- [ ] Every entity whose status changes in a BP has an LC map; every external call has an INT map.
- [ ] Gap table compares with PRD / SDD / UX where they exist; each gap is a CQ or an FR proposal.
- [ ] `index.md` lists every map, the landscape, and the process × module × FR matrix.
- [ ] Load-bearing facts carry C-IDs (3–7 per map) checked at the mapped commit.
- [ ] Explanations are readable by a non-developer.
- [ ] From doc: every flow, rule and open point of the source document is in a map, a BR or a CQ (§7); the source copy is unchanged.

## 7. From doc: reading a flow analysis written outside BMAD

| In the document | In the maps |
|---|---|
| A flow / branch ("Opening the day", "Sale") | One BP (a sub-process when over ~25 steps); the document's number kept in the name |
| A role / department column or lane | A lane; an outside system or party → a participant |
| A step | A typed task with `n`; the document's wording in the explanation |
| "Wait until step X of flow Y" | A message flow or intermediate catch event to BP-Y; the Steps row says which step |
| "Only when …" / "one of two steps" | An exclusive / inclusive gateway with labeled branches |
| Steps in any order, or in parallel | A parallel gateway, or an ad-hoc sub-process |
| A rule with its reference | BR-NN, the rule in plain words, the reference quoted verbatim |
| "Not stated yet", "?", "TBD", a question to the client | A CQ (Raise) + an **Open points** row; no step or rule guessed |
| "Done when …" | End event(s) and the **Outcomes** header line |
| An exception / incident rule ("stop the affected task") | A boundary event `X#` + an Exceptions row |
| A status that moves across flows (order, shift, stock item) | An LC map |
| A general rule that applies to every flow | One BR in `index.md` (**Rules for every process**), cited by each BP that relies on it |
| Time of day, shift, deadline | A timer event; the landscape in `index.md` follows the document's order |
| A groundwork flow (master data, access, opening a period, first stock) | A BP like the others; `bmad-journeys` uses it as the maker of Needs (setup journey) |

- **Header:** `Status | as-documented`, `Mapped at | commit <sha>` of the project, plus a
  `Source document | sources/<slug>/ (version / date)` row.
- **Source cell:** the project-root path of the copied file with an anchor
  (`bmad-output/sources/<slug>/06-sale.md#step-3`), then the document's own reference in
  quotes. JSON data: `file.json#<flow>/<step>`. A rendered HTML only: the heading text as anchor.
- **Quotes:** keep the document's terms; add a plain explanation beside them, never instead of them.
- **Code exists:** the Gap table compares the document with the code. A step with no code is
  `not built`; code with no step in the document is `undocumented`. Both are CQs or FR proposals.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). All methodology credit belongs to the BMAD Code Organization.

## 8. Project map (`map.html`)

`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/project_map.py" [--output DIR] [--config config.yaml]`
writes `{outputFolder}/map.html` (one file, opens from `file://`, no internet). It only reads; every
input is optional (`journeys.md`, `flow-catalog.md`, `system-setup.md`, `business-processes/`,
`evidence/tours/guide.html`, `ba-compare/ba-notes.json`).

- **Tier 1, overview:** the phases in order (Setup = the `setup` journeys, then one phase per
  flow-catalog group in the order the journeys use them; flows with no journey are listed in their
  group) and a role x journey grid (which role acts in which journey, with the step numbers).
- **Tier 2, per flow and journey:** BP / LC / INT chips (open the diagram in `bpmn-viewer.html` with
  it selected; the `.md` when there is no viewer), journey steps (each number opens
  `guide.html#<slug>/<n>` when the guide exists; a step's BP comes from the `BP-xxx` in its
  row or the comment line under it), Needs with S-id chips and their makers.
- **Tier 3:** links to every planning file.
- **Both directions:** S-id -> journeys and flows needing it; BP -> journeys and flows; journey -> flows.
- **Mismatches (top of the page):** flow / journey with no BP map, BP in no journey or flow, flow in no
  journey, Need with no maker or an S-id missing from `system-setup.md`, and the BA-vs-code note
  count per flow (a note may carry `flow` (F-id) or `bp`; else its `journey_step` is used).

Under `publish.brownfield: export` the map stays local like the rest of the output folder.

## 9. BA compare: notes and overlay

`ba-notes.json` (written by the AI, never by hand-editing the BA files):

```json
{
  "ba_root": "../ba-requirement/docs",
  "code_commit": "abc1234",
  "notes": [
    {
      "id": "BA-001",
      "file": "rules/refunds.md",
      "quote": "within 14 days of purchase",
      "kind": "differs-number",
      "severity": "high",
      "code": ["be/refund.go:42"],
      "what_code_does": "Accepts a return up to 30 days.",
      "why": {"evidence": "commit 9f2c: extended after complaints"},
      "searched": "git log -S 14, be/refund*, stories 3.x",
      "cq": "CQ-007",
      "journey_step": "J-02/1",
      "inference": false,
      "flow": "F-02"
    }
  ]
}
```

- `kind`: `missing` (BA has it, code does not: red), `extra` (code has it, BA does not: blue; empty
  `quote` allowed, it lands in the "code adds" list), `differs-rule`, `differs-number`,
  `differs-order`, `differs-role` (yellow), `matches` (green tick; use sparingly, for the rules that
  matter most).
- `severity`: `high` = money, compliance, permissions; `medium` = behavior; `low` = wording.
- `why`: `{"evidence": "<commit / story / D-ID / CQ / comment / issue + short text>"}` or
  `{"none": true}`. Without a recorded reason the page says "no recorded reason found". Never guess one.
- `searched`: where you looked when claiming `missing` (paths, `git log -S` terms). A `missing` note
  without it is not credible.
- `inference: true` when the conclusion comes from reading code, not from a test, a tour or a commit.
- `quote` must be copied exactly from the BA text. Matching ignores markdown marks, case, table pipes
  and whitespace, so a quote may cross a line or a table row. A quote that no longer matches is listed as
  "quote moved or changed" (the BA text was edited): re-read the passage, update the quote.
- Order of work: read one BA file, trace its rules in code, write that file's notes, next file.
  Group wording-only differences per section into one `low` note. Raise a CQ for each `high` difference.
- Run: `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/scripts/ba_overlay.py" [--output DIR] [--ba-root DIR] [--all-files]`
  writes `{outputFolder}/ba-compare/index.html`: the BA files rendered with highlighted sentences / table
  rows, notes in the margin, a severity and kind filter, a file list with counts, and the stale-quote list.
  `ba_root` (note file paths are relative to it) may be set in the JSON or with `--ba-root`;
  `--all-files` renders every `.md` under it, not only the noted ones.
- The `ba-compare/` folder follows the same publish rules as the other planning output.
