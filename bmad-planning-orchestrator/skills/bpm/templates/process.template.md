# {{BP_ID}} · {{PROCESS_NAME}}

| | |
|---|---|
| **Status** | {{as-is \| to-be}} |
| **Mapped at** | commit `{{COMMIT_SHA}}` · {{DATE}} |
| **Trigger** | {{what starts it — e.g. customer clicks "Đặt hàng"}} |
| **Outcomes** | {{end states — e.g. order approved / rejected / cancelled}} |
| **Actors (lanes)** | {{Customer · System · Warehouse manager · Payment gateway}} |
| **Entities changed** | {{Order (see LC-001) · Stock}} |
| **Integrations** | {{Payment gateway (see INT-001)}} |
| **Related** | {{PRD:FR-021 · SDD specs/003-orders/spec.md · UX journey J-02}} |

## Purpose

{{2–3 sentences in plain language: what this process achieves for the business and who cares.}}

## Diagram

```mermaid
flowchart LR
  subgraph L_ACTOR1["{{Actor 1}}"]
    S1(["1. {{Trigger step}}"])
  end
  subgraph L_SYS["{{System}}"]
    S2["2. {{Step}}"]
    D1{"3. {{Decision question?}}"}
    S4["4. {{Step}}"]
  end
  subgraph L_ACTOR2["{{Actor 2}}"]
    S5["5. {{Step}}"]
  end
  S1 --> S2 --> D1
  D1 -- "{{No}}" --> S4
  D1 -- "{{Yes}}" --> S5
  S4 --> E1(["{{End: outcome}}"])
  S5 --> E1
  S2 -. "{{failure}}" .-> X1["X1. {{Exception handling}}"]
  classDef exc stroke-dasharray: 4 3
  class X1 exc
```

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

## Open points

- {{none | CQ-NNN — question}}

## Claims

| C-ID | Claim | Status | Backing |
|------|-------|--------|---------|
| C-001 | {{load-bearing fact}} | checked | commit {{COMMIT_SHA}} — {{path}} |
