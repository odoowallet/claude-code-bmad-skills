# BMAD Planning & Orchestrator — VS Code GitHub Copilot edition

This branch is a **generated build** of the Claude Code plugins on `main`, converted for
**GitHub Copilot in Visual Studio Code** (VS Code 1.110+ Agent Plugins).
Do not edit it by hand: change the plugins on `main` and rebuild with `copilot/publish.sh`.

It implements the [BMAD Method](https://github.com/bmad-code-org/BMAD-METHOD) by the BMAD Code
Organization. All BMAD concepts belong to them; see each plugin's `ATTRIBUTION.md` / `LICENSE`.

| Plugin | What it does |
|---|---|
| `bmad` | Planning and orchestration: brief, PRD, UX, architecture, epics and ready-for-dev stories, parallel waves, handoff. Never writes code. |
| `dev-runner` | Runs the handed-off stories wave after wave: one developer agent per story in its own worktree, review, merges into the integration branch, tests, one PR. |
| `bmad-cq-gate` | Makes the agent get Open CQs decided before it edits code. |
| `pixi-env` | Keeps runtimes and installs inside pixi. |

## Install

### Option A — Marketplace (recommended in VS Code)

Add this branch to `chat.plugins.marketplaces` in VS Code `settings.json`:

```json
{
  "chat.plugins.enabled": true,
  "chat.plugins.marketplaces": [
    "odoowallet/claude-code-bmad-skills#copilot"
  ]
}
```

Then open **Command Palette → Chat: Open Customizations → Plugins** and install `bmad`
(and optionally `dev-runner`, `bmad-cq-gate`, `pixi-env`).

### Option B — Local clone + `install.sh`

```bash
git clone --branch copilot --single-branch https://github.com/odoowallet/claude-code-bmad-skills.git bmad-copilot
cd bmad-copilot
./install.sh                 # all four; or: ./install.sh bmad dev-runner
```

`install.sh` copies each plugin to `~/.copilot/plugins/<plugin>/` and prints the
`chat.plugins.paths` snippet to add to VS Code `settings.json`. Reload VS Code, open Copilot
Chat in **Agent** mode, and type `/bmad:help`.
To update: `git pull` and run `./install.sh` again.

## Differences from the Claude Code edition

- **Names.** The same as in Claude Code: `/bmad:prd`, `/dev-runner:run`. Builds before bmad
  0.55.0 showed them as `/bmad:bmad-prd`; those names are gone.
- **Custom agents.** Bundled under `com.github.copilot/agents/*.agent.md` with Copilot tool
  aliases (`read`, `search`, `edit`, `execute`, `web`). Model is inherited from your VS Code
  Copilot picker so it works across Copilot plans; `bmad dev-handoff` checks which
  models your account can use and saves one for coding and one for reviews. An account limited
  to Auto runs every agent on Auto.
- **Permissions.** Switch Copilot Chat to **Agent** mode. Configure terminal auto-approval via
  `chat.tools.terminal.autoApprove` in VS Code settings if desired. The plugins' own hooks
  guard safety boundaries; VS Code's own confirmations and deny rules still win.
- **Hooks.** Session context, next-step nudges, night-mode floor/continue, publish guard, CQ
  gate, pixi guard and dev-runner's permission hook all run via `hooks/copilot/adapter.py`.
  Claude Code's `PreCompact` hook and dev-runner's context-size hook have no Copilot
  equivalent and are omitted.
- **Worktrees.** `dev-runner` creates each developer's worktree itself (`.worktrees/dev-<id>`)
  before delegating to `dev-runner:developer`.
- Every plugin carries `instructions/<plugin>-copilot.instructions.md` (`applyTo: "**"`) so
  Copilot knows how to map Claude Code tool names and UI terms inside the skills.
- Each plugin uses Python ≥ 3.8 for its hooks (`python3` on PATH, or `BMAD_PYTHON`).
