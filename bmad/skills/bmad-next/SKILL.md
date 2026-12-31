---
name: bmad-next
description: "The shortest way through the BMAD workflow. `/bmad-next` runs the ONE next step from the bmad-help router: typing it is the yes. `/bmad-next go` runs EVERY remaining planning step back to back until coding can start, deciding on the recommendations. `/bmad-next map` (or \"all\", \"quy trình\") shows the workflow map. Use when the user types \"/bmad-next\", or says \"next\", \"do the next step\", \"go on\", \"làm tiếp\", \"bước tiếp\", \"chạy bước tiếp theo\", \"tiếp tục đi\"; and for go: \"go straight to code\", \"just get it to code\", \"I want to implement now\", \"chạy thẳng tới code\", \"làm luôn đi\", \"làm hết luôn\", \"muốn code nhanh\", \"nhanh lên để code\", \"đừng hỏi nữa\". ROUTES only: it never writes planning documents itself and never codes."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/next/`; a relative path below means that folder.

# BMAD Next

One command for "what now?": name the next step and run it.

## Workflow

1. **Night first.** If a night charter is open or a morning report waits, the next step is
   `bmad-night` (Wake / Report). Say so and stop.
2. **Arguments.** If the user passed `map`, `all`, `workflow`, `quy trình` or `bản đồ`, run
   the workflow map and show it, then stop:
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/help/scripts/workflow_map.py"`
3. **Ask the router:**
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/help/scripts/recommend-next.sh" <output-folder>`
   Read `Run:`, `Why:`, `Note:` and `NEXT_SKILL=`. `<output-folder>` is the planning folder
   (`bmad-output`, or the one with BMAD's `config.yaml`), not the project root.
   **A step that contradicts what you see** (e.g. `bmad-init` in a project that is set up): check the
   folder and run the router again. Never show the user a step you believe is wrong.
   **The same step as last time, with nothing changed:** do not offer it again as it is. Follow
   `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/decision-flow.md` §6–7 (decide all, or park) and say what it unblocks.
4. **Nothing to plan.** When the result is "(none — …)", say what it means: implementation is
   running in the dev tool, or the handoff is complete. If `<output-folder>/dev-run-prompt.md`
   exists, tell the user exactly what to do: open a new dev session in Auto mode
   (terminal: `claude --permission-mode auto`; VS Code extension: a new conversation with
   **Auto** picked under the prompt box), then type `/dev-runner-run` if the dev-runner plugin
   is installed (`/dev-runner-continue` to resume), or paste that file, or say "continue the
   run" in the running one. Offer to show the prompt text, and the map (`/bmad-next map`). Then stop. Never paste
   it into a session or start the run yourself.
5. **Say it, then run it.** The user typed next: that is the yes. In the user's language write two
   or three lines: what the step does and which file it produces (the skill's line in
   `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/help/next-steps.tsv`, English or Vietnamese column) and why now, in
   plain words. Then invoke the skill in the same turn with the Skill tool (`bmad:<skill>`),
   passing any words the user added. Ask first only when:
   - the router names an action in brackets, such as `(confirm track with the user)`: ask the size,
     recommend the smallest that fits, and record it with `bmad-init`. Never call a skill named
     after the bracket;
   - the step is `bmad-init` in a folder that is not a BMAD project yet.
   For `bmad-cq` use **Decide all**: one table, one answer.
6. **After the step finishes**, end with one line: the next step from the router, so
   `/bmad-next` can be typed again.

## Go: straight to code

The user wants to code, not to plan perfectly. One request covers every planning step up to the
handoff. Follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/decision-flow.md` §8, then loop:

1. Fix the scope: only the feature / epic / spec the user named, never the whole project. Say it in one line.
2. Run the router, then the step it names, then the router again, in the same turn. No question between steps.
3. Stop when `bmad-handoff` has written `dev-run-prompt.md`, or when nothing is left but parked items.
4. End with: what is ready to code (story ids), how to start it (step 4 of the workflow), the
   decisions made for the user (one line each, how to reverse), and what was parked and why.

## Rules

- Plain next runs one step and ends. Only go runs several.
- Never skip the router's choice silently. If the user wants another step, run that one
  and say which step the router suggested.
- Strategic decisions inside the step still go through the step's own rules (`bmad-cq`, D-IDs).
- This skill plans and routes only. Coding, tests and builds belong to the dev tool.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin that drives the `bmad-help` router one confirmed step at a time. All methodology credit belongs to the BMAD Code Organization.
