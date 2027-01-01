# Changelog

All notable changes to the **BMAD Planning & Orchestrator** plugin are recorded
here. The plugin tracks the **BMAD Method** by the BMAD Code Organization (v6.x up to
0.48.1; v6.12 with selected v7.2 ideas from 0.49.0); each release notes the upstream line it follows.

## [0.59.1] — 2027-01-02

### Changed
- `bmad:investigate` given a folder or a file with several bug reports no longer asks which one to start with: it names
  `/dev-runner:fix-list <path>` (dev-runner 0.34.0), which sorts them all. Missing features come back through `/bmad:correct-course`.

## [0.59.0] — 2027-01-01

### Changed: writing stories ends with stories the dev tool can take
In a large project over a hundred author-agent runs wrote a whole backlog of drafts, two audits ran, and nothing was
ready for dev. The skill stopped at drafts, and 25 of 30 agents on a light model returned nothing and were simply started again.
- **Audited go** for `bmad:epics-and-stories` (`plan_go.py start --audit`; typing the command for a batch, an epic or the
  backlog opens it): up to 8 stories at a time go through writing, free checks, independent audit, fixes and one re-check.
  The script makes those that PASS `ready-for-dev` in the story, `sprint-status.yaml` and `epics.md`. Nothing new is
  written while written stories still wait for their audit, so a go that is interrupted leaves ready stories behind.
- **PASS must be newer than the last edit.** Still open after `audit.max_rounds` → left out with its report; accepted
  CONCERNS: `plan_go.py accept <id> --why "D-NNN"`. A FAIL cannot be accepted.
- **No paying for the same failure again.** The step names the model for each agent on Copilot / Antigravity, and
  three rounds without any change leave the stories out.
- `bmad:parallel-plan` no longer makes a story ready whose last audit says FAIL. It still does not audit by itself.
- The report starts with "N ready, M not ready". `story-author` checks paths, symbols and scope before it returns.

### Fixed
- `ready_now.py` listed stories as ready that `sprint-status.yaml` already had at `in-progress`, `review` or `done`, or
  that a `merge story` commit had brought in.
- A story counted as done when an earlier plan in the same repository had merged another story with the same number, and
  was silently left out. Merges older than this plan's first decision no longer count (`board.py`).
- `validate-skill.sh` stopped at its first warning, so the scope check never ran for that skill, and reported missing
  fields at random on a busy machine.
- `update-status.sh story` deleted the comments on the `status:` and `last_updated:` lines.

## [0.58.2] — 2027-01-01

### Fixed: the plan still went round, because the model never started the driver
In the same project the model read "run `plan_go.py start`", did not run it, and opened about 40 new questions which it
parked itself with "compare with the base first". "Decide them all" then answered that none could be decided.
- **Typing the command opens the go.** A UserPromptSubmit hook reads `/bmad:parallel-plan [đợt 2]` (also `chốt đợt 2`, and
  `/bmad:epics-and-stories` for a batch or the backlog), runs the driver itself and ties it to that tab, so the Stop hook
  works whatever the model does. "stop" / "dừng" closes it.
- **A check is not a reason to park.** The go and "decide it all" decide parked questions on their recommendation too. Left
  out: a failed audit, a conflict with an accepted D-ID, and with `cq.preflight: auto` a fact only the user has.
- A go raises no new questions, and takes at most 15 questions per step.
- The next-step line stays quiet while a go is open: it named another step than the driver.

## [0.58.1] — 2027-01-01

### Fixed: "plan parallel" still stopped halfway
In a real run (Copilot) the model finished one story per turn and reported back, so nothing was handed off.
- New `skills/parallel-plan/scripts/plan_go.py` holds the plan instead of the prompt: it makes every complete story
  `ready-for-dev` itself, names the one next step, hands off what is ready first, and a **Stop hook** sends the tab back to
  work until all of the scope is handed off or left out with a reason. A story tried 3 times without a change is left out,
  so it always ends. `plan_go.py end` stops it.
- Complete drafts were held back for reasons that do not matter to the dev run: a size a little over the limit (now only
  above twice), trace errors of other stories, and "LOCKED" sections of stories that are still drafts.
- Ticked decisions in Clarifications (`- [x] D-012`) no longer count as built tasks.
- "Blocked by: none; 2.1 already merged" names no dependency. `trace_check.py` finds citations in `context/`.

## [0.58.0] — 2027-01-01

### Changed: two skills renamed
- `bmad:handoff` → **`bmad:dev-handoff`**, `bmad:research` → **`bmad:planning-research`**, on every host. GitHub Copilot
  lists plugin skills by their bare name, so a project's own `handoff` or `research` skill hid ours and the
  command did not work. "bmad handoff" and "bmad research" in words still reach the new skills.
- `handoff-manifest.json`, `dev-run-prompt.md` and `research-report.md` keep their names and format.
- Copilot edition: when a project skill hides a plugin skill, the agent reads the plugin's own `SKILL.md`.

### Changed: "plan parallel" goes all the way
- `bmad:parallel-plan` in one go: counts what is missing, decides the open CQs, finishes the stories, plans the
  waves and hands off. Then only `/dev-runner:run` is left. A story that cannot be completed is left out with its reason.
- **Batches.** `batches.md` fixes which stories belong to batch 2, 3, …; "chốt đợt 2-12" takes them in order, one
  run and one PR per batch. `board.py --batch 2-4`; `build-dependency-graph.py --only <ids>`.

### Fixed: waves
- The planner did not read `- **Blocked by:** …` as the story template writes it, and chained all stories of an
  epic one after another. It now uses the declared dependencies; only a story without that line is chained.
- Ids with a slug in `sprint-status.yaml` were not matched, so finished stories could be planned again.

### Added: `/bmad:status` shows the board
- New `scripts/board.py` (read-only): every story in one column (done, running, stuck, handed off, ready, waiting,
  undecided, unfinished, not written), per epic and per wave, with the open CQs and the next command for each group.
- A merged story counts as done (dev run state or a `merge story X.Y` commit) even when its status was not updated.

## [0.57.0] — 2026-12-31

### Added: `bmad:ux`, which colours to take
- A Figma / artifact / image that shows several palettes or versions: the skill asks which one, with the colour
  codes, and never mixes them. The board and the D-ID keep the pick (`sources[].variant`).
- New role for a source, **Colours only** (`role: "colors"`): its palette, our layout, type and components. On an
  existing board only the tokens change; no screen is redrawn.

## [0.56.2] — 2026-12-31

### Added
- `config.yaml` template: `evidence.look` (dev-runner 0.32.0). `bmad:ux` Update says how screens that are
  already built get the new design; a claude.ai artifact link is a design source like a Figma link.

## [0.56.1] — 2026-12-31

### Added
- `config.yaml` template: `dev_runner.test_go_timeout` and `dev_runner.test_go_split` (dev-runner 0.30.0).

## [0.56.0] — 2026-12-31

### Fixed: models on Copilot and Antigravity
- `sonnet` / `opus` do not exist there, so agents failed or reviews silently ran on the small model Auto had
  picked. New `scripts/host_models.py` (`show`, `check`, `set`) reads the live model list of the account
  (Copilot: over `copilot --acp`; Antigravity: `agy models`; no model is called), takes the newest model of the
  preferred lines, and saves the choice per machine. No model version is hardcoded; a choice of the user stays. `bmad:handoff` step 5b and `bmad:preflight` use it.
- The manifest keeps the role names, so one plan runs on every host. No schema change.
- An account limited to Copilot Auto gets no model card and one audit round. The script also names the active
  `gh` account, because Copilot CLI uses it when it has no login of its own.

## [0.55.0] — 2026-12-31

### Changed: the short way to code
- **Partial handoff.** The router waited until every story was ready, so one open CQ held back all the
  complete ones. Complete stories now go to `bmad:handoff` at once and planning goes on beside the dev
  run. New `skills/help/scripts/ready_now.py` leaves out stories behind an unplanned one, with an
  undecided CQ, or with ticked tasks (built, status outdated).
- **`/bmad:next go`** runs every planning step up to the handoff on the recommendations, without
  questions in between (`resources/decision-flow.md` §8). It plans only the feature named, and an
  existing spec is sharded straight into stories.
- **`/bmad:next` runs the step** instead of asking "run it?" each time.
- `audit.max_rounds` defaults to **2** (was 3); `audit_round.py --go` allows one. Existing
  projects keep the value in their `config.yaml`.
- `bmad:init` sizes the track on the work planned now, not on the repository.

Tracks BMAD Method **v6.12** (unchanged).

### Changed: decide once, then move (Claude Code, Antigravity, Copilot)
- New `resources/decision-flow.md`, followed by `bmad:cq`, `bmad:next`, `bmad:readiness-check`,
  `bmad:epics-and-stories` and the validate loop: one table for everything open, a
  recommendation for each, "chốt hết" / "approve all" = yes to all of them, no second confirmation.
- `bmad:cq` gains **Decide all** and **Sync**. A CQ whose audit failed twice is **parked**
  (`- **Parked:** …`): it holds its own stories only.
- A gate the user accepts with open findings is recorded as a D-ID and stops blocking later steps.
  Its verdict is never rewritten.
- `bmad:cq`, `bmad:handoff`, `bmad:help` and `bmad:night` descriptions shortened to under 1024 characters: the Antigravity and Copilot builds cut the
  old one, and its trigger phrases were lost.

### Fixed: loops
- The router counted unticked `- [ ] CQ-NNN` boxes in stories even when `cq-log.md` had the decision, so it led back
  to `bmad:cq` with nothing to decide. New `skills/cq/scripts/cq_sync.py` compares both and repairs
  the boxes. `CQ-?` placeholders, which nothing counted before, now block their story.
- The router said `bmad:init` for a project that was set up when it was given the project root, or
  when the output folder has another name. It now finds the planning folder.
- Enterprise: a missing `devops-plan.md` / `threat-model.md` is a note once stories are
  `ready-for-dev`, not the next step forever.

### Changed: one set of commands
- Copilot uses the Claude Code names: `/bmad:prd`, `/dev-runner:run` (they were `/bmad:bmad-prd`,
  `/dev-runner:dev-runner-run`). `bmad next` typed without a slash works on every host. Antigravity has no
  plugin namespace and keeps `/bmad-prd`.

## [0.54.0] — 2026-12-28

Tracks BMAD Method **v6.12** (unchanged).

### Added: lessons while the dev tool runs (`bmad:retrospective` Wave)
- New intent **Wave**. It reads the dev tool's `run-notes/wave-<n>.json`, written when a wave
  closes, and draws sourced L-IDs (`observed`) without stopping the run:
  - **how-to** lessons (no AC, scope or decision change) go to `lessons-in-flight.md` under
    `## Active`, with the paths they apply to;
  - **plan changes** become CQs under `## Needs the user`, and are never applied;
  - one-offs are recorded only;
  - a lesson broken again moves to `## Repeats`;
  - a file in conflicts of 2+ waves is noted for `bmad:refactor` Prep.
- The epic retro (Create step 7b) reads the run notes, closes every in-flight lesson with its
  outcome, and counts repeats toward promotion. Only the epic retro promotes.
- New template `lessons-in-flight.template.md`; REFERENCE.md documents the run-notes events,
  what counts as a lesson, the file's line shapes, and a checklist item.
- Handoff manifest **1.11**: optional `runPolicy.lessons` (`waveNotes`, `draw`, `notesDir`,
  `inFlight`, `maxLines`), from the new `config.yaml` → `retrospective:` (`wave_lessons: true`,
  `in_flight_max: 10`). Schema, template, SKILL and REFERENCE are updated; older dev tools
  ignore the field.
- README, skill catalog, method mapping and the Vietnamese guide (section 7, "Rút kinh nghiệm
  ngay trong lúc chạy").

## [0.53.0] — 2026-12-28

Tracks BMAD Method **v6.12** (unchanged).

### Added: `bmad:refactor` — analyze the source, plan the restructure
- New skill that reads the code (read-only) and plans how to reorganize it, as stories that
  change no behavior. Intents: **Scan**, **Target**, **Prep**, **Verify**, **Validate**.
- New read-only scanner `skills/refactor/scripts/refactor_check.py`:
  - `scan` reads source files and `git log`, and lists candidates with an evidence grade:
    - R1 large file, R2 long function, R3 god file;
    - R4 import cycle (file, module, Odoo addon); a module cycle names its weakest edge, the
      cheapest place to cut;
    - R5 duplicated block (all copies in one finding), R6 layer-rule violation;
    - R7 churn hotspot, R8 change coupling across modules, R9 misplaced file;
    - R11 Odoo addon importing another addon it does not depend on.
  - Imports are resolved for Python, JS / TS (each app's `tsconfig` paths), Go (`go.mod`) and
    Dart (`pubspec.yaml`). A monorepo's apps are found by their manifests, and modules are
    named inside each app.
  - It also records modules (files, lines, fan-in, fan-out, instability), every file's
    public names, a Mermaid module graph and the modules without tests.
  - `diff` compares two scans:
    - FAIL: a new cycle or layer violation, a public name lost outside the Move map and
      Approved API changes, or a `remove` shim still present;
    - WARN: a targeted finding still reported, or a shim callers still import.
  - `compare` reads the dev tool's `baseline.json` / `after.json` (tests, characterization
    outputs, interfaces). A test that moved is matched through the Move map. Failures already
    present at baseline are listed, never blamed.
- `refactor/refactor-plan.md`:
  - goal, current structure and graded RF-NN findings;
  - 2–3 target-structure options; the user picks one (strategic D-ID, an ADR when
    `architecture.md` exists);
  - machine-read Layer rules, Move map and Approved API changes;
  - a safety net, and stories in expand → migrate → contract waves. Shims keep callers
    working, so the migrate stories run in parallel. The contract wave adds a boundary guard
    in CI.
- Every refactor story carries a behavior contract as LOCKED ACs. It never mixes in a feature
  or a fix. The batch runs on its own integration branch (`integration/refactor-<date>`).
- **Prep** plans only the refactors an upcoming epic needs, as foundation stories in that
  epic's wave 1.
- Wiring:
  - `config.yaml` → `refactor:` (paths, exclude, module depth, thresholds, legacy);
  - `bmad:help` map and next-steps; the `story-author` rules for refactor stories;
  - `bmad:parallel-plan`: refactor batches, and a pointer to Prep when one decoupling
    story is not enough;
  - `bmad:night` (Scan / Prep / Verify are night-safe; the target, API changes and
    deletions are parked);
  - brownfield protect mode (legacy zone only with `refactor.legacy: true` and a decided CQ);
  - README, the skill catalog and the Vietnamese guides (section 7g).

## [0.52.0] — 2026-12-27

Tracks BMAD Method **v6.12** (unchanged).

### Added: `bmad:ux` draws on a stronger model the user picks
- New planning subagent `ux-designer` draws the design directions, the prototype screens and
  the UX board, renders and screenshots them, looks at the shots and fixes what is off (at most
  three rounds), then reports in ≤ 20 lines. It never talks to the user, picks a direction or
  records the review verdict.
- New card 3 in `bmad:ux`, "who draws?", lists the models with a recommendation: Opus for
  Create, Expand, a new direction or flow, or more than 3 screens; Sonnet for an Update of at
  most 3 screens with no new direction or tokens; Fable on request (strongest, most costly).
  Haiku is never offered.
- New config `help.ux_design_model: ask | opus | sonnet | fable` skips the card; at night
  `ask` means opus.
- The planning session keeps its model (no `model:` on the skill), so its prompt cache
  survives; the review gate stays on opus through `readiness-auditor`.
- Large boards can run one designer per app or stage (at most 3 at once, each owning its own
  screen files).
- Antigravity and Copilot editions: rules for the model card (Antigravity: the agent's own
  model; Copilot: pick the tier in the model picker).

## [0.51.1] — 2026-12-27

Tracks BMAD Method **v6.12** (unchanged).

### Fixed: what a trial of `bmad:ux` on a real project found
- Setup flows were always labelled "master data" ("Dữ liệu nền"), so a daily flow such as
  opening the day looked like master data. They are now labelled "Setup" / "Chuẩn bị".
- A board that draws only a slice of a large project warned about every journey left out.
  New `outOfScope` (ids, or `{id, why}`) lists them on purpose; the overview shows the list.
- A need made by a journey not drawn on the board had to be written as `outside: …`. Now
  `J-11 step 4` is accepted when J-11 is in `journeys.md` or `outOfScope` (a warning when it is
  in neither list), and the board shows "not on this board".
- Kit: a badge leading a list row (step number, ✓) is a fixed circle, so the text after it
  lines up.
- The rendered board and the kit named BMAD (a header comment, a `data-bmad-h` attribute, the
  kit's comment), which breaks `publish.mention_bmad: false` when a board is exported into the
  project. They no longer do (`data-board-h`).
- Kit: the brand in a dark sidebar was drawn in the body text colour and could not be read.
  Text in `.ui-sidebar` now uses the nav colours.
- The directions view ended its subtitle with a stray "·" when no decision was recorded. It now
  reads screen · state shown · decision (when there is one).
- Two setup flows that need each other at different steps (devices → accounts → devices) were
  reported as a dependency cycle. A need can now say `forStep` (from which step it applies), and
  `check` looks for cycles step by step; a real deadlock is still an error, and the message names
  the steps.
- `shots` stopped a long board view after 8 bands without saying so, and a reviewer reading the
  shots missed the end of long flows. The cap is now 24 bands, and a view longer than that is
  reported (`truncated` in `shots/report.json`, a `check` warning).

## [0.51.0] — 2026-12-27

Tracks BMAD Method **v6.12** (unchanged).

### Changed: `bmad:ux` makes UX right, logical and good-looking before any story
The old skill went from the PRD straight to tokens and grey ASCII / box wireframes, studied
nothing first, never looked at what it drew, and grouped screens by module in an 8,000-line
document nobody could review. The dev side builds what it sees, so grey or ugly prototypes
became ugly apps. Now:
- **Business flows first**: stages in working order, setup / master data before the main flows,
  every main flow's "needs first" with the flow that makes it (from `journeys.md`,
  `system-setup.md`, `flow-catalog.md`). A need made by a later stage, a need nobody makes, or a
  cycle is an error.
- **Sources with roles**: Figma, images, web pages, the current UI and domain documents, each
  "match exactly" (binding) or "reference only"; several at once. Binding screens are rebuilt to
  match and shown next to their source; missing screens are drawn in the same style.
- **Study before drawing**: 3–5 similar products / industry patterns (take / avoid), a heuristic
  evaluation of the current UI (Nielsen + visual hierarchy, spacing, type, colour, density), a
  style profile, and 2–3 **design directions** rendered on the key screen for the user to pick
  (D-ID). New `ux-research.md` notebook (template). `help.ux_references: web | user | off`.
- **Prototype kit** (`skills/ux/templates/ux-kit.css`): app shells, cards, tables, forms,
  badges, dialogs, drawers, empty states, icons, all driven by tokens, touch and office
  density, RTL-safe. Screens are HTML fragments with `<!-- state: … -->` markers and shared
  shells; raw colours and font sizes are flagged. DESIGN.md now uses the kit's token names, and
  the check fails when DESIGN.md and the board disagree.
- **The UX board** (`ux/ux-board.html`, data `ux/board.json`), one self-contained page:
  overview with the business flow map and the needs table, one storyboard per flow (screen, what
  the user does, what the system shows, branches hanging under their step), one page per screen
  (state tabs, compare with source, where it is used), design directions, design system with
  contrast pairs, checks. `skills/ux/scripts/ux_board.py` (`check`, `render [--embed]`, `shots`,
  `review`, `new`, `--sample`); `shots` uses a local Chrome / Edge / Chromium and installs nothing.
  Bundled example: `templates/board-sample/` (a small bookshop: setup → open shift → sell →
  close shift).
- **Review gate** before Go: `readiness-auditor` (opus) Reads the screenshots and scores
  business fit, flow logic, source fidelity, visual quality, consistency, states,
  accessibility, presentation and research (REFERENCE.md §9). The verdict is recorded with a
  content hash, so any later edit marks it stale.
- **Stories follow the board**: `story-author` cites the screen and state, adds a "looks like
  screen S-05 on the UX board" AC and plans a screenshot comparison against `ux/shots/…`.
  `bmad:readiness-check` runs `ux_board.py check` and flags UI stories built on an unreviewed or
  stale board.
- `EXPERIENCE.md` is now a short contract (flow map, rules per flow, screen catalogue, edge
  cases); the screens live on the board. `wireframe.template.html` is gone; the
  `help.ux_wireframe_html` setting is no longer read.
- **Long views are shot whole**: views taller than one screen come as bands
  (`board--flow-J-02--2.png` …), and `shots/report.json` lists screen states whose content is
  clipped; `check` warns about them, and about shots older than the board.
- `ux_board.py capture <url>` saves a public web page as a source image (it asks first);
  `review --accept "<words>"` records CONCERNS the user accepts; `render --out` outside `ux/`
  embeds the images.
- Stricter `check`: a main flow without an error / offline branch is an error (`noErrorBranch`
  says why when there is none), and so are steps not numbered 1..n, a flow in two stages, invalid
  ids, unsafe token values and unsafe source links. Warnings for directions that differ too
  little and for colours it cannot read. The review hash also covers shells and source images.
- The auto-allow hook prompts for `ux_board.py` writes outside the output folder (`--out`,
  `--board`, abbreviated or quoted) and for `capture`.
- Guides updated for the new flow (md + html): user guide §7f rewritten (sources, steps, how the
  board reads, after the review), role guide, standard process (md + hand-made html), docs index,
  commands, configuration, getting started, skills index, MIGRATION; the story template takes
  UI states from the board.

## [0.50.0] — 2026-12-24

Tracks BMAD Method **v6.12** (unchanged).

### Added: let the AI decide everything, with a record and an audit
- **`cq.preflight: all`** (opt-in): the AI decides every Open CQ, the floors `auto` asks about
  included. A fact only the user has becomes a working assumption marked `user fact — check`
  and kept in one place (config value / interface / flag). One floor stays: the AI never
  overrules an accepted D-ID or an explicit user statement; if every option would, the CQ stays
  Open. `auto` stays the default.
- **Full decision record** in every CQ (`cq-log.md` template): a **Where** block (epic, stories,
  feature FR-/NFR- id, flow = journey / business process + step, scenario, kind), and in the
  decision: Why chosen, Why not the others, Risk if wrong, Assumption kind, Isolation, Audit.
  The decision card shows Where too.
- **Opus audit of AI decisions**: `readiness-auditor` gets domain `decision` (Where true and
  complete, real options, reversal cost per rubric, choice follows the plan, reasons hold,
  honest assumption, isolation). The audit runs **before** propagation: only PASS / CONCERNS
  decisions reach the docs, stories and decision log. FAIL → fix or re-decide once; a second
  FAIL puts the CQ back to Open (parked at night) with nothing to undo.
- **`skills/cq/scripts/decision-report.py`** (via `py.sh`, read-only except its report): writes
  `reports/decisions-<date>.md` grouped epic → feature, with CHECK THESE FACTS, AUDIT NOT
  PASSED and RECORD GAPS on top, in English or Vietnamese (`languages.communication`);
  `--check` lists record gaps, `--brief` prints bullets for the morning report.
- **No dialog waits for a human at night** (`hooks/scripts/night-permission.sh`, a new
  `PermissionRequest` hook, dormant unless a charter is open): every permission dialog is
  answered at once. Allowed: planning edits inside the output folder (not control files /
  config.yaml), WebSearch, WebFetch only from hosts in `night.web_domains` (a fetched URL can
  carry project data out; `night.allow_web: search` default, `true` any URL, `false` no web), Agent / Task,
  TodoWrite, Skill. Denied, with "use a planning way or park it, do not retry": Bash the
  auto-allow hook did not approve, MCP tools, anything else. The session goes on after a deny.
  Each answer is logged to `night/permission-answers.log` and listed in the morning ledger.
- **The night floor denies `AskUserQuestion`**: nobody is there to answer, so the Night
  Ladder decides or parks instead of a question waiting until morning.
- **Pre-approved ready-for-dev overnight**: at Sleep the user may pre-approve
  (`night-charter.sh open --preapprove ready-for-dev|ready-for-dev+handoff --preapprove-epics
  "3,4"|all --preapprove-ai-cqs audited|none`; default none). The new gate
  `skills/night/scripts/night_ready.py <story> --audit <report>` is then the only way a story
  becomes ready-for-dev at night: backlog, Risk readable and not critical (label or score 12+),
  sections filled, no Open CQ (named in the story, or affecting it through the cq-log Overview /
  Where → Stories), AI-decided CQs audited PASS, a readiness-auditor PASS report that names the
  story exactly and is newer than it, size and trace checks clean. sprint-status.yaml is
  updated first; if that fails the story stays unchanged. READY / HELD lines go to `night/ready-log.md` and morning section 3c.
- **Floor hole closed**: ready-for-dev written from the shell (`update-status.sh … ready-for-dev`,
  `sed -i`, redirects) was not caught at night; now only `night_ready.py` may do it, and
  read-only looks pass. The floor accepts the gate only in its exact one-line form. At night only
  the `readiness-auditor` subagent may write under `audit/` (the floor reads the hook's
  `agent_type`; paths are folded, so `audit/./x` or `//` do not slip past, and `ln` is denied),
  so a PASS report the session wrote itself cannot open the gate. The story audit must be a
  Stories / Artifact audit; an AI-decided CQ's `Audit: PASS` must cite a decision audit under
  `audit/` whose row for that CQ says PASS. Subagents with `isolation` (worktree / remote) and
  dev-runner agents are denied at night, by the floor and in permission dialogs.
  A third audit closed the rest: the story audit must be the story's own
  `audit/ready-<id>-<HHMM>.md` naming the story file; the story must sit inside the output
  folder (no links); the CQ log comes from `paths.cq_log` (also in `decision-report.py` and the
  morning report); ranges (`2.1–2.4`) and unreadable Affected values hold the story; a failed
  write puts sprint-status.yaml and the story back; each decision audit pass gets its own
  `audit/decisions-<date>-<HHMM>.md`. The floor applies Edit / MultiEdit / Write to the whole
  file before counting ready-for-dev lines (`hooks/scripts/ready_delta.py`), strips quotes and
  backslashes before its text checks, never lets a shell write target a story,
  sprint-status.yaml, handoff, `audit/` or a glob, and write-protects the night ledgers. On
  Antigravity / Copilot the gate stays shut (a hook there cannot tell the auditor apart).
- **`bmad:status` shows progress in % and what looks stuck** (`scripts/activity.py`): the dev
  run as stories merged / total (%), per wave, and ≈ time left at the current pace
  (count-based); the night run as queue items finished / total (%) from `night/progress.md`
  (items now carry their queue number, `#<n>`), the item in progress, the share of the night
  used. ⚠ lines: a story marked running with no live dev-runner agent on it (matched by story
  id in the agent's task or brief), the tab driving the run idle 20+ min with no agent alive,
  a night with nothing written for 30+ min, one night item 90+ min, a night past its time but
  still open. `--json` carries both. Each ⚠ says what to do (`/dev-runner:continue`, go back
  to the night's tab).
- **A fifth audit closed:** the night "nothing written for 30+ min" warning never fired (the
  tab running `/bmad:status` counted as activity; now only the output folder counts);
  `progress.md` carried earlier nights into tonight's % (a new night moves it aside); the
  stop tripwire could loop on denied tries (permission answers and ready-log are not progress);
  paths compared case-folded on macOS too; a WebFetch host with `\` or other odd characters
  is denied; a manifest entry is read by `id` and `storyFilePath` and an unreadable one is
  denied; CRLF files and an `old_string` the floor cannot find in a story / sprint-status are
  denied; every status form a reader takes (`- **Status:**`, `status:`, `## Status`) counts,
  with one parser for the floor and the dawn check (`ready_check.py`); sprint-status items are
  read with keys in any order; a ready-for-dev story is locked at night, and the dawn check
  flags one changed after its READY line; a decision audit row names the audited Choice
  (`CQ · Choice · Verdict …`), so a re-decision on the same day needs a new audit.
- **Backstop at dawn** (`skills/night/scripts/ready_check.py`): the floor reads command text,
  so it can be outsmarted; the state cannot. At Sleep the charter records which stories are
  ready-for-dev; the morning report lists, on top, every story ready-for-dev now that was not
  then and has no READY line from the gate (**READY-FOR-DEV WITHOUT THE GATE**). A night
  handoff manifest may list only those two sets. A fourth audit also closed: expanded
  `--status` values, value swaps that keep the count (ready_delta compares per story id and
  per Status line), `>|` and every `tee` file, shell writes to ledgers / config.yaml, a decoy
  copy of a story (it must be the only `<id>.*.story.md` in the stories folder), and a CQ
  audit older than the CQ's last decision. `decision-report.py --out <bare name>` no longer
  crashes.
  `handoff-manifest.json` may be written only with `+handoff`.
- **Fixed: `decision-report.py` dated a CQ by its first History line with "decided"**, so a CQ
  re-decided after a Reverse was missing from `--since`; it now takes the last decision line
  (`→ Provisional / Confirmed`, or "decided"), and "to be decided" does not count.
- **Fixed: `update-status.sh story` dropped the indent of the `status:` line** in
  sprint-status.yaml, which broke the YAML; it now keeps the indent.
- **`bmad:night`**: with `all`, rungs 1–3 of the Night Ladder become decide + record (no A/B
  forks, no proposed D-IDs, no parked briefs except against an accepted decision). The morning
  report links the decision report and lists the facts to check and the audits not passed.

## [0.49.1] — 2026-12-23

### Fixed: hooks time out on a busy machine
- Every hook that had a 5-second limit now has 30 seconds, in `bmad`, `bmad-cq-gate` (0.3.1) and
  `pixi-env` (0.2.1). The scripts still finish in about 0.1 s; on a heavily loaded machine they
  ran past 5 s, Claude Code skipped them ("didn't answer in time"), and the CQ gate and pixi guard
  then let the action through unchecked.

## [0.49.0] — 2026-12-23

Tracks BMAD Method **v6.12**, with selected ideas from **v7.2.1** (upstream's v7 "teams edition"
is a ground-up rebuild; the plugin keeps its own contracts and takes the planning ideas below).

### Added: requirement trace, invariants, EARS option
- **`scripts/trace_check.py`** (v7.2 idea, read-only, via `py.sh`): every live FR is covered by a
  story, every FR-/NFR-/INV- id a story names exists, every `[Source: …]` file exists, every `INV-N` is
  declared; warnings for an NFR nothing addresses, an FR no epic maps, an invariant no story binds.
  `bmad:epics-and-stories` runs it before `ready-for-dev` and in Validate; `bmad:readiness-check` uses
  its counts (errors are blockers). Exit 2 when there is no PRD / tech-spec.
- **Invariants `INV-N`**: `## Invariants` in the PRD template, technical invariants in architecture,
  `**Invariants:**` per epic, and a new `## Invariants & Boundaries` story section (bound rules + "Must
  not change" behavior).
- `trace_check.py` reads FR declarations as headings, bullets, table rows or `FR-001: …` lines;
  takes WON'T only from the priority token; counts `INV-N` only in `## Invariants & Boundaries` and
  `[Source:]` anchors (an invoice "INV-042" in an AC is data); resolves `prd.md` under `planning/`
  and `path:line` citations; a missing planning document is an error, a code path or named source
  only a warning. `--partial` (used by epics-and-stories) keeps an FR of an epic with no story yet a
  warning, so stories can be written epic by epic.
- Export / plain mode keeps `INV-N` out of committed code (`sdd_export.py` leak check).
- **Handoff `schemaVersion` 1.10**: optional `stories[].invariants` (`{id, rule}`); dev-runner 0.26.0
  passes them to the developer and the reviewer.
- **`stories.ac_style: gwt | ears`** in `config.yaml` (default `gwt`): EARS clauses with real values
  for API / backend-heavy work.

### Added: bounded Validate loop (no endless re-audits)
- **`scripts/audit_round.py`** + **`resources/validate-loop.md`**: before each audit the counter reads
  the reports already on disk (`audit/validate-<artifact>-<date>[-rN].md`), so the cap is the same on
  Claude Code, Antigravity and Copilot and survives a compacted session. `audit.max_rounds` (default
  3 audits / artifact / day, 2 while a night charter is open); round 1 is a full audit, later rounds are
  **delta** audits (only the open items of the last report + what the fixes changed, no new CONCERNS
  on untouched text); stop after a PASS, when only CONCERNS are left, or on a REPEAT finding (→ CQ).
  `--fresh` = the user asked for a new audit. The 22 skills that said "re-validate until PASS" now
  point at the rule; `readiness-auditor` has a Delta mode; `setup-map`, `journeys`, `readiness-check`
  follow it. Deterministic checks that still fail after two fixes become CQs.

### Added: works from a subfolder or a linked git worktree (v7.1 idea)
- **`scripts/lib-locate.sh`** (POSIX sh, Git Bash on Windows): finds the project's config in the
  parent folders (up to the top of the repository), then in the main checkout of a linked worktree
  whose own copy has no output folder. Used by `load-config.sh` (new `PROJECT_ROOT`, `FOUND_VIA` keys),
  `session-start.sh` (a `BMAD location:` line), `suggest-next.sh` and the publish guard. It walks up as
  many levels as git's `--show-prefix` says, so a symlinked path or `C:/` vs `/c/` never leaves the
  repository; `load-config.sh` makes relative config paths absolute when relocated. Same on
  Claude Code (CLI, VS Code), Antigravity and Copilot, which all pass the project folder to the hooks.
- **Publish guard in worktrees:** a session opened in a worktree now honours the project's
  `publish.mention_bmad: false` / `brownfield.publish: export` (it was silent there). Git still reads the
  worktree's own index; the config path reaches `mention_check.py`, `sdd_export.py` and `tickets.py`
  through `BMAD_CONFIG`.
- The night floor and the auto-allow hook do not look outside the folder they run in: they never
  police or approve files elsewhere.

### Changed: upstream mapping
- `resources/bmad-method-mapping.md` names the current upstream counterparts (`bmad`, Mary, John,
  Sally, Winston, Sofia, Toolsmith, `bmad-deep-recon`, `bmad-project-context`) with the v6 names they
  replaced, marks `readiness-check`, `investigate`, `parallel-plan` and `handoff` as extensions, and
  adds an "Upstream v7" section: what is taken and what is not (ticket tree, facilitation engine, TOML
  config, `uv`, build / review).

## [0.48.1] — 2026-12-13

Tracks BMAD Method v6.x (no upstream change).

### Fixed: brownfield tour contracts, parsers, `project_map.py`, `ba_overlay.py`, `bpmn_build.py` & routing
- **`project_map.py` & `ba_overlay.py`:** fixed `output_folder()` to read `bmad-output/config.yaml` and
  indented `paths.output_folder:`; stripped `**Repeat step N:**` tables in `project_map.py` and
  `setup_check.py` so data rows never become fake steps; cleaned backticks on `S-NN`/`F-NN` and
  connected `S-NN ↔ J-NN` transitively via `flow-catalog.md`; made `cq` and `journey_step` clickable
  links in `ba_overlay.py` and fixed `--all-files` root resolution.
- **`bpmn_build.py`:** fixed `<documentation>` lookup when JSON `"n"` is an integer; fixed duplicate
  `element.click` listener on `bpmn-js` toggle; added `hashchange` listener.
- **Templates & Vietnamese parsers:** added `UI language` & `Bootstrap` to `system-setup.template.md`,
  6 missing `evidence.*` keys to `config.template.yaml`, and `Say` / `Repeat step N` / `Pronunciation`
  to `journeys/templates/fanout-brief.md`; improved Vietnamese header/field parsing and alphanumeric
  sub-step diagnostics in `journeys_check.py`.
- **Routing & Antigravity:** updated `bmad:help` (`recommend-next.sh`, `detect-state.sh`) for the
  existing-code tour flow and depth-2 UI repos; shortened `bpm` & `journeys` descriptions under 1,024
  chars so all EN/VI trigger phrases survive Antigravity build; updated Vietnamese docs.

## [0.48.0] — 2026-12-12

Tracks BMAD Method v6.x (no upstream change).

### Added: one project map, BA documents checked against the code, BPMN drawn without overlaps
- `scripts/project_map.py` writes `<output>/map.html` (self-contained): the phases in order, the
  roles and the journey steps each one acts in, then per flow / journey its BP / LC / INT maps, its
  steps (linked to the user guide, `guide.html#slug/n`, when it exists) and the setup items it needs
  with their makers, with links both ways. It lists the mismatches it finds: a flow with no map or
  no journey, a map no journey uses, a Need with no maker, the BA notes per flow. `bmad:bpm` runs it
  at the end of Create / Update.
- `bmad:bpm` **BA compare** intent + `skills/bpm/scripts/ba_overlay.py`: notes on the BA documents
  without editing them (`ba-compare/ba-notes.json` → `ba-compare/index.html`). Each note quotes the
  BA text, says what the code does (file:line), its kind (missing / extra / differs: rule, number,
  order, role / matches) and severity (money, compliance, permissions first), and **why** only from
  a recorded source (commit, story, D-ID, CQ, comment, issue); none → "no recorded reason found".
  Important differences become CQs; who is right stays with the user. Quotes that no longer match
  are listed as moved or changed.
- `bmad:bpm` viewer: `bpmn-viewer.html` draws the maps itself as SVG swimlanes (no CDN, works from
  file://). Boxes are sized from their text, labels wrap, edge labels get their own place, loops go
  around lanes; the `.bpmn` gets the same layout, so Camunda shows it too. `bpm_check.py` reports
  any two boxes that overlap. The bpmn-js view stays as an option.
- `bmad:journeys`: steps double as a user guide. One person, one screen, one action per step; a
  step done for many records is written once with a `**Repeat step N:**` table; a **Say** column
  (5th) holds the guide's voice-over line; `## Pronunciation` fixes how abbreviations are read; a
  seed shortcut is never written as a step's result; the Start line says how to switch the app's
  language. `journeys_check.py` flags steps that are too long or name 3+ people, and steps leaning
  on the seed; it ignores Repeat tables when counting steps.
- `bmad:setup-map`: L0 records the app's UI languages and how to switch them; L1 marks the items
  with no screen (the **bootstrap** a user guide starts from) and offers `evidence.bootstrap`,
  `evidence.ui_language`, `evidence.ui_locale`.

## [0.47.0] — 2026-12-11

### Added: `bmad:setup-map` — what must be set up first, and the flows named
On an existing app, the first step before BPMN maps, journeys and tours (read-only).
- `system-setup.md`: what must exist before anyone can use the app, in seven layers and in order:
  L0 how it starts (start command, URL, services, env variable **names**; a real `.env` is never
  read and no secret value is written), L1 first admin / migrations / seed, L2 organization,
  L3 roles × permissions, L4 users, L5 settings (each with the flows it changes), L6 master data.
  Each item (`S-NN`) has a maker (`screen:`, `seed`, `env:`, `cli:`, `migration`, `outside:`,
  `runtime`, CQ) and what must come first.
- `flow-catalog.md`: the business flows (`F-NN`) named verb + business object in the users' words,
  taken from menus, page titles and buttons, with actor, start, end, priority, the setup they need
  (Needs setup, which decides what goes into `J-00`),
  the code alias, and the BP / journey ids filled in later. Entry points in no flow are listed for
  the user to decide. One confirmation, logged as a decision.
- Names are given once. Precedence: decided D-ID > SDD feature name > existing BP name > UI
  words; two that disagree → CQ. The catalog has a Spec column for the SDD id.
- Works with or without an SDD: without one, the code is the only source and these files become
  the app's first written description; with one, its feature names win and conflicts become CQs.
- `scripts/setup-discover.sh` (setup layers; `--flows` for UI words; never prints a line that may
  carry a secret) and `scripts/setup_check.py` (ids, makers, sources, the setup order and cycles, secret
  values, code-like flow names, links to BP / J ids, share of inferred names).

### Added: reading broken code (`resources/reading-broken-code.md`)
Shared by `bmad:setup-map`, `bmad:bpm` and `bmad:journeys` From code: never fix, never stop.
- A step that is unfinished, points at missing code or cannot be traced is written with
  `[Broken: <why> · path:line]` and the work goes on; the file's Status gets `(partial)`.
- `## Code findings`: what looked wrong while reading (record only; `bmad:investigate` for the
  ones the user picks). Added to the BP process template and both setup-map templates.
- A reading budget per flow (~40 files / 3,000 lines; per module in setup-map), part files under
  `.local/setup-parts/`, `.local/bpm-parts/`, `.local/journeys-parts/`
  written at once, Update re-scans `partial` work first; where to look when the trace breaks
  (Odoo, Django, Spring, Laravel, NestJS, Rails, front end); one question per critical flow about
  steps done outside the app.
- `bpm_check.py` accepts `[Broken: …]` as a source and wants `(partial)` + Code findings with it;
  `journeys_check.py` does the same and warns on a maker outside its grammar.

### Secrets in the setup map
- The shared `scripts/mask.py` holds the one list of secret words, and `scripts/mask-filter.sh`
  runs it (a wider word list when there is no Python). `setup-discover.sh`, `prereq-discover.sh`
  and `bpm-discover.sh` never print a line that may carry a secret: it prints
  `path:line: [secret line hidden: NAMES]` instead (a secret word in any name, also inside one
  word such as `PGPASSWORD` / `JWTSecret` / `matKhau`; a Vietnamese secret phrase; an account call
  or `Hash::make` with a literal; an SQL insert into a users table in any case, schema or
  Vietnamese name; a password on a command line; an e-mail or `admin` login followed by a value that looks like a password). A
  setting about a secret with harmless values stays visible, and so do menu / i18n / settings
  keys with a lowercase key value, role lists, `AuthorizationGuard` and `chart_of_accounts`. The
  marker prints a word only from a place where only a name can be (the left side of an
  assignment, an object key, a `--flag=` / `-D` name, an XML tag or `name="…"`, an env read, a
  member or a call); every other word shows as `a value`. With no Python a
  wider awk word list runs. URL credentials are masked on the rest. The output folder is
  left out by path, not by folder name, and only a BMAD config names it. `setup_check.py` judges the
  values in planning docs: FAIL on a credential-looking value or 4+ digits next to a secret name
  that is not a setting, on a credential in a URL or a private key; CONCERN when unsure; env
  names, `process.env.X`, `${X}`, citations, ids, paths, i18n keys and `auto-generated` pass; an
  account row's Default (first admin, users) FAILs when a part looks like a password or a login
  is followed by a common one (`admin / admin`); labels, e-mails, role keys and paths pass. Its findings never repeat the value.
  `--self-test` covers every audit example (114 cases). Secrets
  are never asked for and never a `J-00` step (a Need made by `outside: set by <who> (secret)`).
  A setting about a secret (minimum length, lifetime, on / off) is not one and passes.

### Fixed (journeys)
- `journeys_check.py` (and `setup_check.py`): a journey ends at any `## ` heading, so
  `## Code findings` / `## Open questions` rows are not read as steps.
- `bmad:journeys`: the "How the rest of the plan uses journeys" heading, lost in 0.46.0, is back;
  the fan-out merge copies the parts' Code findings into `journeys.md`.

### Changed
- `bmad:journeys` From code: reads `flow-catalog.md` and `system-setup.md` first; main journeys
  come from the critical / important flows with the same names; personas from the L3 roles; a
  need's maker is looked up in the setup map first and translated (REFERENCE §1 "Makers from the
  setup map"); each Needs-setup entry becomes a cited Need row (so `journeys_check.py` sees it and
  a tour of one journey films `J-00` first); `J-00` follows the setup order and holds only the
  screen items those Needs point to, and writes `J-00 step N` back into the map. The fan-out brief
  names the setup map.
- `bmad:bpm` Create: the process list starts from the flow catalog (same names, lanes from roles,
  gateways cite the setting behind them) and writes BP ids back; with no catalog it names the
  processes and a later `bmad:setup-map` keeps those names.
- `bmad:document-project` hand-off, `bmad:help` (router note, workflow map, entry points) point to
  `bmad:setup-map` on existing code.

### Changed: the next-step line says what to do, what comes out, and what to type
- `hooks/scripts/suggest-next.sh` reads `skills/help/next-steps.tsv` (one plain line per skill,
  English and Vietnamese: what the step does and the file it produces) and shows
  "<what it does> · why now · type /<skill>". The Vietnamese line says what the step does and
  what to type; the reason is shown by `/bmad:next`.
- An output folder with notes only (brainstorm, research, audits) and no `config.yaml` /
  `project-context.md` is not a BMAD project yet: `/bmad:init` is offered once as optional (in
  English and Vietnamese), then the hook stays quiet, and replies no longer end with a
  next-step line.
- A folder with `config.yaml` but no `project-context.md` (init stopped half-way) says "finish
  /bmad:init". A project with no track yet says "confirm the project size" instead of a broken
  `/(confirm …)` command. Control characters are stripped before the JSON line, and the line is
  no longer cut by bytes (which could split a Vietnamese letter).
- `bmad:next` shows the same three parts (what / why now / what to type) from the same table.

## [0.46.1] — 2026-12-10

- `config.yaml` template: `evidence.secrets` (`show` default: tour reports keep the login, passwords
  and OTPs as typed, local / dev data; `mask` hides them).
- `bmad:journeys`: branches are filmed as sub-flow tours by dev-runner 0.24.0, so each must read
  "at step N, condition → what the user sees".

## [0.46.0] — 2026-12-08

### Added: `bmad:journeys` fan-out for large projects, and the merge script
- **Large projects: fan out, then merge.** The shared frame (Personas with one name per person,
  the demo location, the main-journey titles) is written in `journeys.md` first; one read-only
  subagent per 1–2 journeys gets `templates/fanout-brief.md` and writes a part under
  `<output>/.local/journeys-parts/`. Makers come back in a fixed grammar (`SETUP: … · app:/route`,
  `J:<title>`, `seed:`, `outside:`, `CQ:`).
- `scripts/journeys_assemble.py`: numbers the main journeys after the setup journeys, turns
  each SETUP maker into `J-00 step N` by matching its route with a setup step's Screen,
  `J:<title>` into `J-NN`, `CQ:` into an id under "## Open questions", names the branches, and
  lists what it could not resolve (`--map "/route=J-00 step N"` settles it). Dry run by default.
- `prereq-discover.sh --grants <permission|role>`: which roles hold a permission stored as data
  (migrations, seeds, policy files) and what grants it. REFERENCE §3: follow a call into another
  service and scan there.
- `config.yaml` template: `evidence.server_log`, `evidence.step_timeout_ms`,
  `evidence.tour_timeout_ms` (read by dev-runner 0.23.0 for stopped-tour reports).

## [0.45.1] — 2026-12-08

### Fixed: `bmad:journeys` setup journey numbering and CQ makers
- A second setup journey takes the next free number (`J-08`), never a letter suffix: `J-00b`
  read as branch b of J-00 and was not parsed as a journey.
- `journeys_check.py` recognises prefixed CQ ids (`CQ-J01`) as open-question makers.

## [0.45.0] — 2026-12-08

### Added: `bmad:bpm` From doc — maps from a flow analysis someone already wrote
- New intent for when the flows are already analysed outside BMAD (an HTML page with lanes and
  rules, Markdown per flow, a JSON data file, an SOP). The source is copied unchanged into
  `<output>/sources/<slug>/` (with `SOURCE.md`) on the user's OK; each flow becomes a BP with
  `Status: as-documented`: roles → lanes, rules → BR-NN quoting the document's own reference
  verbatim, waits on other flows → message flows, "done when" → end events.
- Every "not stated yet" point in the document becomes a CQ, never a guess. With code, a Gap
  table compares "as documented" with "as built".
- `REFERENCE.md` §7 maps document elements to BPMN; `index.md` template gains **Source
  documents** and **Rules for every process**; `bpm_check.py` accepts `as-documented`.
- `bmad:journeys` reads these maps: a flow analysis document goes through `bmad:bpm` From doc
  first, so journeys, PRD and stories share one set of maps.

### Added: `bmad:journeys` Needs and setup journeys — what must be true first
- Every journey gets a **Needs** table: what must be true before step 1, in five kinds every
  domain has (`people`, `records`, `state`, `outside`, `time`), each with its **maker** and a
  source. Needs are derived, not asked: on existing code, the new read-only
  `scripts/prereq-discover.sh <handler files>` lists the guards behind each step (role / scope
  checks, not-found lookups and foreign keys, status guards, config and outside calls, validity
  windows), and `--creates <Name>` lists the screens, writes, seeds and events that make a
  record. Without code, the BP maps, PRD rules and source documents give them. Only what
  neither answers becomes a CQ.
- Makers: a person on a screen → a step of a **setup journey** (`Kind: setup`, `J-00`, outside
  the 3–7 limit, with its own E2E and tour); seed / migration → `seed`; another journey →
  `J-NN`; an outside system → `outside: …`.
- Personas get a **Scope** column (where, what limit, approves what) and rows for people with
  no login.
- `journeys_check.py`: a need with no maker on a critical journey, a maker journey or step that
  does not exist, or a needs cycle → FAIL; a `seed` maker with no seed command, a missing
  Needs table or source → CONCERNS.
- `bmad:epics-and-stories` orders setup journey steps first and has the seed story make every
  `seed` need; `bmad:architecture` fills Demo & test data from them; `bmad:bpm` From doc treats
  groundwork flows as the makers.

## [0.44.0] — 2026-12-08

### Changed: D2 is the main diagram for lifecycles, integrations and the landscape
- `bmad:bpm` LC / INT maps and the `index.md` landscape are drawn in **D2** (cleaner layout
  than Mermaid): state diagrams, `sequence_diagram` with numbered messages, success / failure
  groups. A **Mermaid fallback** with the same states and numbers stays below each D2 block,
  because GitHub, IDE previews and pages opened from `file://` show only Mermaid.
  BP maps stay BPMN.
- `bpmn-viewer.html` now shows every diagram: BPMN (bpmn-js) plus each D2 block, rendered
  with D2.js (WebAssembly). D2.js needs the page served over http:
  `bpmn_build.py --serve [folder] [port]` (127.0.0.1:8765) or VS Code "Live Preview". From
  `file://` the viewer shows the Mermaid version with a note. Download gives `.bpmn` / `.svg`.
- `bpm_check.py`: LC / INT need a ```` ```d2 ```` block, and D2 and Mermaid must carry the same
  transitions (`T#`) / the same number of messages.
- `bmad:adopt-sdd` Export puts the D2 diagrams (from the cleaned text) in the exported viewer.
- Existing Mermaid-only LC / INT maps: say "convert to D2" / "chuyển sang D2".

## [0.43.0] — 2026-12-07

### Added: journeys from the code — see the main flow of an existing app
- `bmad:journeys` **From code**: on an app with no PRD it finds the main flows read-only (BPMN
  maps from `bmad:bpm`, routes, menus, existing E2E specs) and the demo data in seeds /
  fixtures, cites each screen to the code, and writes them as journeys marked
  `Status: as-built` for the user to confirm. Unclear steps become CQs.
- Then `/dev-runner:tour` (dev-runner 0.18.0) films them on the running app: a video with a
  caption per step, a screenshot per step and a checklist.
- `config.yaml`: `evidence.video` (`tour` · `always` · `off`).
- `bmad:help` points existing-code projects at this path.

## [0.42.0] — 2026-12-07

### Changed: `bmad:bpm` draws business processes as BPMN 2.0
- BP maps are now BPMN: each `BP-NNN-<slug>.md` ends with a `## BPMN model` (JSON: lanes,
  external participants, typed tasks, gateways with labeled branches, boundary / timer /
  message events, message flows). `scripts/bpmn_build.py` turns it into
  `BP-NNN-<slug>.bpmn` (BPMN 2.0 XML with layout) and one `bpmn-viewer.html` for all
  processes (pan / zoom; click a step to see its explanation, rule and source). The `.bpmn`
  opens in Camunda Modeler, the VS Code "BPMN Editor" extension or demo.bpmn.io.
- Every BPMN element carries its Steps / Exceptions row as documentation.
- `bpm_check.py` checks the BPMN model (lanes, ids, reachable nodes, end events, labeled
  gateway branches), step numbers against the Steps table, and a stale `.bpmn`.
- Lifecycles (LC) and integrations (INT) stay Mermaid. Old Mermaid BP maps: say "convert to
  BPMN" / "chuyển sang BPMN".
- Docs export (`brownfield.publish: export`) also writes each BP's `.bpmn`, rebuilt from the
  cleaned text, and `bpmn-viewer.html`.

## [0.41.0] — 2026-12-06

### Added: Google Antigravity (Gemini) edition
- `antigravity/build.py` generates an Antigravity edition of all four plugins (bmad,
  dev-runner, bmad-cq-gate, pixi-env) from the Claude Code sources: Antigravity plugin.json,
  skills renamed `bmad-<x>` / `dev-runner-<x>`, agents on flash (plan / implement) and pro
  (review), an always-on `rules/AGENTS.md` that maps Claude Code tool names, and the original
  hook scripts run through a hook adapter. `antigravity/publish.sh` commits it to the
  `antigravity` branch; `install.sh` there installs it with `agy plugin install`.
- Session start no longer writes `.claude/settings.local.json` when run by Antigravity
  (`BMAD_HOST=antigravity`). Nothing changes for Claude Code.

## [0.40.1] — 2026-12-06

### Fixed: Windows (Git Bash)
- `.gitattributes` pins LF line endings: with Git's default `core.autocrlf=true` the scripts were
  checked out with CRLF and every hook failed (`$'\r': command not found`).
- Night floor, auto-allow: Windows paths (`C:\…`, `C:/…`, `/c/…`, any case) are recognised, so
  planning files inside the output folder are no longer blocked / prompted at night; the plugin's
  own scripts are recognised by their `C:/…` root too.
- PowerShell: the publish guard now checks it; the night floor blocks it while a charter is open
  (its rules read bash syntax). Session start tells Claude to use the Bash tool on Windows.
- `py.sh` also finds the `py -3` launcher; `workflow_map.py` runs Git Bash, never WSL's bash.
- README / troubleshooting: what Windows needs (Git for Windows, Python 3.8+).

## [0.40.0] — 2026-12-06

### Added: test targets, planned per acceptance criterion (handoff schema 1.9)
- `testing.targets` in config.yaml: where ACs that need more than the normal tests are verified
  (for example headless → web → emulator → device), cheapest first. `bmad:epics-and-stories`
  proposes them once and writes them on your OK.
- Stories get a Testing › **Verify on** line; the handoff emits `testPolicy.targets` and
  `verifyOn`. Planning only: nothing is run.

## [0.39.1] — 2026-12-05

### Changed
- `config.yaml` template: `dev_runner.test_env` (commented). It is the isolated test
  environment template that dev-runner 0.15.0 fills in per run, so several test runs can
  share one machine.

## [0.39.0] — 2026-12-04

### Added: a guided flow for "Design from elsewhere" (Figma, a web page, screenshots)
- **Step by step, by choice.** `bmad:ux` card 1 → *Design from elsewhere* now asks: what do you
  have (Figma, a web page, images, or a mix) → give it (paste the link, give a file or folder
  path, or attach the images) → it reads the source → shows the **screen coverage** → asks once.
- **Reading.** Figma through the Figma tools when the connector is authorized (frames, variables for
  tokens, a screenshot per frame); when it is not, one line says to authorize it in the claude.ai
  connector settings and offers the fallback of exported PNGs. A public web page is fetched
  read-only; a page behind a login falls back to screenshots. Images are read and saved to
  `<output>/design-sources/`.
- **Coverage.** `EXPERIENCE.md` gets a Design sources table (`DS-n`) and a Screen coverage table
  (screen · source frame · FR · `from source` / `drawn` / `missing`). Missing screens can be drawn as
  wireframes or left for later.
- **Stories follow the source.** The story author cites `DS-n` and the frame in Dev Notes, adds an AC
  "matches the source frame …" and plans a screenshot comparison against the source image. A `missing`
  screen gets no UI story.
- **Gate.** `bmad:readiness-check`: a `missing` screen is CONCERNS (FAIL when a story builds it); an
  unreachable `DS-n` is CONCERNS.
- Detail in `skills/ux/REFERENCE.md` (Design from elsewhere — step by step).

## [0.38.0] — 2026-12-04

### Added: `bmad:ux` asks the source and the depth first
- **Card 1, the source of the UI**: existing UI in the code (runs Adopt), a design from
  elsewhere (Figma, screenshots, a mockup: registered as a Design source and not redrawn), or
  nothing yet. The recommendation is detected from the repo and the user's words.
- **Card 2, the depth**: **Sketch** or **Full**.
  - Sketch: `EXPERIENCE.md` only, with short journeys, a simple ASCII wireframe per key screen
    (Default / Empty / Error) and the main branches. No `DESIGN.md`, no tokens, no WCAG run. It
    ends with a go / no-go card recorded as a strategic decision; nothing suggests
    `bmad:epics-and-stories` before a Go.
  - Full: both documents, as before.
  - Sketch is recommended while there is no approved PRD or no `go` decision; Full once there
    is one. **Expand** upgrades a Sketch with a Go to Full.
- **`wireframe.html`**: a Sketch also writes one self-contained, clickable grey-box page for
  people who cannot read ASCII (inline CSS, no JavaScript, no external request; screens link
  by anchor, state chips switch Default / Empty / Error). It is a review artifact, not
  application code; `EXPERIENCE.md` wins on any difference and the dev tool never reuses it.
  Template: `skills/ux/templates/wireframe.template.html`.
- Config: `help.ux_depth: ask | sketch | full` (default `ask`),
  `help.ux_wireframe_html: true | false` (default `true`).

## [0.37.0] — 2026-12-04

### Changed: a provisional decision is final; deciding shows options and the AI recommendation
- **No re-confirmation.** A CQ decided Provisionally (by the user, or by the AI in
  `cq.preflight: auto`) stands. Nothing asks the user to confirm it again:
  - `bmad:help`, the retrospective and night runs no longer nudge a Review. They name a
    Provisional CQ only when new evidence contradicts its assumption, as a possible Reverse.
  - `bmad:readiness-check` no longer flags review triggers before the first release. Only
    Provisional + High cost without an isolation note stays a concern.
  - The morning report moves AI-decided CQs out of *APPROVE THESE* into a new record section,
    *DECIDED BY AI OVERNIGHT*.
  - Review runs only when the user asks; "chốt hẳn" makes a decision Confirmed.
- **Recorded in reports.** The auto-decide table is a record (CQ · options · choice · why ·
  reversal cost · review trigger). `bmad:report` adds a Decisions part to epic summaries and PR
  descriptions: question, choice, who chose, why, other options. Plain mode drops the ids.
- **Decision card.** Decide shows every option with pros, cons and reversal cost, then the
  AI's recommended best option, why, and its assumption. The user picks one in an
  AskUserQuestion card (recommended first) and is asked nothing else: status Provisional, the
  AI writes the assumption and review trigger. Format in `skills/cq/REFERENCE.md`.

## [0.36.0] — 2026-12-04

### Added: see what is running
The tab itself is the orchestrator. In the VS Code extension its background agents are nearly
invisible, so the tab looked done while agents were still writing files.
- **`bmad:status`** (new skill) and `scripts/activity.py` read Claude Code's session logs for
  this project and change nothing. They list:
  - the Claude tabs active recently, each with its last request and busy / idle;
  - per tab, the subagents: task, type, model, background or not, start time, last action,
    and running / waiting / quiet / finished;
  - the dev-runner run state.

  The command works from any tab. When the log format cannot be read, it says so.
- **Stop line**: when the tab still has background agents running, a line names them (task,
  start time, last action) and points to `/bmad:status`. It follows
  `languages.communication`.
- **Session rule**: the orchestrator says one line before it spawns subagents (how many, what,
  background or not) and one line when each finishes. It never ends a turn silently while
  background agents run.
- The process guide and the user guide explain who orchestrates and how to check.
- Config template: `dev_runner.sync_base` (`before-pr` | `after-pr`, dev-runner 0.8.0).

## [0.35.0] — 2026-12-03

### Added: user journeys, from the idea to the developer's walkthrough
- **`bmad:journeys`** (new skill) writes `journeys.md`: 3–7 end-to-end journeys with personas,
  concrete data, steps (does → sees → screen), branches and "done when", approved by the user
  as the acceptance script. `journeys_check.py` reports step and E2E coverage.
- Stories:
  - carry `**Journey:** J-01 steps 2–3`;
  - write their ACs as Given / When / Then examples that reuse the journey's data;
  - the story that completes a journey plans its E2E with `journey:<slug>`;
  - epic 1 gets a demo-data story when the data is still "to plan".
- Readiness check:
  - a critical journey with an uncovered step or no planned E2E → FAIL;
  - any other gap → CONCERNS;
  - journeys without demo data (no seed, no architecture section) → CONCERNS.
- Architecture template: **Demo & test data** (one command to a usable app, seed, persona
  accounts, reset, fixed clock).
- Config: `evidence.seed`, `dev_runner.walkthrough` (dev-runner 0.7.0 tours and walkthrough
  gate), `help.skip_journeys`.
- `bmad:help` routes to `bmad:journeys` after the PRD / tech-spec, and the workflow map
  shows it.
- `bmad:report` adds a Journeys part (tour steps, ticks, walkthrough notes).
- The process guide, role guide and user guide add the journey step and the walkthrough.

## [0.34.1] — 2026-12-03

### Changed
- Config template: `dev_runner.pr_base` and `pr_branch` stay empty, because each epic's handoff
  names the branch and the target. Set them only to force one value for every epic.

## [0.34.0] — 2026-12-03

### Added
- Config template keys for dev-runner 0.6.0's finish:
  - `dev_runner.finish`: `report`, `pr` (default) or `merged`;
  - `pr_base`, `pr_branch`, `pr_draft`;
  - `auto_merge`, `merge_method`.
- The standard process, role guide and user guide describe the stop card and the one OK to
  push and open the PR.
- CLAUDE.md states the new dev-side push rule: only through `runner.py publish`, never forced,
  and a merge only through `runner.py land` with `auto_merge`.

## [0.33.2] — 2026-12-03

### Fixed
- Config template: `dev_runner.allow_all` is now empty by default, so it follows the machine-wide
  setting (`~/.claude/dev-runner.yaml`). Before, `bmad:init` wrote `false`, and that explicit value
  overrode a machine-wide `true`. Every planning tool call (analysis, PRD, stories) then asked for
  permission. Older configs keep `false` until it is blanked; dev-runner 0.5.2 points it out at
  session start.

## [0.33.1] — 2026-12-03

### Changed
- Config template `dev_runner.context_warn` (dev-runner 0.5.1 context watch). The guides
  explain how dev runs keep context small.

## [0.33.0] — 2026-12-03

### Added
- **Which screens a story changes.** Stories now carry `- **UI affected:**` in Testing:
  `` `app:/route` [state, …] ref `/reference` `` items, separated by `;`, or `none`.
  - story-author derives the screens from the Owned Scope (routes from the UI inventory /
    `current-ui.md`) and the ACs, the states from EXPERIENCE.md, and the reference screen
    from `current-ui.md`; in multi-app repos it prefixes the app.
  - `bmad:readiness-check` raises CONCERNS for a UI-touching story without it.
- Config `evidence:`: `ui` and `before` (auto | off). The overrides `start`, `url` and `login`
  are commented out; detection is the default.
- Handoff manifest **schema 1.8**: `evidencePolicy`, plus `uiAffected` on each story.
- `bmad:report` adds a "Screens" part from `<output>/evidence/index.md`: before and after
  per screen and state, attached by hand.
- Guides: UI evidence in the standard process (step 3, dev run, pre-PR checklist,
  situations), the role guide (QA, UX) and the user guide.

## [0.32.2] — 2026-12-03

### Fixed
- **Sessions answered in English although `languages.communication` was Vietnamese.** The
  setting was read only inside planning skills.
  - The SessionStart hook now adds a `BMAD language:` line: talk to the user in that language
    in every reply, including dev runs and relayed agent reports, and write documents in
    `document_output`.
  - The Stop line follows the language. Vietnamese gets its own wording for the next step,
    "handoff complete" and "dev run in progress". Other languages get the short form
    `BMAD next: /<skill> (/bmad:next)` instead of English reasons.

## [0.32.1] — 2026-12-03

### Changed
- Config template `dev_runner:` gains `sync_from` and `post_pr_replies`, for dev-runner 0.4.0
  (sync from a chosen branch, `/dev-runner:pr-fix`).

## [0.32.0] — 2026-12-03

### Added
- **Security planned into every track**, not only Enterprise.
  - Stories carry `**Security:** sensitive — <trigger> | standard`. The triggers are auth /
    permissions, money, personal data, external input, upload, admin, public API, and secrets
    / crypto.
  - A sensitive story gets security ACs and a `Security tests` line; story-author fills them.
  - `bmad:readiness-check`: a sensitive story without a security AC or test → FAIL; a missing
    Security line → CONCERNS; a story that looks sensitive but is marked standard → CONCERNS.
- Config `security:`:
  - `level` standard | strict;
  - `dep_check` auto | command | osv-online | off.
- Handoff manifest **schema 1.7**: `securityPolicy`, plus a `security` field on each story.
  `dev-run-prompt.md` adds a secret scan before merge, security-focused reviews of sensitive
  stories, and a dependency check at the end.
- Guides: security in the standard process (steps, rule 9, pre-PR checklist, situations) and
  a "Bảo mật trong quy trình" block in the user guide.

## [0.31.3] — 2026-12-03

### Fixed
- **`bash -c "…"` look-arounds prompted.** Dev agents wrapped read-only chains in
  `bash -c "cd …; git ls-files …; grep … | head"`.
  - The read-only checker now checks the script inside `bash|sh|zsh -c` with the same rules,
    nested at most 3 deep. Anything that writes still prompts.
  - The planning hook also considers single `sed`, `cd` and `bash -c` commands.

## [0.31.2] — 2026-12-03

### Fixed
- **Read-only look-arounds still prompted**, for example
  `cd <repo>; B=story/1.6-…; git show $B:file | sed -n 30,60p; git grep -n "…" $B -- dir | head`.
  `readonly_cmd.py` now also accepts these, still only when every part reads:
  - `cd DIR`;
  - lone `NAME=value` assignments;
  - `sed -n` in print-only form (`N,Mp`, `$p`, `/re/p`);
  - `git grep` (never `-O`).
- **Security:** variables set inside the command (assignments and `for` loop words) are now
  substituted before each part is checked. `B=--output=x; git diff $B` and
  `for o in --output=x; do git diff $o; done` are rejected; earlier versions let a loop
  variable through.

## [0.31.1] — 2026-12-03

### Changed
- Config template `dev_runner:` gains `fix_attempts`, `auto_fix_bugs`, `sync_main` for
  dev-runner 0.2.0 (conflict resolution, test fixes, main sync, bug hunt).

## [0.31.0] — 2026-12-03

### Added
- **New companion plugin `dev-runner` (0.1.0)** in the marketplace runs the handoff:
  - `/dev-runner:run`: one approval, then a rolling queue of developer agents (sonnet /
    medium, one worktree per story) and opus / medium reviewers, with local `--no-ff` merges
    into the integration branch;
  - tests: conflict-zone tests after each merge, E2E per `testPolicy.e2e` and the full suite
    once at the end;
  - stories that need a decision, conflict on merge, or fail review twice are parked;
  - an end-of-run report; it never pushes;
  - `/dev-runner:continue` resumes; `/dev-runner:status` shows the table;
  - opt-in `dev_runner.allow_all` permission hook: approves everything except a safety floor
    (push, reset --hard, deploy, sudo, rm -r outside the project, edits outside it) and logs
    every decision to `<output>/.local/dev-run/permission-log.jsonl`.
- `bmad` points to it: the router hint, `/bmad:next`, the handoff summary and the
  `dev-run-prompt.md` header say "type `/dev-runner:run`" (pasting the prompt still works).
  Config template gains the `dev_runner:` section. The Vietnamese guide gains "Chạy dev bằng
  plugin dev-runner".

## [0.30.1] — 2026-12-03

### Fixed
- **Dev runs kept prompting on read-only look-arounds** such as
  `git show …; git ls-tree … | sort | tail; for b in …; do git ls-tree $b … 2>/dev/null | grep …; done`.
  Allow rules never match chains, and the auto-allow hook approved only single commands.
  New `hooks/scripts/readonly_cmd.py` checks the text (never runs it). The hook now approves
  a chain only when every part only reads:
  - git read subcommands, plus listing-only `branch` / `worktree` / `stash` / `remote`;
  - text filters such as sort, head, tail, grep and wc;
  - `find` without -exec / -delete;
  - `for` loops, and redirects to /dev/null.

  Substitution, background jobs, subshells, assignments, other redirects, `git -c`,
  `--output`, `sort -o`, `xargs`, `sed` and anything that writes still go through the normal
  prompt.
- `dev-run-prompt.md` rule 8 applies one command per call to the orchestrator too; only pure
  look-arounds may be chained. Preflight and the guide say what the hook approves.

## [0.30.0] — 2026-12-02

### Added
- **E2E test policy (`testing.e2e`).** End-to-end tests are planned on their own:
  - `scope`: `affected` (default, only what stories list) / `epic` (plus their folders) / `full`;
  - `when`: `end-of-epic` (default, once after the last wave merged, before the final PR) /
    `per-wave` / `final-pr`;
  - `full_on`: where the whole E2E suite runs — `final-pr` (default) / `nightly` / `never`.
- Story Testing gains the line `**E2E affected:**` (specs / `route:/path` / `none`); story-author
  fills it from the project's existing E2E specs.
- `build-dependency-graph.py` reads it; `plan-parallel-waves.py` takes `--e2e-scope`,
  `--e2e-when`, `--e2e-full-on` and writes `test_policy.e2e` (targets, stories with none) and
  `waves[].e2e` for per-wave runs. The parallelization plan gets an **E2E run** section.
- Handoff manifest **schemaVersion 1.6**: `testPolicy.e2e` and `conflictZones[].e2e`.
  `dev-run-prompt.md` states which E2E tests run and when, and reports their result.
- Vietnamese guide: "Chạy E2E: chạy cái nào, lúc nào".

## [0.29.1] — 2026-12-02

### Fixed
- **VS Code extension sessions kept prompting.** The extension ignores the project's
  `defaultMode` (and CLI flags), so the auto-setup `acceptEdits` never applied there.
  `preflight.py` now detects the extension (`CLAUDE_CODE_ENTRYPOINT=claude-vscode`), reports
  the mode from user settings only, and words its advice as "pick Auto / Edit automatically in
  the mode indicator under the prompt box" (or `claudeCode.initialPermissionMode`).
- `dev-run-prompt.md`, the router hint, `bmad:next`, `bmad:night`, `bmad:preflight` and the
  Vietnamese guide now give both ways to start in Auto mode: terminal flag and VS Code picker.
  The guide no longer claims Shift+Tab works in VS Code.

### Added
- **CLI and VS Code extension parity.** The SessionStart hook adds a `BMAD surface:` line in
  extension sessions so every skill words its instructions for the extension UI (mode
  indicator, Open in New Tab, `/plugins`, Customize › Permissions) instead of CLI flags.
  Preflight words `/permissions` and "keep the session open" per surface. The Vietnamese guide
  gains a "CLI hay extension VS Code" table (install, mode, new session, permissions, night
  runs, `--plugin-dir` is CLI only) and VS Code steps for install / update / troubleshooting.

## [0.29.0] — 2026-12-02

Tracks upstream **BMAD Method v6.x**.

### Added
- **Run policy for the dev side** (`parallel.run: roll`, default), so the waves no longer stop
  after wave 1.
  - The user approves the whole plan once.
  - The dev tool merges each story whose review passed into the integration branch itself
    (locally, no push) and starts every story whose dependencies are merged there as soon as
    a slot frees.
  - A story needing a human decision is parked, the others continue. The human merges only
    the final PR.
  - `merge-gate` keeps the old stop-after-each-wave behaviour.
- **Handoff manifest schema 1.5:** optional top-level `runPolicy` (mode, approval,
  startWhen, mergeBy, integrationBranch, maxParallel, onAskFirst, push). Handoff REFERENCE
  §3.3 "Rolling runner".
- The parallelization plan header shows the run mode and the model policy.
- **`bmad:preflight --for dev` checks more** (read-only):
  - a runner command whose next wave waits for a human merge into the epic / main branch;
  - hook scripts that match `rm|mv` without word boundaries and block words like
    "permissions";
  - allow rules pinned to a scratchpad or an old plugin-version path;
  - `git rev-parse / merge-base / rev-list` added to the proposed dev rules.
- **`dev-run-prompt.md`** (from `bmad:handoff`): the exact text to paste into a new dev
  session so it runs every wave back to back, filled from `runPolicy`, `modelPolicy` and
  `testPolicy`. Plain language, no planning-tool name. The user no longer has to know what to
  say to the dev tool.
  - `bmad:handoff` triggers on "run the waves", "continue the run", "chạy nhiều wave",
    "chạy song song", "bắt đầu code thế nào", "nói gì để chạy dev".
  - The router suggests `bmad:handoff` when stories are ready but no run prompt exists. With
    the prompt it says "open a new dev session and paste …", and during a run "say
    'continue the run' or paste it again".
  - The next-step line, `/bmad:next` and the workflow map show the same instruction.

### Fixed
- `detect-state.sh` reported no parallel plan when `parallelization-plan.md` existed without
  `waves.json` (`ls` fails if any listed path is missing), so the router kept suggesting
  `bmad:parallel-plan`.
- `preflight --for dev` with an old `delivery.dev_model: opus` (no `review_model`) told the
  user to move dev agents to opus. It now checks against the current policy (implement
  sonnet/medium, review opus/medium) and says the config is outdated.
- Removed examples taken from one specific project (app names, colours, counts, routes,
  story ids) from the `current-ui` template, `bmad:ux`, `story-author`, `hotspot-check.py`,
  the report reference and the guide. Examples are generic now.

## [0.28.0] — 2026-12-02

Tracks upstream **BMAD Method v6.x**.

### Added
- **`/bmad:next`**: one command for "what now?".
  - It shows the next step from the bmad:help router with its reason and notes, asks one
    question (run it / show the map / not now), and on yes runs that skill.
  - `/bmad:next map` shows the whole workflow.
  - It never runs a step without the user's yes.
- **Reviewed ticks in the workflow map** (`help.require_review: true`, default). A reviewable
  document is ✓ only when its latest review PASSed and nothing changed since.
  - The review can be a Validate report in `audit/`, or the readiness gate for prd,
    tech-spec, architecture, epics, devops, threat-model and cybersec.
  - New mark ◐: made but not reviewed, or changed since the review.
  - CONCERNS or FAIL → ⚠, with the report named.
  - Unreviewed documents become a "Validate (…)" next action.
- Guide: "Chỉ cần nhớ hai lệnh", the meaning of the marks, and that a bare `/bmad` is not a
  command.

## [0.27.0] — 2026-12-02

Tracks upstream **BMAD Method v6.x**.

### Added
- **Workflow map in `bmad:help`** (`workflow_map.py [--write]`, read-only). It shows the
  whole workflow for the project's track, not just one next step:
  - **Steps:**
    - start: init, document-project, bpm and adopt-sdd when they apply, product brief;
    - requirements and design: prd or tech-spec, ux, architecture, and on Enterprise also
      devops, threat-model and cybersec;
    - breakdown: epics, stories, CQs;
    - handoff: readiness, sprint and parallel planning, handoff;
    - after dev: report, retrospective, consolidate.
  - **Marks** with their facts: ✓ done / → current / ⚠ attention / ○ to do / – skipped.
    The facts include stories ready or done, oversized stories, outside waits, hotspots,
    missing `current-ui.md` and reports due.
  - **Next actions:** up to 3, ordered by how much they block.
  - **`--write`** saves `workflow-status.md`, with plain step names when
    `publish.mention_bmad: false`.
  - Triggers: "list the workflow", "liệt kê quy trình", "đang ở bước nào", "bản đồ quy trình".
- **Entry points** (help REFERENCE and guide): from an idea, messy documents, an existing
  PRD / BRD, a BA's documents, SDD, or running code into the same workflow. Also covers the
  BA's role (decides business CQs, confirms process maps, receives reports).

### Fixed
- `bmad:help`:
  - a split parent no longer keeps an epic "not done", so retrospective and consolidation
    become due;
  - `waiting_for` counts only stories whose story file is not finished; sprint-status may
    lag behind the dev tool.

## [0.26.0] — 2026-12-02

Tracks upstream **BMAD Method v6.x**.

### Changed
- **Dev-side model policy:** implement = **sonnet · medium**; every review, including the
  re-review of a fix = **opus · medium**. One policy for every story, with no tiering by
  risk.
  - `delivery.dev_model` default changed from `opus` to `sonnet`. New keys: `dev_effort`,
    `review_model`, `review_effort`.
  - Handoff manifest **1.4** adds the optional `modelPolicy` (`implement` / `review` →
    `{model, effort}`). `modelHint` now defaults to `sonnet`.
  - Handoff tells the user that a fork inherits the main session's model, so implementation
    should use a named dev agent whose frontmatter sets `model` and `effort`.
- **`bmad:preflight --for dev`** (read-only) reports:
  - dev / review agents in `.claude/agents/` whose `model` / `effort` differ from the policy;
  - commands or skills that pick models per story by risk, or override `model:` on the
    agent call;
  - a config still on the old `dev_model: opus` default.

  It never edits project files.
- Guide: `docs/huong-dan-su-dung.md` "Chọn model".

## [0.25.0] — 2026-12-01

Tracks upstream **BMAD Method v6.x**.

### Added
- **`hotspot-check.py`** (`bmad:parallel-plan`, read-only) finds what makes "parallel"
  stories run one by one:
  - files in the Owned Scope of ≥ `parallel.hotspot_min` (3) stories, each with a
    decoupling pattern for its kind (append-only list, registration entry point, i18n
    bundle, barrel index, dependency manifest, shared schema / config);
  - "Blocked by" edges whose only reason is a shared file (collisions, not dependencies).

  It simulates the waves now and after one small foundation story that removes the
  hotspots (for example 7 waves → 3).
  `--summary` gives one line for `bmad:help`.
- `bmad:parallel-plan` runs it before sorting and shows the before/after instead of
  serialising silently; the fix goes through `bmad:correct-course`. `bmad:epics-and-stories`
  runs it after the size check. `epic-scoper` now says: decouple shared files with a
  foundation story, never chain stories for a shared file, and every "Blocked by" names
  what is produced and read.
- `bmad:help`:
  - suggests `bmad:parallel-plan` when ≥3 stories are ready and no
    `parallelization-plan.md` exists;
  - notes hotspots and the waves they cost;
  - notes stories waiting on outside items (`waiting_for` in `sprint-status.yaml`);
  - the UserPromptSubmit context now also carries these notes to Claude.
- Guide: `docs/huong-dan-su-dung.md` §7 "Vì sao đã lên kế hoạch song song mà story vẫn chạy từng cái một?".

## [0.24.0] — 2026-12-01

Tracks upstream **BMAD Method v6.x**.

### Added
- **`bmad:ux` Adopt**: new UX now matches the existing UI instead of inventing a new look.
  - **`ui_inventory.py`** (read-only) finds every frontend app and reports, with
    `file:line` sources:
    - the stack (framework, Tailwind v3 config or v4 `@theme`, CSS Modules, UI libraries);
    - tokens (CSS custom properties, theme);
    - the de-facto scale (most-used Tailwind utilities per family);
    - drift (hard-coded colours, arbitrary classes);
    - components (props, usage counts);
    - patterns (table, form, modal, drawer, pagination, tabs, toast, empty / loading / error);
    - routes (Next app / pages router) and screenshots.

    It skips tests, e2e and scripts, and never builds, installs or opens a browser.
  - **`current-ui.md`** (new template) holds canonical tokens, canonical components, screen
    archetypes with reference screens, voice, drift (observations only), and inherit rules.
  - **Inherit rules:** DESIGN.md / EXPERIENCE.md use only these tokens and components, and
    name a reference screen. Anything new needs a decided CQ. Drift is never fixed inside a
    feature story.
  - **`story-author`:** UI stories cite `current-ui.md`, carry an AC naming the components
    and reference screen, and plan a screenshot comparison.
  - **Validate** checks new screens against the inventory.
  - **`bmad:help`** detects a frontend without `current-ui.md`. It routes UX to Adopt and adds
    a note on architecture and story steps.
- Guide: `docs/huong-dan-su-dung.md` §7e.

## [0.23.0] — 2026-12-01

Tracks upstream **BMAD Method v6.x**.

### Added
- **`bmad:report`** writes evidence-based, paste-ready reports: story / task comment, epic
  summary, wave / branch note, PR description and release notes.
  - Facts come only from the story, the dev tool's Dev Agent Record, read-only git (commits,
    files, out-of-scope changes, migrations) and a test report (JUnit XML or `go test -json`).
  - Each AC is marked ✅ / ❌ / ⚠️ / ❔ (not verified) with its evidence. The report never
    says "tests pass" without proof, and states an empty Dev Agent Record plainly.
  - Output is Markdown or Jira wiki markup (`report.format`), in `report.language`, under
    `<output>/reports/`. Nothing is posted.
  - `report_facts.py story|epic|due` gathers the facts.
- **Temporary ticket keys:**
  - Stories carry `**Ticket:** TMP-<story>` (or a real key, or `none`). A temporary key never
    blocks ready-for-dev. `jira-map.md` maps temporary keys to real ones.
  - `tickets.py`:
    - `status`;
    - `csv`: a Jira import file, with Epic Link only for real epic keys;
    - `resolve`: writes real keys into the stories;
    - `scan`: finds temporary keys left in commits or added lines of `BASE..HEAD`, or in text.
  - The publish guard blocks `gh pr create|edit` into main/master (or with no `--base`) whose
    title or body still holds a temporary key. This works whether or not
    `publish.mention_bmad` is set.
- Wiring:
  - `bmad:help` suggests a report when a story is done without one (`REPORT_DUE`);
  - `bmad:parallel-plan`'s final-PR checklist adds keys resolved, scan clean, and the PR
    description from `bmad:report`;
  - `bmad:night` may draft reports (REFERENCE §3 8a);
  - `story-author` writes the Ticket line;
  - config gains `report:` and `tickets:`.
- Guide: `docs/huong-dan-su-dung.md` §7d.

## [0.22.0] — 2026-12-01

Tracks upstream **BMAD Method v6.x**.

### Added
- **Story size limits** (`delivery.story_limits`): at most 8 routes / endpoints / handlers /
  screens, 10 Owned Scope paths, 7 ACs and ~4,000 words per story. New
  `scripts/story_size_check.py` flags any story above them as SPLIT. It counts routes named
  in the story and claims like "30 routes", and skips split parents and done stories.
  - `bmad:epics-and-stories` runs it next to the scope-conflict check. A flagged story
    cannot become `ready-for-dev`. Validate checks it.
  - `story-author`, the sizing guide and REFERENCE carry the new split signals.
  - Why: one dev agent applying a change to 30 routes ran for 90 minutes and 437k tokens.
- **Testing › Dev run line** in every story: one command per shell call (no `&&` / `;` / `|`,
  `git -C`), focused tests with summary output, read only Owned Scope and cited files, and
  a final report of ≤20 lines. This keeps dev-agent context small and lets allow rules match.
- **`bmad:preflight --for dev`**:
  - adds read-only git rules;
  - warns that `acceptEdits` still prompts on Bash (unattended dev should use allow rules
    or `--permission-mode auto`) and that allow rules never match chained commands;
  - gives context-size advice;
  - no longer proposes `npx` in pixi projects.
- **Next-step nudge that is actually visible.** The Stop hook used to print to stdout, which
  neither the user nor Claude sees. It also had its own crude routing: it required a
  product brief and ignored track, CQs and stories. `suggest-next.sh` now:
  - asks bmad:help's router (`recommend-next.sh`), the single source of truth;
  - **Stop:** shows the user one `BMAD next: /bmad:<skill> — why` line as a `systemMessage`;
  - **UserPromptSubmit (`--context`):** gives Claude the same line, so a reply that finishes
    a planning step ends with "next step: …" in the user's language.
  - is configured with `help.nudge: always | on-change | off` and stays silent while a night
    charter is open.
- `bmad:help` routing fixes:
  - UX is suggested only before architecture and stories exist;
  - `DESIGN.md` / `EXPERIENCE.md` count as UX done;
  - `help.skip_ux: true` turns UX off;
  - split, cancelled, dropped or superseded stories no longer count as "not ready".
- Guide: `docs/huong-dan-su-dung.md` "Cấu trúc một story", §2 (automatic next step) and §6d.

## [0.21.1] — 2026-12-01

### Added
- **Automatic permission setup** (`permissions.auto_setup: true`, default). At session start
  in a BMAD project, `preflight.py --auto` creates or completes `.claude/settings.local.json`:
  - `defaultMode: acceptEdits`, only when no settings file sets a mode;
  - read-only allow rules.

  It never removes or changes existing entries and leaves an invalid file untouched. It
  git-ignores the file via `.git/info/exclude`, never sets bypassPermissions, and prints one
  line only when it changed something. `--write` also refuses an invalid file and git-ignores.
- Guide §6d: how the automatic setup works, and that `claude --permission-mode …` is a
  terminal command (in the chat box use the mode picker or Shift+Tab).

## [0.21.0] — 2026-12-01

Tracks upstream **BMAD Method v6.x**.

### Added
- **Auto-allow hook** (`hooks/scripts/auto-allow.sh`, PreToolUse). Parallel and night
  planning no longer stalls on permission prompts. It approves only:
  - edits inside the output folder;
  - the plugin's own scripts, as a single command (no chaining, pipes, substitution or
    redirects). `py.sh` may only run a plugin `.py`. Subcommands that write outside the
    output folder keep the prompt;
  - read-only `git` and `gh`.
  Everything else prompts as before. Deny and ask rules, the night floor and the publish
  guard still win. Turn it off with `permissions.auto_allow_planning: false`.
- **`bmad:preflight`** (`preflight.py --for planning|parallel|night|dev [--mode] [--write]`):
  - reads user, project and local settings plus the config;
  - reports the mode, the hook, missing allow rules, and deny rules that block planning;
  - proposes a `.claude/settings.local.json` snippet and merges it only on the user's yes.
  `bmad:night` (preflight), the parallel fan-out in `bmad:epics-and-stories`, and
  `bmad:handoff` (dev profile) call it. It never proposes bypassPermissions.
- Guide: `docs/huong-dan-su-dung.md` §6d.

## [0.20.0] — 2026-12-01

Tracks upstream **BMAD Method v6.x**.

### Added
- **`bmad:consolidate`**: plans the cleanup of migrations and tests that pile up over sprints.
  Four intents:
  - **Scan** → `consolidation/consolidation-plan.md` + `scan.json`. The read-only
    `consolidate_check.py scan` reports, with an evidence grade:
    - migrations: a column or table created then dropped (M1/M2), a table changed in many
      migrations (M3), data migrations (M4), the count over the threshold (M5), a column
      altered repeatedly (M6);
    - tests: skipped (T1), duplicate names (T2), imports of removed code (T3), identical
      bodies (T4), no assertion (T5).
    Findings become `CF-NN` with an action and their AC impact. The migration cut-off, any
    production squash, removing an AC's only test, and data migrations are strategic user
    decisions. Removals go in an **Approved removals** table.
  - Cleanup stories run as their own batch (`integration/consolidate-<date>`): a baseline
    story in wave 1, the migration squash alone in its wave with `Risk: high`, and test
    cleanup by area. Each carries a LOCKED **before/after verification contract**: schema
    equality from a fresh DB, upgrade from the production head is a no-op, every
    baseline-passing test still passes or is an approved removal, no AC loses its test,
    old migrations archived for rollback.
  - **Pre-release**: collapse the migrations an integration batch added that no shared
    environment has applied, before its final PR.
  - **Verify**: `consolidate_check.py compare baseline.json after.json --plan …` reads the
    dev tool's reports. Exit 0 = PASS, 2 = FAIL. Tests failing at baseline are reported as
    pre-existing.
- `config.yaml` → `consolidate:` (`every_epics`, `migration_dirs`, `test_dirs`,
  `migration_threshold`, `table_change_threshold`, `prerelease_squash`, `legacy`).
- `bmad:help` suggests a Scan once `consolidate.every_epics` epics are done and not yet in
  a consolidation plan (`**Epics covered:**`).
- `story-author` notes when a migration touches a table another unreleased story of the
  same batch changes, and copies the verification contract into consolidation stories.
- `bmad:parallel-plan` adds the Pre-release collapse to the final-PR checklist and plans
  consolidation batches separately from feature waves.
- Brownfield: the legacy zone is in scope only with `consolidate.legacy: true` and a decided CQ.
- Night mode: Scan and Verify are night-safe (read-only, write only
  `<output>/consolidation/`; the floor allows them and still blocks test runners, `rm`,
  `git rm` and framework squash commands). They can be queued, or picked by
  `initiative: planning` (`night/REFERENCE.md` §3 item 8b). The migration cut-off,
  squashing applied migrations, removing an AC's only test, and data migrations are
  parked as Open CQs, never decided overnight. A Verify FAIL becomes morning items.
- Guide: `docs/huong-dan-su-dung.md` §7b (including a "Chạy đêm" subsection) and §6c.
- **`publish.mention_bmad: false`**: nothing that leaves the machine mentions BMAD.
  `brownfield.publish: export` implies it.
  - New `scripts/mention_check.py`:
    - `commit`: staged files, added lines, paths and the commit message;
    - `text`: PR / issue / release title and body;
    - `exclude`: adds the output folder and `CLAUDE.local.md` to `.git/info/exclude`;
    - `status`.
  - The publish guard now also runs in this mode. It blocks `git add` of the workspace, a
    commit that mentions BMAD, new or pushed branch names containing `bmad` (deleting one is
    fine), and `gh pr|issue|release create|edit|comment` text that mentions it.
  - `session-start` prints the rule. `story-author` adds a publishing rule line to Dev
    Notes and suggests plain branch, migration and test names. `bmad:init` asks once and
    sets it up. `bmad:parallel-plan` replaces a configured branch name containing `bmad`.
  - Docs export strips `bmad:` skill names and output-folder paths, and refuses to write a
    file that still mentions BMAD. Export markers are now `<!-- sync:k… -->`; old
    `<!-- bmad:k… -->` pairs are still read.
  - Default integration branch renamed from `integration/bmad` to `integration/next`.
    Existing configs keep their value.
  - `bmad-cq-gate` 0.2.1: in this mode, provisional code is marked with a plain
    `provisional: <question>` comment instead of `CQ-NNN provisional`.
- Guide: `docs/huong-dan-su-dung.md` §7c.

## [0.19.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- **`bmad:cybersec`**: security planning after `bmad:threat-model`. It adapts the
  planning-relevant parts of BMAD-CYBERSEC (MIT) and leaves out all of its execution
  features. It has three intents:
  - **Review** → `security/security-review.md`:
    - an 8-domain control baseline with a project ASVS 5.0 level;
    - a cross-component pass (transitive trust, data aggregation);
    - design-time attack paths to crown jewels, each with a named breaker;
    - lenses: zero trust (NIST SP 800-207 tenets), OWASP API Top 10 2023, OWASP LLM Top 10 2025;
    - operational readiness: vulnerability SLA built on CVSS + EPSS + KEV × asset tier,
      incident severity tiers and notification clocks, detectability per feature, cloud baseline;
    - specific `SREC-NN` recommendations.
  - **Compliance** → `security/compliance-matrix.md`: `OBL-NN` per framework, gap type, Risk ×
    Audit → P0–P4, evidence by design with an owning story, non-software obligations
    listed for the user.
  - **Abuse** → `security/abuse-cases.md`: `ABU-NN` misuse scenarios. Each carries a testable
    expected behavior, an OWASP 2025 / API / LLM category, an ASVS chapter, an owner, and a
    planned test level.
- Accepted controls are appended to the SWI table in `threat-model.md`, which stays the
  single list of security work. `cybersec_check.py` (advisory, read-only) flags:
  - generic control wording;
  - missing hand-offs, and SWIs the hand-off names that do not exist;
  - priorities that do not match Risk × Audit;
  - critical abuse cases with no owner.
- Wiring:
  - `story-author` copies ABU into ACs and planned security tests, and OBL evidence into
    Dev Notes; a critical ABU sets `Risk: critical`.
  - `bmad:epics-and-stories` lists `threat-model.md` and `security/` as inputs.
  - `bmad:readiness-check` fails on a P0 SREC/OBL with no SWI or a critical ABU with no story.
  - `bmad:help` suggests `bmad:cybersec` on Enterprise before stories.
  - Export mode copies `security/*.md` to `<export_docs_dir>/security/`.

## [0.18.1] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Fixed
- **pixi projects:** every bundled Python helper now runs through the shared
  `scripts/py.sh` (`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" <script.py> …`), which
  replaces the bare `python3` calls. The pixi-env guard blocked those calls, and Claude
  then tried to install Python. The interpreter is chosen in this order:
  - `$BMAD_PYTHON`;
  - the python already in the project's pixi env (`.pixi/envs/<env>`, used directly so
    nothing is installed and the lock is not touched);
  - `python3` (≥ 3.8) on PATH.
  Nothing is ever installed. In a pixi project with no python at all, the helper stops
  and asks for `pixi add python` in the project.
- **Installs in pixi projects go through pixi.** The SessionStart hook now runs in any
  project with `pixi.toml` or `[tool.pixi]`, even one without BMAD set up. It tells
  Claude to state and plan every install as `pixi add <pkg>` in the project and every
  command as `pixi run …`, never pip, uv, npm -g, brew, apt or a separate install. The
  `story-author` subagent and `bmad:devops` follow the same rule in stories and
  deployment plans. The publish-guard hook, `bmad:help`'s
  detect-state and `night-charter.sh` use the same wrapper.
- **Night floor:** `pixi` (run / exec / add / install) is now denied overnight, like the
  other runners. Before this fix, `pixi run pytest` slipped through.

## [0.18.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Changed — BREAKING (shorter commands)
- The plugin is now named **`bmad`** (was `bmad-planning-orchestrator`) and skills drop the
  `bmad-` prefix: `/bmad:prd`, `/bmad:help`, `/bmad:cq`, `/bmad:night`, `/bmad:adopt-sdd`…
  (was `/bmad-planning-orchestrator:bmad-prd`). Subagents: `bmad:story-author`,
  `bmad:epic-scoper`, `bmad:readiness-auditor`.
- Skill folders moved: `skills/bmad-<name>/` → `skills/<name>/`. Install with
  `/plugin install bmad@bmad-method-harness`; an existing install must be uninstalled
  (`bmad-planning-orchestrator@bmad-method-harness`) and reinstalled. Planning workspaces
  (`bmad-output/`) are unaffected.
- Upstream BMAD names (in the mapping table and attribution footers) are unchanged.
- The repository folder stays `bmad-planning-orchestrator/`; the display name stays
  "BMAD Planning & Orchestrator".

## [0.17.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- **Test-policy safeguards** (`testing:` in `config.yaml`):
  - `own_tests_at_merge: [wave-1, critical]`: foundation and critical-risk stories also
    have their own tests scheduled at merge.
  - `sync_main_each_wave`: `main` is merged into the integration branch before each wave,
    and merge commits are kept (`merge story X.Y (wave N)`) so a failing final PR can be
    bisected.
  - `final_pr_scope: epic | release | all` (default epic: `integration/epic-N`).
  - "Shared Surfaces" in the architecture template feed conflicts and conflict zones.
  - SDD write-back keeps `done` as review until `sdd_sync.py --final-pr-passed`.
- `build-dependency-graph.py`: `--architecture` (shared surfaces), `--epics`, and the story
  risk score. `plan-parallel-waves.py`: `--own-tests`, `run_own_tests_at_merge`,
  `before_wave`, merge messages.
- **Night mode × tests**:
  - Planning upkeep for the test policy, as an initiative source: fresh conflict zones,
    AC-to-test coverage, final-PR readiness.
  - Nightly-CI triage: read-only `gh run list/view` (the only `gh` the night floor now
    allows), `scripts/test-signal-map.py` maps failures to stories / waves / conflict
    zones, investigations and backlog fix stories, and a **TEST SIGNALS** section in the
    morning report.
  - The nightly-CI workflow spec lives in `bmad-parallel-plan/REFERENCE.md` and is handed
    off as a DevOps work item.
- Handoff `testPolicy`: `ownTests`, `beforeWave`, `finalPrScope`, and `nightlyCi`
  (optional fields, schema 1.3).

## [0.16.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- **Test policy** (`testing:` in `config.yaml`, planned here, run by the dev tool):
  - `during_epic: conflict`: after each wave merges, run only the tests covering the
    wave's conflict zone. That zone is the paths and shared modules the wave shares with
    earlier waves, plus contract tests for the shared surfaces it changes. No full suite
    mid-epic.
  - `full_suite: final-pr`: all waves merge into one integration branch
    (`integration/bmad`). The full suite plus `final_pr_requirements` run once, on the
    final PR to `main`.
- `plan-parallel-waves.py`: `--full-suite final-pr|per-wave`, `--integration-branch`;
  each wave gets a `conflict_zone` (paths, modules, story pairs), and the output has a
  top-level `test_policy`.
- Handoff manifest schema **1.2 → 1.3**: optional top-level `testPolicy` (conflict zones
  per wave, final PR and its requirements).
- `bmad-document-project` and `bmad-adopt-sdd` record the project's / SDD's own test
  rules (constitution, CONTRIBUTING, plan "Testing", CI) into
  `testing.final_pr_requirements`, each with its source.

### Changed
- Parallelization plan template: conflict-check table per wave and a "Final PR" section;
  waves no longer PR to `main` one by one (`per-wave` keeps the old behaviour).
- Story Testing section gains a **Run policy** line; readiness-check flags a missing one
  and an empty `final_pr_requirements` when the project has test rules.

## [0.15.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- **Export mode** for existing projects (`brownfield.publish: export`): the BMAD workspace
  stays local (`.git/info/exclude`, never `.gitignore`), and `bmad-adopt-sdd` **Export**
  writes what the team needs into the project's own locations and formats:
  - decided CQs go into the spec's clarifications, and requirements into the spec;
  - new stories become SDD task lines with the next SDD id;
  - architecture decisions go into the plan, or the ADR folder if the repo has one;
  - business-process maps and the threat model go into `docs/`.

  Exported blocks carry opaque markers so a re-export updates them in place without
  touching text people wrote. BMAD ids never reach committed files or code (story code
  markers use the SDD task id).
- `scripts/sdd_export.py`:
  - `setup` adds the workspace to `.git/info/exclude`;
  - `docs [--apply]` exports the maps and the threat model with readable text instead
    of BMAD ids;
  - `leak-check [--all]` checks for workspace files and BMAD ids;
  - `key` prints an opaque marker.
- `hooks/scripts/publish-guard.sh` (PreToolUse Bash): blocks `git add` of the workspace
  and commits whose added lines contain BMAD ids, when publish is export.
- `config.yaml`: `brownfield.publish` (commit | export) and `brownfield.export_docs_dir`.

### Changed
- `bmad-handoff` runs Export first in export mode; the bmad-cq code-marker rule uses
  SDD ids in export mode.

## [0.14.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- `bmad-bpm` — business process mapping from the code (read-only). Under
  `business-processes/` it writes swimlane flowcharts (`BP-NNN`), entity lifecycles as
  state diagrams (`LC-NNN`), and integrations as sequence diagrams (`INT-NNN`), all in
  Mermaid, plus an `index.md` landscape, a process × module × FR matrix, and a glossary.
  Every step is numbered, explained in plain language, and cited to `path:line` or marked
  `[Inference]`; business rules (BR-NN), exceptions, and a gap table vs PRD / SDD / UX.
  Contradictions → CQs, load-bearing facts → claims. Intents: Create, Update, Validate
  (opus auditor), To-be.
- `scripts/bpm-discover.sh` (grep for routes, jobs, events, states, workflows,
  integrations) and `scripts/bpm_check.py` (numbering ↔ tables, sources exist, Mermaid
  shape and quoting).

### Changed
- `bmad-prd` and `bmad-threat-model` read the maps when present; `bmad-document-project`
  offers `bmad-bpm`; `bmad-help` suggests it before the PRD on existing code.

## [0.13.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- **CQ preflight** (`cq.preflight: auto | ask | off`, default `auto`): `bmad-sprint-planning`,
  `bmad-parallel-plan`, and `bmad-night` (Sleep) first run `bmad-cq` **Auto-decide** — the AI
  scores each Open CQ's options against the plan, picks the best, and records it
  **Provisional** (`Decided by: AI (auto-preflight)`, assumption, review trigger, D-ID).
  Floors keep a CQ Open for the user: the best option contradicts an accepted D-ID or an
  explicit user statement, or needs facts only the user has. At night, new CQs are
  auto-decided the same way and listed under APPROVE THESE in the morning report.
- `cq-count.sh --open` lists Open CQs.

### Changed
- bmad-cq: the user owns every decision and may delegate the first, Provisional call to
  the AI; Review / Reverse stay with the user.

## [0.12.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Changed
- **Sonnet plans, opus reviews.** Every skill declares `effort: medium` and no model, so
  it inherits the session model (run the session on sonnet) and never breaks the prompt
  cache with a model switch. `story-author` and `epic-scoper` subagents: sonnet.
- Every skill's **Validate** intent is delegated to the `readiness-auditor` subagent
  (opus, own context); the auditor gains a generic `artifact` domain that applies the
  calling skill's own checklist plus D-ID / claims / CQ / brownfield checks.
- `bmad-readiness-check` runs as `context: fork` on opus.
- `bmad-builder`'s scaffold emits `effort: medium` and no model.
- The dev-tool `modelHint` in the handoff manifest stays `opus` (`delivery.dev_model`).

## [0.11.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Changed
- One model for everything: the planning subagents (`story-author`, `epic-scoper`,
  `readiness-auditor`) now run on **opus** (were sonnet). No per-task model tiering.
- `handoff-manifest.json` schema **1.1 → 1.2**: optional top-level `modelHint`, filled
  from the new `delivery.dev_model` in `config.yaml` (default `opus`).

## [0.10.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- `bmad-adopt-sdd` — brings an existing project's spec-driven documents (specs, plans,
  tasks) under the BMAD plan instead of beside it: `sdd-map.md` maps every SDD file and
  task to a BMAD target; PRD / architecture / stories are built from the SDD with
  citations; gaps become CQs. `scripts/sdd_sync.py coverage` reports unmapped items;
  `sync [--apply]` writes story status back to the mapped SDD task marker (checkbox or
  `Status:` line) and nothing else, logging to `sdd-sync.log`.
- `config.yaml` → `brownfield.legacy_docs_mode: protect | adopt` and `brownfield.sdd_writeback`.

### Changed
- Brownfield guide gains an "Adopt mode" section; protect remains the default.
- `bmad-help` routes to `bmad-adopt-sdd` when SDD markers drift from story status.
- `bmad-document-project` offers adoption when it finds SDD documents.

## [0.9.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**. Adapts planning-side features of
[bmad-swarm](https://github.com/odoowallet/fork-BMAD-Swarm) (MIT); its code-writing,
testing, review, and merge features were left out (planning-only scope).

### Added
- `bmad-night` — night mode for planning: a charter (`night/charter-<date>.md`) arms a
  fail-closed floor hook (edits only inside the output folder; no code, tests, builds,
  installs, git writes, deletes, `ready-for-dev`, or handoff manifest overnight). Night
  Ladder: fork reversible choices, propose low-stakes ones, park high-stakes ones as Open
  CQs. A user prompt lifts the floor; a Stop hook keeps the session on the queue with a
  no-progress tripwire; `morning-report.sh` builds a ranked six-section morning queue from
  durable files. Off by default (`night.enabled` in `config.yaml`).
- `bmad-advisory` — R-NNN recommendations with per-recommendation stakes, three delivery
  modes, a contradiction floor, and re-open triggers (`advisory-log.md`).
- `bmad-retrospective` — epic retrospectives and the `lessons-learned.md` L-ID ledger,
  fed forward into the next epic's stories.
- `bmad-elicit` — 16 elicitation methods to deepen one weak section of any artifact.
- `bmad-threat-model` — STRIDE/DREAD threat model and security work items (required on
  Enterprise) with `scripts/dread-score.sh`.
- **D-ID decision traceability** (`resources/decision-traceability.md`): tactical vs
  strategic decisions, `Affects`, status lifecycle, supersession; `update-status.sh
  decision` assigns the next D-ID; PRD / ADR / story templates cite D-IDs.
- **Claims table** (`resources/claims-table.md`) and `scripts/claims-lint.sh` with claim
  decay (`--decay`, read-only git); research template gains a `## Claims` section.
- **Project brain** (`project-brain.md`, seeded by `bmad-init`) and a PreCompact hook that
  flushes it into the compaction summary; SessionStart asks for a read-back.
- **Risk score** on every story (five factors, 5–15 → standard / elevated / critical).
- `bmad-brainstorm/REFERENCE.md` — 13 more techniques and anti-bias disciplines.

### Changed
- `handoff-manifest.json` schema **1.0 → 1.1**: optional per-story `risk` and `decisionIds`.
- Decision-log template and every skill's entry format use `### D-NNN · date — title`.
- `bmad-help` routes to an open night / pending morning report, pause-tier advisories,
  the Enterprise threat model, and epics that need a retrospective.
- `bmad-readiness-check` and `readiness-auditor` check D-ID citations, claims, advisories,
  threat model, and critical-risk approvals.
- Story `Blocked by` edges need a named reason (stories are independent by default).

## [0.8.0] — 2026-11-30

Tracks upstream **BMAD Method v6.x**.

### Added
- **Existing-project (brownfield) support**: `resources/brownfield-guide.md`, a
  `brownfield:` block in `config.yaml` (legacy and new zones), "Existing Project
  Constraints" in `project-context.md`, and `## Legacy Touchpoints` in the story template.
- `scripts/brownfield-check.sh` — a story may plan a change to a legacy path only
  through a Legacy Touchpoint backed by a decided CQ that names the path.
- `bmad-document-project` records existing spec / plan / task conventions and proposes zones.
- Planning skills and subagents follow the brownfield guide when it is enabled.
- `bmad-readiness-check` fails on brownfield violations; `bmad-handoff` leaves violating
  stories out (and now allows `Bash` to run the check).

### Changed
- `bmad-init` no longer rewrites an existing `config.yaml`; a re-run updates only the
  project name and track.

### Fixed
- `bmad-init` could write into a folder of existing project files. It now stops (exit 3)
  unless the user confirms with `--adopt`, and never replaces a non-BMAD `config.yaml`.

## [0.7.0] — 2026-11-29

Tracks upstream **BMAD Method v6.x**.

### Added
- **`bmad-devops`** — deployment planning for local, dev, staging and production
  (`devops-plan.md` template, Create / Update / Validate). Plans only.
  Adds an architecture feasibility gate, a planning coverage checklist
  (`CHECKLIST.md`) with READY / CONDITIONAL / NOT READY verdict, and a brownfield
  Assess intent. Adapted from `matthew-on-git/bmad-module-infrastructure-devops`
  (MIT, see `ATTRIBUTION.md`).
- `bmad-devops` guides: deployment targets (local / cloud / on-prem / hybrid),
  tool selection (incl. Argo CD vs Flux), per-tool artifact specifications, and
  environment parity with simulation levels and a difference register. Plan
  template gains an artifact catalog (`ART-NN`) that `bmad-epics-and-stories`
  carries into stories.
- `bmad-help` detects `devops-plan.md` and routes Enterprise projects to
  `bmad-devops` before epics and stories.

## [0.6.0] — 2026-11-29

Tracks upstream **BMAD Method v6.x**.

### Added
- **`bmad-cq`** — cross-phase clarification questions with Provisional decisions
  (Raise / Decide / Review / Reverse / Status), `cq-log.md` template and
  `cq-count.sh` helper.
- `bmad-init` seeds `cq-log.md`; `config.yaml` gains `paths.cq_log` and
  `cq.decider` / `cq.gate_mode`.
- Story template gains `## Clarifications (CQ)`; `story-author` reports Open CQs.
- `bmad-help` routes to `bmad-cq` when a story lists an Open CQ
  (`detect-state.sh` emits `CQ_OPEN`, `CQ_PROVISIONAL`, `CQ_BLOCKED_COUNT`, `CQ_BLOCKED_IDS`).
- `bmad-readiness-check` counts CQs: Open CQ on a story = FAIL, other Open = CONCERNS.
- SessionStart hook prints a one-line CQ summary.
- PRD / tech-spec / architecture / UX / epics-and-stories / correct-course raise
  CQs instead of guessing or writing "TBD".
- Marketplace now also lists the dev-time companions **`bmad-cq-gate`** and **`pixi-env`**.

### Fixed
- `detect-state.sh` never recognised the template's `**Status:**` line, and read
  the lifecycle comment as the status — story counts / ready-for-dev routing were wrong.
- `readiness-check.sh` exited silently (no verdict) when the requirements doc had no
  `FR-NNN` labels (`set -o pipefail` + empty `grep`).
- SessionStart hook now reads `config.yaml` written by `bmad-init` (custom output folder).

## [0.5.0] — 2026-06-19

Initial public preview of the Claude Code **plugin** (pre-1.0). Tracks upstream
**BMAD Method v6.x** (skills-centric architecture, scale-adaptive tracks,
three-intent planning, decision log, two-document UX, SPEC kernel).

### Added
- Plugin packaging: `.claude-plugin/plugin.json` + marketplace
  (`bmad-method-harness`); install via `/plugin marketplace add` →
  `/plugin install`.
- **Orchestration spine:** `bmad-help` (next-step router), `bmad-init` (track
  selection, workspace, `decision-log.md`, `project-context.md`).
- **Analysis:** `bmad-brainstorm`, `bmad-research`, `bmad-product-brief`
  (Create/Update/Validate), `bmad-prfaq`, `bmad-spec`.
- **Planning:** `bmad-prd` (Create/Update/Validate; `prd.md` + `addendum.md` +
  `decision-log.md`), `bmad-tech-spec`.
- **Solutioning:** `bmad-ux` (two-document `DESIGN.md` + `EXPERIENCE.md`),
  `bmad-architecture` (ADRs, NFR coverage, semantic-conflict prevention),
  `bmad-epics-and-stories` (compiled-context stories with Owned File/Module
  Scope), `bmad-readiness-check` (PASS/CONCERNS/FAIL gate).
- **Orchestration & handoff:** `bmad-sprint-planning` (sequencing-only
  `sprint-status.yaml`), `bmad-parallel-plan` (dependency DAG → conflict-free
  waves), `bmad-handoff` (tool-agnostic `handoff-manifest.json`).
- **Cross-phase & meta:** `bmad-correct-course`, `bmad-investigate`,
  `bmad-document-project`, `bmad-builder`.
- Planning subagents (`story-author`, `epic-scoper`, `readiness-auditor`),
  next-step hooks, shared scripts (incl. `scope-conflict-check.sh`), and resource
  guides (`story-sizing-guide`, `track-selection-guide`,
  `conflict-avoidance-guide`, `bmad-method-mapping`).

### Changed
- Refocused the project to **planning and orchestration only**. Right-sizing now
  uses **tracks** (Quick Flow / BMad Method / Enterprise) instead of numbered
  Levels 0–4.
- Story sizing is **one-dev-day decomposition** with **count-based delivery**.

### Removed
- All **development execution**: the `developer` skill, the `/dev-story`
  workflow, and lint/coverage/pre-commit helpers. Implementation is handed off
  to external dev tools.
- **Fibonacci story points, velocity, and burndown** tracking.
- The `install-v6.sh` / `install-v6.ps1` installers (replaced by marketplace
  install) and the dual `bmad-v6/` + `bmad-skills/` source trees (collapsed into
  one plugin).

See [`../MIGRATION.md`](../MIGRATION.md) for upgrade steps.
