---
name: bmad-readiness-check
description: "SOLUTIONING GATE — validates cohesion across planning artifacts before any implementation begins. Cross-references PRD (or tech-spec), architecture document, and epics/stories for coverage consistency and missing pieces. Returns a verdict of PASS, CONCERNS, or FAIL with specifics. Does NOT touch code. Use when the user says: - \"check if we're ready to build\" / \"are we ready to implement?\" - \"validate planning\" / \"gate check\" / \"readiness check\" - \"run the solutioning gate\" / \"check implementation readiness\" - \"is the architecture complete?\" / \"do requirements match architecture?\" - \"sign off on planning\" / \"planning done, check it\" - \"validate PRD against architecture\" / \"cross-reference planning docs\" Intents supported: Validate (primary). Track-adaptive: works for Quick Flow (tech-spec + architecture), BMad Method (PRD + architecture + epics), and Enterprise (all of the above + DevOps plan and threat model)."
---

> **Antigravity:** this skill runs in a forked context in Claude Code. Here, run it inside a subagent (`invoke_subagent`; reviews go to `bmad-readiness-auditor`) and relay its verdict.

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/readiness-check/`; a relative path below means that folder.

# BMAD Readiness Check

**"Planning ends here."** This skill is the gate between Solutioning and
Implementation. It validates that the planning corpus is internally consistent
— requirements are covered by architecture, epics trace back to requirements,
and nothing critical is missing — before a single line of code is written.

The output is a `readiness-report.md` with a clear PASS / CONCERNS / FAIL
verdict and actionable specifics.

---

## Workflow

Use TodoWrite to track: Load Artifacts → Cross-Reference → Quality Checks →
Generate Report → Display Verdict.

---

### Step 1 — Locate Planning Artifacts

Run the bundled existence check:

```bash
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/readiness-check/scripts/readiness-check.sh" <output-folder>
```

The script checks for required artifact files and prints a PASS / CONCERNS /
FAIL pre-flight verdict. Read its output; it will also print artifact paths
for you to load in Step 2.

Default search root is `bmad-output/` (or the user-configured `outputFolder`).
If the user supplies a custom path, pass it as the argument.

---

### Step 2 — Load and Parse Artifacts

Read each artifact the script located:

**Requirements document** (PRD or tech-spec):
- Extract labelled Functional Requirements (FR-001, FR-002 …) or requirement
  bullets if not labelled.
- Extract Non-Functional Requirements (NFR-001 … or named sections:
  Performance, Security, Scalability, Reliability, Maintainability).
- Note epic count and high-level scope statements.

**Architecture document**:
- Extract system components and their responsibilities.
- Locate FR traceability matrix or explicit FR-to-component mappings.
- Locate NFR coverage sections.
- Note technology stack decisions and trade-off notes.

**Epics / stories** (if present):
- Count epics and stories.
- For each epic, identify which PRD requirement(s) it references.

Record a baseline:

```
Baseline
- FRs found: N
- NFRs found: N
- Epics found: N  (0 if Quick Flow)
- Stories found: N  (0 if not yet decomposed)
```

---

### Step 3 — Cross-Reference Checks

#### 3a. FR → Architecture Coverage
For each FR, search the architecture document for the FR identifier AND for
the subject matter of the requirement. Mark:
- **Covered** — FR explicitly addressed, component assigned.
- **Implied** — subject matter covered but not explicitly linked.
- **Missing** — no evidence of coverage.

#### 3b. NFR → Architecture Coverage
For each NFR category, check for a dedicated architecture section or explicit
strategy:
- Performance: caching, response-time targets, async patterns.
- Security: auth/authz model, encryption, secrets management.
- Scalability: horizontal/vertical strategy, load balancing.
- Reliability: failover, backup, uptime targets.
- Others as present.

Mark each: **Addressed** / **Partial** / **Missing**.

#### 3c. Epic → FR Traceability (BMad Method / Enterprise tracks)
For each epic, verify it references at least one FR or PRD section.
Flag orphan epics (no traceable requirement).

When stories exist, run the deterministic trace check and use its counts, not an estimate:
`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/trace_check.py" --output <output>`.
Each `uncovered` FR, `unknown-id` / `unknown-inv`, or `bad-source` citation is a **blocker**;
`no-epic`, `nfr-unplaced` and `inv-unbound` warnings are CONCERNS. Exit 2 (no PRD / tech-spec)
means nothing to trace: fall back to the reading above.

#### 3c-bis. Clarification Questions (CQ)
The script counts Open / Provisional CQs (`cq-log.md`) and stories whose
`## Clarifications (CQ)` still lists an Open item. Open CQ on a story = blocker
→ route to `bmad-cq`. Provisional CQs pass and are final (never ask to confirm
them). The only concern: Provisional + High reversal cost without an isolation note
in the story Dev Notes.

#### 3c-ter. Decisions, advisories, claims, and threats
- **D-IDs** (`resources/decision-traceability.md`): every strategic, `accepted` D-ID is cited
  in the artifacts its `Affects` names; no artifact contradicts an accepted D-ID (a
  contradiction is a blocker). `proposed` D-IDs that stories rely on → CONCERNS.
- **Advisories** (`advisory-log.md`): an open **pause**-tier R-record → CONCERNS (route to
  `bmad-advisory`). Open inline/silent R-records are informational.
- **Claims** (`resources/claims-table.md`): for each artifact with a `## Claims` table, run
  `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/claims-lint.sh" <file> --decay`; attack the table first.
  A stale `checked` claim, or an `assumed` claim a design decision rests on with no CQ or
  review trigger → CONCERNS.
- **Threat model** (`threat-model.md`, `bmad-threat-model`): Enterprise with none → FAIL;
  BMad Method with none while the PRD handles auth / personal data / payments → CONCERNS.
  A Critical/High threat with no security work item, no Avoid/Transfer response, and no
  user-accepted residual risk → FAIL; a work item no story cites → CONCERNS.
- **Cybersec** (`security/`, `bmad-cybersec`): a P0 SREC or P0 OBL with no SWI and no
  user-accepted risk → FAIL on Enterprise, CONCERNS elsewhere. A critical ABU no story
  carries → FAIL. Enterprise whose PRD names a regulation but has no `compliance-matrix.md`
  → CONCERNS. Run `cybersec_check.py` (via `scripts/py.sh`) and attach its output.
- **Risk**: stories scored critical (12–15) without a logged user approval → CONCERNS.
- **Journeys** (when `journeys.md` exists): run `skills/journeys/scripts/journeys_check.py`
  (via `scripts/py.sh`) and attach its output.
  - Exit 1: a critical journey has a step no story covers, or no story plans its E2E
    (`journey:<slug>`) → FAIL.
  - Exit 2: the same gap on an important journey, or a story points at a step that does not
    exist → CONCERNS.
  - A project with a UI and stories but no `journeys.md` → CONCERNS ("run bmad-journeys").
  - Journeys present, but neither `evidence.seed` in config.yaml nor a Demo & test data section
    in architecture → CONCERNS ("nobody can walk through the app without data").
- **Design sources**: `EXPERIENCE.md` / `ux-research.md` has a screen coverage table and a screen
  is still `missing` → CONCERNS (FAIL when a story builds that screen: "no source and no screen
  to build from"). A `DS-n` row whose link or file cannot be reached → CONCERNS.
- **UX board** (when `ux/board.json` exists): run `skills/ux/scripts/ux_board.py check` (via
  `scripts/py.sh`) and attach its output.
  - Exit 1 (a need nobody makes or made by a later stage, a missing screen / state, a contrast
    error, DESIGN.md and the board disagree, review FAIL) → FAIL.
  - Stories with a UI affected screen while the board review is missing, CONCERNS the user did
    not accept, or stale → CONCERNS ("the screens the stories copy were not reviewed").
  - A UI story whose screen is not on the board, or has no "looks like screen …" AC → CONCERNS.
  - A project with a UI and Full-depth stories but no board → CONCERNS ("run bmad-ux").
- **UI evidence**: a story whose scope or ACs touch a screen but has no `UI affected` line,
  or writes `none` → CONCERNS ("no screenshot evidence will be captured for it").
- **Security** (every track): a story with no `**Security:**` line → CONCERNS. A story marked
  `sensitive` without a security AC or without a `Security tests` line → FAIL. A story that
  touches auth / money / personal data / external input / upload / admin / public API (from
  its scope and ACs) but is marked `standard` → CONCERNS ("re-check the Security line").
- **Test policy** (`testing:` in `config.yaml`): project / SDD test rules found
  (`project-documentation.md` → Test requirements) but `testing.final_pr_requirements` empty
  → CONCERNS. A story whose Testing section has no Run policy line → CONCERNS.

#### 3d. Architecture Quality Spot-Checks
Verify the architecture document contains:
- [ ] Architectural pattern stated and justified
- [ ] Component responsibilities and interfaces defined
- [ ] Data model / entity relationships
- [ ] API design or service contracts
- [ ] Technology choices with rationale
- [ ] Trade-offs documented
- [ ] Assumptions and constraints listed

#### 3e. Existing-project protection (when `brownfield.enabled`)
The script runs `brownfield-check.sh`; a violation or config error = FAIL. It reads
story scope only, so also read the architecture, epics, and stories against
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/brownfield-guide.md`. Any of these = **FAIL**,
whatever the other scores:
- Legacy files or folders moved, renamed, merged, or restructured.
- Legacy documents converted or rewritten into BMAD shape.
- A legacy refactor, restructure, or stack change the user did not ask for.
- A shared surface changed (DB schema, API contract, event, config, dependency
  version) with no decided CQ.

---

### Step 4 — Compute Verdict

Apply these thresholds (adapted from BMAD Method v6 gate criteria, expressed
as PASS / CONCERNS / FAIL):

| Criterion | PASS | CONCERNS | FAIL |
|-----------|------|----------|------|
| FR coverage (covered + implied) | ≥ 90 % | 80–89 % | < 80 % |
| NFR coverage (addressed + partial) | ≥ 90 % | 80–89 % | < 80 % |
| Architecture quality checks | ≥ 80 % | 70–79 % | < 70 % |
| Blocker issues (critical gaps) | 0 | have mitigation | unmitigated |
| Epic traceability (if applicable) | all linked | ≥ 80 % linked | < 80 % |
| Clarification questions (`cq-log.md`) | 0 Open | Open CQs not yet on a story | Open CQ listed on a story |
| Existing-project protection (brownfield) | no violation, or disabled | — | any violation (3e) |
| Decisions / advisories / claims / threats (3c-ter) | clean | any CONCERNS item | contradiction of an accepted D-ID, Enterprise without threat model, unmitigated Critical/High threat |

**Accepted by the user:** a finding covered by a D-ID `Gate … accepted by …`
(`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/decision-flow.md` §4) is listed under "Accepted" with that D-ID.
It counts as CONCERNS with mitigation, never as FAIL, and is not asked about again. Stories held only by a
parked CQ stay out of the batch; they do not fail the gate.

**Overall verdict rule:**
- **PASS** — all criteria at PASS threshold, no blockers.
- **CONCERNS** — one or more criteria in CONCERNS band, blockers have
  mitigation plans. Proceed with caution; address concerns during story
  refinement.
- **FAIL** — any criterion below CONCERNS threshold, or any unmitigated
  blocker. Do not proceed to story creation until issues are resolved.

---

### Step 5 — Generate Report

Write the readiness report using the template:

```
${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/readiness-check/templates/readiness-report.template.md
```

Save to: `<outputFolder>/readiness-report-<project-slug>-<date>.md`

Use the Write tool. Fill all `{{placeholder}}` fields from your analysis.

---

### Step 6 — Display Verdict

Print a concise summary to the user:

```
Readiness Check Complete

Artifact Coverage
  FR coverage:          XX %
  NFR coverage:         XX %
  Architecture quality: XX %

Verdict: PASS | CONCERNS | FAIL

<One-sentence rationale>

Report saved: <file path>
```

Then give a concrete **Next Step** recommendation:
- **PASS** → Proceed to epic/story decomposition
  (`/bmad-epics-and-stories`).
- **CONCERNS** → Proceed with caution; list the open items the story author
  must carry forward as Dev Notes.
- **FAIL** → Fix what the documents can answer without asking; put the rest in ONE table with a
  recommendation each (decision-flow.md §2), including "accept and go on" when the user may. Then re-run readiness check after
  addressing them. Re-runs follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/validate-loop.md`
  (`audit_round.py --artifact readiness`; at most `audit.max_rounds`, default 2; a re-run
  checks the previous FAIL items and what the fixes changed).

---

## Scope Boundary

This skill validates **planning documents only**. It does not:
- Write application code.
- Run tests, linters, or build tools.
- Review pull requests or diffs.
- Execute coverage or velocity metrics.

When the verdict is PASS or CONCERNS, hand off to your dev tools via the
story files produced by the epic/story skill.

---

## Persona Note

This gate is traditionally owned by Winston (System Architect) in the BMAD
Method. The skill is a workflow, not a character, but Winston's voice —
thorough, systematic, quality-focused — should guide the tone of the report.

---

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Implements the spirit of `bmad-check-implementation-readiness`. All methodology credit belongs to the BMAD Code Organization.
