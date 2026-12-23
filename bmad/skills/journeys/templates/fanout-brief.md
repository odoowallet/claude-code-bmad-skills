# Brief: draft {{N}} user journey(s) — READ-ONLY on the project

<!--
  Filled by bmad:journeys before a fan-out (one copy per subagent). Every {{placeholder}} is
  replaced. Shared by all subagents: the cast, the demo location, the main-journey titles and
  the maker grammar, so their parts merge without renaming (journeys_assemble.py).
-->

Project root: {{project_root}} (commit {{commit}}).
Apps and where their screens / handlers live: {{apps}}
Business process maps (if any): {{bp_folder}}
Existing UI walks (E2E specs) worth reading: {{e2e}}
Seeds / fixtures / demo data: {{seeds}}
Setup map and flow catalog (bmad:setup-map; "none" if absent): {{setup_map}} — use its flow names,
its roles for people, and look a need up there first; translate its makers with REFERENCE §1
"Makers from the setup map" into the grammar below.
Write in: {{language}}.

RULES
- Never edit, create, run, build or test anything in the project. Read with Read / Grep / Glob and
  run only the two read-only scripts below.
- Never write a password, token or secret. Name accounts by login or role.
- Broken or unfinished code: write the step as a person would do it with `[Broken: … · path:line]`
  in its comment, list it under `### Code findings`, and go on. Reading budget about 40 files or
  3,000 lines per journey; out of budget → `[Broken: not traced — budget]` on the rest and say so
  ({{plugin_root}}/resources/reading-broken-code.md).
- Use ONLY the people below (same names, same roles, same scope) and the demo location
  {{demo_location}}. A role you need that is missing: use "<role> (new)" and say so in your reply.

Cast:
{{cast}}

Main journeys of the product (titles are the ids for `J:` makers):
{{all_main_titles}}

Method: {{plugin_root}}/skills/journeys/SKILL.md and REFERENCE.md §1–§3; format:
{{plugin_root}}/skills/journeys/templates/journeys.template.md

Read-only scripts (run from the project root):
  bash "{{plugin_root}}/skills/journeys/scripts/prereq-discover.sh" <handler / service files>
  bash "{{plugin_root}}/skills/journeys/scripts/prereq-discover.sh" --creates <Name> <src dirs>
  bash "{{plugin_root}}/skills/journeys/scripts/prereq-discover.sh" --grants <permission or role> <src dirs>

FOR EACH JOURNEY ASSIGNED TO YOU
1. Steps (3–10, integer numbers 1, 2, 3… — never `1a`/`1b`):
   `"The user does | The app shows | Screen | Say"`, plain words, concrete data from the seeds where
   they exist. One person, one screen, one action per step. `Say` is one short spoken sentence for the
   user-guide voice-over. If a step repeats for many records (e.g. 17 roles, 40 products), write it once
   and add a `**Repeat step N:** <note>` data table right after. Screen = `app:/route` of a route that
   exists; cite it in an HTML comment on the next line: `<!-- [Source: path:line] -->`. Not found → `[Inference]`.
2. Branches (2–5): `- **Title:** at step N, condition → what the person sees`. Done when.
3. Needs: for each step, the handler behind the screen; run prereq-discover on it; one need per
   guard that can stop the step (kind people | records | state | outside | time), plain words,
   `[Source: path:line]`. A guard that calls another service: follow the call and scan there too.
   Permissions stored as data (migrations, seeds): `--grants <permission>` shows who gets them.
4. Maker of each need, in exactly one of these forms (the merge script reads them):
   - `SETUP: <what a person does> · <who> · <app:/route>` — a person makes it on a screen;
     add `· also seed: <file or command>` when a seed makes it too;
   - `J:<main journey title>` or `J:<title> (step N)`;
   - `seed: <file or command>` — no person does it (seed, migration, CLI, background job);
   - `outside: <system> sandbox|stub|default`;
   - `outside: set by <who> (secret)` — a password, token or key: never a SETUP step, never a value;
   - `CQ: <question>` — only when neither code nor documents answer.

WRITE your result to {{part_file}} (the planning folder; nothing else is written), then reply
in at most 5 lines: the journeys done, the number of needs, the CQs, and anything you could not
find. The file holds, in this order:
- one block per journey, exactly in the template's journey format (`## <Title>` without a
  J-number, `- **Kind:** main`, Persona, Goal, Priority, Slug, Start, Data, `**Needs:**` table
  `| Need | Kind | Made by | Source |`, the 5-column steps table with `Say` and source comments,
  optional `**Repeat step N:**` tables, Branches, Done when);
- `### Pronunciation` (optional): any domain abbreviations / codes to pronounce in voice-over (`| Text | Say as |`);
- `### Setup makers`: every SETUP maker you used, one line each, in the order they must happen:
  `<what> · <who> · <app:/route> · [Source: …] · also seed: …`;
- `### Notes`: gaps between the code and the journey, in one line each;
- `### Code findings`: what looked wrong while reading, one row each:
  `| what looks wrong | path:line | high · medium · low | effect on the journey |`.
