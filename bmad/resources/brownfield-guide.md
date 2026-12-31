# Brownfield rules — planning in an existing project

Read this when `brownfield.enabled` is `true` in `config.yaml`. These rules
override a skill's default file names, layout, and templates **for legacy work**.

## Two zones

| Zone | Defined by | How it is planned |
|------|-----------|-------------------|
| **Legacy** | `brownfield.legacy_code`, `brownfield.legacy_docs` | Keep what exists: architecture, folder layout, file names, document formats |
| **New** | `brownfield.new_code` (carve-outs, win over legacy) | The normal BMAD way, documents in the BMAD output folder |

A path in neither list is unclassified. If planned work needs it, ask the user which
zone it belongs to and update `config.yaml` after they answer.

## Before planning anything

1. Read `project-documentation.md` in the output folder, including **Existing Artifact
   Conventions**. Missing → run `bmad-document-project` first.
2. Read the "existing project constraints" in `project-context.md`.
3. Say which zone the work falls in. Work that spans both is planned per zone.

## Classify the work

| Work | Where the plan goes |
|------|---------------------|
| New feature or module | BMAD artifacts in the output folder |
| Fix or extension of legacy behavior | The project's existing spec / plan / task convention, in its existing location |
| New feature that plugs into legacy | BMAD artifacts; legacy-side changes follow legacy conventions and appear as Legacy Touchpoints |

## Writing in the legacy convention

- Read at least two existing files of the same kind first. Match location, file name,
  headings, numbering, language, and status markers.
- No convention recorded, or examples disagree → ask. Never invent one, never fall
  back to the BMAD template.
- Never move, rename, merge, reformat, or convert existing documents to BMAD shape.
- Link to legacy documents from BMAD artifacts; do not copy their content.
- Edit an existing legacy document only when the user asked for that change.
- `bmad-help`, sprint planning, parallel planning, and handoff track BMAD stories only.
  Say so when work is recorded as a legacy-format task.

## Adopt mode (existing SDD under the BMAD plan)

When `brownfield.legacy_docs_mode: adopt`, the project's spec-driven documents (specs,
plans, tasks) become a **cited source** for BMAD artifacts instead of a separate world.
Run `bmad-adopt-sdd`. What changes, for SDD **documents only**:

- Work on legacy behavior is planned as BMAD stories (citing the SDD task and spec), not
  as new SDD-format tasks — "Classify the work" and "Writing in the legacy convention"
  above no longer apply to documents.
- `{outputFolder}/sdd-map.md` maps every SDD file and task to its BMAD target.
- SDD content stays read-only (never moved, renamed, reformatted, converted). With
  `brownfield.sdd_writeback: true`, the mapped task **status marker** is written back
  from story status by `sdd_sync.py sync --apply` — the only edit ever made to SDD files.
- `bmad-help`, sprint planning, parallel planning, handoff, readiness check, and night
  mode cover adopted stories.

Everything about legacy **code** below (Legacy architecture, Legacy Touchpoints, Check)
applies unchanged.

### Export mode (`brownfield.publish: export`)

The BMAD workspace is never committed. What the team needs is written by
`bmad-adopt-sdd` **Export** into the project's own locations and formats — decided CQs
into the spec's clarifications, requirements into the spec, new stories as SDD task
lines, architecture decisions into the plan / ADR folder (if one exists), and
business-process maps and the threat model into `docs/` (`export_docs_dir`). No BMAD id
(CQ-, D-, R-, L-NNN, story numbers) appears in committed files or code: use SDD ids and
readable titles. The publish-guard hook enforces the workspace and id rules at commit.
Export mode also implies `publish.mention_bmad: false`: nothing committed, no branch name
and no PR text mentions BMAD, a `bmad:` skill or the output folder.

## Which skills do not apply to legacy-only work

(Protect mode only — in adopt mode every skill applies.) When all the work is in the legacy zone, there is no PRD, architecture, or story file to
produce, so `bmad-readiness-check` (which requires them) does not apply. Keep using the
project's own review and tracking process.

## Legacy architecture

- Record it in `architecture.md` as **existing, unchanged** current state, citing
  `project-documentation.md`. Design only the new part and the seams between them.
- Add one ADR that locks the legacy architecture and names the seams.
- No planned refactor, restructure, stack change, or "cleanup" of legacy code.
  `bmad-consolidate` follows this: it scans only paths that BMAD stories created, unless
  `consolidate.legacy: true` and a decided CQ name the legacy migrations or tests in scope.
  `bmad-refactor` too: the legacy zone is in scope only with `refactor.legacy: true` and a
  decided CQ naming the legacy paths; each is then a Legacy Touchpoint.
- Shared surfaces change old behavior even when old files do not: database schema,
  API contracts, events, configuration, dependency versions. Any change to one needs a CQ.

## Legacy Touchpoints

When a story must create or modify a path in the legacy zone:

1. Prefer a design that avoids it (adapter, new module, extension point).
2. Otherwise raise a CQ with `bmad-cq`. Its context **names each exact path** and the
   smallest change needed. The user decides — or, with `cq.preflight: auto`, the AI decides
   it Provisionally and the user can reverse it.
3. List each path in both `## Owned File/Module Scope` and the story section below,
   spelled the same way:

   ```markdown
   ## Legacy Touchpoints

   - `src/app/router.ts` — CQ-004 — register the new route
   ```

4. Dev Notes state that the edit is limited to that change and follows the style
   already in the file.

A story with an unapproved legacy path stays `backlog`.

## Check

```bash
sh "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/brownfield-check.sh" <output-folder>
```

Exit 0 pass or disabled, 1 config error, 2 violations. Fix the plan or get the CQ
decided; never edit `brownfield:` just to make the check pass.

The script reads declared story scope only. Also review the plan for what it cannot
see: moved or renamed legacy files, and changes to shared surfaces. Nothing here
controls what a dev tool edits — Dev Notes carry the constraint, and the user verifies
with diffs, regression tests, code review, or edit permissions.

---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Brownfield rules are an extension of this plugin. All methodology credit belongs to the BMAD Code Organization.
