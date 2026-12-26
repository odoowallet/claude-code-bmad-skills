<!--
  STORY CONTEXT OBJECT — bmad:epics-and-stories
  File name: {epic}.{story}.{slug}.story.md  (e.g. 2.1.stripe-integration.story.md)

  This file is SELF-CONTAINED (~8K-token target): a dev agent should need nothing else.
  It is the LAST planning artifact before external dev handoff.

  LOCKED SECTIONS: Acceptance Criteria, Dev Notes, and Testing are LOCKED.
  External dev tools MUST NOT edit them — they are the compiled, cited contract.
  Only this planning skill may change a LOCKED section, via an explicit Update + decision-log entry.

  The external dev tool fills ONLY the "Dev Agent Record" section.
-->

# {{epic}}.{{story}}: {{Story Title}}

**Story ID:** {{epic}}.{{story}}
**Epic:** {{epic}} — {{Epic Title}}
**Slug:** {{slug}}
**Status:** backlog   <!-- lifecycle: backlog -> ready-for-dev -> in-progress -> review -> done -->
**Ticket:** {{REAL-KEY | TMP-{{epic}}.{{story}} | none}}   <!-- temporary key until a real one exists (jira-map.md); never blocks ready-for-dev; keep keys out of code -->
**Risk:** {{score 5-15}} ({{standard | elevated | critical}}) — constraint {{1-3}} · blast {{1-3}} · reversibility {{1-3}} · verifiability {{1-3}} · ambiguity {{1-3}}
<!-- RISK of the RESULT, not effort: sizes how hard the dev tool must VERIFY it, never how big the story is.
     5-7 standard · 8-11 elevated · 12-15 critical (the user approves the plan before dev starts).
     A big, reversible, loud-failing change scores LOW; a 3-line auth or data-migration change scores HIGH.
     Rubric: ${CLAUDE_PLUGIN_ROOT}/skills/epics-and-stories/REFERENCE.md#risk-score -->
**Journey:** {{J-01 steps 2–3; J-02 step 1 — the journey steps this story makes work (journeys.md) | none}}
<!-- The story that completes a journey adds `journey:<slug>` to E2E affected (the dev side writes
     e2e/journeys/<slug>.spec.ts from the journey's steps). -->
**Security:** {{sensitive — <which trigger: auth / permissions · money · personal data · external input · file upload · admin · public API · secrets / crypto> | standard}}
<!-- sensitive = the story touches one of those triggers (any track). It then carries security
     ACs (below) and planned security tests (Testing), and the dev side reviews it with a
     security focus. security.level: strict in config.yaml treats every story as sensitive. -->

> Owned by planning until `ready-for-dev`. Sized to one dev-day (~2-8h). No story points.

## Story

As a **{{user type / role}}**,
I want **{{capability}}**,
so that **{{business value}}**.

## Clarifications (CQ)

<!-- Managed by bmad:cq. Any OPEN item blocks ready-for-dev. Provisional decisions do not block,
     but every dependent AC / Dev Note cites [Source: cq-log.md#CQ-NNN (provisional)].
     Leave "none" when the story has no open question. -->

- none

## Acceptance Criteria

<!-- LOCKED. Numbered, testable. External dev tools must not edit. -->

1. {{Given <concrete state, reusing the journey's data>, when <the user does X>, then <what they see / what is stored>.}}
2. {{Given …, when …, then ….}}
3. {{Given …, when …, then ….}}

<!-- Examples with real values ("Given a ring priced 12.500.000đ with stock 3, when the cashier
     sells it for 13.000.000đ cash, then the change shows 500.000đ and stock is 2") — a person
     reads them and knows how the app behaves without reading code. Reuse the persona and data
     of the journey this story serves. -->

<!-- stories.ac_style: ears (config.yaml) writes each AC as one EARS clause instead, still with
     real values: "WHEN the cashier sells a ring priced 12.500.000đ for 13.000.000đ cash, the
     till shall show change 500.000đ and set stock to 2." / "IF the stock is 0, THEN the till
     shall refuse the sale and keep the stock at 0." One `shall` per AC, a named subject, no
     vague words (fast, easy, appropriate, user-friendly, as needed). Default: gwt. -->

<!-- Keep to ~3-7. More than ~7 means the story is too big — split it. -->
<!-- Security: sensitive → add the security ACs it needs, as testable outcomes, e.g.
     "Given user A, when A requests B's order by id, then 403 and nothing of B's is returned";
     "Given a field over the limit or with markup, then it is rejected and nothing is stored";
     "No secret, token or personal data appears in logs or error messages". -->

## Invariants & Boundaries

<!-- Planning-owned. The INV-N rules from the PRD / architecture / epic this story must keep,
     and the nearby behavior it must not change. The dev side's review checks each one.
     Write "none" for both when nothing applies. -->

- Binds: {{INV-N — the rule [Source: prd.md#invariants] | none}}
- Must not change: {{adjacent behavior or contract, e.g. "the public booking API response shape" | none}}

## Tasks / Subtasks

<!-- Every task maps to one or more ACs via (AC: #N). A task with no AC mapping is a smell. -->

- [ ] {{Task}} (AC: #1)
  - [ ] {{Subtask}} (AC: #1)
  - [ ] {{Subtask}} (AC: #1)
- [ ] {{Task}} (AC: #2, #3)
- [ ] {{Task}} (AC: #3)

## Dev Notes

<!-- LOCKED. Concrete guidance compiled from the planning docs WITH SOURCE CITATIONS.
     Cite every fact: [Source: prd.md#anchor] / [Source: architecture.md#anchor] /
     [Source: ux-design.md#anchor] / [Source: decision-log.md#D-NNN] for a logged decision.
     Label your own inferences [Inference]. An AC that exists because of a decision ends with (D-NNN). -->

- {{Architecture/pattern guidance.}} [Source: architecture.md#{{anchor}}]
- {{Data model / API contract detail.}} [Source: architecture.md#{{anchor}}]
- {{Requirement detail this story satisfies.}} [Source: prd.md#{{FR-XX}}]
- {{UI/UX acceptance detail, if relevant.}} [Source: ux-design.md#{{anchor}}]
- {{A judgment call not in any doc.}} [Inference]

## Testing

<!-- LOCKED. STRATEGY ONLY — what to verify and how. NEVER run tests or quote coverage here. -->

- **Approach:** {{unit / integration / e2e mix appropriate to this story}}
- **Key scenarios:** {{the behaviors that prove each AC}}
- **Per-AC verification:** AC #1 → {{how it's checked}}; AC #2 → {{...}}; AC #3 → {{...}}
- **Fixtures / mocks:** {{data, stubs, or doubles the dev tool will need}}
- **Edge cases to cover:** {{error paths, boundaries}}
- **Security tests:** {{sensitive: the planned tests for each security AC — authorization (another user's id → 403), input validation / injection, data exposure in responses and logs; standard: none}}
- **UI affected:** {{screens this story changes, `;`-separated: `/route` [state, state] ref `/reference-route` — prefix the app in a multi-app repo (`fe-admin:/orders`); states from the UX board (`ux/board.json`) or EXPERIENCE.md (default, empty, loading, error, editing…); ref = the reference screen from current-ui.md — or `none`. dev-runner captures before / after screenshots of exactly these as evidence}}
- **E2E affected:** {{backticked E2E specs and / or routes this story changes or must keep working, e.g. `e2e/orders/list.spec.ts`, `route:/orders`, and `journey:<slug>` when this story completes (or changes) a journey — or `none` (no UI / user flow touched)}}
- **Verify on:** {{ACs the normal tests cannot prove, one entry per target from config testing.targets: `emulator` AC 3, 4 — manual steps in one line — or `none`. Cheapest target that can prove the AC; see bmad:epics-and-stories REFERENCE "Test targets"}}
- **Dev run (keep the context small):** one command per shell call, with no `&&`, `;` or
  `|` chains (they also defeat permission allow rules); use `git -C <dir>` rather than
  `cd <dir> &&`. Run only this story's tests with summary output:
  {{focused test command, e.g. `pixi run test-pkg <package>` / the project's task for one package}}.
  Read only the files in Owned Scope and the ones cited here. Final report to the
  orchestrator: ≤20 lines (what changed, files, tests passed or failed).
- **Run policy:** {{per config testing: — default "not run per story; tests covering this story's conflict-zone paths run in the wave conflict check; everything runs at the final PR; its E2E targets run once when the epic's last wave is merged (testing.e2e)". Wave-1 or critical-risk story: "its own tests ALSO run when it is merged"}}

## Dependency Maps

<!-- Stories are INDEPENDENT by default. A "Blocked by" edge needs a NAMED reason: this story
     reads something the other produces (a schema, an API, a module) or needs a decision it makes.
     A dependency you cannot name is not one — leave it out so the story can run in parallel. -->

- **Blocked by:** {{epic.story}} — {{why}} | {{none}}
- **Blocks:** {{epic.story}} — {{why}} | {{none}}
- **External:** {{API / service / library / env this story needs}}

## Owned File/Module Scope

<!-- EXPLICIT list of paths this story may create or modify. This is the lever for
     parallel-conflict-free scheduling: disjoint scopes can run in parallel. Be path-precise,
     prefer files over broad globs, include test paths, and call out shared/contended files.
     Validated by ${CLAUDE_PLUGIN_ROOT}/scripts/scope-conflict-check.sh. -->

- `{{path/to/file_a}}`
- `{{path/to/file_b}}`
- `{{tests/path/**}}`
- Shared/contended (must serialize if another story also lists it): `{{path/to/shared_file}}`

## Legacy Touchpoints

<!-- Existing projects only (brownfield.enabled in config.yaml). One bullet per legacy-zone
     path this story creates or modifies, spelled as in Owned Scope, citing a decided CQ
     whose text names that path:
     - `path/to/legacy_file` — CQ-NNN — smallest change needed
     Leave "none" otherwise. -->

- none

## Learnings from Previous Stories

<!-- Carried forward from completed sibling stories: chosen patterns, gotchas, helpers
     created, naming conventions. Only what is actionable for THIS story. -->

- {{Learning carried forward}} (from {{epic.story}})
- {{...}}

## Dev Agent Record

<!-- LEFT EMPTY by planning. The external dev tool fills this in during implementation. -->

_(empty — to be completed by the external dev tool)_
