---
name: bmad-adopt-sdd
description: "BROWNFIELD planning: bring an existing project's spec-driven documents (SDD — specs, plans, tasks; spec-kit, Kiro, OpenSpec, Taskmaster, or a home-grown convention) UNDER the BMAD plan instead of beside it. Reads the SDD as a cited SOURCE, builds or extends prd.md, architecture.md, epics and stories from it, records every SDD item in sdd-map.md, raises CQs for gaps and conflicts, and — when enabled — writes story status back to the SDD task markers so people and tools that read the SDD stay current. SDD content is never moved, renamed, reformatted, or rewritten; only mapped status markers. Use when the user says \"adopt our specs\", \"bring the existing SDD into BMAD\", \"apply BMAD to our spec-kit / Kiro / OpenSpec docs\", \"map our tasks to stories\", \"one plan for old and new\", \"sync status back to the SDD\", \"SDD coverage\", \"áp BMAD vào SDD cũ\", \"dung hoà BMAD với SDD\", \"nhận SDD vào BMAD\", \"đồng bộ trạng thái về SDD\".…"
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/adopt-sdd/`; a relative path below means that folder.

# BMAD Adopt SDD — one plan for old and new

Without this skill an existing project's SDD stays a separate world: BMAD plans only new
work, and `bmad-help`, sprint planning, parallel waves and handoff never see SDD tasks.
Adoption makes the SDD a **cited source** for BMAD artifacts, so every piece of work —
old or new — is planned, sequenced, and handed off the BMAD way, while the SDD files
stay in place and keep their status current.

## Scope Law (read first)

- Planning only. Reads SDD documents and (read-only) code; never writes code.
- **SDD content is read-only.** Never move, rename, merge, reformat, translate, or convert
  an SDD file. The only edit ever made to it is the status marker of a mapped task, by
  `sdd_sync.py sync --apply`, when the user enabled write-back.
- Legacy **code** stays protected exactly as in `resources/brownfield-guide.md`.
- Gaps and contradictions in the SDD become CQs (`bmad-cq`) — never guesses.

## Prerequisites

1. `bmad-document-project` has run: `project-documentation.md` → **Existing Artifact
   Conventions** records the SDD kinds, locations, status markers, and examples read.
2. `config.yaml` → `brownfield.enabled: true` with `legacy_docs` listing the SDD folders.
3. The user confirmed adoption. Write these keys in the `brownfield:` block and log a
   strategic D-ID ("Adopt SDD into BMAD; write-back on|off"):
   ```yaml
   brownfield:
     legacy_docs_mode: adopt      # protect (default) | adopt
     sdd_writeback: true          # adopt only: write story status back to SDD task markers
   ```

## Adopt (first pass)

Use TodoWrite with these steps. Fan out read-only subagents per SDD feature folder when
there are many.

1. **Inventory.** Read every file under `legacy_docs`. Classify each as spec / plan /
   task / other. Copy the status vocabulary from the conventions table.
2. **Map.** Create `{outputFolder}/sdd-map.md` from
   `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/adopt-sdd/templates/sdd-map.template.md`: one row
   per spec/plan file and one row per task (Locator = text that appears on exactly one
   line, usually the task ID). Pick the Status style per file: `checkbox` (`- [ ] T012`),
   `status-line` (`Status: Todo` under the task heading), or `none`.
3. **Requirements.** For each spec: add or extend FR/NFR in `prd.md` (or `tech-spec.md`
   on Quick Flow), each citing `[Source: <spec path>#<anchor>]`. Keep the SDD's IDs in
   the text when it has them. Do not invent requirements the SDD does not state.
4. **Architecture.** For each plan: record its decisions in `architecture.md` as
   **existing, adopted** decisions (ADR per significant choice, `Status: Accepted
   (adopted from <plan path>)`) and log each as a D-ID with `Source: SDD <path>`.
   Contradictions between plans, or between a plan and the code → CQ.
5. **Epics and stories.** Group tasks into epics; compile one story per task (or per
   small group of tasks done together) with `bmad-epics-and-stories` rules: Owned
   File/Module Scope, Risk, named Blocked-by edges, Dev Notes citing the SDD task and
   spec. Story status mirrors the SDD status (a task already done → story `done`, Dev
   Agent Record "completed before adoption"). Legacy-code paths still need Legacy
   Touchpoints + decided CQs.
6. **Test requirements.** Copy what the SDD / constitution / plans require to pass (full
   suite, e2e, coverage gate…) into `testing.final_pr_requirements`, each with its source.
   Under the BMAD test policy these run once, on the final PR — say so to the user.
7. **Gaps.** List in the map's "Gaps and conflicts" and raise CQs: tasks with no spec,
   specs with no task, duplicate or conflicting statements, unclear status.
8. **Check.** Run Coverage (below) until nothing is unmapped, then
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/brownfield-check.sh" {outputFolder}` and offer
   `bmad-readiness-check`.

## Update

New or changed SDD items since the last pass (someone kept writing SDD): run Coverage,
map the new items, extend PRD / architecture / stories, never renumber existing rows.
A changed SDD spec that alters an adopted story's contract → `bmad-correct-course`.

## Coverage

```bash
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/adopt-sdd/scripts/sdd_sync.py" coverage
```
Lists unmapped SDD files, task lines with no mapped locator, map rows pointing at
missing files, FR IDs missing from the PRD, and stories that do not exist.

## Sync (status write-back)

Run after story statuses change (the dev tool moves stories to in-progress / review /
done; planning moves them to ready-for-dev):
```bash
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/adopt-sdd/scripts/sdd_sync.py" sync          # dry run
bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/adopt-sdd/scripts/sdd_sync.py" sync --apply  # write
```
Show the dry run to the user first; apply when they agree (or when they have said "always
sync"). The script edits only the mapped marker, refuses when write-back is off or a
night charter is open, reports (never guesses) a locator found zero or several times, and
logs every change to `{outputFolder}/sdd-sync.log`. With `testing.full_suite: final-pr`, a
`done` story is written to the SDD as **review** (checkbox stays `[ ]`) until the final PR
passed: then run `sync --apply --final-pr-passed`. BMAD is the source of truth for
status: an SDD marker changed by hand is overwritten on the next sync — say so.

## Export (`brownfield.publish: export`)

The BMAD workspace stays on this machine; the team only ever sees the project's own
formats. Run Export after decisions change and **before handoff**.

1. **Setup (once):** `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/adopt-sdd/scripts/sdd_export.py" setup`
   — adds the output folder and `CLAUDE.local.md` to `.git/info/exclude` (local, never
   `.gitignore`), warns about already-committed workspace files and BMAD lines in
   `CLAUDE.md` (move them to `CLAUDE.local.md`).
2. **Write, in the project's format and location** (from *Existing Artifact Conventions*
   and `sdd-map.md`; no convention → ask, never invent a location):

   | What | Where / how |
   |---|---|
   | Decided CQs (Provisional / Confirmed) | the feature spec's clarification section (spec-kit: `## Clarifications` → `### Session YYYY-MM-DD` → `- Q: … → A: …`) |
   | New / changed requirements | the feature spec, in its own requirement format and numbering |
   | Architecture decisions | `plan.md` / `research.md`, or the ADR folder **only if the repo has one** |
   | New stories | task lines in the feature's tasks file with the **next SDD task ID**; add the row to `sdd-map.md` so Sync covers them |
   | Business-process maps, threat model | `sdd_export.py docs` (dry run, then `--apply`) → `<export_docs_dir>/business-processes/`, `<export_docs_dir>/security/` |

   Rules: show the proposed text / diff first and write after the user agrees; write
   **readable text, never BMAD ids** (CQ-/D-/R-/L-NNN, story numbers) — use SDD ids and
   titles; wrap every exported block in an opaque marker from `sdd_export.py key <id>`
   (`<!-- sync:k… -->` … `<!-- /sync:k… -->`; an older `<!-- bmad:k… -->` pair is read the
   same way and rewritten as `sync:` on the next Export) so a later Export updates it in place and
   never touches text people wrote; log each export in `{outputFolder}/export-log.md`.
3. **Code markers:** story Dev Notes tell the dev tool to mark provisional code with the
   **SDD task id** (`T021 provisional`), never a CQ id.
4. **Check:** `sdd_export.py leak-check --all` before the user commits. The publish-guard
   hook also blocks `git add` of the workspace and commits with BMAD ids in added lines.

## Integration

- `bmad-help` routes here when SDD markers drift from story status (`SDD_DRIFT`).
- In adopt mode, `bmad-readiness-check`, sprint planning, `bmad-parallel-plan`,
  `bmad-handoff`, and `bmad-night` cover adopted stories like any other story.
- `bmad-retrospective` may cite SDD tasks through their stories.

Details, convention recipes (spec-kit, Kiro, OpenSpec, Taskmaster), and edge cases:
[REFERENCE.md](REFERENCE.md).

## Validate runs on a stronger model

The planning session runs on sonnet. **Validate** (and any "review / check this
artifact" request) is delegated to the `readiness-auditor` subagent, which runs on opus
in its own context: spawn it with domain `artifact`, the artifact path(s), this skill's
`SKILL.md` (and `REFERENCE.md` if it holds the checklist) as the checklist source, and a
report path `{outputFolder}/audit/validate-<artifact>-<date>.md`. Present its verdict and
findings; apply fixes only after the user agrees. Do not validate inline on the session
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 3), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

This skill exists only for brownfield projects. Read and follow
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/brownfield-guide.md` — its "Adopt mode" section replaces
"protect" rules for SDD documents only; every rule for legacy code still applies.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Extension of the plugin's brownfield support; builds on upstream `bmad-document-project`. All methodology credit belongs to the BMAD Code Organization.
