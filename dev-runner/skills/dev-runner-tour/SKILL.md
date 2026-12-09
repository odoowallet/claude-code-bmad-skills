---
name: dev-runner-tour
description: "Film the app's main flows end to end: for each user journey (journeys.md from planning) it starts the app, loads the demo data, walks the journey step by step with the project's own Playwright and records a video with a caption per step, plus a screenshot per step and a checklist to follow by hand. Works on any checkout, no dev run needed (an existing app, or after a run). Use when the user types /dev-runner-tour or says \"quay video flow chính\", \"quay film e2e\", \"chạy full ứng dụng từng bước\", \"demo từng bước với dữ liệu mẫu\", \"record the journeys\", \"film the main flow\", \"video walkthrough\", \"show the app step by step\". Never edits application code, never pushes."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/tour/`; a relative path below means that folder.

# Tour — film each journey on the running app

Talk to the user in `languages.communication` from the project's config.yaml. Runner output
and agent replies are English; translate them when you relay them.

`R` = `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/scripts/runner.py"`.
Write every `R …` out in full, as its own shell call. Long commands follow "Long commands" in
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/dev-runner}/skills/dev-runner-run/SKILL.md`.

1. **Journeys first.** The tour films `<output>/journeys.md`. None → stop and tell the user
   to write them in the planning tab: `bmad-journeys` (new work) or `bmad-journeys` **From
   code** (an existing app: it finds the main flows in the code and the demo data in the seeds).
2. **Plan.** `R tour plan` films every journey; give ids or slugs to film some
   (`R tour plan J-01 J-03`). The plan adds, first, the journeys whose steps make what the
   chosen ones need (each journey's **Needs**: setup journeys, or a refund needing a sale),
   unless the seed makes it; `--only` films exactly the ones named. Options: `--no-video` (screenshots only), `--slow 600` (slower
   actions; default 400 ms), `--dir <path>` (another checkout, e.g. the run's integration
   worktree `.worktrees/<integration>`).
3. **Show the plan and get one OK.** Relay: the journeys and steps, how each app starts and its
   URL, whether it is already running (reused), the login, the journeys added for their Needs and
   any need nothing makes (`!` line: a planning gap → `bmad-journeys`), and the **demo data command**: it
   writes to the app's local data, so the user must agree. Wrong port or start command →
   `R evidence set <app> url|start <value>`, then plan again.
4. **Film.** Spawn `subagent_type: "dev-runner-evidence"` with the printed `agent prompt:` line.
   It reads the plan, runs the seed once, writes and runs the capture spec, saves the video,
   step times and screenshots.
5. **Index.** `R tour index`: converts each video to mp4 when ffmpeg is installed (else the
   `.webm` stays: Chrome, Edge, Firefox and VS Code play it), writes `evidence/tours/<slug>.md`
   (checklist + video link; your ticks are kept) and `evidence/tours/index.html`.
6. **Report, short:** per journey, steps reached or where it stopped and why; the paths to
   open: `evidence/tours/index.html` in a browser (video beside the step list; click a step
   to jump there) and the `.md` checklists. A journey that stopped is a finding. `R tour index`
   wrote `evidence/tours/<slug>/failure.md` for it: the step, the failed requests and their error
   codes, console errors, the matching lines of the app's log (`evidence.server_log`), the
   trace, and the **Need** the error points to. `R tour failures` lists them with their kind:
   - `needs`: a Need is not met → film its setup journey first or run the seed, then again;
   - `app-bug` → `/dev-runner-fix <name> --report <failure.md>` (needs a run) or `bmad-investigate`;
   - `check` / `journey`: the journey misses a Need or no longer matches the app → planning tab
     (`bmad-journeys` Update), unless the screen is plainly broken (then fix).
   Every step and tour has a time limit (`evidence.step_timeout_ms`, default 30000;
   `evidence.tour_timeout_ms`, default 900000), so a stuck tour ends as a failure with a report.

Everything goes under `<output>/evidence/` (git-ignored). Nothing is committed or pushed.
