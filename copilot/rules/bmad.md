
**bmad specifics.**
- Validate / review steps go to the `bmad-readiness-auditor` custom agent (use an Opus-tier model when available); `bmad-story-author` and `bmad-epic-scoper` run on a Sonnet-tier model. `bmad-readiness-check` runs the whole gate inside `bmad-readiness-auditor`.
- `bmad-preflight` reads Claude Code settings. Here, instead of writing `.claude/settings.local.json`, tell the user to switch VS Code Copilot Chat to **Agent** mode and enable `chat.plugins.enabled` (plus any `chat.tools.terminal.autoApprove` rules they want for read-only / BMAD scripts). Never suggest disabling all safety confirmations.
- `bmad-night`: keep the VS Code window and this Copilot Chat session open overnight. The `Stop` hook keeps the night going just as in Claude Code.
- This plugin plans and orchestrates; it never writes application code, runs tests, builds or reviews an implemented diff. The handoff to the dev side is `handoff-manifest.json` (`dev-runner`).
