---
applyTo: "**"
---

# bmad on VS Code GitHub Copilot: how to read its skills

The skills and agents of this plugin were written for Claude Code. They still use Claude Code names. Read them with this table; everything else in them (what to do, what never to do) applies unchanged.

**Plugin folder.** `${CLAUDE_PLUGIN_ROOT:-$HOME/.copilot/plugins/bmad}` is this plugin's folder. Run shell commands in the terminal exactly as written. For file-reading tools (`read_file`), expand it to the absolute path. If a SessionStart note names another folder, use that one.

**Names.** The same commands as in Claude Code: `/bmad:prd`, `/bmad:next`, `/dev-runner:run`. Custom agents are `bmad:readiness-auditor`, `dev-runner:developer`…; when the agent list shows one without the plugin name, use the name it shows. Tell the user only the `/plugin:skill` form.

**Words instead of slashes.** On every host `bmad <x>` typed without a slash is `/bmad:<x>` (`bmad next`, `bmad cq`), and `dev-runner <x>` is `/dev-runner:<x>`. When <x> is no skill name, it is a normal request to answer with the fitting skill.

**Tools.**
- `Read` → `read_file`. `Glob` → `file_search`. `Grep` → `grep_search`.
- `Edit` → `replace_string_in_file`. `MultiEdit` → `multi_replace_string_in_file`. `Write` → `create_file`. `Bash` / `PowerShell` → `run_in_terminal`. `WebFetch` → `fetch_webpage`.
- `AskUserQuestion` → the host's question tool: Copilot CLI `ask_user`, VS Code `askQuestions`. Put every open question in ONE call (CLI: one form, one `enum` field per question, `default` = the recommended option). Mark the recommended option in its label. No such tool → one numbered list in chat that the user can answer with "ok" (= all recommended) or "2B, 5A". `TodoWrite` → `manage_todo_list` (if available) or a short checklist in chat.
- `Agent` / `Task` tool with `subagent_type: "X"` → invoke the custom agent `X` (e.g. `bmad:readiness-auditor`, `dev-runner:developer`) via `runSubagent` / agent delegation. If parallel subagent calls are supported, launch them together; otherwise run them sequentially and collect all results.
- **Models.** `sonnet`, `opus`, `haiku`, `fable` are role names of the plan, not Copilot models: never pass them (the call fails). sonnet = plan / implement, opus = review. Pass `model` on an agent call only when `~/.claude/dev-runner/host-models.json` has one for that role under `copilot`; otherwise pass none and the agent uses this conversation's model. Ignore `effort`. Copilot's own rule to pass a model only when the user asks is met: a saved choice is the user's.
- **"Model … is not available" / "not supported"** → repeat the call once with no model; if it fails again, use the built-in general-purpose agent with the same brief plus "follow the agent file `X`". Never park work or ask the user for this. Say it once.
- A model card (bmad:handoff, bmad:ux "who draws?") → offer only models of the host: saved ones, or the live list and recommendation of `host_models.py check` (bmad plugin, free). Account limited to Auto → skip the card and say so in one line.
- "Never write a wait loop (`until … sleep`)" applies to `run_in_terminal` too: wait with `runner.py test wait --minutes N`, or wait for subagents to return.
- A skill marked `context: fork` → delegate it to a subagent (reviews go to `bmad:readiness-auditor`) and relay its verdict.

**Claude Code surface.** Translate these when you talk to the user:
- Permission modes (Manual / Edit automatically / Auto / Plan, Shift+Tab, `claude --permission-mode …`) → VS Code Copilot Chat modes (**Ask / Edit / Agent**) and VS Code terminal auto-approve settings (`chat.tools.terminal.autoApprove`).
- `.claude/settings*.json` allow / deny rules → VS Code `settings.json` (`chat.tools.terminal.autoApprove`, `chat.plugins.enabled`). Never create `.claude/` files for the user here.
- "Open in New Tab" / a new Claude session → a **New Chat** session in VS Code Copilot Chat (`Cmd+L` / `Ctrl+L` or the `+` button). `/plugins` → **Chat: Open Customizations** → **Plugins** (or `chat.plugins.paths` / `chat.plugins.marketplaces`). `CLAUDE.md` → `.github/copilot-instructions.md` / `.github/instructions/*.instructions.md`.
- Claude Code features without an equivalent here (`PreCompact` and `PermissionRequest` hooks, `/compact`; at night, run the preflight so no approval waits for a human) simply do not happen; carry on without them.

**Decide once, then move.** The full rules are in the bmad plugin's `resources/decision-flow.md`. In short:
- "chốt hết", "duyệt hết", "gợi ý duyệt luôn", "you decide", "approve all" = yes to every recommendation. Write the decisions down in the same turn and go on. Never answer it with another question or by repeating what is open.
- Every question carries your recommendation. An answered question is not asked again in other words.
- Findings you can fix, you fix; do not ask "shall I fix them?".
- Something that stays stuck is parked with its own stories; the other stories go on.

**bmad specifics.**
- Validate / review steps go to the `bmad:readiness-auditor` custom agent (role review); `bmad:story-author` and `bmad:epic-scoper` have the role implement. Models: see Models above. On an account limited to Auto an audit is not stronger than the author: run one round (`audit_round.py --go`), then the deterministic checks. `bmad:readiness-check` runs the whole gate inside `bmad:readiness-auditor`.
- `bmad:preflight` reads Claude Code settings. Here, instead of writing `.claude/settings.local.json`, tell the user to switch VS Code Copilot Chat to **Agent** mode and enable `chat.plugins.enabled` (plus any `chat.tools.terminal.autoApprove` rules they want for read-only / BMAD scripts). Never suggest disabling all safety confirmations.
- `bmad:night`: keep the VS Code window and this Copilot Chat session open overnight. The `Stop` hook keeps the night going just as in Claude Code.
- This plugin plans and orchestrates; it never writes application code, runs tests, builds or reviews an implemented diff. The handoff to the dev side is `handoff-manifest.json` (`dev-runner`).
