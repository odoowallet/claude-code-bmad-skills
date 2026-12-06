# {{INT_ID}} · {{INTEGRATION_NAME}}

| | |
|---|---|
| **Status** | {{as-is \| to-be}} |
| **Mapped at** | commit `{{COMMIT_SHA}}` · {{DATE}} |
| **Systems** | {{Our backend · Payment gateway (VNPay) · Webhook endpoint}} |
| **Used by** | {{BP-003 step 6 · BP-007}} |
| **Contract** | {{API docs URL / OpenAPI file / SDK version}} |

## Diagram

```mermaid
sequenceDiagram
  autonumber
  actor U as {{Customer}}
  participant API as {{Our backend}}
  participant PG as {{Payment gateway}}
  U->>API: {{Pay order}}
  API->>PG: {{Create payment (idempotency key = orderId)}}
  PG-->>API: {{redirect URL}}
  API-->>U: {{redirect}}
  alt {{success}}
    PG-)API: {{webhook PAID (signed)}}
    API->>API: {{mark order PAID}}
  else {{failure / timeout}}
    PG-)API: {{webhook FAILED}}
    API->>API: {{mark PAYMENT_FAILED}}
  end
  Note over API,PG: {{signature check, retries, timeouts}}
```

## Messages

| # | From → To | Message | Sync / async | Essentials | On failure | Source |
|---|-----------|---------|--------------|------------|------------|--------|
| 1 | {{Customer → Backend}} | {{Pay order}} | sync | {{orderId}} | {{…}} | `{{path:line}}` |

## Reliability

- **Idempotency:** {{key, where enforced}} · **Retries:** {{who retries, how many, backoff}}
- **Timeouts:** {{values}} · **Signature / auth:** {{how verified}}
- **Reconciliation:** {{job or manual process that fixes mismatches, or "none found" ⚠}}

## Claims

| C-ID | Claim | Status | Backing |
|------|-------|--------|---------|
| C-001 | {{…}} | checked | commit {{COMMIT_SHA}} — {{path}} |
