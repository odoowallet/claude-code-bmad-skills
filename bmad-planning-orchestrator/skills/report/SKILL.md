---
name: report
description: |
  Accurate, paste-ready work reports from evidence, for when there is no real Jira key (or
  there is one) and the team still needs exact detail: a story / task comment (goal, what
  changed, each AC with its proof or "not verified", files, migrations, how to check,
  follow-ups), an epic summary, a wave / branch note, a PR description and release notes.
  Facts come only from the story file, the dev tool's Dev Agent Record, read-only git and a
  test report if one exists. Output in Markdown or Jira wiki markup, in the configured
  language, saved under <output>/reports/ for the user to paste. Also manages temporary
  ticket keys (TMP-<story>) and jira-map.md: status, a Jira CSV import file, writing real
  keys back into stories, and a scan that keeps temporary keys out of main.
  Use when the user says "report", "/report", "write the report", "task comment", "Jira
  comment", "epic summary", "PR description", "release notes", "what was done in story X",
  "temporary ticket", "no Jira key", "jira map", "import to Jira", "viết báo cáo",
  "comment vào task", "mô tả PR", "báo cáo epic", "chưa có mã Jira", "jira tạm".
  PLANS and REPORTS only - never posts to Jira / GitHub, runs tests, or changes code or git.
allowed-tools: Read, Write, Edit, Glob, Grep, Bash, TodoWrite
effort: medium
---

# BMAD Report (evidence-based work reports)

**Why:** often there is no real Jira key, and sometimes no Jira at all. The work must still
be reported exactly, in the task, the epic, the branch and the PR. A report that claims
more than the evidence shows is worse than none.

## Scope Law

This skill reads planning files, the Dev Agent Record, read-only git and test reports, and
writes reports under `<output>/reports/`. It does not post anything to Jira, GitHub or Slack,
run or re-run tests, or change code, git or the Dev Agent Record. The user pastes the
reports. If an Atlassian connector is available, a post happens only on the user's explicit
yes for each one.

## Accuracy rules (non-negotiable)

1. Every statement comes from a source. Valid sources are the story, the Dev Agent Record,
   git (commits and files), and the test report. Internally, mark each claim with its source;
   in the pasted text, keep an "Evidence" line per section.
2. **No evidence → "not verified".** Never write "tests pass" without a test report or a
   Dev Agent Record that quotes the result. An empty Dev Agent Record is said plainly.
3. AC status is one of ✅ done (evidence named), ❌ not done, ⚠️ partial, or ❔ not verified.
4. Changes outside the story's Owned Scope, and migrations, are always listed.
5. Do not invent ticket keys, people, dates or numbers. Missing → say it is missing.
6. With `publish.mention_bmad: false`, there is no "BMAD", no `bmad:` skill and no planning ids
   (CQ-/D-/…) in the text. Decisions are written as plain sentences.

## Report types

| Type | Command (facts) | File |
|------|-----------------|------|
| **Story / task comment** | `report_facts.py story <id> [--branch B] [--base BASE] [--tests FILE]` | `reports/story-<id>-<date>.md` |
| **Epic summary** | `report_facts.py epic <N>` (+ the story reports) | `reports/epic-<N>-<date>.md` |
| **Wave / branch note** | `report_facts.py story …` per story of the wave + `parallelization-plan.md` | `reports/wave-<N>-<date>.md` |
| **PR description** | epic facts + story reports + `tickets.py scan --base main` | `reports/pr-<branch>-<date>.md` |
| **Release notes** | the PR report, user-visible changes only | `reports/release-<date>.md` |

Run scripts as `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/report/scripts/<script>" …`.
Section layouts for both formats are in [REFERENCE.md](REFERENCE.md).

## Workflow

1. Which report, which story / epic / branch? Ask only if it is unclear.
2. Collect facts with the script. If git has no branch for the story, report from the Dev
   Agent Record and say so.
3. Write the report in `report.format` (`markdown`, `jira` or `both`) and `report.language`
   (empty means `languages.document_output`). Keep it tight: a task comment fits one
   screen, and a PR description has a summary of five lines or fewer at the top.
4. **UI evidence.** When `<output>/evidence/index.md` exists (written by the dev side), add a
   "Screens" part to story comments and the PR description. For each screen and state, give
   the before / after image paths and the AC they prove. Say that the images are attached by
   hand: nothing is uploaded. A UI story listed there without images is "not verified".
   When `<output>/evidence/tours/` exists, add a "Journeys" part:
   - per journey, its title (never the J-id in plain mode);
   - the steps reached, from the tour images;
   - the ticks the developer made during the walkthrough;
   - the walkthrough notes from the dev run report.
   A journey with no tour images and no ticks is "not verified".
   **Decisions.** Epic summaries and PR descriptions add a "Decisions" part
   for the CQs this work relies on (from `cq-log.md`): the question, the option chosen, who
   chose it (user or AI), why, and the other options in a few words. It is a record, not a
   request: never ask the reader to confirm a Provisional decision. In plain mode, write
   them as sentences without ids.
5. Show it to the user, then save it under `<output>/reports/`. Mention what is "not
   verified" so the user can chase the evidence.
6. Ticket line: the real key from `jira-map.md` / the story, else the temporary key with the
   label "(temporary)", else "No ticket". The report must stand on its own without a key.

## Temporary ticket keys (no real Jira key yet)

- A story carries `**Ticket:** TMP-<story>` (prefix `tickets.temp_prefix`) until a real key
  exists, or `none` when the team has no Jira. A temporary key does **not** block
  `ready-for-dev`.
- `<output>/jira-map.md` (template in `templates/`) holds story / epic → temporary key →
  real key.
- `tickets.py status` lists unresolved keys. `tickets.py csv` writes a Jira CSV import file;
  the user imports it — this skill never creates tickets. After the user fills the real keys
  into `jira-map.md`, `tickets.py resolve` writes them into the stories.
- Keys stay out of code, comments, test and migration names. Temporary keys never reach
  `main`: before the final PR, `tickets.py scan --base main` must be clean, and the
  publish guard blocks a PR into main whose title or body still holds one.
- The final PR (integration branch → main) carries the real keys in its title and body,
  so Jira links it; the report lists story → key.

## Called by

- `bmad:help` suggests a report when a story is `done` and has no report.
- `bmad:parallel-plan` puts these on the final-PR checklist: PR description from
  `bmad:report`, plus `tickets.py scan` clean.
- `bmad:night` may draft reports (read-only sources, writes only `reports/`), for the user to
  review in the morning.

## Reference

- [REFERENCE.md](REFERENCE.md): section layouts (Markdown and Jira wiki), wording rules,
  examples
- [templates/jira-map.template.md](templates/jira-map.template.md)

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow) for evidence-based reporting at the handoff seam. All methodology credit belongs to the BMAD Code Organization.
