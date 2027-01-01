# BMAD Planning & Orchestrator — Antigravity edition

This branch is a **generated build** of the Claude Code plugins on `main`, converted for
[Google Antigravity](https://antigravity.google/) (IDE and `agy` CLI, Gemini models).
Do not edit it by hand: change the plugins on `main` and rebuild with `antigravity/publish.sh`.

It implements the [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD) by the BMAD Code
Organization. All BMAD concepts belong to them; see each plugin's `ATTRIBUTION.md` / `LICENSE`.

| Plugin | What it does |
|---|---|
| `bmad` | Planning and orchestration: brief, PRD, UX, architecture, epics and ready-for-dev stories, parallel waves, handoff. Never writes code. |
| `dev-runner` | Runs the handed-off stories wave after wave: one developer agent per story in its own worktree, review, merges into the integration branch, tests, one PR. |
| `bmad-cq-gate` | Makes the agent get Open CQs decided before it edits code. |
| `pixi-env` | Keeps runtimes and installs inside pixi. |

## Install

```bash
git clone --branch antigravity --single-branch https://github.com/odoowallet/claude-code-bmad-skills.git bmad-antigravity
cd bmad-antigravity
./install.sh                 # all four; or: ./install.sh bmad dev-runner
```

`install.sh` runs `agy plugin install <folder>` for each plugin. Without the `agy` CLI it copies
them to `~/.gemini/config/plugins/<plugin>/`. Restart Antigravity, then type `/bmad-help`.
To update: `git pull` and run `./install.sh` again.

## Differences from the Claude Code edition

- **Names.** No `plugin:` namespace here: `/bmad:prd` → `/bmad-prd`,
  `/dev-runner:run` → `/dev-runner-run`, `/bmad-cq-gate:cq-gate` → `/cq-gate`.
- **Models.** sonnet → `flash`, opus → `pro` in the agent files; `bmad dev-handoff` suggests the real
  models for this account (Gemini 4 Hydrogen to code, Gemini 4 Carbon to review).
- **Permissions.** Pick the permission preset in the message box (Request Review / Default /
  Auto / Turbo). Auto is the right one for planning and dev runs. The plugins' own hooks
  auto-approve only their safe actions; your own deny / ask rules still win.
- **Hooks.** Session context, the next-step note, the night-mode floor and continue, the
  publish guard, the CQ gate, the pixi guard and dev-runner's permission hook all run, through
  `hooks/agy/adapter.py`. Claude Code's PreCompact hook and dev-runner's context-size hook
  have no Antigravity equivalent and are left out.
- **Worktrees.** dev-runner creates each developer's worktree itself (`.worktrees/dev-<id>`)
  before invoking the agent; in Claude Code the harness does it.
- Every plugin carries `rules/AGENTS.md`, an always-on rule that tells the agent how to read
  the Claude Code tool names still used inside the skills.
- Each plugin uses Python ≥ 3.8 for its hooks (`python3` on PATH, or `BMAD_PYTHON`).
