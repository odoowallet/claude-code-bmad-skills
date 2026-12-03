# dev-runner

Runs the stories of a planning handoff wave after wave, until the queue is empty. It is the
dev-side companion of the `bmad` planning plugin: `bmad` plans and writes
`handoff-manifest.json`; `dev-runner` executes it.

## What a run does

1. `/dev-runner:run` reads `<output>/handoff-manifest.json` and shows the plan: waves,
   dependencies, models, test policy and test commands. You approve **once**.
2. Rolling queue: each story whose dependencies are merged starts at once, in its own git
   worktree, with one **developer** agent (sonnet / medium). At most `maxParallel` at a time.
   A wave does not wait for the previous one to finish completely.
3. Each finished story is reviewed by a **reviewer** agent (opus / medium, read-only). A
   blocking finding gets one fix round and a re-review.
4. Passed stories are merged `--no-ff` into the integration branch (local, in
   `.worktrees/<branch>`). Then only the wave's conflict-zone tests run.
5. A story that needs a human decision, a merge conflict, or a second failed review is
   **parked** with a short note. The other stories go on and nobody is asked mid-run.
6. At the end: the E2E targets once (`testPolicy.e2e`), the full suite once, then a report.
   You push and open the final PR yourself. The runner never pushes.

Interrupted? Open a new session and type `/dev-runner:continue`. Merged stories are skipped.
`/dev-runner:status` shows the table at any time.

## Start it

| | VS Code extension | Terminal (CLI) |
|---|---|---|
| Install | `/plugins` → Marketplaces: `bmad-method-harness` → Plugins: `dev-runner` | `/plugin install dev-runner@bmad-method-harness` |
| New session | Command Palette → *Open in New Tab* | a new terminal, `claude` |
| No prompts | pick **Auto** in the mode indicator under the prompt box | `claude --permission-mode auto` |
| Run | `/dev-runner:run` | `/dev-runner:run` |

## Configuration (`<output>/config.yaml`)

```yaml
dev_runner:
  allow_all: false      # true = approve every tool call without a prompt, except the safety floor
  log: true             # log every allow_all decision to <output>/.local/dev-run/permission-log.jsonl
  test_focused: ""      # e.g. "pixi run test {paths}" — asked once at approval when empty
  test_e2e: ""          # e.g. "pixi run e2e"
  test_full: ""         # e.g. "pixi run test"
```

**allow_all safety floor.** These are always asked, even in Auto mode:
- `git push`, `reset --hard`, `clean -f`, branch deletion, history rewrites;
- `rm -r` outside the project, `sudo`, `curl … | sh`, `dd`, `mkfs`, `chmod -R 777`;
- `kubectl`, `terraform apply|destroy`, `helm` changes, `docker push`, package publish;
- `gh pr create|merge`, `gh release`;
- edits outside the project or the temp folder, and edits in `.git/` or
  `.claude/settings*.json`.

Deny and ask rules in your settings still win. The runner's own state script is always
approved.

## Files

- `<output>/.local/dev-run/state.json` holds the run state.
- `report-<date>.md` is the end-of-run report.
- `permission-log.jsonl` is the allow_all log.

All three are local and git-ignored through `.git/info/exclude`. `sprint-status.yaml` story
statuses follow the run: `in-progress` while a story runs, `review` once it is merged into
the integration branch, `done` after your final PR.

## License

MIT. See `LICENSE`.
