# {{BP_ID}} · {{PROCESS_NAME}}

| | |
|---|---|
| **Status** | {{as-is \| as-documented \| to-be}} |
| **Mapped at** | commit `{{COMMIT_SHA}}` · {{DATE}} |
| **Trigger** | {{what starts it — e.g. customer clicks "Đặt hàng"}} |
| **Outcomes** | {{end states — e.g. order approved / rejected / cancelled}} |
| **Actors (lanes)** | {{Customer · System · Warehouse manager · Payment gateway}} |
| **Entities changed** | {{Order (see LC-001) · Stock}} |
| **Integrations** | {{Payment gateway (see INT-001)}} |
| **Related** | {{PRD:FR-021 · SDD specs/003-orders/spec.md · UX journey J-02}} |

## Purpose

{{2–3 sentences in plain language: what this process achieves for the business and who cares.}}

## Diagram (BPMN 2.0)

- **Open:** [{{BP_ID}}-{{slug}}.bpmn]({{BP_ID}}-{{slug}}.bpmn) in Camunda Modeler, the VS Code
  "BPMN Editor" extension or demo.bpmn.io — or open [bpmn-viewer.html](bpmn-viewer.html) in a
  browser (all processes; click a step to see its explanation and source).
- **Generated** from the *BPMN model* section at the end of this file by `bpmn_build.py`.
  Edit the model, never the `.bpmn` file; step numbers match the Steps table.

## Steps

| # | Step | What happens (plain language) | Rule / data | Source |
|---|------|-------------------------------|-------------|--------|
| 1 | {{Trigger step}} | {{…}} | {{…}} | `{{path:line}}` |
| 2 | {{Step}} | {{…}} | {{field that changes}} | `{{path:line}}` |
| 3 | {{Decision}} | {{…}} | BR-01 | `{{path:line}}` |
| 4 | {{Step}} | {{…}} | {{…}} | `{{path:line}}` |
| 5 | {{Step}} | {{…}} | {{…}} | {{[Inference] — why}} |

## Business rules

- **BR-01** — {{rule with exact value}} ({{where it lives: path:line / config key / DB table}}) {{[C-001]}}

## Exceptions

| # | When | What the system does | Source |
|---|------|----------------------|--------|
| X1 | {{failure / cancel / timeout / retry}} | {{…}} | `{{path:line}}` |

## Gaps (as documented vs as built)

| Topic | Documented ({{PRD / SDD / UX}}) | Built (code) | Action |
|---|---|---|---|
| {{threshold}} | {{PRD:FR-021 says 5,000,000}} | {{code uses 10,000,000}} | {{CQ-013}} |

## Code findings

<!-- Only when something looked wrong or a step could not be traced ([Broken: …] in Source; then the
     Status is "as-is (partial)"). Record only, never fix. -->

| # | What looks wrong | Where | Confidence | Effect on the flow |
|---|---|---|---|---|

## Open points

- {{none | CQ-NNN — question}}

## Claims

| C-ID | Claim | Status | Backing |
|------|-------|--------|---------|
| C-001 | {{load-bearing fact}} | checked | commit {{COMMIT_SHA}} — {{path}} |

## BPMN model

<!-- Source of the .bpmn diagram. Types: start · end · task (task: user|service|script|send|
receive|manual|rule|none) · call · xor · and · or · eventgw · catch · throw · boundary.
Events: none · message · timer · error · signal · escalation · conditional · terminate.
Gateway branches carry their condition as the 3rd item of a flow. -->

```json
{
  "id": "{{BP_ID}}",
  "name": "{{PROCESS_NAME}}",
  "lanes": [
    {"id": "L_ACTOR1", "name": "{{Actor 1}}"},
    {"id": "L_SYS", "name": "{{System}}"},
    {"id": "L_ACTOR2", "name": "{{Actor 2}}"}
  ],
  "participants": [
    {"id": "P_EXT", "name": "{{External system}}"}
  ],
  "nodes": [
    {"id": "S1", "n": "1", "type": "start", "event": "none", "lane": "L_ACTOR1", "name": "{{Trigger step}}"},
    {"id": "S2", "n": "2", "type": "task", "task": "service", "lane": "L_SYS", "name": "{{Step}}"},
    {"id": "D1", "n": "3", "type": "xor", "lane": "L_SYS", "name": "{{Decision question?}}"},
    {"id": "S4", "n": "4", "type": "task", "task": "service", "lane": "L_SYS", "name": "{{Step}}"},
    {"id": "S5", "n": "5", "type": "task", "task": "user", "lane": "L_ACTOR2", "name": "{{Step}}"},
    {"id": "X1", "type": "boundary", "attachedTo": "S2", "event": "error", "name": "{{failure}}"},
    {"id": "E1", "type": "end", "event": "none", "lane": "L_SYS", "name": "{{End: outcome}}"},
    {"id": "E2", "type": "end", "event": "error", "lane": "L_SYS", "name": "{{End: failed}}"}
  ],
  "flows": [
    ["S1", "S2"], ["S2", "D1"],
    ["D1", "S4", "{{No}}"], ["D1", "S5", "{{Yes}}"],
    ["S4", "E1"], ["S5", "E1"],
    ["X1", "E2"]
  ],
  "messages": [
    ["S2", "P_EXT", "{{request}}"]
  ]
}
```
