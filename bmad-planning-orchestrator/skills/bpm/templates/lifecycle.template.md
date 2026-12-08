# {{LC_ID}} · Lifecycle of {{ENTITY}}

| | |
|---|---|
| **Status** | {{as-is \| as-documented \| to-be}} |
| **Mapped at** | commit `{{COMMIT_SHA}}` · {{DATE}} |
| **Where the state lives** | {{e.g. orders.status (enum OrderStatus, src/order/order.entity.ts:12)}} |
| **Changed by** | {{BP-003 Approve order · BP-007 Refund · cron release-holds}} |

## Meaning of each state

| State (code) | Name | Meaning for the business |
|---|---|---|
| `{{NEW}}` | {{Mới}} | {{…}} |
| `{{PENDING_APPROVAL}}` | {{Chờ duyệt}} | {{…}} |

## Diagram

D2 is the main diagram (open `bpmn-viewer.html`); the Mermaid block below is the fallback that
GitHub and a plain `file://` page show. Keep both in step: same states, same T# labels.

```d2
direction: down
classes: {
  state: {style: {border-radius: 12; fill: "#eef4ff"; stroke: "#2f6fde"}}
  end: {shape: circle; width: 26; height: 26; label: ""; style.fill: "#1d2733"}
}
start: {class: end; style.fill: "#ffffff"; style.stroke: "#1d2733"}
NEW: "{{Mới}}" {class: state}
PENDING_APPROVAL: "{{Chờ duyệt}}" {class: state}
APPROVED: "{{Đã duyệt}}" {class: state}
CANCELLED: "{{Đã hủy}}" {class: state; style.fill: "#fdecec"; style.stroke: "#c0392b"}
done: {class: end}
start -> NEW
NEW -> PENDING_APPROVAL: "T1 submit [total > limit]"
NEW -> APPROVED: "T2 submit [total <= limit] / auto-approve"
PENDING_APPROVAL -> APPROVED: "T3 approve [role=manager]"
PENDING_APPROVAL -> CANCELLED: "T4 after 24h (cron)" {style.stroke-dash: 4}
APPROVED -> done
CANCELLED -> done
```

```mermaid
stateDiagram-v2
  state "{{Mới}}" as NEW
  state "{{Chờ duyệt}}" as PENDING_APPROVAL
  state "{{Đã duyệt}}" as APPROVED
  state "{{Đã hủy}}" as CANCELLED
  [*] --> NEW
  NEW --> PENDING_APPROVAL : T1 submit [total > limit]
  NEW --> APPROVED : T2 submit [total <= limit] / auto-approve
  PENDING_APPROVAL --> APPROVED : T3 approve [role=manager]
  PENDING_APPROVAL --> CANCELLED : T4 after 24h (cron)
  APPROVED --> [*]
  CANCELLED --> [*]
```

## Transitions

| T# | From → To | Event | Guard | Action | Who / what triggers | Source |
|----|-----------|-------|-------|--------|---------------------|--------|
| T1 | NEW → PENDING_APPROVAL | {{submit}} | {{total > limit (BR-01)}} | {{notify manager}} | {{Customer via BP-003 step 3}} | `{{path:line}}` |

## Notes

- ⚠ {{Transitions present in code but unreachable / missing in docs / states with no exit.}}
- Invalid transitions: {{what the code does if someone tries — reject, ignore, error}} (`{{path:line}}`)

## Claims

| C-ID | Claim | Status | Backing |
|------|-------|--------|---------|
| C-001 | {{…}} | checked | commit {{COMMIT_SHA}} — {{path}} |
