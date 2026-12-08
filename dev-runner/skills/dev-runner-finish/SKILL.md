---
name: dev-runner-finish
description: "Take a finished dev run to its PR and, with dev_runner.finish: merged, until the PR is merged: pushes the integration branch and opens the PR behind Claude Code's one permission prompt (the one OK), then CI failures, review comments, conflicts with the base branch and new commits are handled and pushed. Every stop shows one card: done, missing, next step, continue or stop. Merges the PR only with dev_runner.auto_merge: true. Started by /dev-runner-run and /dev-runner-continue at the end of a run, or by the user typing /dev-runner-finish."
disable-model-invocation: true
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/finish/`; a relative path below means that folder.

# Finish — from the report to the PR, and on to the merge

Talk to the user in `languages.communication` from the project's config.yaml, for example
Vietnamese. Translate runner output and agent replies when you relay them. Commands, paths,
branch names and commit messages stay as they are.

**Keep this session's context small.** Write one progress line per event. Spawn agents with
the `agent prompt:` line `R` printed and never paste a brief.

Long commands follow "Long commands" in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-run/SKILL.md`: a clear `description`, `run_in_background`, no `&`.

`R` = `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py"`.
Write every `R …` out in full, as its own shell call. Do not use a function or alias, and do
not chain anything after it.

## The loop

1. `R next-step`. Its first line is `NEXT: <code> (go on | stop — show the card)`. The lines
   after it are the card: Done, Missing, PR, Next and Choose.
2. **stop**: show the card to the user, translated, as it is. Add one sentence on why it
   stopped, and end your turn. Never ask "what next?" in other words. The card is the
   question.
3. **go on**: do the step below, then go back to 1.

The user typing `/dev-runner-continue` or "continue" after a stop means: do the step on the
card once, then go on with the loop.

## Steps

| NEXT | Do |
|---|---|
| `waves`, `conflicts`, `approve*` | `/dev-runner-run` (`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-run/SKILL.md`), section 2 or 1 |
| `tests`, `fix-tests` | `/dev-runner-run` section 3 step 1, then `R finish-set tests pass` (or `fail`) |
| `security` | section 3 step 2, then `R finish-set security done` |
| `evidence` | section 3 step 3, then `R finish-set evidence done` (or `skip` when it cannot run) |
| `bugs` | section 3 step 4, then `R finish-set bugs done` |
| `report` | section 3 step 5, then `R finish-set report <path>` |
| `publish-ok` | Go on: `R publish --yes`. Do not ask the user first and do not show a card; the approval already said the push and the PR are part of it. Claude Code asks for permission on that call, and that prompt is the one OK. If the user denies it, say in one line that the run ended at the report and the user pushes, then end the turn. Do not retry the call. |
| `pr-body` | `R pr-draft`. It builds the PR description from what the run gathered as it went: each story's PR notes (written by its developer at the time), review verdicts, fixes, recorded test results, security, screenshots, decisions, follow-ups. Do not re-read diffs or story files. Fill only the `<!-- TODO … -->` gaps it names: the Summary (1–3 sentences from the Changes below it), and a story without notes from its developer report alone. Trim the result to one screen, keep the first line `# <title>`, then `R publish`. That call refuses while a gap is left. Decisions are a record (what was chosen, by whom, why), not a request. |
| `publish`, `push` | `R publish`. New commits after the PR opened (a sync, a fix) go up to the same PR. When it prints `STALE:` lines, the description or an evidence comment still calls something pending / not verified that a pushed commit settled: fix the description in `pr-body.md` and run `R publish --body-file <that file>`. Draft a short evidence update (what is done now, at which commit, how it was checked) and post it with the user's OK. |
| `sync-base` | `sync_base: after-pr`: the PR is open and the reviewer can start, so now do the part that needs the target branch. Run `R sync --from <base>`. On conflicts, follow `/dev-runner-sync`: resolver, review, `R sync --commit`. Then run the tests covering what the base changed and the resolved files, then `R publish` to update the PR. |
| `ci-running` | `R pr-wait`, run in the background. Wait for its notification, then go back to 1. |
| `ci-failing` | Read the failure with `gh run view --log-failed` (read-only), keeping the last lines only. Then `R fix ci-<check> --bug "CI <check> failed: <one line>"`, run the fixer agent and the review, `R merge-fix`, `R publish`. |
| `review` | Follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-pr-fix/SKILL.md` for PR N, then `R publish` and `R pr-replies N`. |
| `conflict`, `behind` | `R sync --from <base>`, then follow `/dev-runner-sync` for conflicts, then `R publish`. |
| `land` | `R land` (only reached with `auto_merge: true`) |
| `walkthrough` | Stop and show the card plus `R walkthrough`: the start commands, the demo data command, each tour file and its ticks. The developer walks through the tours by hand. When they tell you something:<br>• a surprise: `R walkthrough note "<what they saw>" --kind bug\|question\|ok`;<br>• a bug against a story's AC: offer `R fix walk-<n> --bug "…"` and run the fixer and review flow on their OK;<br>• a question about what the app should do: say it goes to the planning tab (`bmad-cq` / `bmad-correct-course`), and do not decide it.<br>"Done" → `R walkthrough done`. "Skip" → `R walkthrough skip --reason "…"`, which the report shows. |
| `ready` | Stop. The card says the PR is ready, and the user merges it on GitHub. |
| `wait-review`, `draft`, `closed` | Stop with the card. |
| `merged` | `R cleanup`, then a 3-line close: PR link, stories merged, follow-ups. |
| `done-report` | `finish: report`. Show the report's Next section. |

`R fix`, `merge-fix`, `sync` and `publish` use the same agents and models as the run:
implement = developer or fixer (sonnet), every review = reviewer (opus).

## Rules

- **One epic = one PR.** The run's integration branch goes to its target in a single PR. Stories
  are merged into it locally and never get a PR of their own. After the approval nothing else is
  asked: go through the table above to the end, stopping only on the cards that are `stop`.

- **Push only through `R publish`.** It pushes the run's integration branch to its configured
  name and is never forced. By default that name comes from the handoff of this epic (see
  `R pr-config`). It refuses:
  - when the remote branch moved: `R sync --from <that branch>`, then publish again;
  - when there is a likely secret, or the branch name, commit messages or PR text hold a
    planning id or tool name in plain mode, or a temporary ticket key in a PR into main.
  Reword the text and never bypass the check.
- Never run `git push`, `gh pr create`, `gh pr merge` or `gh pr edit` yourself.
- When the user wants another target, remote branch name or finish level for this run, use
  `R pr-config --pr-base B --pr-branch NAME --finish pr|merged|report`. An empty value goes back
  to config.yaml, then the handoff. Never edit config.yaml for a single epic.
- Merge the PR only through `R land`. It works only with `finish: merged` and
  `auto_merge: true`, when the PR is approved (or needs no review), every check is green, no
  thread is open, and the head is what was pushed.
- Replies to review comments are drafts (`R pr-replies`). Post them only with
  `post_pr_replies: true` and after the user's OK.
- Never delete branches, edit the PR's base, or deploy.
- Never mark the walkthrough done yourself. Only the person says they walked through it.

