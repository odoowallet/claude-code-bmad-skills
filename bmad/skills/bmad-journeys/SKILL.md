---
name: bmad-journeys
description: "Planning skill that writes journeys.md: the 3–7 end-to-end user journeys that ARE the product, in plain words with real personas and concrete data. Each journey is the acceptance script the user approves before code, the E2E test the dev side writes from it, and the guided tour (one screenshot per step) the developer walks through by hand at the end of an epic, so the people building with AI still understand and can use what was built. Runs after the PRD / tech-spec (and EXPERIENCE.md when there is one), before architecture and stories. Use when the user says \"user journeys\", \"journeys\", \"acceptance scenarios\", \"end-to-end scenarios\", \"how will people use it\", \"E2E scenarios\", \"walkthrough\", \"guided tour\", \"demo script\", \"hành trình người dùng\", \"kịch bản sử dụng\", \"kịch bản e2e\", \"kịch bản nghiệm thu\", \"người dùng sẽ dùng thế nào\". Intents: Create, Update, Validate. PLANS only — never writes tests or code, never runs the app."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/journeys/`; a relative path below means that folder.

# BMAD Journeys — the product as people use it

**Why:** when AI writes most of the code, the people who own the product lose sight of it. A
journey is the cure that works at every stage:
- **Before code**, the user approves it in plain words.
- **During dev**, it becomes the E2E test.
- **At the end of an epic**, it becomes a tour with a screenshot per step, which the developer
  follows by hand.

The same text runs from the idea to the release.

## Scope Law

This skill reads the planning documents and writes `<output>/journeys.md`. It never writes
tests, seed scripts or code, and never starts the app. The dev side (dev-runner) turns journeys
into E2E specs and tours.

## Inputs

- `prd.md` (user stories and FRs) or `tech-spec.md`;
- `EXPERIENCE.md` flows, when UX ran. Reuse its flows; do not invent different ones;
- `business-processes/*.md` and `project-documentation.md` on an existing project;
- `current-ui.md` for the routes that already exist.

## Create

1. **Pick the journeys** with the user: 3–7 of them. Each one is a goal someone reaches from
   start to finish, for example "sell a ring paid in cash", not "the cart screen".
   - Priority `critical` means the product is useless without it. `important` and `nice`
     are the other two levels.
   - More than 7 means some are steps or branches of another journey.
2. **Personas.** One row per role that appears, with the demo account it uses. Accounts are
   referred to by name or login state, never by a password.
3. **Per journey**, from `templates/journeys.template.md`:
   - **Data**: the exact records, with real-looking values (names, prices, dates, stock).
     Vague data ("a product") hides the questions that matter.
   - **Steps**: what the person does, then what the app shows, then the screen
     (`app:/route`), each in the user's words. Aim for 3–10 steps.
   - **Branches**: the failures that matter, such as out of stock, wrong permission,
     network loss, or a duplicate. Each is written as "at step N, condition → what the user
     sees".
   - **Done when**: the observable end state.
4. **Open questions** (what happens when…?) → `bmad-cq`. Never guess a business rule into a
   step.
5. **Demo data.** List what the journeys need to exist: personas, records, settings. Say how
   it will exist:
   - a seed command that already exists, recorded in `config.yaml` → `evidence.seed`;
   - or "to plan": `bmad-architecture` then adds a **Demo & test data** section, and
     `bmad-epics-and-stories` makes a story for it in the first epic.
6. Show the journeys to the user and get an explicit OK. They are the acceptance contract.
   Save them, and log the OK as a decision (`scripts/update-status.sh decision`).

## How the rest of the plan uses journeys

- **Stories** (`bmad-epics-and-stories`):
  - Each story carries `**Journey:** J-01 steps 2–3` (or `none`).
  - Its Acceptance Criteria are Given / When / Then examples that reuse the journey's data.
  - The story that completes a journey lists `journey:<slug>` under **E2E affected**. The
    dev side then writes `e2e/journeys/<slug>.spec.ts` from the steps.
- **Readiness** (`bmad-readiness-check`) runs `journeys_check.py`:
  - a critical journey with an uncovered step or no planned E2E → FAIL;
  - any other gap → CONCERNS.
- **Dev** (dev-runner):
  - writes each journey's E2E from its steps;
  - at the end of an epic, captures a **tour**: one screenshot per step, in
    `evidence/tours/<slug>.md`, with a checkbox per step;
  - stops on the card **walkthrough** until the developer has followed the tours by hand on
    the running app;
  - surprises during the walkthrough go to `bmad-investigate` (bugs) or `bmad-cq` /
    `bmad-correct-course` (requirements).
- **Change**: `bmad-correct-course` updates the journey first, then the stories.

## Plain mode

With `publish.mention_bmad: false`, J-ids, persona tables and this file stay in the planning
folder. Test titles, file names and PR text use the journey's title and slug only.

## Update / Validate

- **Update**: change the steps, data or branches. Re-run the coverage check and tell the user
  which stories it affects (`bmad-correct-course` if they are already ready-for-dev).
- **Validate**: delegate to the `readiness-auditor` agent (domain `artifact`). Check:
  - every step names a screen;
  - the data is concrete;
  - every critical journey has at least one branch;
  - no step describes code.
  Then run
  `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/journeys/scripts/journeys_check.py"`.

## Next

Recommend `bmad-architecture`, or `bmad-epics-and-stories` on Quick Flow. Mention the Demo
data line when it says "to plan".

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow) building on BMAD's user-journey and acceptance practice. All methodology credit belongs to the BMAD Code Organization.
