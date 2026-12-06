---
name: bmad-preflight
description: "Permission preflight before a parallel or night run, so the run does not stall on permission prompts. Reads the user / project / local Claude Code settings and the BMAD config, reports the permission mode, the auto-allow hook, missing allow rules and deny / ask rules that will still block, and proposes a snippet for .claude/settings.local.json (written only after the user agrees). Profiles: planning, parallel, night, dev (the session that implements stories: suggested rules only). Use when the user says \"preflight\", \"/preflight\", \"check permissions\", \"it keeps asking for permission\", \"run without prompts\", \"stop asking me\", \"permission prompts\", \"chạy không hỏi quyền\", \"hỏi quyền hoài\", \"kiểm tra quyền trước khi chạy\". bmad-night and the parallel fan-out in bmad-epics-and-stories run it in their preflight. PLANS only - never runs code, installs, tests or builds; never turns on bypassPermissions."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/preflight/`; a relative path below means that folder.

# BMAD Preflight (permissions)

**Why:** a background subagent or a night run that hits a permission prompt waits for a
human. Nobody is there, so the run stalls. Check before starting, while the user is here.

## Three layers (what makes a run smooth)

1. **Auto-allow hook (built in, on by default).** Approves only the plugin's own safe
   actions:
   - edits inside the output folder;
   - the plugin's own scripts, run as a single command, except the few subcommands that
     write outside the output folder;
   - read-only `git` and `gh`.
   Everything else still prompts. Deny and ask rules in settings still win. The night floor
   and the publish guard still block. Turn it off with
   `permissions.auto_allow_planning: false` in `config.yaml`.
2. **Permission mode.** Start parallel and night sessions with
   `claude --permission-mode acceptEdits`, or set `defaultMode: acceptEdits`. Subagents
   inherit it. **VS Code extension:** flags and the project's `defaultMode` do not apply.
   The mode is the one picked in the indicator under the prompt box ("Edit automatically",
   "Auto"), or `claudeCode.initialPermissionMode` in the VS Code user settings. The script
   detects the extension and words its advice that way.
3. **Allow rules** for read-only shell commands and web research, in
   `.claude/settings.local.json`. That file is local to the machine and never committed.

**Automatic setup (`permissions.auto_setup: true`, the default).** At every session start
in a BMAD project, `preflight.py --auto` creates or completes `.claude/settings.local.json`:
- `defaultMode: acceptEdits`, only when no settings file sets a mode;
- the read-only allow rules.

It never removes or changes existing entries, never touches an invalid file, and
git-ignores the file through `.git/info/exclude`. It prints one line only when it changed
something. The new mode applies from the next chat session.

Never propose `bypassPermissions` or `--dangerously-skip-permissions` outside a container or VM.

## Workflow

1. Pick the profile from the request: `planning`, `parallel` (subagent fan-out), `night`,
   or `dev` (rules to paste into the session that implements stories; planning never runs
   them). Ask which mode the session was started with, if the user knows it.
2. Run
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/preflight/scripts/preflight.py" --for <profile> [--mode <mode>]`
   (it reads settings only).
3. Show the result: ✓ ready items, ✗ missing items, ! warnings, and the proposed snippet.
   Explain each proposed rule in one line.
4. **On the user's yes**, re-run with `--write`. It merges the snippet into
   `.claude/settings.local.json` and never removes existing rules. A new `defaultMode`
   applies from the next session; until then, tell the user to restart with
   `claude --permission-mode acceptEdits` or switch mode with Shift+Tab. In VS Code, tell them
   to pick the mode under the prompt box instead.
5. Deny and ask rules that block planning are only reported. Changing them is the user's
   call (`/permissions`).
6. For a night run, also remind the user to keep the session open (the terminal, or the VS
   Code window with that Claude tab) and the machine awake. On macOS that is `caffeinate -i`.
   In VS Code, `/permissions` is the menu item Customize › Permissions.

`dev` profile: the suggestions are a starting point for the dev session (worktrees, merges,
the project's own task runner — via `pixi run` in pixi projects). It also warns about:
- `acceptEdits` alone still prompts on every Bash command. For unattended dev runs, use the
  allow rules or Auto mode (`--permission-mode auto`; in VS Code, "Auto" under the prompt box).
- Allow rules never match chained commands, so dev agents must run one command per call.
- Each dev agent's context must stay small: one story per agent, focused tests, a short report.
- Agent files and commands that break the model policy (implement sonnet/medium, review
  opus/medium). An old `delivery.dev_model: opus` without `review_model` is checked as the
  current default.
- `parallel.run: roll` (default): a runner command whose next wave waits for a human merge
  into the epic / main branch stops after each wave (`runPolicy`, handoff REFERENCE §3.3).
- Hook scripts matching short commands such as `rm|mv` without word boundaries: they also
  hit words like "permissions" and block agents by mistake.
- Allow rules pinned to a scratchpad or an old plugin-version path, which never match again.

The user reviews them; the project owner edits the runner, hooks and settings. This skill
does not apply anything unless asked, and never runs dev commands.

## Called by

- `bmad-night` preflight, with `--for night`.
- `bmad-epics-and-stories`, with `--for parallel`, before fanning out story-author agents.
- `bmad-handoff` offers `--for dev`, so the dev session gets its rules before parallel dev.

## Reference

- Hook: `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/hooks/scripts/auto-allow.sh`
- Claude Code docs: permissions, permission modes, hooks (`permissionDecision`).

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow) that keeps unattended planning runs from stalling. All methodology credit belongs to the BMAD Code Organization.
