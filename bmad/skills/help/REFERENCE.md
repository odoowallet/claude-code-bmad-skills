# BMAD Help — Reference

Detailed routing logic and per-track step tables for the orchestration spine. The
SKILL.md keeps the summary; this file holds the full detail.

## Threaded artifacts (every track)

| File | Role |
|------|------|
| `project-context.md` | Project "constitution" — loaded across all skills. Tech constraints, domain, goals, non-goals. If missing, the project is un-initialized. |
| `decision-log.md` | Append-only log of decisions threaded across workflows, including the **confirmed track**. Read it to learn which track is active. |

The detector treats the absence of `project-context.md` as "not initialized."

## Phase map (canonical order)

```
Analysis  ──►  Planning  ──►  Solutioning  ──►  Implementation-handoff
```

- **Analysis** — ALWAYS optional. Product brief, research, brainstorming. Skip freely.
- **Planning** — REQUIRED. PRD (or tech-spec for Quick Flow) + epics. UX here if UI.
- **Solutioning** — CONDITIONAL. Architecture (+ security/devops for Enterprise).
  Skipped entirely for Quick Flow.
- **Implementation-handoff** — REQUIRED. Story files compiled to `ready-for-dev`. This
  is the LAST thing the plugin produces; implementation runs in an external tool.

## Per-track required vs optional steps

### Quick Flow (1–15 stories)

| Step | Artifact | Skill | Status |
|------|----------|-------|--------|
| Project context | project-context.md | init | required |
| Analysis | product-brief.md | product-brief | optional |
| Tech spec | tech-spec.md | tech-spec | required |
| UX | ux-design.md | ux | optional (only if UI) |
| Architecture | architecture.md | architecture | skipped |
| Stories | *.story.md | epics-and-stories | required (ready-for-dev) |

### BMad Method (10–50+ stories)

| Step | Artifact | Skill | Status |
|------|----------|-------|--------|
| Project context | project-context.md | init | required |
| Analysis | product-brief.md / research | product-brief / research | optional |
| PRD | prd.md | prd | required |
| UX | ux-design.md | ux | required IF UI, else skip |
| Architecture | architecture.md | architecture | required |
| Epics | epics.md | epics-and-stories | required |
| Stories | *.story.md | epics-and-stories | required (ready-for-dev) |

### Enterprise (30+ stories)

Everything in BMad Method, plus:

| Step | Artifact | Skill | Status |
|------|----------|-------|--------|
| Security plan | architecture.md (security sections) | architecture | required |
| DevOps / deployment plan | devops-plan.md | devops | required |

## Full decision table

Evaluate top-down; the first unmet row for the ACTIVE track is the recommendation.

| # | Condition | Recommend | Notes |
|---|-----------|-----------|-------|
| 1 | No project-context.md | init (or product-brief) | Confirm track first |
| 2 | Track unconfirmed in decision-log | (ask user) | Heuristic suggests; user confirms |
| 3 | No prd.md AND no tech-spec.md | tech-spec / prd | tech-spec for Quick Flow, PRD otherwise |
| 4 | Has UI, no ux-design.md (BMad/Ent) | ux | Skip if no UI |
| 5 | Needs architecture, no architecture.md | architecture | Quick Flow skips |
| 6 | Enterprise, no security sections | architecture | Enterprise only |
| 6a | Enterprise, no devops-plan.md | devops | Optional on other tracks |
| 7 | No epics.md (BMad/Ent) | epics-and-stories | Quick Flow uses tech-spec instead |
| 8 | No story files | epics-and-stories | Compile context objects |
| 9 | Stories exist, some not ready-for-dev | epics-and-stories | Finish compiling |
| 10 | All required present, stories ready-for-dev | (none) | Handoff complete |

## Story status lifecycle (read-only here)

`backlog → ready-for-dev → in-progress → review → done`

This plugin advances stories to **ready-for-dev** only. `in-progress`, `review`, and
`done` are set by the external dev tool. If the detector sees stories beyond
`ready-for-dev`, implementation is underway externally — report it and recommend nothing.

Story file name convention: `{epic}.{story}.{slug}.story.md`
(e.g. `2.1.stripe-integration.story.md`).

## How "has UI" is determined

The detector cannot reliably infer UI presence from files alone. The recommender checks,
in order:
1. `decision-log.md` for a recorded `ui: true|false` / `has_ui` decision.
2. Presence of any `ux-design.md` (implies UI was intended).
3. Otherwise: UX is treated as an OPEN optional question — surface it to the user rather
   than forcing it.

## Delivery tracking (count-based only)

Progress is measured by **stories remaining vs. stories ready-for-dev** — a simple count
and completion rate. There are NO story points, velocity, burndown, or Fibonacci sizing
anywhere in this plugin. Story sizing is qualitative: "small enough for one agent
session" (~2–8h, one dev-day max); larger stories are split by `epics-and-stories`.

## Entry points

Every project follows the same workflow; only the way in differs. Pick the entry point from
what the user has, then hand over to the normal flow (`help` routes each step).

| The user has | Start with | Produces |
|--------------|------------|----------|
| Only an idea | `init` → optional `brainstorm`, `research`, `product-brief` or `prfaq` | a clear product framing: problem, users, goals |
| Messy material (notes, transcripts, emails, chat) | `spec` | `SPEC.md`: Problem, Capabilities, Constraints, Non-Goals, Success Metrics |
| An existing PRD / BRD | `prd` (Update / Validate) | a normalised PRD with FR / NFR ids; gaps become CQs |
| A BA's documents (BRD, use cases, user stories, process descriptions) | `spec` or `prd` from them, then `bpm` | a PRD citing the BA's documents, plus process maps for the BA to confirm |
| Spec-kit / SDD specs, plans, tasks | `adopt-sdd` | the existing specs brought into one plan, read-only |
| Running code | `document-project` → `setup-map` → `bpm` → `ux` Adopt (UI) | the system, its setup order, the flows named, processes and UI as built |
| Running code that is hard to change, or many stories colliding on the same files | `document-project` → `refactor` (Scan → Target; Prep before one epic) | a refactor plan and stories that change no behavior, in parallel-safe waves |
| Running code, and the wish to watch the main flows run | `document-project` → `setup-map` → `journeys` From code → `/tour` (dev tab) | the setup journey and the main flows, filmed step by step with a video |

Then the flow is:
1. requirements (`prd` or `tech-spec`);
2. `ux`;
3. `architecture`, plus `devops`, `threat-model` and `cybersec` on Enterprise;
4. `epics-and-stories`;
5. `readiness-check`;
6. `sprint-planning` → `parallel-plan` → `handoff`;
7. after the dev tool codes: `report` → `retrospective` → `consolidate`, and
   `refactor` when the structure itself slows the work.

Throughout: `cq` for anything unclear, `elicit` for a thin section, and
`correct-course` for change.

**With a BA**:
- The BA decides the business CQs. Without a BA, the user decides them Provisionally and
  the BA confirms later.
- The BA confirms the `bpm` maps before stories are cut.
- Stories cite the BA's documents (`[Source: BRD#…]`).
- The BA receives `report` output: each AC done, not done, or not verified.

**Track:**
- Quick Flow: a small feature, 1–15 stories, tech-spec and no PRD.
- BMad Method: a product or a large feature.
- Enterprise: adds DevOps, threat model and security.
