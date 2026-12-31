---
applyTo: "**"
---

# dev-runner on VS Code GitHub Copilot: how to read its skills

The skills and agents of this plugin were written for Claude Code. They still use Claude Code names. Read them with this table; everything else in them (what to do, what never to do) applies unchanged.

**Plugin folder.** `${CLAUDE_PLUGIN_ROOT:-$HOME/.copilot/plugins/dev-runner}` is this plugin's folder. Run shell commands in the terminal exactly as written. For file-reading tools (`read_file`), expand it to the absolute path. If a SessionStart note names another folder, use that one.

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

**dev-runner specifics.**
- **Worktrees.** In Claude Code the developer agent gets its own worktree automatically. Here you make it: before invoking `dev-runner:developer` for story `<id>`, run `git worktree add .worktrees/dev-<id> <integration-branch>` from the project root (reuse it when it exists). Start the subagent's prompt with "Your working directory is `<absolute path>`; run every command there and use absolute paths for edits." Remove it with `git worktree remove .worktrees/dev-<id>` after the story is merged or parked. Fixer, resolver and evidence agents get the worktree `runner.py` prepared for them; pass it the same way.
- **Models.** The line in brackets under each brief says what to pass for this host and account; follow it exactly.
- **The one OK.** The push is still behind one explicit approval: VS Code Copilot asks to approve the `git push` terminal command; that prompt is the user's one OK. Never force-push, never deploy. Agents never run `git push` or `gh pr` writes themselves.
- **allow_all.** When on (`dev_runner.allow_all`), the `PreToolUse` hook answers `allow` for terminal / file tools outside the safety floor; VS Code's own safety confirmations and user deny rules still win. Its machine-wide switch stays `~/.claude/dev-runner.yaml`.
- The context-size Stop hook of Claude Code does not run here; a long session is no reason to stop a run.
- **Same model for code and review** (account limited to Auto): still review in a fresh agent, and lean on what does not depend on the model: tests, `runner.py` checks, one AC at a time with file:line proof. Say it in the report.
- **Keep going.** The `Stop` hook sends you back to work while the approved run has something to do. End a turn only while a subagent or background command is working, or at a stop card.
