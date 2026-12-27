# dev-runner on Antigravity: how to read its skills

The skills and agents of this plugin were written for Claude Code. They still use Claude Code names. Read them with this table; everything else in them (what to do, what never to do) applies unchanged.

**Plugin folder.** `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}` is this plugin's folder. Run shell commands exactly as written. For `read_file`, expand it to the absolute path. If a session note names another folder, use that one.

**Names.** Antigravity has no `plugin:` namespace, so skills and subagent types were renamed: `bmad:<x>` → `bmad-<x>` (`/bmad:prd` → `/bmad-prd`), `dev-runner:<x>` → `dev-runner-<x>`, `bmad-cq-gate:cq-gate` → `cq-gate`, `pixi-env:pixi-env` → `pixi-env`. Script output may still print the old form; read it the same way.

**Tools.**
- Read / Glob / Grep → `read_file`, or a read-only `run_command` (ls, find, grep). Edit / MultiEdit → `edit_file`. Write → `write_file`. Bash → `run_command`. WebSearch / WebFetch → `search_web`.
- AskUserQuestion → `ask_question` with the same options. TodoWrite → `manage_task`.
- Agent / Task tool with `subagent_type: "X"` → `invoke_subagent`, TypeName = X renamed as above, Prompt = the prompt. "Spawn N agents in one message" → one `invoke_subagent` call with N entries. `run_in_background: true` → the same call; then wait for their messages instead of polling. SendMessage to a running agent → `send_message`.
- `model: sonnet / opus / haiku` and `effort` → each agent already has its model (sonnet → flash, opus → pro, haiku → flash_lite). Never pick a model yourself; ignore effort.
- A model card (e.g. bmad:ux "who draws?": Opus / Sonnet / Fable) → skip it: the subagent (`bmad-ux-designer`, pro) draws on its own model. Tell the user once that the model is set in that agent's file.
- "Run this tab / the orchestrator on sonnet" → the conversation's model picker: Flash. Say it once; never switch it yourself.
- "Never write a wait loop (`until … sleep`)" applies to `run_command` too: wait with `runner.py test wait --minutes N`, or for the subagent's message.
- A skill marked `context: fork` → run it inside a subagent and relay its result.

**Claude Code surface.** Translate these when you talk to the user:
- Permission modes (Manual / Edit automatically / Auto / Plan, Shift+Tab, `claude --permission-mode …`) → the permission preset in the message box: Request Review / Default / Auto / Turbo. CLI: `agy`, permissions in `~/.gemini/antigravity-cli/settings.json`.
- `.claude/settings*.json` allow / deny rules → Antigravity permissions (`command(...)`, `read_file(...)`, `write_file(...)`). Never create `.claude/` files for the user here.
- "Open in New Tab" / a new Claude session → a new conversation in the Agent Manager (or a new `agy` session). `/plugins` → `agy plugin`. CLAUDE.md → AGENTS.md / GEMINI.md.
- Claude Code features without an equivalent here (PreCompact and PermissionRequest hooks, task notifications, `/compact`; at night, run the preflight so no approval waits for a human) simply do not happen; carry on without them.

**dev-runner specifics.**
- **Worktrees.** In Claude Code the developer agent gets its own worktree automatically. Here you make it: before invoking `dev-runner-developer` for story `<id>`, run `git worktree add .worktrees/dev-<id> <integration-branch>` from the project root (reuse it when it exists). Invoke the agent with Workspace = the absolute path of that worktree, and start its Prompt with "Your working directory is <absolute path>; run every command there." Remove it with `git worktree remove .worktrees/dev-<id>` after the story is merged or parked. Fixer, resolver and evidence agents get the worktree `runner.py` prepared for them; pass it the same way.
- **Models.** A brief that ends "(model sonnet, effort medium)" or "(model opus, …)" needs nothing from you: developer / fixer / resolver / evidence run on flash, reviewer / bug-hunter / tour-triage on pro.
- **Waiting.** "Wait for task notifications" = wait for the subagents' messages. Do not poll or sleep.
- **The one OK.** The push is still behind exactly one approval: Antigravity asks to approve the `git push` command; that prompt is the user's one OK. Never force-push, never deploy. Agents never run `git push` or `gh pr` writes themselves.
- **allow_all.** When on (`dev_runner.allow_all`), the hook answers `auto_approve` for `run_command`, `edit_file`, `write_file` and `read_file` outside the safety floor; the user's own deny / ask rules still win. Its machine-wide switch stays `~/.claude/dev-runner.yaml`.
- The context-size Stop hook of Claude Code does not run here; if the conversation gets very long, suggest a new conversation and `/dev-runner-continue`.
