---
name: bmad-journeys
description: "Writes journeys.md: 3–7 end-to-end user journeys in plain words with real personas, concrete data, Say lines for voice-over, and Repeat tables. Each journey is the acceptance script, E2E basis, and guided tour (screenshots + video). Runs after PRD/tech-spec, or directly from code on an existing app. PLANS only — never writes tests/code or runs the app. Use when the user says \"user journeys\", \"journeys\", \"acceptance scenarios\", \"end-to-end scenarios\", \"how will people use it\", \"E2E scenarios\", \"walkthrough\", \"guided tour\", \"demo script\", \"hành trình người dùng\", \"kịch bản sử dụng\", \"kịch bản e2e\", \"kịch bản nghiệm thu\", \"người dùng sẽ dùng thế nào\", \"setup journey\", \"what must exist first\", \"dữ liệu nền\", \"cần có trước\", \"what is the main flow\", \"flow chính của app\", \"journeys from the code\", \"luồng chạy full ứng dụng\", \"kịch bản demo từ code\". Intents: Create, From code, Update, Validate."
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

This skill reads the planning documents and writes `<output>/journeys.md`, part files under
`<output>/.local/journeys-parts/`, and, when `bmad-setup-map` ran, write-backs into its files: the
Journey column of `flow-catalog.md`, `· J-00 step N` in a `system-setup.md` Made by, and a row for
a need the map lacks. It never writes tests, seed scripts or code, and never starts the app.
Broken or unfinished code is marked, never fixed ([reading-broken-code.md](${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/reading-broken-code.md)). The dev side (dev-runner) turns journeys
into E2E specs and tours.

## Inputs

- `prd.md` (user stories and FRs) or `tech-spec.md`;
- `EXPERIENCE.md` flows, when UX ran. Reuse its flows; do not invent different ones;
- `business-processes/*.md`, `project-documentation.md`, `system-setup.md` and `flow-catalog.md`
  (`bmad-setup-map`) on an existing project;
- a flow analysis someone already wrote (BA HTML / MD / JSON, SOP, workbook): run `bmad-bpm`
  **From doc** first, then read the `business-processes/` it writes. Never read the same document
  a second way here: one set of maps feeds journeys, PRD and stories;
- `current-ui.md` for the routes that already exist.

## From code (existing app, no PRD)

The app already runs and nobody wrote down how people use it. Find the main flows in the
code, read-only, and write them as journeys the user confirms.

1. **Read what exists**, in this order:
   - `flow-catalog.md` and `system-setup.md` (`bmad-setup-map`): the flows with their agreed
     names, the roles, and the setup order. Run `bmad-setup-map` first when they are missing:
     without it the setup journey only holds what some guard showed, and a tour can stop on a
     setting nobody listed;
   - `business-processes/` (`bmad-bpm`): BPMN maps and their steps. Run `bmad-bpm` first
     when there are none and the code is more than a few screens (**From doc** when a flow
     analysis document exists). `as-documented` maps give the steps, rules and roles; the
     code gives the screens and data;
   - `project-documentation.md` (`bmad-document-project`), `current-ui.md` (`bmad-ux` Adopt);
   - front-end routes and menus (Glob / Grep the router, pages folder, nav config);
   - existing E2E specs (`e2e/`, `tests/`, `cypress/`): they often already walk a main flow;
   - seed / fixture / factory files and demo accounts: the demo data the journeys can reuse.
2. **Propose the main flows.** With a flow catalog, the candidates are its `critical` and
   `important` flows, with the same names and priorities (the user already confirmed them);
   write each journey's id into the catalog's Journey column. Without one, rank candidate
   journeys by how central they are: the BP happy path that creates the core record (an order,
   a loan, a ticket) is `critical`; approvals, refunds and reports come next. Show 3–7 with one
   line each and let the user pick, rename and set priority.
3. **Write each journey** as in Create step 3, with two differences:
   - every step's Screen is a route that exists, cited `[Source: path:line]` in an HTML
     comment after the row; a step you could not find in the code is marked `[Inference]`
     and raised as a CQ; a step whose code is unfinished or whose trace broke is written as the
     user would do it, with `[Broken: … · path:line]` in its comment, and the journey goes on
     (the tour will show whether it really works);
   - a `critical` journey: take the steps done outside the app from its BP map's "Outside the
     system" lane; only when there is no BP map, ask once (a paper approval, a phone call) and add
     them with Screen `—`;
   - the Data reuses records from the seed / fixtures (cite the file). Nothing there →
     invent realistic values and say "to create" in **Demo data**.
4. **Needs and setup** (next section): derive them from the handlers of every step; with a
   setup map, start the setup journey from it (Needs step 3).
5. **Demo data and start.** Record the existing seed command and how the app starts
   (package.json / pixi tasks / README) in the Demo data line; offer to write `evidence.seed`
   in `config.yaml` (on the user's OK only).
6. **Status line.** Write `**Status:** as-built (from code at commit <sha>)` under the title,
   so later readers know these describe today's app, not a plan; `as-built (partial)` while a
   step is `[Broken: …]`, with a `## Code findings` section listing what looked wrong (the user
   may send some to `bmad-investigate`).
7. Get the user's OK and log it as a decision, as in Create step 7.

**Seeing it run:** a journey written from code can be played on the running app at once:
in a dev tab, `/dev-runner-tour` starts the app, loads the demo data, walks each journey with
the project's Playwright and records a video with a caption per step, plus one screenshot
per step and a checklist to follow by hand (`evidence/tours/`). That is the dev side's job;
this skill only writes the journeys.

## Create

1. **Pick the journeys** with the user: 3–7 of them. Each one is a goal someone reaches from
   start to finish, for example "sell a ring paid in cash", not "the cart screen".
   - Priority `critical` means the product is useless without it. `important` and `nice`
     are the other two levels.
   - More than 7 means some are steps or branches of another journey.
   - `as-documented` maps (`bmad-bpm` From doc) exist: a journey follows a BP's main path
     across the lanes; the BP's waits on other flows and its exceptions give the branches.
2. **Personas.** One row per role that appears, with the demo account it uses. Accounts are
   referred to by name or login state, never by a password.
3. **Per journey**, from `templates/journeys.template.md`:
   - **Data**: the exact records, with real-looking values (names, prices, dates, stock).
     Vague data ("a product") hides the questions that matter.
   - **Steps**: what the person does, then what the app shows, then the screen
     (`app:/route`), then **Say**: the guide's voice-over line. Each in the user's words. Aim for
     3–10 steps. The steps double as a user guide, so:
     - **one person, one screen, one action** per step. "Minh requests, Rashid approves, Tuấn
       executes" is three steps;
     - a step done the same way for many records (17 roles, 40 products) is written **once** with
       one record (the pattern), followed by a `**Repeat step N:** <note>` table holding the other
       records. The tour films the pattern; the guide hands the table over;
     - **Say**: one or two short sentences (≤ ~25 words) saying what the person does and why it
       matters ("Tạo đề nghị cấp vai Thu ngân cho Lina, để Lina được bán hàng"). The user approves
       them with the journeys; abbreviations the voice would misread go in `## Pronunciation`;
     - never write a shortcut as a result ("empty because the seed made it"). A seed or
       bootstrap shortcut goes on the Demo data line; the step says what a person does and sees.
   - **Branches**: the failures that matter, such as out of stock, wrong permission,
     network loss, or a duplicate. Each is written as "at step N, condition → what the user
     sees".
   - **Done when**: the observable end state.
4. **Open questions** (what happens when…?) → `bmad-cq`. Never guess a business rule into a
   step.
5. **Needs and setup** (next section): what must be true before each journey, and what makes it.
6. **Demo data.** List what the needs marked `seed` require. Say how it will exist:
   - a seed command that already exists, recorded in `config.yaml` → `evidence.seed`;
   - or "to plan": `bmad-architecture` then adds a **Demo & test data** section, and
     `bmad-epics-and-stories` makes a story for it in the first epic.
7. **App language.** Note on the Start line how a person switches the app to the user's language
   (a menu, a profile setting), or that it has none. The guide films in that language.
8. Show the journeys to the user and get an explicit OK. They are the acceptance contract.
   Save them, and log the OK as a decision (`scripts/update-status.sh decision`).

## Needs and setup (what must be true first)

Selling needs stock and a seller allowed to sell; a loan needs a product and an approver; a visit
needs a doctor's schedule. Every journey has needs like these, and the plan must say what makes
each one true, or tours and E2E run on missing data. Derive them; do not ask what the code or a
document already says. Method, kinds and table format: [REFERENCE.md §1](REFERENCE.md).

1. **Needs per journey.** Code exists: for each step, find its handler (screen → route →
   handler) and run
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/journeys/scripts/prereq-discover.sh" <handler files>`.
   Each guard that can stop the step is a need (`people`, `records`, `state`, `outside`,
   `time`), in plain words, cited. No code: take them from BP maps, PRD rules and the source
   document.
2. **Maker per need.** A setup map exists: look the need up there first and translate its
   Made by with the table in [REFERENCE.md §1](REFERENCE.md) (`screen:` → `J-00 step N`,
   `env:` → `outside: environment`, …). Otherwise, or when it is not there,
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/journeys/scripts/prereq-discover.sh" --creates <Name>`
   lists where it is created. A person on a screen → a step of a **setup journey** (`J-00`,
   `Kind: setup`); seed / migration / import → `seed`; another journey → `J-NN`; an outside
   system → `outside: …`. Nothing found → a CQ (only now, and only that question).
3. **Write the setup journey(s)** from the person-made needs, in dependency order, with the same
   concrete data the main journeys use. They do not count toward the 3–7. With a setup map:
   - each S-id in the journey's flow's **Needs setup** becomes a **Need row** of the journey:
     the item in plain words, its kind (L2 / L6 → `records`, L3 / L4 → `people`, L0 / L5 →
     `outside`, L1 → `records`), the translated maker, and the flow's why as Source. So
     `journeys_check.py` sees it and a tour of that one journey films `J-00` first;
   - `J-00` holds the `screen:` items those Needs point to, in the map's **Setup order**; the
     map row gets `· J-00 step N` in its Made by. Items no flow needs stay out, so tours stay short;
   - a secret item (password, token, key…) is never a `J-00` step: the tour cannot type it.
     Its Need's maker is `outside: set by <who> (secret)`; a pure `runtime` item is never a step
     either;
   - a need found here that the map lacks → add the row to `system-setup.md` too.
4. **Personas** come from the setup map's roles (L3) when it exists, and get a Scope column (where, what limit, approves what); people with no login
   (a walk-in customer) get a row too.

## Large projects: fan out, then merge

More than ~3 journeys on a large codebase: write them in parallel, one read-only subagent per
1–2 journeys. Order matters, or the parts will not merge ([REFERENCE.md §3](REFERENCE.md)):

1. **Fix the shared frame first**, in `journeys.md`, before any subagent starts: the Personas
   table (one name per person, with scope and demo login), the demo location (branch, tenant,
   store), and the agreed list of main journey titles. Subagents use these; they never invent
   people or places.
2. **Brief** each subagent from `templates/fanout-brief.md` (fill every placeholder; one file per
   agent under `{outputFolder}/.local/journeys-parts/`). Spawn them in one message
   (`general-purpose`, read-only by the brief). Each writes its part and replies in 5 lines.
3. **Write the setup journeys** from the parts' `### Setup makers` lists (merge, order by need,
   one step per screen), with the frame's people and data.
4. **Merge**: `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/journeys/scripts/journeys_assemble.py" {outputFolder}/.local/journeys-parts --order "<titles>"`
   numbers the main journeys, turns every raw maker into `J-00 step N` / `J-NN` / `seed (…)` /
   a CQ id, and names the branches. Fix each "unresolved maker" (add the missing setup step, or
   `--map "/route=J-00 step N"`), then re-run with `--write` and run `journeys_check.py`.
5. **Code findings**: `journeys_assemble.py` moves each part's `### Code findings` and `### Notes`
   into `.local/journeys-parts/_tails.md`; copy the findings rows into one `## Code findings`
   section at the end of `journeys.md` (numbered again), and the notes into the CQs or the reply.

## How the rest of the plan uses journeys

- **Stories** (`bmad-epics-and-stories`):
  - Each story carries `**Journey:** J-01 steps 2–3` (or `none`).
  - Its Acceptance Criteria are Given / When / Then examples that reuse the journey's data.
  - The story that completes a journey lists `journey:<slug>` under **E2E affected**. The
    dev side then writes `e2e/journeys/<slug>.spec.ts` from the steps.
- **Readiness** (`bmad-readiness-check`) runs `journeys_check.py`:
  - a critical journey with an uncovered step, no planned E2E or a need with no maker → FAIL;
  - any other gap → CONCERNS.
- **Dev** (dev-runner):
  - writes each journey's E2E from its steps;
  - runs a journey's setup journeys (or the seed) before it, in the Needs order;
  - at the end of an epic, captures a **tour**: one screenshot per step, in
    `evidence/tours/<slug>.md`, with a checkbox per step;
  - films each **branch** as a sub-flow tour once its main journey passes (the main steps up to
    "at step N", then the condition, then the result), so write every branch in that form;
  - stops on the card **walkthrough** until the developer has followed the tours by hand on
    the running app;
  - surprises during the walkthrough go to `bmad-investigate` (bugs) or `bmad-cq` /
    `bmad-correct-course` (requirements).
- **Change**: `bmad-correct-course` updates the journey first, then the stories.

## Plain mode

With `publish.mention_bmad: false`, J-ids, persona tables and this file stay in the planning
folder. Test titles, file names and PR text use the journey's title and slug only.

## Update / Validate

- **Update**: change the steps, data or branches; on journeys written From code, re-trace the
  `[Broken: …]` steps first (the Status says `(partial)`). Re-run the coverage check and tell the
  user which stories it affects (`bmad-correct-course` if they are already ready-for-dev).
- **Validate**: delegate to the `readiness-auditor` agent (domain `artifact`). Rounds follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/validate-loop.md` (`audit_round.py` before each audit; at most `audit.max_rounds`, default 3). Check:
  - every step names a screen;
  - the data is concrete;
  - every critical journey has at least one branch;
  - every journey has its Needs, each with a maker and a source; setup journeys exist for the
    person-made ones;
  - no step describes code.
  Then run
  `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/journeys/scripts/journeys_check.py"`.

## Next

After **From code**: run `setup_check.py` (`bmad-setup-map`) when a setup map exists, then
`/dev-runner-tour` (dev tab) to film the journeys on the running app;
then the normal path (PRD or tech-spec for new work, `bmad-architecture`, stories).

Recommend `bmad-architecture`, or `bmad-epics-and-stories` on Quick Flow. Mention the Demo
data line when it says "to plan".

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow) building on BMAD's user-journey and acceptance practice. All methodology credit belongs to the BMAD Code Organization.
