# pixi-env — Claude Code plugin

Keeps every project runtime (python, node, …) and tool inside **pixi**.

- **SessionStart**: in a pixi project, tells Claude to use `pixi run` / `pixi add` and lists `[tasks]`.
- **PreToolUse guard** (Bash / PowerShell): blocks `pip`, `python -m pip|venv`, `uv`, `poetry`,
  `pipx`, `conda`, `nvm`, `pyenv`, `npm|pnpm|yarn -g`, OS installs of python/node, and bare
  `python`/`node`/`npm`/`npx`/`pytest` outside `pixi run`. Projects without a pixi manifest are untouched.
- **Skill `pixi-env`**: bootstrap, migrate (requirements.txt / poetry / uv / nvm), CI, multi-env.

## Install
```
claude plugin marketplace add odoowallet/claude-code-bmad-skills
claude plugin install pixi-env@bmad-method-harness
```

## Per-project switches
- `.claude/pixi-guard.off` — disable the guard for this project.
- `PIXI_GUARD_BARE=allow` — allow bare runtimes, still block installs.
- `PIXI_GUARD=off` — disable via environment.

The guard splits commands on `;`, `&&`, `||`, `|`, `&`, `$(…)` and newlines **outside quotes**;
quoted text, `# comments` and heredoc bodies are never inspected, so
`git commit -m "drop pip"` or writing a README that mentions `pip install` is not blocked.
`pixi run`/`pixi exec` options (`-e dev`, `--frozen`, `--manifest-path x`, …) are parsed
before the wrapped command is checked. Requires `bash` (Git Bash on Windows).

> Note: `bmad-builder/validate-skill.sh` flags `npm run dev` in this skill as a "scope
> violation". That rule is for the planning plugin only; pixi-env is a dev-time plugin.

Works with the `bmad` planning plugin with no extra setup. Its Python helpers run through
`bmad/scripts/py.sh`, which uses the python already in the project's pixi env (`.pixi/envs/default`,
no `pixi install`). It falls back to the system `python3`, it is never blocked by this guard,
and when no Python exists it asks for `pixi add python`. In pixi projects `bmad` also tells
Claude that anything to install is a `pixi add` in the project, so stories and deployment
plans never call for a separate install.
