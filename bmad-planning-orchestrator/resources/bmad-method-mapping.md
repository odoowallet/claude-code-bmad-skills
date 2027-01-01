# BMAD Method Mapping — Plugin Skills to Upstream BMAD Counterparts

**For the BMAD Planning & Orchestrator plugin**  
Upstream BMAD Method v6.12 + selected v7.2 ideas | BMAD Code Organization (https://github.com/bmad-code-org/BMAD-METHOD)

---

## About This Document

This file maps every skill in the BMAD Planning & Orchestrator plugin to its upstream counterpart in the BMAD Method (v6.12 and the v7 rebuild) implementation by the **BMAD Code Organization**. The plugin is a Claude Code harness that implements the spirit of that method — adapting it for AI-agent planning workflows, scale-adaptive tracks, and parallel dev handoff. All methodology credit belongs to the BMAD Code Organization.

**Upstream version tracked:** v6.12 (the last v6 line), with selected ideas from v7.2 — see "Upstream v7" below. Names in the table are the current upstream ones (v7.2.1, December 2026), with the v6 name they replaced.

---

## Skill-to-Upstream Mapping

| Plugin skill (namespace: `bmad:`) | Upstream BMAD counterpart | Phase / Role | Notes |
|----------------------------------------------------------|--------------------------|--------------|-------|
| `bmad:init` | `bmad` setup (v7; `bmad-init` removed upstream in v6.3) | Cross-phase scaffolder | Workspace initialization, track selection (Quick Flow / BMad Method / Enterprise), `config.yaml`, `decision-log.md`, `project-context.md` |
| `bmad:help` | `bmad`, the Chief of Staff (v7; was `bmad-help`) | Cross-phase router | Orchestration spine; detects planning state from artifacts present; routes to next skill; replaces a heavyweight orchestrator persona |
| `bmad:spec` | Sofia `bmad-agent-po` (v7; was `bmad-spec`) | Pre-planning kernel | Five-field distiller (Problem, Capabilities, Constraints, Non-Goals, Success Metrics); accepts any messy input; feeds PRD or tech-spec |
| `bmad:prfaq` | Mary `bmad-agent-analyst`, `prfaq` template (v7; was `bmad-prfaq`) | Pre-planning / Analysis | Amazon Working-Backwards press release + internal and external FAQs; stress-tests concept before PRD |
| `bmad:product-brief` | Mary `bmad-agent-analyst`, `brief` template (v7; was `bmad-product-brief`) | Phase 1: Analysis | Guided discovery conversation; produces `product-brief.md`; persona Mary (Business Analyst) |
| `bmad:planning-research` | `bmad-deep-recon` (v6.11+; was the market / domain / technical research trio) | Phase 1: Analysis | Live web research (market, competitive, technical, domain); cited `research-report.md` |
| `bmad:brainstorm` | `bmad-brainstorming` | Phase 1: Analysis | Structured ideation (SCAMPER, SWOT, 5 Whys, Six Thinking Hats, etc.); `brainstorming-report.md` |
| `bmad:document-project` | `bmad-project-context` (v6.11+; was `bmad-document-project`) | Phase 1: Analysis (brownfield) | READ-ONLY codebase scan; produces `project-documentation.md` as brownfield planning ground truth, including existing spec / plan / task conventions (brownfield zone rules are an extension of this plugin) |
| `bmad:prd` | John `bmad-agent-pm`, `prd` / `prd-epic` templates (v7; was `bmad-prd`) | Phase 2: Planning | PRD facilitator (John the PM); FR-###, NFR-###, MoSCoW, RICE, epics outline; `prd.md` |
| `bmad:tech-spec` | John `prd-epic` / a standalone epic from Sofia (v7; was the v6 quick spec) | Phase 2: Planning (Quick Flow) | Lightweight planning doc for 1–15 story scope; replaces PRD + architecture for Quick Flow track |
| `bmad:status` | *(extension — orchestration visibility)* | Any phase | What is running now: Claude tabs of this project, their subagents (task, model, background, last action, running / finished / quiet), dev-runner state; read-only |
| `bmad:journeys` | *(extension — builds on BMAD's user journeys / acceptance practice)* | Phase 2: Planning | `journeys.md`: 3–7 end-to-end user journeys with personas and concrete data, each with its Needs (derived from code guards / documents, each with a maker) and setup journeys for the person-made ones → story ACs, planned journey E2E, and the dev side's guided tour + hands-on walkthrough |
| `bmad:architecture` | Winston `bmad-agent-architect`, `arch-spine` / `arch-epic` (v7; was `bmad-architecture`) | Phase 3: Solutioning | System design, ADRs, FR/NFR coverage matrix; semantic conflict prevention; persona Winston (Architect) |
| `bmad:ux` | Sally `bmad-agent-ux-designer`, DESIGN.md / EXPERIENCE.md (v7; was `bmad-ux`) | Phase 3: Solutioning (optional) | Business flows first (setup → main, from `bmad:journeys` / `bmad:setup-map`), design sources with roles, reference research (upstream's inspiration step), design directions (upstream's design-directions showcase), prototype screens from a shared kit, the UX board (`ux/ux-board.html`) drawn by the `ux-designer` subagent (upstream's UX designer agent) on the model the user picks, with an opus review gate; `DESIGN.md` (tokens, WCAG 2.1 AA) + short `EXPERIENCE.md`; persona Sally (UX) |
| `bmad:devops` | *(extension — adapts ideas from community module `bmad-module-infrastructure-devops`)* | Phase 3: Solutioning (required Enterprise) | Local / dev / staging / production deployment planning; `devops-plan.md` + DevOps work items for story creation |
| `bmad:readiness-check` | *(extension: upstream folded it into sprint planning in v6.11 and into Sofia's validate in v7)* | Phase 3: Solutioning gate | Cross-references PRD, architecture, and epics for coverage; PASS / CONCERNS / FAIL verdict before stories begin |
| `bmad:epics-and-stories` | Sofia `bmad-agent-po`, slice + ticket (v7; was `bmad-create-epics-and-stories`) | Phase 4: Implementation handoff | Shards PRD + architecture into `epics.md` + per-story context objects; compiled self-contained ~8K-token story files; the last planning artifact |
| `bmad:sprint-planning` | Sofia `bmad-agent-po`, board (v7; was `bmad-sprint-planning`; v7's ticket tree replaces `sprint-status.yaml`, the plugin keeps it) | Phase 4: Orchestration handoff | Sequences stories by dependency; assigns parallel waves; emits `sprint-status.yaml`; no velocity, no points |
| `bmad:parallel-plan` | *(extension: no upstream skill; waves and Owned Scope are this plugin's)* | Phase 4: Orchestration handoff | Builds dependency DAG; topologically sorts into conflict-free concurrent waves; emits `parallelization-plan.md` with worktree branch names and merge order |
| `bmad:dev-handoff` | *(extension: no upstream skill; nearest is v7's `implementation_handoff` in `bmad-build`)* | Phase 4: Implementation handoff | Emits `handoff-manifest.json` for dev-tool-agnostic consumption; the final plugin artifact |
| `bmad:correct-course` | Sofia `bmad-agent-po`, replan (v7; was `bmad-correct-course`) | Cross-phase correction | Mid-stream scope / architecture change handler; minimum-blast-radius re-shard; routes to epics-and-stories, sprint-planning, or parallel-plan as needed |
| `bmad:investigate` | *(extension since v6.10: upstream retired `bmad-investigate`)* | Cross-phase triage | Forensic bug triage; graded evidence (A/B/C); hypothesis ranking; produces investigation case file + optional fix story |
| `bmad:cq` | *(extension — no direct upstream skill)* | Cross-phase decision desk | Clarification questions with **Provisional** decisions for teams with no Lead/BA; extends upstream's decision log + `bmad-correct-course` (Raise / Decide / Review / Reverse / Status) |
| `bmad:cybersec` | *(extension — adapts planning-relevant ideas from BMAD-CYBERSEC, MIT)* | Phase 3: Solutioning (after threat-model) | `security/security-review.md` (8 control domains + ASVS level, cross-component pass, attack paths, zero-trust / API / LLM lenses, operational readiness, SREC-NN), `compliance-matrix.md` (OBL-NN, Risk × Audit P0–P4, evidence by design), `abuse-cases.md` (ABU-NN → ACs + planned security tests); accepted controls become SWIs; never pen-tests, scans or operates |
| `bmad:threat-model` | *(extension — adapts ideas from bmad-swarm's security role)* | Phase 3: Solutioning (required Enterprise) | STRIDE/DREAD `threat-model.md` from the architecture; THR-NNN threats, mitigations mapped to component + NFR, residual-risk register, Security work items (SWI-NN) for story creation; never audits code or scans CVEs |
| `bmad:advisory` | *(extension — adapts bmad-swarm's advisory layer)* | Cross-phase advisory desk | Stakes-judged R-NNN recommendations (silent / inline / pause), contradiction floor, one-pitch rule with re-open triggers; accepted R → D-NNN in decision-log (Raise / Decide / Reopen-scan / Status) |
| `bmad:elicit` | `bmad-advanced-elicitation` | Cross-phase quality pass | Deepens ONE weak section of any planning artifact with 16 focused methods; before/after rewrite approved by the user; decisions → D-IDs, unknowns → CQ, unverified claims → `assumed` C-IDs. Method library adapted from bmad-swarm |
| `bmad:next` | *(extension — drives `bmad-help`)* | Cross-phase router shortcut | Shows the next step from the `bmad:help` router, asks once, runs it on yes; `map` shows the whole workflow |
| `bmad:report` | *(extension — no direct upstream skill)* | Implementation handoff / reporting | Evidence-based task / epic / wave / PR / release reports from the story, Dev Agent Record, read-only git and test reports; temporary ticket keys with jira-map.md, a Jira CSV import and a scan that keeps them out of main |
| `bmad:preflight` | *(extension — no direct upstream skill)* | Cross-phase / run preparation | Permission preflight (planning / parallel / night / dev profiles) + the auto-allow hook that approves only safe planning actions, so unattended runs do not stall on prompts |
| `bmad:consolidate` | *(extension — no direct upstream skill)* | Cross-phase / post-epic hygiene | Read-only scan of redundant migrations and tests → `consolidation/consolidation-plan.md` (CF-NN, user-decided migration cut-off, Approved removals) → cleanup stories in their own batch with a before/after verification contract; Pre-release collapse of a batch's unreleased migrations; Verify compares the dev tool's reports; never edits, migrates or runs tests |
| `bmad:refactor` | *(extension — no direct upstream skill; builds on `bmad-document-project` and the architect's role)* | Brownfield analysis / cross-phase | Read-only analysis of the source (files, imports, `git log`) → `refactor/refactor-plan.md` (RF-NN: large files, long functions, god files, import cycles, duplicates, layer violations, hotspots, change coupling, misplaced files, Odoo addon dependencies) → user-chosen target structure (Layer rules, Move map, Approved API changes) → behavior-preserving stories in expand → migrate → contract waves with a before/after contract; Prep plans only what an upcoming epic needs; Verify re-scans (`diff`) and compares the dev tool's reports (`compare`); never edits code or runs tests |
| `bmad:retrospective` | `bmad-retrospective` (v7: under Amelia `bmad-agent-dev`) | Cross-phase / post-epic (SM) | Epic retrospective from planning-side evidence only; sourced L-NNN lessons in `lessons-learned.md` (observed → promoted → retired); human-gated promotion with a D-ID; feeds L-IDs into next-epic stories; Wave (extension): mid-run lessons from the dev tool's run notes into later briefs via `lessons-in-flight.md`. L-ID ledger adapted from bmad-swarm |
| `bmad:night` | *(extension — adapts bmad-swarm's `/sleep` night mode to planning only)* | Cross-phase runtime | Unattended planning behind a fail-closed floor hook (edits only inside the output folder; no code / tests / git writes / ready-for-dev); Night Ladder fork / propose / park; deterministic morning report |
| `bmad:setup-map` | *(extension — brownfield analysis; builds on `bmad-document-project`)* | Phase 1: Analysis (brownfield) | Read-only scan → `system-setup.md` (seven setup layers in order, each item with a maker, roles × permissions, settings that change a flow; env variable names only) and `flow-catalog.md` (business flows named in the users' words, F-ids reused by bpm / journeys / tours); `setup-discover.sh` + `setup_check.py` |
| `bmad:bpm` | *(extension — analysis phase, Mary the Business Analyst; builds on `bmad-document-project`)* | Phase 1: Analysis (brownfield) / Phase 2–3 (to-be) | Read-only scan → annotated business-process maps: BPMN 2.0 processes with pools / lanes (BP, `.bpmn` + browser viewer), entity lifecycles as D2 state diagrams (LC), integrations as D2 sequence diagrams (INT), each with a Mermaid fallback; numbered steps with plain-language explanations, cited to code; business rules (BR-NN), exceptions, gap table vs PRD / SDD; From doc imports an existing flow analysis document as `as-documented` maps; BA compare overlays BA-document-vs-code notes on the unchanged BA markdown (`ba_overlay.py`); `scripts/project_map.py` writes the one-page `map.html`; `bpm-discover.sh` + `bpmn_build.py` + `bpm_check.py` |
| `bmad:adopt-sdd` | *(extension — builds on upstream `bmad-document-project`)* | Phase 1–4: Brownfield adoption | Brings existing SDD specs / plans / tasks (spec-kit, Kiro, OpenSpec, Taskmaster, home-grown) under the BMAD plan as a cited source: `sdd-map.md`, adopted FR / ADR / stories, CQs for gaps, `sdd_sync.py` coverage and optional status write-back to SDD task markers; SDD content stays read-only |
| `bmad:builder` | Toolsmith `bmad-toolsmith` (v7; was BMad Builder) | Meta / tooling | Scaffolds and validates new planning/orchestration skills for this plugin; enforces scope law |

---

## Phase Summary

```
Phase 1: Analysis (optional)
  bmad:product-brief, bmad:planning-research, bmad:brainstorm,
  bmad:document-project, bmad:setup-map, bmad:bpm, bmad:adopt-sdd (brownfield), bmad:prfaq, bmad:spec

Phase 2: Planning (required)
  Quick Flow:     bmad:tech-spec
  BMad / Enterprise: bmad:prd
  then bmad:journeys (user journeys)

Phase 3: Solutioning (track-dependent)
  bmad:architecture, bmad:ux (optional), bmad:devops, bmad:threat-model, bmad:cybersec,
  bmad:readiness-check

Phase 4: Implementation handoff (required)
  bmad:epics-and-stories → bmad:sprint-planning
                         → bmad:parallel-plan (optional)
                         → bmad:dev-handoff

Cross-phase (any point):
  bmad:init, bmad:help, bmad:next, bmad:correct-course,
  bmad:investigate, bmad:cq, bmad:advisory, bmad:elicit,
  bmad:retrospective, bmad:consolidate, bmad:refactor, bmad:preflight, bmad:report, bmad:night, bmad:builder

Shared conventions (resources/): decision-traceability.md (D-IDs),
  claims-table.md (C-IDs); project-brain.md seeded by bmad:init
```

---

## What This Plugin Adapts from the Upstream Method

The plugin faithfully implements the BMAD Method's structure. Where it adapts:

| Upstream concept | Plugin adaptation | Reason |
|-----------------|-------------------|--------|
| Numbered Levels (1, 2, 3 …) | Named Tracks (Quick Flow, BMad Method, Enterprise) | Levels implied fixed scope; tracks are planning-need decisions chosen interactively |
| Story points / Fibonacci | Removed entirely | No estimation currency needed when sizing rule is "one dev-day"; progress tracked by count |
| Velocity and burndown | Removed entirely | Trailing averages are stable only after many sprints; count-based reporting is simpler and equally informative |
| Sprint planning with capacity | Wave planning with `maxParallel` | AI-agent delivery constraint is concurrent session count, not team member capacity |
| Persona-driven agent characters | Persona flavor only (not heavy overhead) | Skills are workflows; personas are flavor to signal intent, not full character simulation |
| v7 ticket tree (`tickets/`, `tickets.toml`, `tickets.py`) | `epics.md` + story files + `sprint-status.yaml` + waves | The story file and `handoff-manifest.json` are the contract with the dev tool; the tree has no Owned Scope or waves |
| v7 `uv run` for every script | `scripts/py.sh` (project pixi env, then `python3`; installs nothing) | pixi projects install only through pixi |
| v7 Build / code review (Amelia) | Not in this plugin; the separate `dev-runner` plugin runs stories | This plugin plans; it never implements |

---

## Upstream v7 (teams edition, November 2026)

v7 rebuilt the method around specialist agents (Mary, John, Sally, Winston, Sofia, Amelia), one
facilitation engine and a fractal ticket tree. The plugin keeps its v6.12-shaped skills and
contracts and takes these v7 ideas, in planning form:

| v7 idea | In the plugin |
|---------|---------------|
| Requirement trace from spec to review (v7.2, `tickets.py trace`) | `scripts/trace_check.py`: every FR covered by a live story, every id and `[Source: …]` real, every `INV-N` declared; run by `bmad:epics-and-stories` and `bmad:readiness-check` |
| Invariants `INV-N` | `## Invariants` in the PRD, `INV-N` in architecture, `## Invariants & Boundaries` in every story, `stories[].invariants` in the handoff (1.10); the dev side's review checks them |
| EARS requirements (v7.2) | Optional `stories.ac_style: ears`; Given/When/Then with real values stays the default |
| Settings shared with linked git worktrees (v7.1) | `scripts/lib-locate.sh`: a subfolder or a worktree without its own output folder uses the project's |
| Story `risk` | Already here: `**Risk:**` score and tier (handoff 1.1) |

Not taken: the ticket tree and external tracker sync, `bmad-facilitate` and its templates, the
layered TOML config, `uv`, build / review / walkthrough (dev-runner's job), and the Founder,
Creative and Toolsmith modules.

---

## Attribution

All BMAD Method concepts, structures, and practices implemented here originate from the **BMAD Code Organization**. The BMAD Planning & Orchestrator plugin is a Claude Code harness for that method. This plugin does not claim authorship of the BMAD Method.

Upstream repository: https://github.com/bmad-code-org/BMAD-METHOD  
Upstream version tracked: **v6.12**, with selected ideas from **v7.2**

---

> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). All methodology credit belongs to the BMAD Code Organization.
