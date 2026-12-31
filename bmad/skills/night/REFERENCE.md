# bmad-night — Reference

## 1. Why the pieces exist

| Piece | Problem it solves |
|---|---|
| Charter as a **file** | Compaction at 3am erases context, not files. The floor hook re-reads it on every call. |
| Wake time stored as an **epoch at open** | A timezone string re-parsed later can drift; an absolute instant cannot. |
| **Wake nonce** + marker written by the UserPromptSubmit hook | Only a real user prompt can lift the floor early: an agent cannot fire that hook, and the floor write-protects the marker path. An empty or forged marker without the nonce does nothing. |
| **Fail closed** | A pointer to a missing / unreadable charter keeps the floor armed. |
| **Grace** (default 2 h after the wake time) | If the user oversleeps, the floor stays until they prompt or the grace ends. |
| **Stop hook + tripwire** | Turns "I'm done with this item" into "take the next one"; after two stops with no new planning file the session may stop — idle beats busy-work. |
| **Morning report from durable stores** | Same queue even if the night's session died. |

## 2. The floor (what `night-floor.sh` blocks)

Allowed exception: read-only GitHub CLI for CI results — `gh run list|view`,
`gh pr view|checks|list`, `gh workflow list`. Every other `gh` command is blocked.


- Edit / Write / MultiEdit / NotebookEdit outside `{outputFolder}/`; writes to
  `night/.active`, `night/.human-wake`, `night/.stop-state`, `night/charter-*`,
  `config.yaml`, `handoff-manifest.json`; any edit that adds a `ready-for-dev` status line.
- Bash: privilege escalation; git writes (push, pull, merge, rebase, reset, commit, tag,
  checkout/switch/restore, clean, stash, config, branch deletes…); deletes (`rm`, `dd`,
  `truncate`…); download-pipe-to-shell; package managers, build tools, test runners,
  containers, IaC, cloud and `gh` CLIs; `eval` / `exec` / `source`; `bash -c` and inline
  interpreter code; running any script that is not this plugin's own; redirects, `tee`,
  `sed -i`, `mv`/`cp`/`ln`/`touch`/`mkdir`/`chmod` that touch paths outside the output folder.
- Read-only commands (`ls`, `cat`, `grep`, `find`, `git log/diff/show/status`) pass.
- AskUserQuestion: nobody can answer at night; decide through the Night Ladder or park.

**Permission dialogs** (`night-permission.sh`, PermissionRequest). A dialog nobody answers
would hang the night, so while the charter is open each one gets an answer at once:

| Tool | Answer |
|---|---|
| Edit / Write / MultiEdit / NotebookEdit inside the output folder (not control files / config.yaml) | allow |
| WebSearch (query logged) | allow; deny with `night.allow_web: false` |
| WebFetch (URL logged) | `night.allow_web: search` (default): allow only hosts in `night.web_domains` (a fetched URL can carry project data out and nobody reviews it at night); `true`: any URL; `false`: deny |
| Agent / Task | allow planning agents; deny `isolation` (worktree / remote = git writes) and dev-runner agents — the floor denies the same even when no dialog shows |
| TodoWrite, Skill | allow |
| Bash that `auto-allow.sh` did not approve, MCP tools, reads outside the project, anything else | deny, with "use a planning way or park it; do not retry" |

The session goes on after a deny (no interrupt). Each answer goes to
`night/permission-answers.log` and the morning ledger. Deny / ask rules in settings still win
over an allow. Claude Code runs plugin hooks in the CLI and in the VS Code extension; run the preflight anyway, since a
tool the hook denies is a queue item that does not get done.

It is a **guardrail, not a sandbox**: a determined indirect escape is possible. Its job
is to make the honest path the only easy one and to log every attempt.

## 2b. Pre-approval (ready-for-dev overnight)

The user decides in advance, at Sleep, with the charter flags. The charter is write-protected
at night, so the scope cannot grow. `night_ready.py <story> --audit <report>` is the only path:

| Check | Holds the story when |
|---|---|
| Charter | no open charter, `preapprove` not set, epic not in `preapprove_epics` |
| Status / risk | not `backlog`; `Risk:` critical, by label or score 12+ (the user approves those plans); no or unreadable `Risk:` line |
| Sections | Story, Acceptance Criteria (numbered), Dev Notes, Testing, Owned File/Module Scope empty or with `{{…}}`; no owned path |
| CQs | an unchecked CQ in the story; a CQ the story names that is Open in cq-log.md; any Open CQ whose Affected stories / Where → Stories is blank, `all`, `global`, the story id, a range (`2.1–2.4`), `<epic>.x`, `E<epic>` or a value the gate cannot read (the log is `paths.cq_log`, else `<output>/cq-log.md`); an AI-decided CQ whose `Audit:` is not PASS or does not cite a report under `audit/` whose row for that CQ says PASS, written no earlier than the CQ's last decision (`audited`), or any AI-decided CQ (`none`) |
| Story file | not inside the stories folder (`paths.stories_folder`), a link, or not the only `<id>.*.story.md` there |
| Audit | the report is not the story's own `audit/ready-<id>-<HHMM>.md` (real path) or does not name the story file, not a Stories / Artifact audit, verdict not PASS, does not name the story (file name, or `Story <id>` exactly: 1.1 is not 1.10), or is older than the story's last change |
| Checks | `story_size_check.py` says split; `trace_check.py --partial` errors |

Pass → sprint-status.yaml, then `**Status:** ready-for-dev` in the story (if either step
fails, both files are put back and the story is held), one READY line in `night/ready-log.md`. Fail →
nothing changes, one HELD line with the reasons. The floor accepts the gate only in its exact
form (`bash <plugin>/scripts/py.sh <plugin>/skills/night/scripts/night_ready.py <args>`, one
line, no shell operators), denies every other way to write `ready-for-dev` (Edit / Write,
update-status.sh, sed, redirects; an Edit / MultiEdit / Write is applied to the whole file and
the ready-for-dev lines counted before and after) and lets read-only looks pass. Shell writes
never target a story, sprint-status.yaml, handoff-manifest.json, `audit/` or a glob, and
quotes / backslashes are removed before the text checks. On Antigravity and Copilot a hook
cannot tell the auditor from the session, so the gate stays shut there.

**Ready stories are locked at night.** A story file that is ready-for-dev (before the night
or through the gate) cannot be edited until morning: dev gets it as it was audited. Paths are
compared case-folded on macOS and Windows (`Audit/` is `audit/` there).

**Backstop at dawn.** The floor reads command text, so some trick may still get past it. At
Sleep `night-charter.sh open` records the stories ready-for-dev at that moment
(`night/ready-at-sleep.txt`, write-protected). The morning report
(`ready_check.py verify`) lists every story ready-for-dev now — in its story file or in
sprint-status.yaml — that was not ready at Sleep and has no READY line from the gate, under
**READY-FOR-DEV WITHOUT THE GATE**, on top, together with stories changed after their READY
line and stories ready at Sleep whose file changed tonight. A night handoff (`+handoff`) is checked the same
way when it is written: it may list only those two sets, and only as a whole-file Write. Audit reports: at night
only the `readiness-auditor` subagent may write under `audit/` (the floor reads the hook's
`agent_type`); the session's own Write there and any shell write there are denied, so a PASS
the session wrote itself cannot open the gate. With `ready-for-dev+handoff` the floor also lets
`handoff-manifest.json` be written. The dev run itself never starts at night from here.

## 3. Initiative (when the queue runs out)

`queue-only` → write the report and stop. `planning` → pick the best item from these
sources, in order, citing the source in `night/progress.md`:

0. **Test signals** (`testing.nightly_ci: true`): read the latest nightly CI run on each open
   integration branch, read-only — `gh run list --workflow <testing.nightly_ci_workflow>
   --branch <integration> --limit 2` and `gh run view <id> --log-failed`. Take the failing
   test files and the source files in their stack traces, run
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/night/scripts/test-signal-map.py" --paths …`,
   and write `night/test-signals.md`: per failure, the suspected wave / story, conflict-zone
   hit, flaky? (failed in only one of the last two runs). For real failures, open a
   `bmad-investigate` case file and draft a fix story (`backlog`, never `ready-for-dev`).
   Never re-run CI, never run tests.
1. Items newly unblocked by work done tonight (not by decisions — those wait).
2. `bmad-readiness-check` / `readiness-auditor` on artifacts changed tonight.
3. `bmad-elicit` Validate on the weakest sections of the PRD / architecture.
4. Claim decay: `scripts/claims-lint.sh <artifact> --decay` on artifacts with claims tables.
5. `bmad-cq` evidence check: a provisional CQ whose assumption new evidence contradicts →
   write the evidence into the CQ History and list it as a possible reverse; never confirm
   or reverse (that stays the user's), and never list decided CQs for confirmation. New Open
   CQs are auto-decided Provisionally when `cq.preflight: auto`.
6. `bmad-advisory` Reopen-scan: list rejected R-records whose trigger may have fired.
7. `scripts/scope-conflict-check.sh` across backlog stories; fix overlaps in drafts.
8. `bmad-retrospective` draft for an epic whose stories are all `done`.
8a. **Reports** (`bmad-report`): draft the task comment for stories that are `done` without a
   report, and the PR description for a batch whose stories are all done. Read-only sources;
   writes only `reports/`. Nothing is posted; the morning reviews them.
8b. **Consolidation** (`bmad-consolidate`):
   - **Verify** first: when `consolidation/baseline.json` and `after.json` exist and the
     plan's Verification table has no verdict for them, run `consolidate_check.py compare`
     and record the verdict. A FAIL becomes a morning item: a CQ for a test missing from
     Approved removals, and a `backlog` fix story draft via `bmad-correct-course` for a
     schema difference or an unprotected AC.
   - **Scan** when `bmad-help` reports `CONSOLIDATE_DUE`: run the read-only scan, confirm the
     findings by reading the files, and draft `consolidation-plan.md` and the cleanup
     stories as `backlog`.
   - Night Ladder for its decisions: merging identical tests, deleting tests of code whose
     removal a story or D-ID records, and re-enabling a skipped test are tactical. The
     migration cut-off, squashing anything a data-keeping environment applied, removing an
     AC's only test, and dropping or moving a data migration are **Rung 3 — PARK** (Open
     CQ + brief). Their stories stay `backlog`; the night never fills Approved removals
     with a strategic row.
8c. **Refactor** (`bmad-refactor`), only when queued: Scan or Prep (read-only scanner and
   `git log`, writes only `refactor/`), confirm the findings by reading the code, draft the
   plan's findings and options and the stories as `backlog`; Verify when `scan-after.json` or
   `after.json` is new. The target structure, every Approved API change, deleting code, a
   move without a shim and anything in the legacy zone are **Rung 3 — PARK** (Open CQ +
   brief). A Verify FAIL becomes morning items, never a re-run.
9. **Test-policy upkeep:** re-run `bmad-parallel-plan` Update for batches whose stories
   moved today (fresh conflict zones and per-wave test tables); have `readiness-auditor`
   check every story names tests for each AC and has a Run policy line; build the
   final-PR readiness list per batch (stories not done, `final_pr_requirements` present).

Never: speculative new epics, scope the user did not ask for, anything that needs a
decision to be useful.

## 4. Fork format (Rung 1)

```
night/forks/<slug>/
  README.md     ← the question, both options in 3 lines each, recommended pick, what changes
  A-<name>.md   ← the complete draft (e.g. the architecture section, or the story set) for option A
  B-<name>.md   ← same for option B
```
In the morning the chosen draft is merged into the real artifact and logged as an
accepted D-ID; the other is deleted by the user (not by the night).

## 5. Parked brief format (Rung 3, ≤10 lines)

```
# <question in one line>  (CQ-NNN)
Claim: …
Evidence: <checkable pointers>
Cost both ways: <choose A now vs later> / <choose B now vs later>
Recommended call: …
Default if you say "go with your recommendation": …
Blocked tonight: <items parked with it>
```

## 6. Progress file

`night/progress.md` (append-only during the night): one line per event —
`HH:MM · started | done | forked | proposed D-NNN | parked CQ-NNN | tripwired · #<n> <item> · <pointer>`
(a new night moves the previous file aside to `progress-before-<date>.md`),
where `#<n>` is the item's number in the charter queue (initiative items: `#i<n>`). `bmad-status`
counts the queue items with a finishing event (done, forked, proposed, parked, tripwired) for
the night's %, and flags an item `started` 90+ minutes ago with no finishing event.
The morning report's section 5 is reconciled against it at dawn.

## 7. Limits

- The session must stay open: a terminal left running (CLI), or the VS Code window with
  that Claude tab left open (extension). Night mode does not schedule itself; it keeps an
  open session working.
- Use accept-edits (or an allow-list) so writes inside the output folder don't wait on
  permission prompts all night.
- The night draws the same usage quota as day work.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Adapted from bmad-swarm's night mode (MIT). All methodology credit belongs to the BMAD Code Organization.
