---
name: bmad-next
description: "The shortest way through the BMAD workflow: shows the ONE next step from the bmad-help router with its reason, asks the user one yes / no question, and on yes runs that skill. `/bmad-next map` (or \"all\", \"quy trình\") shows the whole workflow map instead. Use when the user types \"/bmad-next\", or says \"next\", \"do the next step\", \"continue with the next step\", \"go on\", \"làm tiếp\", \"bước tiếp\", \"chạy bước tiếp theo\", \"tiếp tục đi\". ROUTES only — it never writes planning documents itself, never codes, and never runs a step without the user's yes."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/next/`; a relative path below means that folder.

# BMAD Next

One command for "what now?": see the next step, confirm it, run it.

## Workflow

1. **Night first.** If a night charter is open or a morning report waits, the next step is
   `bmad-night` (Wake / Report). Say so and stop.
2. **Arguments.** If the user passed `map`, `all`, `workflow`, `quy trình` or `bản đồ`, run
   the workflow map and show it, then stop:
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/help/scripts/workflow_map.py"`
3. **Ask the router:**
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/help/scripts/recommend-next.sh" <output-folder>`
   Read `Run:`, `Why:`, `Note:` and `NEXT_SKILL=`.
4. **Nothing to plan.** When the result is "(none — …)", say what it means: implementation is
   running in the dev tool, or the handoff is complete. If `<output-folder>/dev-run-prompt.md`
   exists, tell the user exactly what to do: open a new dev session in Auto mode
   (terminal: `claude --permission-mode auto`; VS Code extension: a new conversation with
   **Auto** picked under the prompt box), then type `/dev-runner-run` if the dev-runner plugin
   is installed (`/dev-runner-continue` to resume), or paste that file, or say "continue the
   run" in the running one. Offer to show the prompt text, and the map (`/bmad-next map`). Then stop. Never paste
   it into a session or start the run yourself.
5. **Confirm once.** In the user's language, show the step in three parts, so someone new to
   BMAD knows what will happen: **what it does and what file it produces** (the skill's line in
   `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/help/next-steps.tsv`, English or Vietnamese column), **why now**
   (the router's reason in one or two plain sentences, no jargon such as "track" or
   "project-context" without saying what it is), and **what to type** (`/<skill>`; when the router
   names no skill but an action in brackets, such as `(confirm track with the user)`, say the
   action in plain words and what to type instead: tell Claude the size, or `/bmad-init`). Then the
   notes as short bullets. Then ask ONE question, with
   AskUserQuestion when available:
   - **Run it now** (Recommended);
   - **Show the whole map**;
   - **Not now**.

   If a note names a more blocking item (open CQs, oversized stories, a missing
   `current-ui.md`), offer it as a second option to run instead.
6. **On yes**, invoke that skill with the Skill tool (`bmad:<skill>`), passing any words the
   user added after `/bmad-next`, and follow it. For a bracketed action, do it in the
   conversation (for the track: ask the size and record it with `bmad-init`); never call a skill
   named after the bracket. On "map", run step 2. On "not now", stop.
7. **After the step finishes**, end with one line: the next step from the router (the nudge
   hook shows it too), so `/bmad-next` can be typed again.

## Rules

- Never run a step without the user's yes in this turn. Approval for one step does not
  carry over to the next one.
- Never skip the router's choice silently. If the user wants another step, run that one
  and say which step the router suggested.
- Strategic decisions inside the step still go through the step's own rules (`bmad-cq`, D-IDs).
- This skill plans and routes only. Coding, tests and builds belong to the dev tool.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin that drives the `bmad-help` router one confirmed step at a time. All methodology credit belongs to the BMAD Code Organization.
