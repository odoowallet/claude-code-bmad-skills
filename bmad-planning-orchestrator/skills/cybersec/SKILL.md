---
name: cybersec
description: |
  Cybersecurity PLANNING for the Solutioning phase, after bmad:threat-model:
  - security-review.md:
    - security control baseline in 8 domains with an ASVS level;
    - cross-component threat pass (transitive trust, data aggregation);
    - design-time attack paths to the crown jewels;
    - lenses: zero-trust (NIST SP 800-207), OWASP API Top 10 and OWASP LLM Top 10;
    - operational-readiness requirements: vulnerability SLA, incident severity tiers,
      detectability, cloud baseline;
    - specific recommendations (SREC-NN).
  - compliance-matrix.md: obligations, gaps scored P0–P4, the evidence each story must produce.
  - abuse-cases.md: ABU-NN cases that become acceptance criteria and planned security tests.
  Every accepted control becomes an SWI in threat-model.md, which stories then pick up.
  Use when the user says "cybersec", "/cybersec", "security review", "security architecture review", "security baseline", "security controls", "zero trust", "OWASP", "ASVS", "API security", "LLM security", "AI security", "prompt injection", "abuse cases", "misuse cases", "security test plan", "compliance", "SOC 2", "ISO 27001", "PCI DSS", "HIPAA", "GDPR", "NIS2", "audit readiness", "incident response plan", "vulnerability SLA", "rà soát bảo mật", "kiểm soát bảo mật", "tuân thủ", "kịch bản lạm dụng", "kế hoạch kiểm thử bảo mật".
  Intents: Review, Compliance, Abuse, Validate.
  PLANS only - never pen-tests, scans, runs security tools, audits code, or operates a SOC.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, WebSearch, WebFetch, TodoWrite
effort: medium
---

# BMAD Cybersec (Security Planning)

**Track phase:** Solutioning, after `bmad:threat-model` and before `bmad:epics-and-stories`.
Re-entered whenever the architecture, the PRD, or the compliance scope changes.

**Function:** `bmad:threat-model` asks what can go wrong at each boundary. This skill asks
whether the planned controls are complete, specific, standard-aligned, compliant and
operable. Whatever is missing goes back as planned work. All security work still flows
through ONE list, the SWI table in `threat-model.md`, so parallel dev agents build the same
controls.

| Track | Use |
|-------|-----|
| **Enterprise** | Review: recommended. Compliance: required when the PRD names a regulation, certification or customer audit. Abuse: recommended. |
| **BMad Method** | Abuse cases are recommended for auth, money, PII or multi-tenant features. The rest is optional. |
| **Quick Flow** | Abuse cases only, for the feature in the tech spec. |

## Scope Law (PLAN, never execute)

This skill writes planning documents about the **designed** system. It does not:
- pen-test, scan (SAST, DAST, SCA, cloud or network), run exploits, or run any security tool;
- review a live environment, console or configuration;
- audit application code, triage real incidents, or collect audit evidence;
- write security code, policies-as-code, IaC or configuration;
- hold secret values.

If tempted to "check whether it is vulnerable", STOP. Write the abuse case or the control as
a requirement and hand it off. Security **tests are planned** (in abuse cases and story
Testing sections) and the dev tool runs them under the project test policy.

## Inputs

1. `threat-model.md` (required on BMad and Enterprise). If it is missing, route to `bmad:threat-model` first. Reuse its THR, DF and SWI IDs and never renumber them.
2. `architecture.md` (Quick Flow: `tech-spec.md`), plus `prd.md` (security, privacy, compliance and availability NFRs).
3. `devops-plan.md` if present, for environments, CI/CD trust, secrets and cloud.
4. `business-processes/` if present: BP and INT maps show where business abuse is possible.
5. `project-context.md`, `decision-log.md`, `cq-log.md`.

Output folder: `<output>/security/` (honor the configured output folder). Write prose in the
user's language and keep IDs as they are.

## Intents

Ask which applies if it is ambiguous. Running all three is normal on Enterprise.

### Review → `security/security-review.md`
Use TodoWrite with these steps. Rubrics are in REFERENCE.md.
1. **Scope and crown jewels:** which assets would end the business if lost, and the project ASVS level (L1, L2 or L3) from data sensitivity. The level is a strategic decision, so the user decides.
2. **Control baseline:** for each of the 8 domains, list the planned control or a gap, with its status (Planned, Partial, Missing or N/A — reason), the THR IDs it covers, and its ASVS 5.0 chapter.
3. **Cross-component pass:** trust-boundary transitions, transitive trust, data aggregation, external integrations, shared infrastructure. A new threat becomes a THR via a `bmad:threat-model` Update.
4. **Attack paths:** design-time chains from an entry point to a crown jewel, with the control that breaks each chain. A chain with no breaker is a finding.
5. **Lenses:** only the ones that apply. Zero trust (the 7 tenets of SP 800-207), API (OWASP API Security Top 10 2023), and AI/LLM (OWASP Top 10 for LLM Applications 2025), used when the product calls or exposes a model or an agent.
6. **Operational readiness:** the vulnerability-remediation SLA and exception policy, incident severity tiers with notification clocks, and the detectability requirements per feature: which events must be logged and alerted, and which runbooks must exist. Add a cloud baseline when `devops-plan.md` targets a cloud.
7. **Recommendations `SREC-NN`:** gap, 2–3 options with trade-offs, the choice, control type, priority P0–P3, standards reference, and the owning component. Each must be specific: "TLS 1.3 + mTLS between services, certs rotated every 90 days", not "use encryption". `cybersec_check.py` flags generic wording.
8. **Hand-off:** every accepted SREC becomes an SWI appended to `threat-model.md` §7 (next free number, `[Source: security/security-review.md#SREC-NN]`). An SREC that changes the design goes to `bmad:architecture` (Update) with an ADR. Operational items go to `bmad:devops` (Update).

### Compliance → `security/compliance-matrix.md`
1. Confirm the frameworks and their exact versions with the user, since only they know which audits apply. Check the current version with WebSearch when it is unsure.
2. Extract the obligations relevant to the planned system as `OBL-NN`: framework, control reference, and the requirement in plain words.
3. Gap per obligation: Covered (cite SWI, NFR or ADR), Missing, Insufficient, or Outdated. Priority P0–P4 comes from Risk impact × Audit impact (REFERENCE.md).
4. **Evidence by design:** for each obligation, the evidence the system must produce (an audit log event, a report, a retention setting, an access review export) and the story that will build it.
5. A Missing or Insufficient obligation becomes an SWI, or an NFR via `bmad:prd` (Update). Out-of-system obligations (policies, training, vendor contracts) are listed as **non-software** and handed to the user, never turned into stories.

### Abuse → `security/abuse-cases.md`
1. Per feature, or per BP or INT map, write `ABU-NN` misuse scenarios from the catalog in REFERENCE.md: authentication, authorization (IDOR / BOLA), input, session, business logic (skipped steps, races, double spend, coupon or referral abuse, negative or overflow values), file handling, API, and AI/LLM.
2. Each one gets the expected safe behavior, written as a testable acceptance criterion, an OWASP mapping, the ASVS chapter, the owning story or feature, and a planned test level (unit, integration or e2e).
3. `bmad:epics-and-stories` copies each ABU into the owning story: the AC into Acceptance Criteria, and the case into Testing as a planned security test. The dev tool runs it. Business-critical ABU (money, auth, tenant isolation) mark the story `Risk: critical`, so the test policy runs its own tests at merge.

### Validate
Use the checklist in REFERENCE.md. Every SREC is specific, has a standards reference, and has an SWI or a recorded rejection. Every OBL has a gap status, a priority, and evidence with an owning story. Every ABU has a testable AC and an owner. Then run:
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/cybersec/scripts/cybersec_check.py"`
(it reads the files only and is advisory).

## Decisions → decision-log.md

The ASVS level, the zero-trust target, a rejected P0/P1 recommendation, an accepted compliance
gap, and the vulnerability SLA are **strategic**: the user decides. Append each with
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/update-status.sh" decision` (format
`### D-NNN · date — title`, Affects: `SREC-NN`, `OBL-NN`, `SWI-NN`, `THR-NNN`). Accepting a
residual risk follows the `bmad:threat-model` rule: the user only, with a review trigger.

## Open questions → CQ

Unknown regulation scope, data residency, retention period, customer audit terms, or two or
more materially different control options? Do **not** guess. Raise a CQ with `bmad:cq` and
cite `[Source: cq-log.md#CQ-NNN (provisional)]`.

## Handoff

Next is `bmad:epics-and-stories`:
- SWI become stories or acceptance criteria, as before.
- ABU become ACs and planned security tests.
- OBL evidence becomes Dev Notes on the owning story.

Then `bmad:readiness-check`. On Enterprise it also fails when a P0 SREC or P0 OBL has no SWI
and no user-accepted risk, or when a critical ABU has no owning story.

## Validate runs on a stronger model

The planning session runs on sonnet. **Validate** (and any "review / check this
artifact" request) is delegated to the `readiness-auditor` subagent, which runs on opus
in its own context: spawn it with domain `artifact`, the artifact path(s), this skill's
`SKILL.md` (and `REFERENCE.md` if it holds the checklist) as the checklist source, and a
report path `{outputFolder}/audit/validate-<artifact>-<date>.md`. Present its verdict and
findings; apply fixes only after the user agrees. Do not validate inline on the session
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 3), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

If `brownfield.enabled` is `true` in `config.yaml`, read and follow
`${CLAUDE_PLUGIN_ROOT}/resources/brownfield-guide.md` before writing. Review the existing
system as-is (read-only) plus the planned change. A control that changes a legacy path is a
Legacy Touchpoint backed by a decided CQ. With `brownfield.publish: export`, the security
review, compliance matrix and abuse cases are exported to `<export_docs_dir>/security/` with
the threat model.

## Reference

- [REFERENCE.md](REFERENCE.md): 8 control domains, cross-component and attack-path prompts, zero-trust tenets, OWASP Top 10 (2025) / API (2023) / LLM (2025) lists, ASVS 5.0 chapters, abuse-case catalog, compliance gap scoring, operational-readiness rubrics, validate checklist
- [templates/security-review.template.md](templates/security-review.template.md) · [templates/compliance-matrix.template.md](templates/compliance-matrix.template.md) · [templates/abuse-cases.template.md](templates/abuse-cases.template.md)
- `bmad:threat-model` · `bmad:architecture` · `bmad:devops` · `bmad:cq` · `bmad:epics-and-stories` · `bmad:readiness-check`

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin; adapts planning-relevant ideas (control domains, cross-component analysis, zero-trust lens, abuse cases, compliance gap scoring, operational-readiness rubrics) from the community **BMAD-CYBERSEC** project by BlackUnicorn Security (MIT). All methodology credit belongs to the BMAD Code Organization.
