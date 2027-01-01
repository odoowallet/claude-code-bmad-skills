
**bmad specifics.**
- Validate / review steps go to the `bmad:readiness-auditor` custom agent (role review); `bmad:story-author` and `bmad:epic-scoper` have the role implement. Models: see Models above. On an account limited to Auto an audit is not stronger than the author: run one round (`audit_round.py --go`), then the deterministic checks (in an audited go `plan_go.py` counts the rounds: do what it prints). `bmad:readiness-check` runs the whole gate inside `bmad:readiness-auditor`.
- `bmad:preflight` reads Claude Code settings. Here, instead of writing `.claude/settings.local.json`, tell the user to switch VS Code Copilot Chat to **Agent** mode and enable `chat.plugins.enabled` (plus any `chat.tools.terminal.autoApprove` rules they want for read-only / BMAD scripts). Never suggest disabling all safety confirmations.
- `bmad:night`: keep the VS Code window and this Copilot Chat session open overnight. The `Stop` hook keeps the night going just as in Claude Code.
- This plugin plans and orchestrates; it never writes application code, runs tests, builds or reviews an implemented diff. The handoff to the dev side is `handoff-manifest.json` (`dev-runner`).
- Renamed in 0.58.0: `bmad handoff` / `bmad:handoff` = `bmad:dev-handoff`, `bmad research` / `bmad:research` = `bmad:planning-research`. A project's own `handoff` or `research` skill is something else: never use it for these.
