# bmad:adopt-sdd — Reference

## 1. Protect vs adopt

| | `legacy_docs_mode: protect` (default) | `legacy_docs_mode: adopt` |
|---|---|---|
| SDD content | read-only | read-only |
| SDD status markers | untouched | written back from story status (if `sdd_writeback: true`) |
| Work on legacy behavior | planned in SDD format, outside BMAD tracking | planned as BMAD stories citing the SDD |
| `bmad:help`, sprint planning, waves, handoff, night mode | BMAD stories only | all work |
| Legacy code | protected (Legacy Touchpoints + CQ) | protected (unchanged) |

Switching back to `protect` is allowed: the BMAD artifacts stay, write-back stops. Log it
as a D-ID.

## 2. Mapping recipes

| SDD style | Spec | Plan | Task | Status style · Locator |
|---|---|---|---|---|
| **spec-kit** (`specs/NNN-feature/`) | `spec.md` → FR/NFR | `plan.md`, `research.md`, `data-model.md`, `contracts/` → ARCH + ADRs | `tasks.md` lines `- [ ] T012 [P] [US1] …` → stories | `checkbox` · `T012` (`[P]` = parallel-safe hint; `[US1]` = epic grouping) |
| **Kiro** (`.kiro/specs/<feature>/`) | `requirements.md` (EARS "WHEN … THE SYSTEM SHALL …") → FR with the EARS text kept as AC | `design.md` → ARCH | `tasks.md` numbered checkboxes `- [ ] 2.1 …` → stories | `checkbox` · `2.1 ` (include the trailing space or title words to stay unique) |
| **OpenSpec** (`openspec/changes/<id>/`) | `specs/**/spec.md` deltas (ADDED/MODIFIED/REMOVED Requirements) → FR changes | `design.md` → ARCH | `tasks.md` checkboxes → stories; `proposal.md` → epic goal | `checkbox` · task text |
| **Taskmaster** (`.taskmaster/tasks/*.md` or `tasks.json`) | PRD file it was parsed from → PRD | — | each task → story; subtasks → Tasks/Subtasks | `status-line` · `# Task ID: 12` |
| **Home-grown** | as recorded in the conventions table | | | ask when examples disagree |

Granularity: map one SDD task to one story when the task is about a dev-day of work.
Several tiny tasks done together → one story, several map rows pointing at the same
story (each row keeps its own locator, so each SDD marker is still synced). A task
bigger than a dev-day → split into stories; map the task to the **last** story of the
split and note "done when 2.3–2.5 are done" in the map row's target
(`Story 2.5 (covers 2.3–2.5)`).

## 3. Status write-back details

- **BMAD → SDD only.** BMAD story status is the source of truth after adoption.
- `checkbox`: `done` → `[x]`; every other status → `[ ]` (a reopened story un-ticks).
- `status-line`: looks for the first `Status: …` line (bold and list forms allowed:
  `- **Status:** Todo`) from the locator line to the next heading of the same or higher
  level; replaces only the value with the vocabulary word.
- Unique locators: if a locator appears on two lines, make it longer in the map (e.g.
  `T012 [P]` or the task title). Never edit the SDD to make it unique.
- Line endings (LF or CRLF) and every other line are preserved byte for byte.
- Night mode: write-back is refused while a charter is open; run it in the morning.

## 4. Citations in adopted artifacts

- PRD: `### FR-014: Password reset (adopted from specs/003-auth/spec.md#reset)`
- ADR: `**Status:** Accepted (adopted from specs/003-auth/plan.md) · **Decision:** D-012`
- Story Dev Notes: `[Source: specs/003-auth/tasks.md#T021]`, `[Source: specs/003-auth/spec.md#reset]`
- Story header: keep the SDD task ID in the title when it has one: `# 2.3: T021 — Password reset email`

## 5. Export mode details

| Setting | Effect |
|---|---|
| `brownfield.publish: commit` (default) | Nothing special: the BMAD workspace may be committed. |
| `brownfield.publish: export` | Workspace local-only (`.git/info/exclude`); Export writes team-facing content in the project's formats; publish-guard blocks workspace files and BMAD ids in commits; story code markers use SDD ids. |

- **Source of truth after export:** exported spec / task / ADR text is the project's
  document — the BMAD artifact keeps a pointer (`sdd-map.md`) and a later Update reads
  changes back from it. CQ decisions and task status flow one way, BMAD → project.
- **Markers:** `<!-- sync:k1a2b3c4 -->` … `<!-- /sync:k1a2b3c4 -->` (neutral, so nothing exported
  names BMAD; older `<!-- bmad:k… -->` pairs are found by the same key and rewritten as `sync:`), key = first 8 hex of
  sha1 of the BMAD id (`sdd_export.py key CQ-012`). Re-export replaces only the text
  between a pair; text outside markers belongs to people and is never edited.
- **Generated docs** (maps, threat model) start with `<!-- generated:k… -->`; Export
  refuses to overwrite a file at that path that does not start with it.
- **spec-kit clarification format:** `## Clarifications` → `### Session YYYY-MM-DD` →
  `- Q: <question> → A: <answer>` (one line per decided question).
- **Night:** Export is refused while a charter is open.

## 6. Validation checklist

- [ ] `config.yaml`: `legacy_docs_mode: adopt`; `sdd_writeback` set; D-ID logged.
- [ ] `coverage` reports no unmapped file and no unmapped task line (or each is listed
      under "Gaps and conflicts" with a CQ or a reason).
- [ ] Every FR / ADR / story built from the SDD cites its SDD source.
- [ ] Story status mirrors SDD status at adoption; `sync` dry run shows no drift.
- [ ] No SDD file was moved, renamed, or edited except status markers (check `git diff --stat` on the SDD folders: only marker lines changed).
- [ ] `brownfield-check.sh` passes; legacy-code paths go through Legacy Touchpoints.
- [ ] Export mode: workspace excluded locally; every decided CQ and new story is exported; `sdd_export.py leak-check --all` is clean.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). All methodology credit belongs to the BMAD Code Organization.
