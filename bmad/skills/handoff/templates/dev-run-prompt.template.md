# Dev run — {{project_name}}

**How to use:** start a NEW dev session in **Auto** mode, then paste everything below the line.
- Terminal: `claude --permission-mode auto`.
- VS Code extension: open a new conversation and pick **Auto** in the mode indicator under the
  prompt box *before* pasting. Command-line flags and the project's `defaultMode` do not apply
  there. To make it the default, set `claudeCode.initialPermissionMode` in your VS Code user
  settings.
- No Auto mode available: use **Edit automatically** (`acceptEdits`) plus the allow rules from
  `preflight --for dev`.

To resume later, say "continue the run" in that session or paste it again.

Have the **dev-runner** plugin? Skip the paste: type `/dev-runner:run` in the new session
(`/dev-runner:continue` to resume). It follows the same rules from the handoff manifest.

<!-- Written by the handoff skill from handoff-manifest.json (runPolicy, modelPolicy,
     testPolicy). Plain language on purpose: it names no planning tool. For
     runPolicy.mode = merge-gate, replace steps 1, 3 and 5 with the merge-gate lines at the end. -->

---

Run every remaining story of {{scope}} in parallel waves, back to back, until the queue is empty.

Read only these: `{{output_folder}}/handoff-manifest.json` (stories, waves, dependencies,
ownedScope, runPolicy, modelPolicy, testPolicy) and `{{output_folder}}/parallelization-plan.md`
(merge order). Each story file is the full brief for its agent: point the agent at it, do
not paste it.

1. Show me the whole plan once (waves, stories, what is parked and why) and wait for my OK.
   After that, do not stop between waves.
2. Create the integration branch `{{integration_branch}}` locally from `{{base_branch}}` if it
   does not exist. Each story gets its own branch `story/<id>` cut from it, in its own git
   worktree.
3. Keep at most {{max_parallel}} dev agents running. Start a story as soon as every story it
   depends on is merged into `{{integration_branch}}` and a slot is free. Do not wait for the
   rest of its wave.
4. Each story: one dev agent (model {{dev_model}}, effort {{dev_effort}}) implements its story
   file inside its Owned File/Module Scope. Then one review agent (model {{review_model}},
   effort {{review_effort}}) reviews the branch diff. A blocking finding gets one fix round
   and a re-review on {{review_model}}. Pass model and effort on every agent call. Never pick a
   bigger model because a story looks risky.
5. Before merging, scan the story's diff for secrets (keys, tokens, private keys, `.env`
   files); a real one parks the story. Stories marked Security: sensitive get a review with a
   security focus (authorization, input validation, data exposure, secrets): a security
   finding is blocking. Review passed: merge the story into `{{integration_branch}}` with
   `--no-ff`. On a merge conflict, abort, park the story, and go on.
6. After each merge, run only the conflict-zone tests that testPolicy lists for that wave.
   End-to-end tests: {{e2e_step}}
   If testPolicy lists test targets, run at the end the ones the stories' verifyOn need. One
   that cannot run here goes in the report and the PR as not verified, with its manual steps;
   never use a cheaper target in its place.
   The full test suite runs once, at the end, on `{{integration_branch}}`.
   At the end, also check the dependencies added or changed in this run with the project's
   own audit tool if it has one; otherwise list them in the report. Install nothing.
7. A story that needs my decision (a migration, money, a public contract, env / prod, an open
   question) is parked with a brief of 10 lines at most. Continue with the other stories; do
   not ask me in the middle of the run.
8. Never push, open a PR, or merge into any other branch. Run one command per shell call
   (no `cd … &&`, no `for` loops around git), so the allow rules match. This applies to you
   as well as to every agent. Only pure look-arounds (git show / log / ls-tree piped into
   sort, head, grep) may be chained; anything that writes, merges or tests runs alone.
9. Keep your own context small: track progress in a state file; agents reply in 15 lines at
   most.

At the end, give me:
- a table: story, branch, commit, tests, review verdict, parked or failed reason;
- the merge order for the real PRs;
- the parked questions;
- the end-to-end result (which tests ran, failures with the story they point to);
- the full-suite result.

Then I open the final PR `{{integration_branch}}` → `{{main_branch}}`.

<!-- merge-gate lines (runPolicy.mode = merge-gate):
1. Show me the plan for the next wave only and wait for my OK.
3. Run the stories of that wave only, at most {{max_parallel}} at once.
5. Review passed: stop when the wave is done and tell me the merge order; I merge, then say "next wave". -->
