# VS Code GitHub Copilot edition (maintainers)

The Claude Code plugins in this repo are the **only source**. This folder turns them into an
edition for **GitHub Copilot in Visual Studio Code** (Agent Plugins 1.0 format, skills,
custom agents, hooks, and always-on instructions).

| File | Role |
|---|---|
| `build.py` | Copies each plugin to `dist/copilot/<plugin>/` and converts it (see its docstring). Also writes `.github/plugin/marketplace.json`. Validates the result; exit 1 on an error. |
| `hook_adapter.py`, `run.sh` | Copied into each build as `hooks/copilot/`. Translate VS Code Copilot hook payloads into Claude Code hook payloads, run the plugin's **unchanged** hook scripts, translate the answers back. |
| `rules/common.md` + `rules/<plugin>.md` | Become each build's `instructions/<plugin>-copilot.instructions.md` (`applyTo: "**"`): how to read Claude Code tool names, models, paths and UI inside the skills. |
| `publish.sh` | Builds and commits the result to the local orphan branch `copilot`. It never pushes. |
| `install.sh`, `BRANCH-README.md` | Go to the root of the `copilot` branch. |

```bash
bash bmad-planning-orchestrator/scripts/py.sh copilot/build.py   # build + validate into dist/copilot/
bash copilot/publish.sh                                          # commit the build to branch 'copilot'
git push origin copilot                                          # publish (your call)
```

## What the build converts

| Claude Code | VS Code GitHub Copilot |
|---|---|
| `.claude-plugin/plugin.json` | `plugin.json` (Agent Plugins 1.0 `$schema`, no `userConfig`) + root `.github/plugin/marketplace.json` |
| `skills/<x>/SKILL.md`, `name: x` | unchanged folder and name. Copilot adds the plugin name itself, so the command is `/bmad:<x>`, the same as in Claude Code. |
| frontmatter `effort`, `allowed-tools`, `context`, `model` | dropped (Copilot `SKILL.md`: `name`, `description`, `argument-hint`, `user-invocable`, `disable-model-invocation`, `license`, `compatibility`) |
| agent frontmatter `disallowedTools`, `autoCompactWindow`, `experimental.cacheTtl` | dropped on purpose: Copilot agents have no such options and do not need them. In past dev runs most input came from the cache, agents averaged under 100k tokens a call, and compaction is automatic. Leaving `skill` out through a `tools:` list would also take away the MCP tools, for a skill list Copilot already caps at 15,000 characters. |
| description > 1024 chars | cut at a sentence / clause boundary |
| `agents/<x>.md` | `com.github.copilot/agents/<x>.agent.md` (`user-invocable: false`; `model` never written: on an Auto-only account it makes every call of the agent fail; `scripts/host_models.py` finds what the account can use) |
| agents `tools: Read, Grep, Glob, Bash, Edit, Write` | `['read', 'search', 'execute', 'edit']` |
| `${CLAUDE_PLUGIN_ROOT}` in Markdown | `${CLAUDE_PLUGIN_ROOT:-$HOME/.copilot/plugins/<plugin>}`; the SessionStart note gives the real folder when it differs |
| `bmad:prd`, `dev-runner:developer` in Markdown | unchanged |
| hooks `SessionStart` / `UserPromptSubmit` / `PreToolUse` / `PostToolUse` / `Stop` | `com.github.copilot/hooks/hooks.json` (`version: 1`) invoking `hooks/copilot/run.sh <Event>` |
| hook `PreCompact`, hook `PermissionRequest` (night dialog answers), dev-runner `context_watch.py` | dropped (no equivalent) |
| hook PreToolUse tool names (`run_in_terminal`, `create_file`, `replace_string_in_file`, …) | mapped to Claude Code tool names (`Bash`, `Write`, `Edit`, …) before calling original hook scripts |
| hook Stop `{"decision":"block"}` | `{"hookSpecificOutput":{"hookEventName":"Stop","decision":"block","reason":...}}` |

**Copilot CLI** loads the same build (`copilot plugin marketplace add ./dist/copilot`, then
`copilot plugin install bmad@bmad-method-harness-copilot`). The adapter detects it by
`COPILOT_CLI=1` and answers with top-level fields instead of `hookSpecificOutput`. An edit sent
as a patch (`*** Begin Patch`) is split per file: any deny / ask wins, and it is auto-allowed
only when every file is, never for a delete or a move.

Test the adapter: `bash bmad-planning-orchestrator/scripts/py.sh copilot/test_hook_adapter.py`.

Scripts (`.sh`, `.py`) are copied unchanged. The adapter gives them the env they have in
Claude Code (`CLAUDE_PLUGIN_ROOT`, `CLAUDE_PROJECT_DIR`, cwd = the project) plus
`BMAD_HOST=copilot`; a script that must behave differently checks that variable
(`session-start.sh` skips writing `.claude/settings.local.json`).

## When you change a plugin

- New skill or agent: nothing to do, the build picks it up.
- New hook event: add it to `EVENT_MAP` in `build.py` and handle it in `hook_adapter.py`, or
  the build warns that it is dropped.
- New VS Code Copilot tool name in `PreToolUse`: add it to `TOOL_TO_CLAUDE` and
  `normalize_tool_input` in `hook_adapter.py`.
- New Claude-only behaviour the agent must translate: one line in `rules/common.md`.
- A script that writes Claude Code files (`.claude/…`): guard it with `BMAD_HOST`.
