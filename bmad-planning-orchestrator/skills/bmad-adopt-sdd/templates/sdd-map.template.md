# SDD Map — {{PROJECT_NAME}}

The bridge between this project's existing spec-driven documents (SDD) and the BMAD plan.
Every SDD spec, plan, and task appears here once, next to the BMAD artifact that now owns
it. Managed by `bmad-adopt-sdd`; read by `sdd_sync.py` (coverage + status write-back).

- SDD documents stay where they are. Their **content is read-only**; only the status
  marker of a mapped task is written back (when `brownfield.sdd_writeback: true`).
- BMAD artifacts cite their SDD source: `[Source: specs/002-auth/spec.md#login]`.
- A row is never deleted. A task dropped from the plan keeps its row with target `dropped (D-NNN)`.

Adopted on: {{ADOPTION_DATE}} · Decision: {{ADOPTION_D_ID}} · SDD tool/convention: {{SDD_TOOL}}

## Status vocabulary

<!-- How the SDD writes status, copied from project-documentation.md
     "Existing Artifact Conventions". Used by the `status-line` style.
     The `checkbox` style needs no vocabulary: done → [x], anything else → [ ]. -->

| BMAD status | SDD word |
|---|---|
| backlog | {{SDD_WORD_TODO}} |
| ready-for-dev | {{SDD_WORD_TODO}} |
| in-progress | {{SDD_WORD_IN_PROGRESS}} |
| review | {{SDD_WORD_REVIEW}} |
| done | {{SDD_WORD_DONE}} |

## Items

<!-- One row per SDD file (specs, plans) and per SDD task.
     SDD item     : path from the project root; add #anchor for a section if useful.
     Kind         : spec | plan | task | other
     Locator      : text that appears on exactly ONE line of the file and identifies the task
                    (e.g. its ID "T012", or its heading text). "—" for whole-file rows.
     BMAD target  : PRD:FR-003 · ARCH:ADR-002 · ARCH:<section> · Story 2.3 · Epic 2 · dropped (D-NNN)
     Status style : checkbox | status-line | none   (write-back only for Kind = task)
     Keep cells free of "|" characters. -->

| SDD item | Kind | Locator | BMAD target | Status style |
|---|---|---|---|---|
| `{{specs/001-feature/spec.md}}` | spec | — | {{PRD:FR-001, FR-002}} | none |
| `{{specs/001-feature/plan.md}}` | plan | — | {{ARCH:ADR-002, ARCH:data-model}} | none |
| `{{specs/001-feature/tasks.md}}` | task | {{T001}} | {{Story 1.1}} | {{checkbox}} |

## Gaps and conflicts

<!-- What the SDD did not say or said twice — each one is a CQ, never a guess. -->

- {{none | CQ-NNN — <what is missing or contradictory> — <SDD files involved>}}
