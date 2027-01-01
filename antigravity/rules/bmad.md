
**bmad specifics.**
- Validate / review steps go to the `bmad-readiness-auditor` subagent (role review); `bmad-story-author` and `bmad-epic-scoper` have the role implement (see Models). `bmad-readiness-check` runs the whole gate inside `bmad-readiness-auditor`.
- `bmad-preflight` reads Claude Code settings. Here, instead of writing `.claude/settings.local.json`, tell the user which Antigravity permission preset to pick (Auto for planning and parallel runs) and which `command(...)` rules to allow. It still never turns on a bypass mode.
- `bmad-night`: keep the Antigravity window and this conversation open overnight. The Stop hook keeps the night going exactly as in Claude Code.
- This plugin plans and orchestrates; it never writes application code, runs tests, builds or reviews an implemented diff. The handoff to the dev side is `handoff-manifest.json` (dev-runner).
- Renamed in 0.58.0: `bmad handoff` / `/bmad-handoff` = `/bmad-dev-handoff`, `bmad research` / `/bmad-research` = `/bmad-planning-research`. A project's own `handoff` or `research` skill is something else: never use it for these.
