---
name: tour
description: |
  Film the app's main flows end to end: for each user journey (journeys.md from planning) it
  starts the app, loads the demo data, walks the journey step by step with the project's own
  Playwright and records a video with a caption per step, plus a screenshot per step and a
  checklist with the exact values entered at each step. It checks first that the setup data
  each journey needs was scanned, records where and why a stuck tour stopped, and ends with one
  HTML report (summary, setup, results, failures, how to re-run). Works on any checkout, no dev
  run needed (an existing app, or after a run). Use when the user types /dev-runner:tour or
  says "quay video flow chính", "quay film e2e", "chạy flow phụ", "chạy nhánh", "film the branches", "chạy full ứng dụng từng bước", "demo từng bước
  với dữ liệu mẫu", "xem flow chính chạy từng bước", "báo cáo html tổng hợp", "record the
  journeys", "film the main flow", "video walkthrough", "show the app step by step".
  Never edits application code, never pushes.
allowed-tools: Bash, Read, Agent
effort: medium
---

# Tour — film each journey on the running app

Talk to the user in `languages.communication` from the project's config.yaml. Runner output
and agent replies are English; translate them when you relay them.

`R` = `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/runner.py"`.
Write every `R …` out in full, as its own shell call. Long commands follow "Long commands" in
`${CLAUDE_PLUGIN_ROOT}/skills/run/SKILL.md`.

1. **Journeys first.** The tour films `<output>/journeys.md`. None → stop and tell the user
   to write them in the planning tab: `bmad:journeys` (new work), or on an existing app
   `bmad:setup-map` (what must be set up first, and the flows named) then `bmad:journeys`
   **From code** (it finds the main flows in the code and the demo data in the seeds).
2. **Plan.** `R tour plan` films every journey; give ids or slugs to film some
   (`R tour plan J-01 J-03`). The plan adds, first, the journeys whose steps make what the
   chosen ones need (each journey's **Needs**: setup journeys, or a refund needing a sale),
   unless the seed makes it; `--only` films exactly the ones named.
   **Sub-flows (branches).** Each journey's branches (`J-01a · Out of stock: at step 2, …`) are
   tours too: the main steps up to the branch point, the condition made true on the app, then the
   branch's expected result.
   - Once the main flow passes: `R tour plan J-01 --branches` films J-01, then each of its
     branches. A branch runs only if J-01 passed; if J-01 stopped, the branch shows "blocked".
   - One branch: `R tour plan J-01a` (J-01 first, then the branch).
   - A branch on its own, without filming J-01 first: `R tour plan J-01a --only`.
   - An independent sub-flow written as its own journey: `R tour plan J-05 --only`.
   - A branch the agent cannot make happen on the app stops with `arrange: failed`: a planning
     gap (`bmad:journeys` Update: say what makes the condition), not a bug. Options: `--no-video` (screenshots only), `--slow 600` (slower
   actions; default 400 ms), `--dir <path>` (another checkout, e.g. the run's integration
   worktree `.worktrees/<integration>`).
3. **Setup scanned first.** A `! setup not scanned` line means some journeys have no **Needs**:
   nobody checked what data must exist before them (accounts, grants, catalog, an open period…),
   so the tour may stop on missing data rather than on a real bug. Recommend scanning first:
   in the planning tab, `bmad:journeys` Update (it reads each step's code guards and writes the
   Needs and a setup journey that makes them through the app's own screens). Film anyway only
   if the user says so, and say the results may show missing data, not bugs.
   A `· no setup map` line (shown on an existing, documented app) means nobody listed the app's whole setup (start, first admin,
   organization, roles, users, settings, master data). On an existing app recommend
   `bmad:setup-map` first in the planning tab: `J-00` then follows its setup order. Information
   only: filming goes on.
4. **Show the plan and get one OK.** Relay: the journeys and steps, how each app starts and its
   URL, whether it is already running (reused), the login, the journeys added for their Needs and
   any need nothing makes (`!` line: a planning gap → `bmad:journeys`), the secrets someone must
   set before filming (`! set before filming` line: `outside: set by <who> (secret)` needs; ask
   the user to confirm they are set, never ask for their values), the branches and where each
   leaves the main flow, and the **demo data command**: it
   writes to the app's local data, so the user must agree. Wrong port or start command →
   `R evidence set <app> url|start <value>`, then plan again.
5. **Film.** Spawn `subagent_type: "dev-runner:evidence"` with the printed `agent prompt:` line.
   It reads the plan, runs the seed once, writes and runs the capture spec, saves the video,
   screenshots, and per step the exact values it typed or chose and what the step created
   (`steps.json`), plus the login (account, password, OTP) as step 0, so a person can redo the
   journey by hand with the same data. `evidence.secrets: show` (default, local / dev data; the
   evidence folder is git-ignored) shows them as typed; `mask` hides them before a report is shared.
6. **Index.** `R tour index`: converts each video to mp4 when ffmpeg is installed (else the
   `.webm` stays: Chrome, Edge, Firefox and VS Code play it), writes `evidence/tours/<slug>.md`
   (checklist + video link + values to enter per step; your ticks are kept) and
   `evidence/tours/index.html`, the full report:
   - **Summary:** when and which commit; how each app starts; the demo data command; the run order
     (setup journeys first); every journey's result (passed / stopped at step N and why / blocked
     by another / not run) with the next step; the setup data the journeys need and what makes
     each; warnings (setup not scanned, screens not found); how to run it again;
   - **one page per journey:** the stop (step, expected / seen, failed requests, the next step,
     link to `failure.md` and the trace), the video beside the steps (click a step to jump there),
     each step's screenshot and the exact values entered, the Needs table, the branches to try.
7. **Report, short:** per journey, steps reached or where it stopped and why; the path to
   open: `evidence/tours/index.html` in a browser, and the `.md` checklists. A journey that stopped is a finding. `R tour index`
   wrote `evidence/tours/<slug>/failure.md` for it: the step, the failed requests and their error
   codes, console errors, the matching lines of the app's log (`evidence.server_log`), the
   trace, and the **Need** the error points to. `R tour failures` lists them with their kind:
   - `needs`: a Need is not met → film its setup journey first or run the seed, then again;
   - `app-bug` → `/dev-runner:fix <name> --report <failure.md>` (needs a run) or `bmad:investigate`;
   - `check` / `journey`: the journey misses a Need or no longer matches the app → planning tab
     (`bmad:journeys` Update), unless the screen is plainly broken (then fix).
   Every step and tour has a time limit (`evidence.step_timeout_ms`, default 30000;
   `evidence.tour_timeout_ms`, default 900000), so a stuck tour ends as a failure with a report.

Everything goes under `<output>/evidence/` (git-ignored). Nothing is committed or pushed.
