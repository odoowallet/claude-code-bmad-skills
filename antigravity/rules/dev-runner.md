
**dev-runner specifics.**
- **Worktrees.** In Claude Code the developer agent gets its own worktree automatically. Here you make it: before invoking `dev-runner-developer` for story `<id>`, run `git worktree add .worktrees/dev-<id> <integration-branch>` from the project root (reuse it when it exists). Invoke the agent with Workspace = the absolute path of that worktree, and start its Prompt with "Your working directory is <absolute path>; run every command there." Remove it with `git worktree remove .worktrees/dev-<id>` after the story is merged or parked. Fixer, resolver and evidence agents get the worktree `runner.py` prepared for them; pass it the same way.
- **Models.** The line in brackets under each brief says which `Model` to pass; follow it exactly, and use the value after "refused" when the first one is not accepted. Never park a story for a model name.
- **Waiting.** "Wait for task notifications" = wait for the subagents' messages. Do not poll or sleep.
- **The one OK.** The push is still behind exactly one approval: Antigravity asks to approve the `git push` command; that prompt is the user's one OK. Never force-push, never deploy. Agents never run `git push` or `gh pr` writes themselves.
- **allow_all.** When on (`dev_runner.allow_all`), the hook answers `auto_approve` for `run_command`, `edit_file`, `write_file` and `read_file` outside the safety floor; the user's own deny / ask rules still win. Its machine-wide switch stays `~/.claude/dev-runner.yaml`.
- The context-size Stop hook of Claude Code does not run here; a long conversation is no reason to stop a run.
- **Keep going.** The `Stop` hook sends you back to work while the approved run has something to do. End a turn only while a subagent or background command is working, or at a stop card.
