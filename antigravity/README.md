# Antigravity edition (maintainers)

The Claude Code plugins in this repo are the **only source**. This folder turns them into an
edition for Google Antigravity (IDE and `agy` CLI, Gemini models). Gemini CLI was replaced by
Antigravity CLI in June 2026, so Antigravity is the one Google target.

| File | Role |
|---|---|
| `build.py` | Copies each plugin to `dist/antigravity/<plugin>/` and converts it (see its docstring). Validates the result; exit 1 on an error. |
| `hook_adapter.py`, `run.sh` | Copied into each build as `hooks/agy/`. Translate Antigravity hook events into Claude Code hook payloads, run the plugin's **unchanged** hook scripts, translate the answers back. |
| `rules/common.md` + `rules/<plugin>.md` | Become each build's `rules/AGENTS.md` (always on): how to read Claude Code tool names, models, paths and UI inside the skills. |
| `publish.sh` | Builds and commits the result to the local orphan branch `antigravity`. It never pushes. |
| `install.sh`, `BRANCH-README.md` | Go to the root of the `antigravity` branch. |

```bash
bash bmad-planning-orchestrator/scripts/py.sh antigravity/build.py     # build + validate into dist/antigravity/
bash antigravity/publish.sh                                            # commit the build to branch 'antigravity'
git push origin antigravity                                            # publish (your call)
```

## What the build converts

| Claude Code | Antigravity |
|---|---|
| `.claude-plugin/plugin.json` | `plugin.json` (no `userConfig`) |
| `skills/<x>/SKILL.md`, `name: x` | `skills/<prefix><x>/SKILL.md`, `name: <prefix><x>`: `bmad-`, `dev-runner-`, none for cq-gate / pixi-env. Only SKILL.md moves; REFERENCE.md, scripts and templates stay in `skills/<x>/` because the scripts reach each other through those paths. |
| frontmatter `effort`, `allowed-tools`, `context`, `model` | dropped (Antigravity: name, description, disable-model-invocation, license, compatibility) |
| agent frontmatter `disallowedTools`, `omitClaudeMd`, `experimental.cacheTtl` | dropped on purpose: the agent options in the Antigravity docs have none of them. It caches and compacts by itself, and a `tools:` list does not hide the skill list from a subagent (tried on agy 1.6.7). |
| description > 1024 chars | cut at a sentence / clause boundary |
| agents `model: sonnet / opus / haiku` | `flash / pro / flash_lite`, `mainAgent: false`, `subagent: true` |
| agents `tools: Read, Grep, Bash` | `[read_file, run_command]` |
| `${CLAUDE_PLUGIN_ROOT}` in Markdown | `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/<plugin>}`; the SessionStart note gives the real folder when it differs |
| `bmad:prd`, `dev-runner:developer` in Markdown | `bmad-prd`, `dev-runner-developer` |
| hooks SessionStart / UserPromptSubmit / PreToolUse / PostToolUse / Stop | SessionStart / PreInvocation (once per new prompt) / PreToolUse / PostToolUse / Stop |
| hook PreCompact, hook PermissionRequest (night dialog answers), dev-runner `context_watch.py` | dropped (no equivalent) |
| hook "allow" / "ask" / "deny" / exit 2 | `auto_approve` / `ask` / `deny` / `deny`; no answer = `allow` (no opinion) |
| hook Stop `{"decision":"block"}` | `{"decision":"continue"}` |

Scripts (`.sh`, `.py`) are copied unchanged. The adapter gives them the env they have in
Claude Code (`CLAUDE_PLUGIN_ROOT`, `CLAUDE_PROJECT_DIR`, cwd = the project) plus
`BMAD_HOST=antigravity`; a script that must behave differently checks that variable
(`session-start.sh` skips writing `.claude/settings.local.json`).

## When you change a plugin

- New skill or agent: nothing to do, the build picks it up.
- New hook event: add it to `EVENT_MAP` in `build.py` and handle it in `hook_adapter.py`, or
  the build warns that it is dropped.
- New Claude Code tool name in hook matchers or agent `tools`: add it to `TOOL_MAP` (build)
  and `TOOL_TO_CLAUDE` / `tool_input` (adapter).
- New Claude-only behaviour the agent must translate: one line in `rules/common.md`.
- A script that writes Claude Code files (`.claude/…`): guard it with `BMAD_HOST`.

Not verifiable here: the build is checked statically (schema, names, sizes, paths) and the
adapter with simulated payloads. A real Antigravity run is the final test.
