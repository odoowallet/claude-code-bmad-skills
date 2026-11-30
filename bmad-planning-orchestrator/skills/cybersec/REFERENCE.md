# bmad:cybersec — Reference

Rubrics for the three intents. These are planning prompts about the designed system. None of
them is an instruction to test, scan or inspect a live system.

> **Versions move.** The lists below are as of late 2026: OWASP Top 10 2025, API Security
> Top 10 2023, Top 10 for LLM Applications 2025, ASVS 5.0, PCI DSS v4.0.1, and
> ISO/IEC 27001:2022. Before citing a requirement number in a deliverable, confirm the
> current edition with WebSearch. Cite chapter or category names, and never write
> requirement IDs from memory.

---

## 1. Control baseline — 8 domains

For each domain, record the planned control (as a requirement), its status (Planned / Partial
/ Missing / N/A — reason), the THR IDs it covers, and the ASVS chapter.

| # | Domain | Plan at least | ASVS 5.0 chapter(s) |
|---|--------|---------------|---------------------|
| A | Authentication & identity | credential policy, MFA scope, recovery flow, service-to-service identity, brute-force limits | V6 Authentication, V9 Self-contained Tokens, V10 OAuth and OIDC |
| B | Authorization | model (RBAC/ABAC/ReBAC), where it is enforced (server side, per object), tenant isolation, admin separation | V8 Authorization |
| C | Data protection | data classes, encryption at rest and in transit (named algorithms/versions), key ownership and rotation, retention and deletion, PII minimisation | V11 Cryptography, V12 Secure Communication, V14 Data Protection |
| D | Input validation & output encoding | validation location, allow-lists, parameterised queries, encoding per sink, file upload rules | V1 Encoding and Sanitization, V2 Validation and Business Logic, V5 File Handling |
| E | Logging, monitoring & error handling | security events, fields, no secrets/PII in logs, retention, alerts, safe error messages | V16 Security Logging and Error Handling |
| F | Network & communication | exposure (public / private), segmentation, egress control, mTLS, rate limits at the edge | V12 Secure Communication |
| G | Application & API security | session handling, CSRF/CORS, security headers, API schema enforcement, dependency policy | V3 Web Frontend Security, V4 API and Web Service, V7 Session Management, V15 Secure Coding and Architecture |
| H | Infrastructure, configuration & supply chain | hardened images, secrets store, IaC review gate, SBOM, signed builds, least-privilege CI | V13 Configuration |

**ASVS levels** (5.0): **L1** is the minimum for every application. **L2** is for
applications handling sensitive or personal data, which is most business systems. **L3** is
for critical systems such as high-value transactions, health or safety, and critical
infrastructure. The project level is a strategic decision. A story may raise its own level
(for example, a payment story at L3 in an L2 project), never lower it.

## 2. Cross-component pass

Run after the per-flow STRIDE in `threat-model.md`:
- **Trust-boundary transitions:** what does each side assume about the other? Is identity re-verified or only forwarded?
- **Transitive trust:** if A trusts B and B trusts C, what can a compromised C do to A? Look at shared service accounts, internal APIs without auth, and queue consumers trusting producers.
- **Data aggregation:** data that is harmless alone but sensitive combined, such as exports, analytics, search indexes, logs and caches.
- **External integrations:** webhook sender verification, replay windows, partner credential scope, failure modes when the partner is down or hostile.
- **Shared infrastructure:** shared database, cache, bucket or CI runner across tenants or environments.

A credible new threat becomes a THR through a `bmad:threat-model` Update. Record it here only as a pointer.

## 3. Attack paths (design-time)

1. List **crown jewels**: the 3–5 assets whose loss is existential.
2. List **entry points**: public endpoints, auth flows, file uploads, webhooks, admin panels, CI/CD, third-party SDKs, AI prompts.
3. For each jewel, draw the shortest plausible chain `entry → step → … → jewel` using THR IDs. Mermaid is encouraged.
4. For each chain, name the **breaker**: the control that stops it (SWI or planned control). Prefer two independent breakers for crown jewels. A chain with no breaker is a finding and becomes an SREC.

## 4. Lenses (apply only when relevant)

### Zero trust — NIST SP 800-207 tenets
1. All data sources and computing services are resources.
2. All communication is secured regardless of network location.
3. Access to each resource is granted per session.
4. Access is decided by dynamic policy: identity, application, asset state, behavioural and environmental attributes.
5. The integrity and security posture of all owned and associated assets is monitored and measured.
6. Authentication and authorization are dynamic and strictly enforced before access.
7. As much information as possible about assets, network and communications is collected and used to improve posture.

Per tenet, record the current design (Meets / Partial / Gap), the gap, and the target. The
target is a strategic decision. Zero trust is a direction, not a checkbox. Plan the next
step, not the end state.

### OWASP API Security Top 10 (2023)
API1 Broken Object Level Authorization · API2 Broken Authentication · API3 Broken Object
Property Level Authorization · API4 Unrestricted Resource Consumption · API5 Broken Function
Level Authorization · API6 Unrestricted Access to Sensitive Business Flows · API7 Server Side
Request Forgery · API8 Security Misconfiguration · API9 Improper Inventory Management ·
API10 Unsafe Consumption of APIs.

Design questions:
- Is object ownership checked on every ID in path, query or body?
- Are writable fields allow-listed, so there is no mass assignment?
- Are pagination, payload size and rate limits set?
- Is GraphQL depth or complexity limited and introspection off in production?
- Which business flows need anti-automation?
- Is there an API inventory with versions and deprecation?

### OWASP Top 10 for LLM Applications (2025)
LLM01 Prompt Injection · LLM02 Sensitive Information Disclosure · LLM03 Supply Chain ·
LLM04 Data and Model Poisoning · LLM05 Improper Output Handling · LLM06 Excessive Agency ·
LLM07 System Prompt Leakage · LLM08 Vector and Embedding Weaknesses · LLM09 Misinformation ·
LLM10 Unbounded Consumption.

Design questions:
- Is untrusted content (documents, web pages, tool results) separated from instructions?
- Is model output treated as untrusted input before it reaches SQL, a shell, HTML or a tool call?
- Which tools can an agent call, with whose permissions, and which actions need human approval?
- Are secrets kept out of prompts and system prompts?
- Do retrieval indexes enforce the caller's authorization?
- Are there per-user token and cost limits?
- What does the UI say about answer reliability?

### OWASP Top 10 (2025) — category map for findings and abuse cases
A01 Broken Access Control · A02 Security Misconfiguration · A03 Software Supply Chain
Failures · A04 Cryptographic Failures · A05 Injection · A06 Insecure Design · A07
Authentication Failures · A08 Software or Data Integrity Failures · A09 Security Logging and
Alerting Failures · A10 Mishandling of Exceptional Conditions.

## 5. Recommendation record (SREC-NN)

| Field | Rule |
|-------|------|
| Gap / threat | cite THR, chain or domain row |
| Options | 2–3, each with trade-offs (security, cost, complexity, UX) |
| Choice | the user decides P0/P1; tactical P2/P3 may be proposed and labelled |
| Control type | Preventive / Detective / Corrective / Compensating |
| Priority | P0 before first release · P1 before GA · P2 next quarter · P3 backlog |
| Standard | ASVS chapter, OWASP category, SP 800-207 tenet, or framework control |
| Component | owning architecture component |
| Hand-off | `SWI-NN` (threat-model.md §7) · ADR · devops-plan section · Rejected (D-NNN) |

**Specific, not generic:** "use encryption", "secure the API", "follow best practices",
"harden the server" and "implement proper validation" are rejected. Name the mechanism,
parameter, location and owner. For example: "Argon2id (m=64 MiB, t=3) in auth-service;
lockout after 10 failures per account per 15 min; MFA mandatory for the admin role."

## 6. Operational readiness

These are requirements for the system and its operators. They go to `bmad:devops` (Update) and to NFRs.

### Vulnerability-remediation SLA (policy, planned now, operated later)
| Priority | Rule (any match) | Fix within |
|----------|------------------|------------|
| P1 | in CISA KEV and internet-facing · or CVSS ≥ 9.0 and EPSS ≥ 0.5 on a Tier-1 asset | 72 h (24 h if actively exploited against you) |
| P2 | CVSS ≥ 7.0 · or KEV on an internal asset | 14 days |
| P3 | CVSS 4.0–6.9 | 30 days |
| P4 | CVSS < 4.0 | 90 days |

Asset tiers: Tier 1 is internet-facing or holds crown jewels; Tier 2 is internal with
sensitive data; Tier 3 is internal; Tier 4 is dev or test. **Exceptions** need a compensating
control, a named risk owner (the user or their delegate), an expiry date and a review
cadence. Escalation on SLA breach is at day 1, 7 and 14. Stories plan the enabling pieces
(SBOM, dependency-update automation, image rebuild pipeline). The dev or ops tooling runs them.

### Incident severity tiers and notification clocks
| Tier | Example | Respond within | Escalate to |
|------|---------|----------------|-------------|
| SEV1 Critical | confirmed breach of crown jewels, ransomware, full outage | 15 min | exec + legal; regulators per clock below |
| SEV2 High | contained breach, partial outage, compromised admin account | 1 h | security lead + product owner |
| SEV3 Medium | blocked attack with impact, single-tenant issue | 4 h | on-call |
| SEV4 Low | policy violation, failed attempt | 24 h | ticket |

Regulatory clocks to record (verify the current rule):
- GDPR: supervisory authority within 72 h of awareness.
- NIS2: early warning 24 h, notification 72 h, final report 1 month.
- Vietnam personal-data law: notification within 72 h.
- HIPAA: individuals within 60 days.
- Contractual customer SLAs.

The playbook itself (NIST SP 800-61 phases: prepare, detect and analyse, contain, eradicate,
recover, post-incident) is a document work item. Running it is operations.

### Detectability per feature
For each feature that touches a crown jewel, record:
- **Events:** authentication success and failure, MFA change, privilege change, access denied, admin action, bulk export, configuration or key change.
- **Fields:** actor, action, object, time (UTC), source, outcome, correlation ID. Never secrets or raw PII.
- **Retention and integrity:** for example, write-once storage in a separate account.
- **Alert rule and runbook name.**

Each becomes acceptance criteria on the owning story.

### Cloud baseline (when devops-plan targets a cloud)
- Root or owner account has MFA and no access keys; break-glass access is documented.
- Workloads use workload identity, not static keys. No wildcard admin policies; permission boundaries are reviewed.
- Encryption at rest uses KMS-managed keys. Key admins are separate from data users. Rotation is defined.
- TLS 1.2 is the minimum (prefer 1.3). Storage is private by default, with public access blocked at account level.
- Audit logs go to a separate, immutable account or project.
- Images follow a hardened baseline (CIS Benchmarks), the network is segmented, and egress is restricted.
- Backups have a planned restore test and recovery objectives (RPO/RTO) per tier.

## 7. Abuse-case catalog (ABU-NN)

Each case needs:
- scenario and preconditions;
- the expected safe behavior, as a testable AC;
- an OWASP 2025 or API category, and the ASVS chapter;
- the owning story or feature;
- a planned test level: unit, integration or e2e.

| Category | Scenarios to consider |
|----------|----------------------|
| Authentication | credential stuffing, MFA bypass via recovery flow, token reuse after logout, password-reset token leakage or reuse, enumeration through error messages or timing |
| Authorization | IDOR / BOLA (change the ID), cross-tenant access, role escalation through profile update, admin function via direct URL, mass assignment of `role`/`price`/`owner` |
| Input | injection per sink (SQL, NoSQL, OS, template, LDAP), XSS per output context, SSRF via URL fields or webhooks, path traversal in file names |
| Session | fixation, missing rotation on privilege change, concurrent sessions policy, CSRF on state-changing requests |
| Business logic | skip a step (jump to the last URL), replay or double-submit, race and TOCTOU (double spend, over-redemption), coupon stacking, self-referral, trial churning, zero/negative/overflow quantity or amount, currency or rounding abuse, order-state change after payment |
| Files | oversized or zip-bomb upload, content-type spoofing, executable upload served back, metadata leakage |
| API | unbounded page size, batch or GraphQL alias amplification, missing rate limit on OTP/login/export, stale API versions still live |
| AI / LLM | indirect prompt injection through documents or web content, tool call with the user's privileges beyond intent, data exfiltration through model output (links, images), system-prompt extraction, cost exhaustion |
| Exceptional conditions | fail-open on dependency timeout, verbose errors with stack or secrets, partial writes left on error, retry storms |

Business-critical cases (money, auth, tenant isolation) mark the owning story
`**Risk:** critical`. Under the default test policy (`own_tests_at_merge: [wave-1, critical]`),
its security tests run at merge time, not only on the final PR.

## 8. Compliance — gap scoring and evidence

**Gap type:**
- Covered: cite SWI, NFR or ADR.
- Missing.
- Insufficient: a control exists but does not meet the obligation.
- Outdated: designed for an older version of the framework.

**Priority = Risk impact × Audit impact**

| Risk \ Audit | High | Medium | Low |
|--------------|------|--------|-----|
| **High** | P0 | P1 | P2 |
| **Medium** | P1 | P2 | P3 |
| **Low** | P2 | P3 | P4 |

Remediation complexity breaks ties within a priority. Do the cheaper fix first.

**Evidence by design:** for every obligation, name the artifact the system must produce, and
the story that builds it. Examples:
- an access-review export;
- an audit-log query;
- a retention job report;
- an encryption configuration record;
- a change-approval trail in CI;
- a data-subject request log.

Collecting evidence for an audit is operations and is out of scope.

**Framework anchors** (confirm the edition with the user):

| Framework | Structure to map against |
|-----------|--------------------------|
| SOC 2 (2017 TSC) | CC1–CC9 common criteria; A1 availability; C1 confidentiality; PI1 processing integrity; P1–P8 privacy |
| ISO/IEC 27001:2022 | Annex A, 93 controls in 4 themes: 5 Organizational, 6 People, 7 Physical, 8 Technological. Software plans mostly touch 5.x and 8.x |
| PCI DSS v4.0.1 | 12 requirements. For software, mostly 3 (stored account data), 4 (transmission), 6 (secure systems and software), 7–8 (access, identification), 10 (logging) |
| HIPAA Security Rule | administrative, physical, technical safeguards. Technical: access control, audit controls, integrity, person/entity authentication, transmission security |
| GDPR | Art. 5 principles, Art. 25 by design and by default, Art. 30 records, Art. 32 security, Art. 33–34 breach notification, Art. 35 DPIA, Art. 15–22 data-subject rights |
| NIS2 | Art. 21 risk-management measures, Art. 23 reporting |
| EU Cyber Resilience Act | secure by default, vulnerability handling, SBOM, security updates (phased application) |
| Vietnam personal data protection | personal data law and implementing decree: consent, data-subject rights, impact assessment, cross-border transfer dossier, 72 h breach notification |

Policies, training, vendor contracts, physical security and HR controls are **non-software**.
List them for the user and never turn them into stories.

## 9. Validate checklist

- [ ] `threat-model.md` exists. No THR, DF or SWI ID is renumbered. New threats went through a threat-model Update.
- [ ] Project ASVS level is recorded with a D-ID. Every one of the 8 domains has a status, and N/A carries a reason.
- [ ] The cross-component pass covers transitive trust and data aggregation, or records "none found".
- [ ] Every crown jewel has at least one attack path with a named breaker. Chains without a breaker have an SREC.
- [ ] Every SREC has options, a choice, a control type, a priority, a standard, a component, and a hand-off (SWI, ADR, devops section, or "Rejected (D-NNN)").
- [ ] No SREC or SWI uses generic wording (`cybersec_check.py`).
- [ ] P0/P1 SRECs are either SWIs or user-accepted risks with a review trigger.
- [ ] Every OBL has a framework edition, a control reference, a gap type, Risk × Audit priority, evidence, and an owning story or "non-software".
- [ ] Every ABU has a testable expected behavior, an OWASP category, an ASVS chapter, an owner and a test level. Critical ABUs mark the story Risk: critical.
- [ ] Operational readiness has a vulnerability SLA, severity tiers with notification clocks, and detectability for crown-jewel features, or records N/A with a reason.
- [ ] Nothing in the files tells anyone to run a scanner, pen-test, or touch a live environment.
