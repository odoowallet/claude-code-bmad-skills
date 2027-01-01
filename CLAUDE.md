# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

This repo is a **Claude Code plugin marketplace** shipping a single plugin,
**BMAD Planning & Orchestrator** — a harness for the [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD)
focused on **planning and orchestration only**. There is no application to build
or run. The "product" is Markdown skills + a few shell/Python helper scripts +
document templates, distributed as a plugin and installed from the marketplace.

## The one rule that defines this project

**This plugin plans and orchestrates work; it never implements it.** No skill,
agent, hook, or script here may write application code, run tests, lint, check
coverage, build, or review an implemented diff. The last artifact the plugin
produces is a `ready-for-dev` story file (plus a handoff manifest); a separate
dev tool does the coding. When editing or adding anything, if it starts to
*execute* development rather than *plan* it, it's out of scope — plan it and hand
it off instead. This is the line reviewers must protect (`bmad:builder`'s
`validate-skill.sh` flags scope leaks automatically).

**The dev side is a separate plugin: `dev-runner/`.** It reads `handoff-manifest.json`
and runs the stories: developer agents (sonnet) in worktrees, opus review, local `--no-ff`
merges into the integration branch, and the tests the manifest plans. It also holds the
opt-in `dev_runner.allow_all` permission hook, which has a safety floor and a log. Execution
lives there and never in `bmad`. `dev-runner` never deploys. It pushes and opens the PR only
through `runner.py publish` (`dev_runner.finish: pr`, the default, or `merged`). The first push
of a run always asks: that prompt is the user's one OK. Pushes are never forced. It merges a PR
only through `runner.py land` with `auto_merge: true`. Agents never run `git push` / `gh pr`
writes themselves. The
manifest (`runPolicy`, `modelPolicy`, `testPolicy`) is the only contract between the two
plugins, so a schema change means updating `dev-runner/scripts/runner.py`.
`validate-skill.sh`'s scope check guards `bmad` skills only. `dev-runner` skills run tests
and merges on purpose, so their "SCOPE VIOLATIONS" are expected.

## Architecture: marketplace → plugin → skills

```
.claude-plugin/marketplace.json          # marketplace "bmad-method-harness", one plugin entry → ./bmad-planning-orchestrator
bmad-planning-orchestrator/
├── .claude-plugin/plugin.json           # manifest: name, version, userConfig, hooks path
├── skills/<skill>/SKILL.md              # 38 auto-discovered, model-invoked skills (+ REFERENCE.md, scripts/, templates/)
├── agents/*.md                          # planning subagents (story-author, epic-scoper, readiness-auditor, ux-designer)
├── hooks/hooks.json + scripts/          # SessionStart context, Stop nudge, PreCompact brain flush,
│                                        #   bmad:night floor/wake/continue + PermissionRequest answer
│                                        #   (dormant unless a charter is open),
│                                        #   publish guard, auto-allow (approves only safe planning actions +
│                                        #   read-only inspection chains, readonly_cmd.py)
├── scripts/*                            # SHARED utils referenced by skills via ${CLAUDE_PLUGIN_ROOT}
└── resources/*.md                       # guides + bmad-method-mapping.md (skill→upstream credit)
```

- **Skills are the primitive.** Mirroring current BMAD (v6.1+), everything is a
  skill with a `SKILL.md` entrypoint. Skills are namespaced
  `/bmad:<skill>` and mostly auto-invoke based on their
  `description` trigger phrases.
- **`bmad:help` + `bmad:init` are the spine.** `bmad:init` selects a track and
  scaffolds the workspace; `bmad:help` reads artifact state and routes to the
  next skill. The hooks fire a lightweight next-step nudge.
- **Phases:** Analysis → Planning → Solutioning → Implementation-handoff. The
  plugin owns everything up to and including story creation
  (`bmad:epics-and-stories`) and the orchestration seam (`bmad:sprint-planning`,
  `bmad:parallel-plan`, `bmad:dev-handoff`). `bmad:readiness-check` is the literal
  "Planning Ends Here" gate.
- **Parallel-safety is an upstream planning product** (the project's whole
  thesis): `bmad:architecture` prevents *semantic* conflicts; story **Owned
  File/Module Scope** + `scripts/scope-conflict-check.sh` prevent *file/merge*
  conflicts; `bmad:parallel-plan` topo-sorts stories into disjoint **waves**.
  Understanding this requires reading `bmad:architecture`,
  `bmad:epics-and-stories`, and `bmad:parallel-plan` together.

## Conventions that are easy to get wrong

- **Tracks, not Levels.** Right-size with Quick Flow / BMad Method / Enterprise.
  There are no numbered project Levels 0–4 (that was the old model).
- **No story points.** Sizing is "small enough for one agent session" (~one
  dev-day); delivery is count-based (stories remaining ÷ completion rate). There
  is deliberately no Fibonacci/velocity/burndown anywhere.
- **`${CLAUDE_PLUGIN_ROOT}` for every bundled path.** Plugins are copied to a
  cache on install, so never hardcode `~/.claude` or absolute paths, and never
  use `../` to escape the plugin root. Double-quote the variable in hook commands.
- **Story file shape is a contract.** `{epic}.{story}.{slug}.story.md` with
  source-cited Dev Notes, Owned File/Module Scope, and **locked** Acceptance
  Criteria / Dev Notes / Testing. The `handoff-manifest.json` schema is a stable
  versioned interface — bump `schemaVersion` on change.
- **Decisions have D-IDs.** Every decision-log entry is `### D-NNN · date — title`
  (strategic = user decides, full record; tactical = one line). Artifacts cite them.
  `scripts/update-status.sh decision` assigns the next ID. See
  `resources/decision-traceability.md`.
- **Models: sonnet plans, opus reviews.** Skills declare `effort: medium` and **no model**
  (they inherit the sonnet session, so the prompt cache survives). Every Validate / review
  is delegated to the `readiness-auditor` subagent (`model: opus`, domain `artifact`);
  `bmad:readiness-check` runs as `context: fork` on opus. `story-author` and `epic-scoper`
  are sonnet. `ux-designer` draws the bmad:ux screens on the model the user picks on its
  "who draws?" card (opus recommended, sonnet for an edit of ≤ 3 screens, fable on request;
  `help.ux_design_model`). Never add a `model:` to a skill that talks with the user mid-flow.
  The DEV side gets the same split through `delivery.*` and the handoff `modelPolicy`:
  implement = sonnet / medium, every review = opus / medium, one policy for every story (no
  risk-tiered models). A fork inherits the main session's model, so implement with a named
  agent. `bmad:preflight --for dev` reports mismatches; it never edits project files.
- **CQ decisions.** The user owns them. With `cq.preflight: auto` (default) the AI makes
  the first call Provisionally before sprint/parallel planning and night runs, never past
  a floor (contradicting an accepted D-ID / user statement, or facts only the user has).
  With `cq.preflight: all` (user opt-in) the AI decides those too, except against an accepted
  D-ID / user statement. Every AI decision carries a full record (Where: epic, stories, feature,
  flow, scenario; options with pros/cons; why chosen / why not the others; risk; assumption kind;
  isolation), an opus audit (`readiness-auditor`, domain `decision`) and lands in
  `reports/decisions-<date>.md` (`skills/cq/scripts/decision-report.py`).
  Confirm / Reverse always stay with the user.
- **Export mode keeps BMAD out of the repo.** With `brownfield.publish: export` nothing
  under the output folder is committed, team-facing content is exported in the project's
  own format, and no BMAD id (CQ-/D-/R-/L-NNN) may reach committed files or code.
- **`publish.mention_bmad: false` keeps the word BMAD out of everything shared.** Code,
  comments, test / migration names, commits, branch names, PR text and exported docs never
  name BMAD, a `bmad:` skill or the output folder (export mode implies it). Anything a skill
  suggests for those places uses plain names; default integration branch is
  `integration/next`. `scripts/mention_check.py` + the publish guard enforce it.
- **Test policy is planned, never run.** Default: conflict-zone tests after each wave
  merge, full suite + project/SDD test rules only on the final PR (integration branch →
  main). Skills write this into plans, stories, and the handoff; the dev tool runs tests.
- **Python helpers go through `scripts/py.sh`.** Never write a bare `python3 …` call in a
  skill, hook or doc. Use `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" <script.py> …`. The
  wrapper picks the project's pixi env python, then system `python3`, and it installs
  nothing. Bare calls get blocked by the pixi-env guard in pixi projects.
- **pixi projects install only through pixi.** Whatever a skill, story or plan says to
  install is `pixi add <pkg>` in the project (`--pypi` only if not on conda-forge), and
  commands run as `pixi run …`. Never pip, uv, npm -g, brew, apt or a separate install.
- **Never send the user round in circles.** `resources/decision-flow.md` is the rule for every
  skill that asks or gates: a finite list, each question once with a recommendation, "decide it
  all" is honoured, an accepted gate gets a D-ID and stops blocking, stuck = parked. `cq-log.md`
  is the truth about a CQ; story checkboxes are a view that `skills/cq/scripts/cq_sync.py --fix`
  repairs. In `dev-runner`, an approved run goes to its stop card by itself (Stop hook
  `runner.py keep-going`; `runner.py pause` holds it).
- **One command set.** `/bmad:prd`, `/dev-runner:run` on Claude Code and Copilot; only
  Antigravity (no plugin namespace) uses `/bmad-prd`. `bmad prd` without the slash works on all.
- **Model names are per host and per account.** `sonnet` / `opus` in the plan are roles (implement / review).
  `scripts/host_models.py` reads the live list (`copilot --acp`, `agy models`; never hardcode a version, only the
  preferred lines in `FAMILIES`) and saves the choice in
  `~/.claude/dev-runner/host-models.json`; `runner.py host_model()` prints what to pass. Never write a model
  into a Copilot agent file (Auto-only accounts: the agent fails) or a model id into an Antigravity one (skipped).
- **Night mode is still planning.** `bmad:night` + its hooks must never allow code,
  tests, builds, git writes, `ready-for-dev` (except stories the user pre-approved in the
  charter at Sleep, through the `night_ready.py` gate only), or deciding for the user overnight beyond what
  `cq.preflight` delegates (`auto`: Provisional calls short of a floor; `all`: every call, recorded
  and audited). Confirm / Reverse never happen at night.
- **Two surfaces: CLI and the VS Code extension.** Any user-facing "how to start / switch /
  open" instruction gives both: `claude --permission-mode auto` / Shift+Tab (CLI) and the mode
  indicator under the prompt box (VS Code; it ignores the project's `defaultMode` and CLI
  flags). Scripts detect the extension with `CLAUDE_CODE_ENTRYPOINT=claude-vscode`.
- **Windows runs the same scripts in Git Bash.** Keep scripts LF (`.gitattributes`), never
  assume `/`-only paths (hook JSON gives `C:\…`; compare via `norm_path` in `lib-night.sh` /
  `npath` in `allow_all.py`), run bash from Python via `bash_exe()` (never a bare `"bash"`:
  Windows finds WSL's bash first), no `fcntl` / `os.kill(pid, 0)` / `killpg` / `SIGHUP`
  without a Windows path (`os.kill(pid, 0)` KILLS the process there). A PreToolUse guard on
  `Bash` also matches `PowerShell`, and fails closed or stays out of auto-approval for it.
- **SKILL.md ≤ ~5K tokens**, overflow into `REFERENCE.md`. Every `SKILL.md` ends
  with the BMAD attribution footer.

## Commands

```bash
# Validate a SKILL.md (frontmatter + scope-leak check)
./bmad-planning-orchestrator/skills/builder/scripts/validate-skill.sh <path-to-SKILL.md>

# Scaffold a new planning skill
./bmad-planning-orchestrator/skills/builder/scripts/scaffold-skill.sh <new-skill-name>

# Make scripts executable after creating/editing them
find bmad-planning-orchestrator -name "*.sh" -o -name "*.py" | xargs chmod +x

# Validate the manifests parse
python3 -m json.tool .claude-plugin/marketplace.json >/dev/null && \
python3 -m json.tool bmad-planning-orchestrator/.claude-plugin/plugin.json >/dev/null && echo OK

# Test the plugin locally without installing
claude --plugin-dir ./bmad-planning-orchestrator

# Regression tests: loops (CQ sync, router, keep-going) and the Copilot hook adapter
bash bmad-planning-orchestrator/scripts/py.sh tests/test_loops.py
bash bmad-planning-orchestrator/scripts/py.sh copilot/test_hook_adapter.py
```

There is no compiler/linter for the repo itself. "Does it work" =
manifests parse, `validate-skill.sh` passes on every `SKILL.md`, scripts are
executable, templates keep their `{{placeholders}}`, and **no scope leaks**.

## Distribution

Install is marketplace-only (`/plugin marketplace add` → `/plugin install`).
There are no `install-v6.sh/ps1` scripts anymore. Version is pinned in
`plugin.json` (bump it to ship updates) and the CHANGELOG records which upstream
BMAD v6.x the release tracks.

### Antigravity (Gemini) edition

`antigravity/build.py` generates an Antigravity edition of all four plugins from these sources
into `dist/antigravity/` (gitignored); `antigravity/publish.sh` commits it to the orphan
branch `antigravity` (never pushes). Never edit the generated edition: fix the Claude Code
source or the converter. Hooks run unchanged through `hooks/agy/adapter.py`; a script that must
not do something on Antigravity (e.g. write `.claude/` files) checks `BMAD_HOST=antigravity`.
New hook events, Claude tool names or Claude-only UI wording need a line in the converter /
`antigravity/rules/common.md` — see `antigravity/README.md`. Run the build after changing a
plugin: it validates names, description length (≤ 1024), and leftover `${CLAUDE_PLUGIN_ROOT}`.

### VS Code GitHub Copilot edition

`copilot/build.py` generates a VS Code GitHub Copilot Agent Plugins edition of all four plugins
from these sources into `dist/copilot/` (gitignored), plus `.github/plugin/marketplace.json`;
`copilot/publish.sh` commits it to the orphan branch `copilot` (never pushes). Hooks run
unchanged through `hooks/copilot/adapter.py` with `BMAD_HOST=copilot`. See `copilot/README.md`.

## Attribution (non-negotiable)

The BMAD Method™ and all its concepts belong to the **BMAD Code Organization**
(https://github.com/bmad-code-org/BMAD-METHOD). Preserve the LICENSE attribution
clause verbatim, the per-`SKILL.md` footer, `ATTRIBUTION.md`, and the upstream
links in the manifest when editing those files. `resources/bmad-method-mapping.md`
records the skill→upstream mapping; keep it current.
