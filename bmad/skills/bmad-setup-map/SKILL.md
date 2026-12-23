---
name: bmad-setup-map
description: "BROWNFIELD first step on existing code, READ-ONLY. system-setup.md: what must be set up before the app is usable, in order: how it starts (env variable names, never values), first admin, organization, roles × permissions, users, settings (with the flows each changes), master data. flow-catalog.md: the business flows named in the users' words (from menus, page titles, buttons), with actor, start, end, priority and the setup they need. bmad-bpm, bmad-journeys From code (setup journey J-00) and /dev-runner-tour reuse both. With or without an SDD; broken code is marked and skipped, never fixed. Use when the user says \"setup map\", \"what must be set up first\", \"roles and permissions\", \"name the business flows\", \"flow catalog\", \"understand this existing app\", \"setup trước khi chạy\", \"quét setup\", \"cấu hình môi trường\", \"thêm người dùng / vai trò\", \"cài đặt chương trình\", \"danh mục luồng nghiệp vụ\", \"gợi ý tên luồng\", \"nắm bắt code có sẵn\". Intents: Create, Flows, Update, Validate. Plans only."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/setup-map/`; a relative path below means that folder.

# BMAD Setup Map — what must exist first, and what the flows are called

**Why:** on an existing app the first questions are always the same. How do I start it? Who is the
first admin? Which branch, roles, users, settings and catalogs must exist before the main flow
works? What are the flows called? Answer them once, from the code, in the order a person would do
them. Everything after this (BPMN maps, journeys, tours, the user guide) reuses these answers,
so a tour does not stop on missing setup and the same flow never gets two names.

```
document-project → setup-map (system-setup.md + flow-catalog.md) → bpm → journeys From code → /dev-runner-tour
```

## Scope Law

Read code with Read / Grep / Glob and the read-only scripts. Never run the app, a migration, a
seed or a build, and never fix code (broken code: [reading-broken-code.md](${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/reading-broken-code.md)).
Writes only `{outputFolder}/system-setup.md`, `{outputFolder}/flow-catalog.md`, part files under
`{outputFolder}/.local/setup-parts/`, CQs through `bmad-cq` Raise (`cq-log.md`) and the decision log
(`scripts/update-status.sh decision`). Write in `languages.document_output`.

**Secrets.** Never read a real `.env`, never ask anyone for a secret, never write one. A
secret-looking item (password, token, key, DSN, credential…) appears by **name** with the Default
`secret, set by <who>`; a URL is written without its user, password or key. `setup_check.py`
fails on any value it finds there.

## Inputs

| Source | Why |
|---|---|
| Codebase (read-only) | The truth about setup: seeds, migrations, policies, settings screens, menus |
| `project-documentation.md` | Stack, apps, start commands. Missing on a large codebase → run `bmad-document-project` first |
| SDD specs + `sdd-map.md` (when the project has them) | Flow names and setup rules people already agreed |
| `business-processes/`, `journeys.md`, `current-ui.md` (if any) | Names and steps already written: reuse them |
| `decision-log.md`, `cq-log.md` | Decisions and open questions already recorded |

**With or without an SDD.** No SDD: the code is the only source. Every row cites code or says
`[Inference]`, names come from the UI, and these two files become the first written description
of the app. With an SDD: read it as a cited source; its spec id goes in the catalog's **Spec**
column. Where the SDD and the code disagree on setup or a flow, raise a CQ, never a silent pick.

**Which name wins:** a decided D-ID > the SDD feature name > an existing BP name (`bmad-bpm` ran
first) > the words on the UI. When two of them disagree for the same flow, raise a CQ with both.

## Create

Use TodoWrite with these steps. More than ~3 apps or ~10 modules: one read-only subagent per app
or module, each with the reading budget of resources/reading-broken-code.md §3 (counted per
module here) and a part file under `.local/setup-parts/` (REFERENCE §3).

1. **Discover setup.**
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/setup-map/scripts/setup-discover.sh" [src-dir ...]` prints
   candidates per layer with `path:line`. A line that may carry a secret prints only as
   `path:line: [secret line hidden: NAME]`: take the NAME for the item (`a value` is not a name:
   it marks a hidden value; never open the line to learn it). Read only the hits that
   matter; follow a seed file or a migration to see what it creates (tables, roles, settings,
   login names), and copy no secret value you see there into any file or reply: write
   `secret, set by <who>` instead.
2. **Write the setup items** in `system-setup.md` from `templates/system-setup.template.md`, one
   row per thing that must be set (layers and what counts: [REFERENCE.md §1](REFERENCE.md)):
   - **L0** how each app starts (command, URL, services) and the env variable names; take what
     `project-documentation.md` already says and cite it, scan only what it lacks; also **the UI
     language**: which languages each app has, how a person switches (a menu, a profile setting,
     a cookie / localStorage key; cite the i18n setup) and how complete each translation is;
   - **L1** first admin / install / migrations / seed; **L2** organization. Mark the L1 items that
     have **no screen** (the first admin, a first legal record loaded by a command): together they
     are the **bootstrap**, the smallest start a user guide films from. Offer to record that command
     as `evidence.bootstrap` (and the language switch as `evidence.ui_language`, the locale as
     `evidence.ui_locale`) in config.yaml; the seed stays `evidence.seed` for test runs;
   - **L3** roles: the role × permission matrix, grouped by module
     (`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/journeys/scripts/prereq-discover.sh" --grants <role>`
     shows who grants what);
   - **L4** users and how they get a role; **L5** settings, each with the flows it changes;
   - **L6** master data the flows read (catalog, prices, taxes, units, numbering).
   Each row has a **maker** (REFERENCE §2): `screen: app:/route`, `seed (…)`, `env: NAME`,
   `cli: …`, `migration`, `outside: …`, `runtime` (only in the database, no screen found) or a CQ.
   **After** lists what must come first. Not in code or a document → CQ.
   **Broken or unfinished code** (a settings screen that points nowhere, a role table never
   created): write what the code does with `[Broken: … · path:line]` in Source, add a
   `## Code findings` row, and go on. Never stop on it, never fix it.
3. **Check and order.**
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/setup-map/scripts/setup_check.py"`
   prints the whole setup order and the gaps. Paste the order under `## Setup order`.
4. **Name the flows** (the **Flows** intent, also run on its own):
   - `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/setup-map/scripts/setup-discover.sh" --flows` lists menu labels, page titles, named routes, i18n keys and
     action buttons; `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/scripts/bpm-discover.sh"` lists
     routes, jobs, events and states;
   - `business-processes/` already exists: each BP is a flow; keep its name (see "Which name
     wins") and write its id in the BP column. Name only what no BP covers;
   - group entry points into flows; name each one **verb + business object** in the users'
     language with the words the UI shows (rules: REFERENCE §4); the route / controller goes in
     Code alias, a spec id in Spec;
   - fill actor (a role from L3), start screen, end state, priority (`critical` = the product is
     useless without it; one or two, not more);
   - **Needs setup**: the S-ids the flow fails without, each with why:
     `S-02 (guard: src/sales/guard.ts:40)` or `S-02 [Inference]`. This column decides what goes
     into `J-00`, so keep it to what the flow cannot run without;
   - a flow whose trace broke gets `[Broken: …]` in Source (it is `partial`);
   - entry points that fit no flow go under **Entry points in no flow** for the user to decide.
5. **Confirm with the user, once.** Show the setup order (short), the flow list as one table
   (name, actor, priority), and the Code findings. The user renames, merges, drops and sets
   priority. When more than 30 % of the names are `[Inference]`, ask about those first. A
   `runtime` item that is not secret: ask its value now (else a CQ); a secret one: never.
   Log the OK (`bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/update-status.sh" decision`), and write its
   D-ID in the catalog's Status line. Status says `as-built (partial)` while `[Broken: …]` rows remain.
6. **Re-run the check** and fix every FAIL (a FAIL still there after two fixes → a CQ, not a third try). Hand off (below). Code findings the user wants
   looked at go to `bmad-investigate`; nothing is fixed here.

## Flows (catalog only)

Steps 4–6 alone, when the user only wants the flows named, or `system-setup.md` already exists.

## Update

Re-scan what changed since the commit in the Status line
(`git diff --name-only <sha>` is read-only): new settings, roles, menus, flows; then the rows and
flows marked `[Broken: …]` (read the part files first). Keep ids; never renumber. A renamed flow
keeps its F-id; tell the user which BP maps and journeys use the old name
(`bmad-correct-course` if stories already cite it).

## Validate

Delegate to the `readiness-auditor` agent (domain `artifact`, model opus): give it both files,
this SKILL.md and REFERENCE.md as the checklist, and the report path
`{outputFolder}/audit/validate-setup-map-<date>.md`. Run `setup_check.py` too. Present the verdict;
apply fixes only after the user agrees. Rounds follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/validate-loop.md` (`audit_round.py` before each audit; at most `audit.max_rounds`, default 3).

## How the other skills use it

- **`bmad-bpm`** Create: the process list starts from the catalog; same names, lanes from the L3
  roles, and a gateway driven by a setting cites its L5 row. It writes the BP id back into the
  catalog's BP column.
- **`bmad-journeys`** From code: main journeys come from the `critical` / `important` flows with
  the catalog's names; personas from the L3 roles. Each S-id in the chosen flow's **Needs setup**
  becomes a **Need row** of the journey (with the flow's why as its source) and its maker is
  translated from the setup map (journeys REFERENCE §1). Screen items become `J-00` steps in the
  setup order, and the row gets `· J-00 step N` in Made by. Items no flow needs stay in the map
  (the user guide uses them), so tours stay short.
- **`/dev-runner-tour`** (dev tab) films `J-00` before any journey whose Needs point at it, then
  the journey, with a video and a screenshot per step. Secrets are never written into journeys,
  so the tour cannot type them: a secret item is a Need made by `outside: set by <who> (secret)`
  (never a `J-00` step), which the person who holds it sets before filming. `--guide` films the
  user guide from the **bootstrap** only (never the seed), so every screen item of the map is shown
  being made, in the app's UI language.

## Plain mode

With `publish.mention_bmad: false` or `brownfield.publish: export`, S-/F- ids stay in the
planning folder. Anything exported uses the flow names and plain words only.

## Next

`bmad-bpm` to draw the critical flows, then `bmad-journeys` **From code**, then `/dev-runner-tour`
in a dev tab to watch them run step by step on video.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). An extension of this plugin (no direct upstream workflow) building on `bmad-document-project` and BMAD's brownfield analysis practice. All methodology credit belongs to the BMAD Code Organization.
