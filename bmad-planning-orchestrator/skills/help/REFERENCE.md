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
| Project context | project-context.md | bmad:init | required |
| Analysis | product-brief.md | bmad:product-brief | optional |
| Tech spec | tech-spec.md | bmad:tech-spec | required |
| UX | ux-design.md | bmad:ux | optional (only if UI) |
| Architecture | architecture.md | bmad:architecture | skipped |
| Stories | *.story.md | bmad:epics-and-stories | required (ready-for-dev) |

### BMad Method (10–50+ stories)

| Step | Artifact | Skill | Status |
|------|----------|-------|--------|
| Project context | project-context.md | bmad:init | required |
| Analysis | product-brief.md / research | bmad:product-brief / bmad:planning-research | optional |
| PRD | prd.md | bmad:prd | required |
| UX | ux-design.md | bmad:ux | required IF UI, else skip |
| Architecture | architecture.md | bmad:architecture | required |
| Epics | epics.md | bmad:epics-and-stories | required |
| Stories | *.story.md | bmad:epics-and-stories | required (ready-for-dev) |

### Enterprise (30+ stories)

Everything in BMad Method, plus:

| Step | Artifact | Skill | Status |
|------|----------|-------|--------|
| Security plan | architecture.md (security sections) | bmad:architecture | required |
| DevOps / deployment plan | devops-plan.md | bmad:devops | required |

## Full decision table

Evaluate top-down; the first unmet row for the ACTIVE track is the recommendation.

| # | Condition | Recommend | Notes |
|---|-----------|-----------|-------|
| 1 | No project-context.md | bmad:init (or bmad:product-brief) | Confirm track first |
| 2 | Track unconfirmed in decision-log | (ask user) | Heuristic suggests; user confirms |
| 3 | No prd.md AND no tech-spec.md | bmad:tech-spec / bmad:prd | tech-spec for Quick Flow, PRD otherwise |
| 4 | Has UI, no ux-design.md (BMad/Ent) | bmad:ux | Skip if no UI |
| 5 | Needs architecture, no architecture.md | bmad:architecture | Quick Flow skips |
| 6 | Enterprise, no security sections | bmad:architecture | Enterprise only |
| 6a | Enterprise, no devops-plan.md | bmad:devops | Optional on other tracks |
| 7 | No epics.md (BMad/Ent) | bmad:epics-and-stories | Quick Flow uses tech-spec instead |
| 8 | No story files | bmad:epics-and-stories | Compile context objects |
| 9 | Stories exist, some not ready-for-dev | bmad:epics-and-stories | Finish compiling |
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
session" (~2–8h, one dev-day max); larger stories are split by `bmad:epics-and-stories`.

## Entry points

Every project follows the same workflow; only the way in differs. Pick the entry point from
what the user has, then hand over to the normal flow (`bmad:help` routes each step).

| The user has | Start with | Produces |
|--------------|------------|----------|
| Only an idea | `bmad:init` → optional `bmad:brainstorm`, `bmad:planning-research`, `bmad:product-brief` or `bmad:prfaq` | a clear product framing: problem, users, goals |
| Messy material (notes, transcripts, emails, chat) | `bmad:spec` | `SPEC.md`: Problem, Capabilities, Constraints, Non-Goals, Success Metrics |
| An existing PRD / BRD | `bmad:prd` (Update / Validate) | a normalised PRD with FR / NFR ids; gaps become CQs |
| A BA's documents (BRD, use cases, user stories, process descriptions) | `bmad:spec` or `bmad:prd` from them, then `bmad:bpm` | a PRD citing the BA's documents, plus process maps for the BA to confirm |
| Spec-kit / SDD specs, plans, tasks | `bmad:adopt-sdd` | the existing specs brought into one plan, read-only |
| Running code | `bmad:document-project` → `bmad:setup-map` → `bmad:bpm` → `bmad:ux` Adopt (UI) | the system, its setup order, the flows named, processes and UI as built |
| Running code that is hard to change, or many stories colliding on the same files | `bmad:document-project` → `bmad:refactor` (Scan → Target; Prep before one epic) | a refactor plan and stories that change no behavior, in parallel-safe waves |
| Screens already coded, and a new or changed design (Figma, artifact, images) | `/bmad:ux <link>` (Update: redraws the board) → `/dev-runner:ui --changed` (dev tab); new behaviour, or the PR is merged → `/bmad:correct-course` → `/bmad:dev-handoff` → `/dev-runner:run` | the built screens match the board |
| Running code, and the wish to watch the main flows run | `bmad:document-project` → `bmad:setup-map` → `bmad:journeys` From code → `/dev-runner:tour` (dev tab) | the setup journey and the main flows, filmed step by step with a video |

Then the flow is:
1. requirements (`bmad:prd` or `bmad:tech-spec`);
2. `bmad:ux`;
3. `bmad:architecture`, plus `bmad:devops`, `bmad:threat-model` and `bmad:cybersec` on Enterprise;
4. `bmad:epics-and-stories`;
5. `bmad:readiness-check`;
6. `bmad:sprint-planning` → `bmad:parallel-plan` → `bmad:dev-handoff`;
7. after the dev tool codes: `bmad:report` → `bmad:retrospective` → `bmad:consolidate`, and
   `bmad:refactor` when the structure itself slows the work.

Throughout: `bmad:cq` for anything unclear, `bmad:elicit` for a thin section, and
`bmad:correct-course` for change.

**With a BA**:
- The BA decides the business CQs. Without a BA, the user decides them Provisionally and
  the BA confirms later.
- The BA confirms the `bmad:bpm` maps before stories are cut.
- Stories cite the BA's documents (`[Source: BRD#…]`).
- The BA receives `bmad:report` output: each AC done, not done, or not verified.

**Track:**
- Quick Flow: a small feature, 1–15 stories, tech-spec and no PRD.
- BMad Method: a product or a large feature.
- Enterprise: adds DevOps, threat model and security.
