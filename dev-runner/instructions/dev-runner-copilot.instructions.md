---
applyTo: "**"
---

# dev-runner on VS Code GitHub Copilot: how to read its skills

The skills and agents of this plugin were written for Claude Code. They still use Claude Code names. Read them with this table; everything else in them (what to do, what never to do) applies unchanged.

**Plugin folder.** `${CLAUDE_PLUGIN_ROOT:-$HOME/.copilot/plugins/dev-runner}` is this plugin's folder. Run shell commands in the terminal exactly as written. For file-reading tools (`read_file`), expand it to the absolute path. If a SessionStart note names another folder, use that one.

**Names.** VS Code Copilot has no `plugin:` namespace, so skills and custom agents were renamed: `bmad:<x>` → `bmad-<x>` (`/bmad:prd` → `/bmad-prd`), `dev-runner:<x>` → `dev-runner-<x>`, `bmad-cq-gate:cq-gate` → `cq-gate`, `pixi-env:pixi-env` → `pixi-env`. Script output may still print the old form; read it the same way.

**Tools.**
- `Read` → `read_file`. `Glob` → `file_search`. `Grep` → `grep_search`.
- `Edit` → `replace_string_in_file`. `MultiEdit` → `multi_replace_string_in_file`. `Write` → `create_file`. `Bash` / `PowerShell` → `run_in_terminal`. `WebFetch` → `fetch_webpage`.
- `AskUserQuestion` → ask the user directly in Copilot Chat with the same numbered options. `TodoWrite` → `manage_todo_list` (if available) or a short checklist in chat.
- `Agent` / `Task` tool with `subagent_type: "X"` → invoke the custom agent `X` (renamed as above, e.g. `bmad-readiness-auditor`, `dev-runner-developer`) via `runSubagent` / agent delegation. If parallel subagent calls are supported, launch them together; otherwise run them sequentially and collect all results.
- `model: sonnet / opus / haiku` and `effort` → VS Code Copilot selects models from the Chat model picker (or per-agent config). Keep planning/implementation on a Sonnet-tier model and reviews/audits on an Opus-tier model when available; ignore `effort`.
- A model card (e.g. bmad:ux "who draws?": Opus / Sonnet / Fable) → ask it the same way, then tell the user to pick that tier (Opus-tier for new design work) in the Chat model picker for `bmad-ux-designer`; VS Code cannot set it per call.
- "Never write a wait loop (`until … sleep`)" applies to `run_in_terminal` too: wait with `runner.py test wait --minutes N`, or wait for subagents to return.
- A skill marked `context: fork` → delegate it to a subagent (reviews go to `bmad-readiness-auditor`) and relay its verdict.

**Claude Code surface.** Translate these when you talk to the user:
- Permission modes (Manual / Edit automatically / Auto / Plan, Shift+Tab, `claude --permission-mode …`) → VS Code Copilot Chat modes (**Ask / Edit / Agent**) and VS Code terminal auto-approve settings (`chat.tools.terminal.autoApprove`).
- `.claude/settings*.json` allow / deny rules → VS Code `settings.json` (`chat.tools.terminal.autoApprove`, `chat.plugins.enabled`). Never create `.claude/` files for the user here.
- "Open in New Tab" / a new Claude session → a **New Chat** session in VS Code Copilot Chat (`Cmd+L` / `Ctrl+L` or the `+` button). `/plugins` → **Chat: Open Customizations** → **Plugins** (or `chat.plugins.paths` / `chat.plugins.marketplaces`). `CLAUDE.md` → `.github/copilot-instructions.md` / `.github/instructions/*.instructions.md`.
- Claude Code features without an equivalent here (`PreCompact` and `PermissionRequest` hooks, `/compact`; at night, run the preflight so no approval waits for a human) simply do not happen; carry on without them.

**dev-runner specifics.**
- **Worktrees.** In Claude Code the developer agent gets its own worktree automatically. Here you make it: before invoking `dev-runner-developer` for story `<id>`, run `git worktree add .worktrees/dev-<id> <integration-branch>` from the project root (reuse it when it exists). Start the subagent's prompt with "Your working directory is `<absolute path>`; run every command there and use absolute paths for edits." Remove it with `git worktree remove .worktrees/dev-<id>` after the story is merged or parked. Fixer, resolver and evidence agents get the worktree `runner.py` prepared for them; pass it the same way.
- **Models.** Keep the orchestrator and developer / fixer / resolver / evidence agents on a Sonnet-tier model, and reviewer / bug-hunter / tour-triage on an Opus-tier model when available.
- **The one OK.** The push is still behind one explicit approval: VS Code Copilot asks to approve the `git push` terminal command; that prompt is the user's one OK. Never force-push, never deploy. Agents never run `git push` or `gh pr` writes themselves.
- **allow_all.** When on (`dev_runner.allow_all`), the `PreToolUse` hook answers `allow` for terminal / file tools outside the safety floor; VS Code's own safety confirmations and user deny rules still win. Its machine-wide switch stays `~/.claude/dev-runner.yaml`.
- The context-size Stop hook of Claude Code does not run here; if the Copilot Chat session gets very long, suggest opening a **New Chat** and running `/dev-runner-continue`.
