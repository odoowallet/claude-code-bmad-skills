# bmad:retrospective — Reference

Detail for the [SKILL.md](SKILL.md) workflow: the L-record schema, section rules,
status ladder, and validation checklist.

## L-record schema

```markdown
- **L-NNN · <Lesson name>** — <one clear directive: "Do X / Never Y, because Z">
  - Status: observed | promoted → <where> | retired (<reason>)
  - Source: <epic-N retro>, <story 2.3 Dev Agent Record>, <CQ-007>, <D-014>, <user (retro YYYY-MM-DD)>
  - Frequency: <n occurrences — e.g. "3 of 5 stories in Epic 2">
  - Applies to: <component / module / story type / "all">
  - Example: <concrete file path, story, or scenario — optional>
```

- **ID**: `L-NNN`, zero-padded, sequential, never reused (retired IDs stay).
- **Directive, not suggestion**: "Use X" — never "consider X" or "be careful with Y".
- **Atomic**: one learning per entry. Split compound lessons.
- **Sourced**: at least one pointer. Unsourced entries are not added.
- **Project-specific**: no generic software-engineering advice.
- **No copy of cold stores**: if the lesson *is* a decision, point to the D-ID instead
  of restating its rationale.

### Adequate vs inadequate

Adequate: "**L-004 · Seed data per story** — Every story that adds a table lists its
fixture file in Owned Scope, because stories 2.1 and 2.4 collided on `seeds/base.sql`.
Source: epic-2 retro, 2.4 Dev Agent Record. Frequency: 2 of 6."

Inadequate: "Be careful with shared files." (not specific, not sourced)

## Sections

| Section | Holds | Extra rule |
|---------|-------|------------|
| Conventions | Naming, structure, contracts the dev tool had to infer | Not already in project-context.md |
| Test strategy patterns | What the Testing section of stories should specify next time | Strategy only — never results or coverage numbers |
| Architecture gotchas | Non-obvious constraints that caused deviation from Dev Notes | Include the correct approach |
| Build & environment | Environment / setup surprises reported by the dev tool | Include the workaround as reported |
| Common mistakes | Planning-level mistakes seen in ≥ 2 stories | `Frequency` required |
| Process improvements | Template, checklist, or workflow changes | `Status: pending | applied` required |
| What works well | Practices that produced first-pass `done` | As important as the problems |

## Status ladder

```
observed ──(frequency ≥ 2 or user asks, user approves)──▶ promoted
    │                                                        │
    └──────────────(no longer applies)──────────▶ retired ◀──┘
```

- **observed** — recorded, fed forward into next stories' Learnings.
- **promoted** — now lives in a durable doc (project-context, architecture, devops-plan,
  template). Keep the entry with `promoted → <path#anchor>`; stories cite the durable doc.
- **retired** — superseded or obsolete; keep for history, stop feeding forward.

Promotion is always human-gated and always produces a decision-log entry with
`Source: bmad:retrospective (L-NNN)`. Retirement of a promoted lesson also gets one
(it changes a durable doc).

## Recurrence counting

When a new observation matches an existing L-ID, add the new source and bump
`Frequency` instead of adding an entry. Two observations in different stories or two
retros = frequency 2 = eligible for promotion. A lesson that recurs **after** promotion
means the promoted text is not reaching stories — raise a process-improvement R-record
via `bmad:advisory`.

## Feed-forward table (in the retro)

| Next story | Carry L-IDs | Why |
|------------|-------------|-----|
| 3.1 | L-004, L-009 | adds a table; touches the auth middleware |

Recommend `bmad:epics-and-stories` Update for `backlog` stories. For `ready-for-dev`+
stories, note only.

## Wave lessons (in flight)

**Run notes** (`run-notes/wave-<n>.json`, written by the dev tool when every story of the wave
is merged, parked or failed): `stories[]` with status, note, review rounds, tests and
`events[]`.

| Event kind | Fact |
|------------|------|
| `review-blocking` | the reviewer's numbered findings of that round (`findings[]`) |
| `conflict` | a merge conflict and its `files[]` |
| `fix` | a fix merged for the story, with the fixer's `cause` |
| `test-failed` | the test that failed after the merge |
| `parked`, `failed` | why the story stopped |
| `outside-scope` | files the branch changed outside its Owned Scope |
| `planning-ids` | planning ids written into code, caught at merge |
| `secret` | a likely secret, caught at merge |

`counts` totals them, and `repeatConflictFiles` lists files in conflicts of two or more waves.
A wave with nothing in it gets no Wave run.

**What is a lesson here.** It needs either the same finding in two or more stories (or
rounds), or a root cause a fixer named. It must be something a developer can act on in the
stories left. A single flaky test or a one-off typo is not one.

**`lessons-in-flight.md`** (seeded from
[templates/lessons-in-flight.template.md](templates/lessons-in-flight.template.md)). The dev
tool reads `## Active` and `## Repeats`, so keep the line shapes exactly:

```markdown
## Active
- [how-to] (paths: `be/internal/orders/**`, `be/cmd/api/routes.go`) Register every new handler in `be/cmd/api/routes.go` in the same story; 3.2 and 3.4 missed it. — L-021 · wave 2
- [how-to] Return money as integer minor units in every new API field. — L-022 · wave 2

## Repeats
- L-021 route not registered: waves 2 and 3 (3.6)

## Needs the user
- CQ-031: the export AC needs the timezone rule decided (wave 2, 3.5 parked)
- `be/cmd/api/main.go` in conflicts of waves 1–3: candidate for bmad:refactor Prep

## Closed
- L-019 held through the batch (closed by epic-3 retro)
```

- `(paths: …)`: Owned Scope globs the lesson applies to. A brief gets a lesson only when its
  paths touch the story's Owned Scope. Leave the paths out only for a lesson that truly applies
  everywhere.
- The text after ` — L-NNN` is for planning. The dev tool strips it, so no id reaches a brief
  or code. Write the lesson itself in plain words, without planning ids, BMAD names or the
  output folder (`publish.mention_bmad: false` applies to briefs too).
- `## Active` has at most 15 lines; each brief carries at most `retrospective.in_flight_max`
  (10), scope matches first.
- The epic retro (Create step 7b) closes every line, and only it promotes.

## Validation checklist

Retro file:
- [ ] Header names epic, window, date, revision, and counts (done / total / cancelled / split)
- [ ] Every evidence line has a pointer to a planning artifact or the user
- [ ] No code-diff, test-run, coverage, velocity, points, or burndown content
- [ ] Previous retro's action items are each marked landed / not landed
- [ ] Feed-forward table present (or "no next epic")
- [ ] Follow-up routes listed (bmad:cq Review / bmad:correct-course / bmad:investigate / none)

Ledger (`lessons-learned.md`):
- [ ] Every entry has an `L-NNN`, status, source, and directive wording
- [ ] IDs are unique and sequential; none reused
- [ ] No duplicates (similar lessons merged with bumped frequency)
- [ ] Common mistakes have frequency ≥ 2; process improvements have a status
- [ ] Every `promoted` entry names where it landed and has a matching decision-log D-ID
- [ ] Nothing duplicates project-context.md verbatim
- [ ] Wave: every in-flight lesson cites a run-notes source, is a how-to (no AC / scope /
      decision change), has paths unless it truly applies everywhere, and has no planning
      id in its text before the ` — L-NNN` tail; plan changes went to CQs.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). L-ID ledger adapted from bmad-swarm (MIT). All methodology credit belongs to the BMAD Code Organization.
