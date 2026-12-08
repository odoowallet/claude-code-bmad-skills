---
name: dev-runner-pr-fix
description: "Handle the review comments on a pull request: - read the open review threads, review summaries and comments (gh, read-only); - triage each one as fix, question, disagree or done, with ONE approval; - fix the chosen ones on fix/… branches cut from the PR's branch: sonnet fixer, opus review, local merge into the PR branch, re-run the affected tests; - draft a reply for every comment. Posting replies stays with the user unless dev_runner.post_pr_replies is true; fixes to the run's own PR are pushed by `R publish` (/dev-runner-finish), other PRs by the user; even then every post asks for permission. Use when the user types /dev-runner-pr-fix <number>, or says \"sửa theo comment PR\", \"fix review comments\", \"xử lý comment trên PR\", \"address PR feedback\"."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/pr-fix/`; a relative path below means that folder.

# Fix a PR's review comments

Talk to the user in `languages.communication` from the project's config.yaml (`R init` and the
session hint print it, for example Vietnamese): every progress line, question, summary and report you
write for the user. Runner output and agent replies are English; translate them when you relay
them. Commands, paths, branch names and commit messages stay as they are.

**Keep this session's context small.** It runs for hours.
- Between events, write ONE progress line: the status line `R` prints. Do not recap what an
  agent did and do not paste diffs or logs.
- Agents reply in at most 5 lines; their full reports are files. Open a report only when you
  must decide something from it, and read only the part you need.
- Give a full summary only at the end (the report), or when the user asks.
- Spawn every agent with the `agent prompt:` line `R` printed: `Read your brief at <file>`.
  Never paste a brief's text into the prompt.

`R` = `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py"`.
Run each `R …` as ONE shell call.

Write every `R …` out in full, as its own shell call, for example
`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py" pr 12`.
Do not define a shell function or alias for it.

1. **Read.** No run state yet → `R init` first; it needs the handoff of the planning plugin.
   Then `R pr <N>`. It lists every open item `[K]` with `file:line`, author and text, and
   skips resolved or outdated threads. It also says which branch the fixes go to: the run's
   integration branch, or the PR's own branch in a worktree.
2. **Triage.** Read the code each item points at. Classify each item:
   - `fix`: a real defect or a reasonable change;
   - `question`: answer it, no code;
   - `disagree`: the comment would make it worse or contradicts a story AC or a decision;
     give the reason and the source;
   - `done`: already handled;
   - `skip`: noise.

   For each item, write a one-line plan or a drafted reply. Show the table and ask ONE
   question: which to fix, and are the replies fine?

   A comment that asks to change a story's locked AC, or a recorded decision, is not fixed
   here. It goes back to the planning tab (`bmad-correct-course`), and the reply says so.
3. **Record.** For each item, run `R pr-set <N> <K> <status> [--reply "<text>"]`.
4. **Fix.**
   - Group `fix` items that touch the same file or the same module. Small items (a comment, a
     rename, a log line, dead code, a doc line) go into ONE group per app however many files
     they touch. Aim for 2–3 fixers per review round, never one per comment: each fixer also
     costs an opus review.
   - For each group: `R fix pr-<N>-<K> --base <PR branch> --pr <N> --item <K[,K2]> --bug "<comment, one line>"`.
   - Spawn `subagent_type: "dev-runner-fixer"` (implement model, default sonnet / medium, in
     the background) with the printed `agent prompt:` line. Groups that share no file run
     in parallel.
   - Then run `R fix-review pr-<N>-<K>` and spawn `subagent_type: "dev-runner-reviewer"`
     (review model, default opus / medium) with its prompt line:
     - PASS → `R merge-fix pr-<N>-<K>`; the item becomes `fixed` with its commit;
     - BLOCKING → one more round via SendMessage to the same fixer; still failing, or
       `NEEDS-DECISION` → `R fix-set … parked --note "…"`, and the reply explains what is open.
   - Then run the tests covering the changed files, plus `R secrets final`, in the PR
     branch's worktree: only the touched packages / spec files, in the background with a
     `description` (for example "Tests, PR fix 3, orders package"). Never the whole suite and
     never a "baseline" run on the base branch. A project rule that wants its PR gate again
     after fixes (builds, the smoke of the touched tasks, E2E specs): re-run only the parts the
     fixes touch, yourself, not through one general-purpose agent. The test guard hook denies
     a hand-typed whole-suite run.
5. **Replies.** `R pr-replies <N>` writes `<output>/.local/dev-run/pr-<N>-replies.md`:
   - one reply per item, for example "Fixed in `<sha>`: …", the answer to a question, or the
     reason for disagreeing, with its source;
   - plain words, so no tool name, planning id or output folder path when
     `publish.mention_bmad` is false. Fix any it flags.
6. **Finish.** Show:
   - the fixed items with their commits, the parked items, and the reply file;
   - the push: for the run's own PR (its head is the run's integration branch), `R publish`
     pushes the fixes (`/dev-runner-finish`); for any other PR, "push the branch, then post the
     replies".

   With `dev_runner.post_pr_replies: true` AND the user's OK in this conversation, post each
   reply with the command noted under it in the file. Each post asks for permission (safety
   floor). Never resolve threads, approve, or merge the PR.

Never `git push`, force-push, rebase the PR branch, or post anything without the user's OK. The only
push is `R publish`, for the run's own PR.
