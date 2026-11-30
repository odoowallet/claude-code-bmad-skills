# {{LC_ID}} · Lifecycle of {{ENTITY}}

| | |
|---|---|
| **Status** | {{as-is \| to-be}} |
| **Mapped at** | commit `{{COMMIT_SHA}}` · {{DATE}} |
| **Where the state lives** | {{e.g. orders.status (enum OrderStatus, src/order/order.entity.ts:12)}} |
| **Changed by** | {{BP-003 Approve order · BP-007 Refund · cron release-holds}} |

## Meaning of each state

| State (code) | Name | Meaning for the business |
|---|---|---|
| `{{NEW}}` | {{Mới}} | {{…}} |
| `{{PENDING_APPROVAL}}` | {{Chờ duyệt}} | {{…}} |

## Diagram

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
