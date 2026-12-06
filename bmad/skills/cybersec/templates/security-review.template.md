# Security Review — {{PROJECT_NAME}}

**Version:** {{VERSION}} · **Date:** {{DATE}} · **Track:** {{TRACK}}
**Sources:** threat-model.md v{{TM_VERSION}} · architecture.md v{{ARCH_VERSION}} · prd.md v{{PRD_VERSION}}{{DEVOPS_SOURCE}}

> Planning document about the designed system. It is not a pen-test, scan or code audit. Every
> accepted recommendation becomes an SWI in `threat-model.md` §7, and the dev tool builds and
> tests it.

## 1. Scope and crown jewels

| Crown jewel | Why existential | Data class | Owning component |
|-------------|-----------------|------------|------------------|
| {{ASSET}} | {{IMPACT}} | {{CLASS}} | {{COMPONENT}} |

**Project ASVS level:** {{L1/L2/L3}} — {{RATIONALE}} ({{D-NNN}})
**Stories above the project level:** {{STORY_OR_FEATURE → L3, or none}}

## 2. Control baseline (8 domains)

| # | Domain | Planned control (requirement) | Status | Covers | ASVS 5.0 | Source |
|---|--------|-------------------------------|--------|--------|----------|--------|
| A | Authentication & identity | {{CONTROL}} | {{Planned/Partial/Missing/N/A — reason}} | {{THR-IDs}} | {{V6}} | {{[Source: …]}} |
| B | Authorization | | | | V8 | |
| C | Data protection | | | | V11, V12, V14 | |
| D | Input validation & output encoding | | | | V1, V2, V5 | |
| E | Logging, monitoring & errors | | | | V16 | |
| F | Network & communication | | | | V12 | |
| G | Application & API security | | | | V3, V4, V7, V15 | |
| H | Infrastructure, config & supply chain | | | | V13 | |

## 3. Cross-component pass

| Concern | Finding | New THR (via threat-model Update) |
|---------|---------|-----------------------------------|
| Trust-boundary transitions | {{FINDING or none found}} | {{THR-NNN or -}} |
| Transitive trust | | |
| Data aggregation | | |
| External integrations | | |
| Shared infrastructure | | |

## 4. Attack paths

```mermaid
flowchart LR
  E1["Entry: {{ENTRY}}"] --> S1["{{STEP}} (THR-NNN)"] --> J1["Crown jewel: {{ASSET}}"]
```

| Path | Chain | Breaker(s) | Gap → SREC |
|------|-------|------------|------------|
| AP-01 | {{ENTRY → … → JEWEL}} | {{SWI-NN / control}} | {{SREC-NN or -}} |

## 5. Lenses

### 5.1 Zero trust (NIST SP 800-207) — {{applied / N/A — reason}}
| Tenet | Current design | Meets / Partial / Gap | Next step |
|-------|----------------|-----------------------|-----------|
| 1 Resources | | | |
| 2 Secure all communication | | | |
| 3 Per-session access | | | |
| 4 Dynamic policy | | | |
| 5 Asset posture monitoring | | | |
| 6 Dynamic, enforced authn/authz | | | |
| 7 Collect and use telemetry | | | |

### 5.2 API (OWASP API Security Top 10 2023) — {{applied / N/A — reason}}
| Category | Design answer | Gap → SREC |
|----------|---------------|------------|
| API1 Broken Object Level Authorization | | |

### 5.3 AI / LLM (OWASP Top 10 for LLM Applications 2025) — {{applied / N/A — reason}}
| Category | Design answer | Gap → SREC |
|----------|---------------|------------|
| LLM01 Prompt Injection | | |

## 6. Operational readiness

### 6.1 Vulnerability-remediation SLA
| Priority | Rule | Fix within | Exception owner |
|----------|------|------------|-----------------|
| P1 | {{RULE}} | {{72 h}} | {{OWNER}} |

### 6.2 Incident severity tiers and notification clocks
| Tier | Example | Respond within | Escalate to | Regulatory / contractual clock |
|------|---------|----------------|-------------|--------------------------------|
| SEV1 | | | | |

### 6.3 Detectability per crown-jewel feature
| Feature | Events | Fields | Retention / integrity | Alert → runbook | Owning story |
|---------|--------|--------|-----------------------|-----------------|--------------|
| {{FEATURE}} | {{EVENTS}} | {{FIELDS}} | {{RETENTION}} | {{ALERT → RUNBOOK}} | {{STORY or SWI}} |

### 6.4 Cloud baseline — {{applied / N/A — reason}}
| Check | Planned control | devops-plan section |
|-------|-----------------|---------------------|

## 7. Recommendations

| SREC | Gap / threat | Options (trade-offs) | Choice | Type | Priority | Standard | Component | Hand-off |
|------|--------------|----------------------|--------|------|----------|----------|-----------|----------|
| SREC-01 | {{THR/AP/domain}} | {{1: … · 2: … · 3: …}} | {{CHOICE}} | {{Preventive/Detective/Corrective/Compensating}} | {{P0–P3}} | {{ASVS V8 / A01 / API1 / …}} | {{COMPONENT}} | {{SWI-NN / ADR-NN / devops §x / Rejected (D-NNN)}} |

## 8. Roadmap

| When | SREC / SWI | Wave hint |
|------|------------|-----------|
| Before first release (P0) | | foundation |
| Before GA (P1) | | with feature |
| Next quarter (P2) | | hardening |

## 9. Open questions

| CQ | Question | Affects |
|----|----------|---------|
| {{CQ-NNN}} | {{QUESTION}} | {{SREC/OBL/ABU IDs}} |

## 10. Change log

| Version | Date | Change | Decision |
|---------|------|--------|----------|
| {{VERSION}} | {{DATE}} | Initial review | {{D-NNN}} |
