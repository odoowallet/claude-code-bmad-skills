# BMAD UX — Reference

Extended reference for the `bmad:ux` skill: the steps in detail (§1–§10), then the pattern
library, breakpoints, state matrix and WCAG notes. Keep SKILL.md under ~5K tokens; read this
file for the step you are on.

---

## §1 Business flows: setup first, then the main flows

Screens are designed per flow, and flows are shown in the order the business runs. A main
flow that needs data nobody can create is a hole in the product, so the board makes every
"needs first" visible.

**Where flows come from** (in this order)
1. `journeys.md` (`bmad:journeys`): setup journeys (`Kind: setup`, usually `J-00`) and main
   journeys, each with a **Needs** table whose **Made by** names a maker (`J-00 step 3`,
   `seed`, `outside: …`, `CQ-NNN`).
2. `system-setup.md` + `flow-catalog.md` (`bmad:setup-map`, existing code): the setup order
   (first admin, organization, roles × permissions, users, settings, master data) and the
   flows named in the users' words.
3. `business-processes/*.md` (`bmad:bpm`), the PRD's journeys, the domain documents the user gave.
None of them? Run `bmad:journeys` (or `bmad:setup-map` on existing code) first, or draft a flow
list from the PRD and confirm it with the user before drawing anything.

**Stages.** Group flows into 3–6 stages in the order of a working day or process, setup first:
`Prepare master data → Open the day → Sell → Close the day`, or `Configure → Onboard → Use →
Report`. Every flow belongs to exactly one stage. A setup flow that is done once still gets a
stage (the first one).

**Needs.** Each main flow lists what must already exist, and which flow (and step) makes it:
- people and permissions (a cashier role at a store), master data (products with a price),
  state (an open shift), time (a price valid today), outside things (a card terminal);
- `madeBy`: `J-00 step 2` · `J-01` · `seed` (demo / migration data) · `import` · `outside: …`
  · `CQ-NNN` (nobody decided yet);
- a need made by a flow in a **later** stage is an ordering error; a cycle is an error; a need
  nobody makes is an error (`ux_board.py check`).

**Domain rules that shape screens** (write them in `ux-research.md` §1): what the user looks at
first at each step (the amount, the stock, the customer), the paper or legal documents the step
replaces, limits and approvals (who may discount, who signs), the environment (standing at a
counter, gloves, bright light, two screens), frequency (once a year vs 200 times a day).
Frequent steps get the fewest touches and the biggest targets.

**Steps and branches.** A step = one screen state: what the user does, what the system shows,
FR / D-ID references. Branches hang under the step that triggers them, with a kind: `error`,
`empty`, `approval`, `alt`, `loading`, `offline`. Every main flow has at least its error branch.

---

## §2 Sources and their roles

| Kind | Read with | Binding ("Match exactly") | Reference ("Reference only") |
|---|---|---|---|
| Figma | Figma tools (ToolSearch "figma"): the named frames (or top-level frames), variables / styles, a screenshot per frame | tokens = Figma variables; screens rebuilt to match the frames; board shows frame next to prototype | learn layout and style; tokens are `[Inference]` proposals |
| Images / screenshots | Read each image (3–10; ask which screens when there are more); attachments saved to `<output>/design-sources/` | measured values `[Inference]`, screens rebuilt to match | patterns and style only |
| claude.ai artifact link | the artifact tools (ToolSearch "artifact"; one shared by someone else asks the user first): its HTML and tokens are the source. No such tool on this host → ask the user to save the page into `<output>/design-sources/` | as Figma: real values from its CSS, screens rebuilt to match | patterns and style only |
| Web page | public pages read-only (WebFetch; `web-fetch` agent for long pages); behind a login → ask for screenshots, never log in | as images | patterns and style only |
| Current UI | Adopt → `current-ui.md` (+ its screenshots) | default for brownfield: new screens look like the app | when the user wants a redesign |
| Domain documents | Read (procedures, forms, rules, sample receipts) | the business rules and field order are binding | — |

Rules
- Ask per source which role it plays; recommend binding for an approved design and for the
  current UI of a brownfield project, reference for "screens I like".
- **Several options in one source.** After reading a source and before any token is written, count its
  alternatives: palettes or themes side by side, frames named A / B / "Option 2", a colour switcher in a page.
  - One palette with many colours (primary, neutrals, success, error…) is ONE option: take it whole,
    ask nothing.
  - Two or more: one AskUserQuestion with an option each, `<name> — primary #…, background #…, accent #…`.
    The host allows 4 options: with more, print the numbered list first and offer the 3 closest to the
    brief plus "another number". The user already named one ("option 2", "the green one") → no question;
    no such option there → say what there is and ask.
  - Light and dark of the same palette are modes, not alternatives: take light, and dark too when the app
    has it or the user asks.
  - Record the pick as the source's `variant` (name + codes) and in the D-ID. The others are not used, not
    even for one accent. At night: take the source's own default / first one, marked Provisional.
- **Colours only** (`role: "colors"`; "just the colours", "keep the layout", "chỉ lấy màu, giữ bố cục"): the source
  binds the palette and nothing else.
  - Map its colours to the kit's colour tokens by job (primary, surface, text, border, status), not by order.
    Type, spacing, radius, shadow, layout, components and copy keep their values.
  - Success / warning / error keep their meaning; the source has none → keep ours, tuned to the new background.
  - A pair fails contrast in `check` → use the nearest shade that passes and tell the user both codes.
  - On an existing board: change `style.tokens` and the colours in DESIGN.md, `render`, `shots`. Do not
    redraw screens; touch a screen file only to replace a hardcoded colour by its token. Card 3 is skipped.
  - Without another source for the layout, a new project still picks a direction (step 6): all directions
    then share this palette.
- Figma connector not authorized: say so in one line (authorize it in the claude.ai connector
  settings, then retry) and offer the fallback: export frames as PNG into
  `<output>/design-sources/` or attach them.
- Record each source in `ux-research.md` §2 and in `board.json` `sources` (`id` `DS-n`, kind,
  role, `variant` when it held several, title, link or image, what we take).
- **Coverage**: list the screens the flows need and match each to a source frame. Status per
  screen: `from-source` (rebuilt from a source), `drawn` (no source: drawn in the chosen style),
  `missing` (not decided yet: the readiness gate flags it), `approved` (the user approved it on
  the board). Ask once: *Looks right* · *Add a source* · *Draw the missing ones (Recommended)* ·
  *Leave for later*.

---

## §3 Reference research

Goal: learn how others already solve the same jobs well, before drawing.

1. List the jobs of the key steps (find a product fast at a counter, take cash and give change,
   approve an exception, close and reconcile).
2. Find 3–5 references: the user's sources first; then public product pages, help centres,
   design galleries and pattern libraries (WebSearch with `help.ux_references: web`; at night
   only within `night.web_domains`). Domain conventions count too (receipt layout, a standard
   form, a regulator's required fields).
3. One table in `ux-research.md` §3:

| Ref | What it is | Take | Avoid | Informs screens |
|---|---|---|---|---|
| R-1 | POS demo pages of 3 retail apps | product grid left, order right; big fixed pay button | tiny category tabs | S-05, S-06 |

Rules: learn patterns, never reproduce one product's look, name, logo or brand. Do not log in,
do not download paid assets, do not copy text. A reference is cited by its R-id in notes.

---

## §4 Evaluating the current UI

For 3–6 archetype screens (list, detail, form, dialog, empty / error), score each heuristic
0 (fine) · 1 (minor) · 2 (major) · 3 (blocks the job), with the evidence (screenshot, route):

| # | Heuristic | Look for |
|---|---|---|
| H1 | Visibility of status | does the user know what happened, what is loading, what is saved |
| H2 | Match with the real world | the users' words, the order of the paper process, units and formats |
| H3 | Control and freedom | undo, cancel, back without losing work |
| H4 | Consistency | one pattern per job, same place for the same action, same words |
| H5 | Error prevention | constraints, confirmation for destructive actions, safe defaults |
| H6 | Recognition over recall | visible options, remembered choices, no codes to memorize |
| H7 | Efficiency | touches per frequent task, shortcuts, defaults, scanning |
| H8 | Minimal, clear design | one primary action, no noise, content before chrome |
| H9 | Error recovery | the message says what happened and the way out |
| H10 | Help | inline hints where people hesitate |
| V1 | Visual hierarchy | the most important thing is the most visible; one focal point |
| V2 | Alignment and spacing | a grid, consistent gaps, related things grouped |
| V3 | Typography | at most 2 families, a clear scale, readable sizes, tabular numbers |
| V4 | Colour | meaning-driven, few accents, status never by colour alone, contrast |
| V5 | Density | right for the device and the frequency (touch vs office) |

Keep (0–1) / improve (2–3). An improvement to an existing screen is a CQ (the user decides;
drift is not fixed by a feature story).

---

## §5 Style profile and design directions

**Style profile** (`ux-research.md` §5): personality (3 adjectives), colour (base, accent,
status), type (families, scale, numbers), density (touch / office), layout (shell, grid, where
primary actions live), shape (radius, borders vs shadows), imagery and icons, copy tone. Binding
sources give real values; references give `[Inference]` proposals.

**Directions** (Full, when no binding visual source decides the look): 2–3 genuinely different
token sets, each with a name, the idea in one sentence, pros, trade-offs and the sources it
draws from. They are rendered on the same key screen (`directionScreen`) side by side on the
board. Directions change colour, fonts, radius and shadow; density sizes stay with the screen's
`data-density`. The user picks one (AskUserQuestion, recommended first); record a strategic D-ID
and set `style.direction` + `style.tokens`. A binding Figma or current UI skips directions.

---

## §6 Prototype screens and the kit

**Who draws.** The `ux-designer` subagent draws directions, screens and the board on the
model of card 3 (`help.ux_design_model`): opus for new work, sonnet for an edit of at most 3
screens, fable when the user asks for it; never haiku. Its brief: intent, depth, the exact
directions / flows / screens / states to draw or change, the user's feedback, and the paths of
`ux-research.md`, `journeys.md`, the sources, DESIGN.md / EXPERIENCE.md and `ux/board.json`.
It returns ≤ 20 lines (files, shots read, `check` result, what is still off). Several designers
run at once only when each owns different screen files (one app or stage each, at most 3).

`templates/ux-kit.css` is the visual vocabulary. Screens are composed from its classes; values
come only from tokens, so one token change restyles every screen.

**Screen file** `ux/screens/<ID>.html`: HTML fragments, one per state, each after a marker:
```html
<!-- state: default | List with books -->
…
<!-- state: empty | No books yet -->
…
```
- `board.json` screen fields: `viewport` (`desktop` 1280×800, `laptop`, `tablet` 1024×768,
  `tablet-portrait`, `phone` 390×844, or `WxH`), `density` (`office` | `touch`), `shell`
  (wraps every state in `screens/_shell-<name>.html` at `{{content}}`; `{{title}}` = screen
  name), `nav` (marks `data-nav="<nav>"` active in the shell).
- Real copy and the journeys' sample data (names, amounts, dates), never lorem ipsum.
- **Simplicity & ease of use**: keep the main path uncluttered with one clear primary action,
  sensible defaults, and plain language. Keep high-frequency actions visible with the fewest
  clicks/touches; tuck rare or advanced options behind progressive disclosure.
- **Flexibility & easy customization**: enforce **system-level** customizability by default
  (modular kit blocks, shared shells, semantic tokens — no hardcoded styles); add **end-user**
  customization UI only when the PRD or domain requires it. Binding sources (`match exactly`)
  stay faithful to the source; log simplification ideas as CQs.
- Every state the flows reach; Sketch: Default + Empty + Error.
- No raw `#hex`, `rgb()` or px font sizes in `style` attributes (check warns); widths in px are fine.
- No JavaScript, no external requests, no images from the web; links are not needed (the board
  turns `<a>` into `<span>`). Overlays (dialog, drawer, toast) are drawn open in their own state.

**Kit classes** (all `ui-`): layout `stack` (`tight` / `loose`), `row` (`wrap` `between` `end`
`top`), `grid c2 c3 c4`, `split` (`wide-side`), `spacer`, `fill`; shell `app` (`no-side`),
`sidebar`, `brand` + `brand-mark`, `nav-label`, `nav-item`, `body`, `topbar`, `main` (`flush`);
text `page-head`, `eyebrow`, `h1 h2 h3`, `title`, `sub`, `display`, `muted`, `strong`, `small`,
`xs`, `num`, `mono`; surfaces `card` (`card-head` `card-body` `card-foot`, `pad`, `flat`),
`panel`, `stat` (`label` `value`), `kv` (`total`); actions `btn` (`primary` `soft` `ghost`
`danger`, `sm` `lg` `block` `icon` `disabled`); forms `field`, `label`, `req`, `help`,
`error-text`, `input` (`placeholder` `focus` `invalid`), `select`, `textarea`, `check` /
`radio` (`on`), `switch` (`on`), `form` (`full`), `search`, `segment` (`on`); data `table`
(`selected` rows), `list`, `pager`, `tile` (`selected` `off`), `thumb`; status `badge`
(`primary` `success` `warning` `danger` `info`, `dot`), `alert` (`success` `warning`
`danger`), `empty` (`empty-icon`), `skel`, `progress`, `steps` (`done` `now`, `data-n`),
`avatar` (`lg`), `kbd`, `tabs` (`on`), `chip` (`on`); overlays `overlay`, `dialog`
(`dialog-head` `dialog-body` `dialog-foot`, `wide`), `drawer`, `toast`; icons
`<i class="ui-i ui-i-search">` (search plus minus check check-circle x alert info chevron back
home store users book box cart cash card clock settings chart printer lock logout filter more
edit trash upload scan wifi-off; sizes `sm` `lg`).

**Tokens** (the names DESIGN.md uses): `--color-bg` `--color-surface` `--color-surface-2`
`--color-border` `--color-border-strong` `--color-control-border` `--color-text`
`--color-text-muted` `--color-primary` `--color-primary-hover` `--color-primary-soft`
`--color-primary-text` `--color-on-primary` `--color-on-danger` `--color-nav-bg`
`--color-nav-text` `--color-nav-active-bg` `--color-nav-active-text` `--color-success(-soft)`
`--color-warning(-soft)` `--color-danger(-soft)` `--color-info(-soft)` `--color-focus`
`--color-backdrop`; `--font-sans` `--font-display` `--font-mono`; `--text-xs … --text-3xl`;
`--weight-*`; `--leading-*`; `--space-1 … --space-12`; `--radius-sm md lg full`;
`--shadow-sm md lg`; `--control-h` `--cell-py` `--sidebar-w` `--topbar-h`. Touch density
raises the text sizes and `--control-h` (48px); `style.touch` overrides them per project.
A component the kit lacks: compose it from the primitives; when it is truly new, describe it in
DESIGN.md §2 and note it in the screen's `notes`.

---

## §7 board.json (schemaVersion 1)

```jsonc
{
  "schemaVersion": 1, "project": "…", "lang": "vi|en", "depth": "sketch|full",
  "version": "1.0", "date": "YYYY-MM-DD", "summary": "one paragraph",
  "sources": [{"id": "DS-1", "kind": "figma|image|web|current-ui|domain|other",
               "role": "binding|colors|reference", "variant": "Option 2, green #…", "title": "…", "link": "…", "image": "../design-sources/x.png",
               "takes": "what we take"}],
  "style": {"direction": "B", "summary": "…", "tokens": {"--color-primary": "#…"}, "touch": {}},
  "directions": [{"id": "A", "name": "…", "idea": "…", "tokens": {}, "pros": [], "cons": [], "basedOn": ["DS-2"]}],
  "directionScreen": "S-05", "directionState": "cart", "decision": "D-003",
  "apps": {"pos": "Counter tablet", "admin": "Back office"},
  "stages": [{"id": "ST-1", "name": "Prepare master data", "note": "…", "flows": ["J-00"]}],
  "flows": [{"id": "J-01", "name": "…", "kind": "setup|main", "persona": "…", "goal": "…",
             "data": "…", "doneWhen": "…", "cover": "S-05~cart", "noErrorBranch": "why (rare)",
             "needs": [{"what": "…", "madeBy": "J-00 step 2 | seed | import | outside: … | CQ-012", "forStep": 3, "status": "blocked?"}],
             "steps": [{"n": 1, "title": "…", "screen": "S-05", "state": "cart", "user": "…", "system": "…",
                        "refs": ["FR-021", "D-004"],
                        "branches": [{"id": "J-01a", "kind": "error|empty|approval|alt|loading|offline",
                                      "label": "…", "screen": "S-05", "state": "out-of-stock", "note": "…"}]}]}],
  "screens": [{"id": "S-05", "name": "…", "app": "pos", "route": "/sell", "viewport": "tablet",
               "density": "touch", "shell": "pos", "nav": "sell", "status": "from-source|drawn|missing|approved",
               "source": {"id": "DS-1", "frame": "Sell / cart", "image": "../design-sources/sell.png"},
               "purpose": "…", "refs": ["FR-020"], "notes": ["…"]}],
  "openQuestions": [{"id": "CQ-004", "title": "…", "status": "open|provisional"}],
  "outOfScope": ["J-08", {"id": "J-11", "why": "this board covers selling only"}],
  "review": {"verdict": "none|PASS|CONCERNS|FAIL", "date": "…", "report": "audit/…", "round": 1, "hash": "…"}
}
```
Paths are relative to `ux/`. Flow ids reuse the journey ids (`J-00`, `J-01`); screen ids are
stable (`S-01`, or the project's own scheme). `review` is written only by `ux_board.py review`.
- `apps`: display names for the `app` keys on screens.
- `directionState`: the state of `directionScreen` shown in each direction (default: its first).
- `cover`: the screen (and `~state`) on the flow card; default the first step that is not an
  overlay / drawer.
- `noErrorBranch`: a main flow without an error / offline branch is an error unless this says why.
- `madeBy` starts with a flow id (`J-00 step 2`), `seed`, `import`, `outside: …` or a CQ id. A
  journey that is not drawn on this board (in `journeys.md` or `outOfScope`) may make a need too
  (`J-11 step 4`); the board shows it as "not on this board".
- `forStep`: the step of this flow from which a need applies (default its first step). `check`
  looks for dependency cycles step by step, so two setup flows that interleave (devices step 3 →
  accounts step 4 → devices step 5) are fine and a real deadlock is an error.
- `outOfScope`: journeys left off this board on purpose (a slice of a large project), each with
  its reason. `check` stops warning about them; a journey in `journeys.md` that is neither drawn
  nor listed is still a warning.
- `kind: setup` is what must be prepared before the main flows: master data, and also daily
  preparation such as opening the day. The board labels it "Setup" / "Chuẩn bị".
- Screen files may use a shell: `screens/_shell-<name>.html` holds `{{content}}` and `{{title}}`;
  `data-nav="x"` items get `data-active` when the screen's `nav` is `x`.
The bundled example: `templates/board-sample/` (`ux_board.py render --sample`).

---

## §8 The UX board

`ux_board.py render` writes `ux/ux-board.html`, one self-contained page (inline CSS, a small
inline script, no network). Its views:
- **Overview**: summary, counts, the **business flow map** (stages left to right, setup tinted,
  each flow a card with its first screen, steps and needs, blocked needs in red), the **needs
  table** (main flow · need · made by · ready / blocked), the design sources with their roles.
- **Directions**: the key screen in each direction, chosen one marked.
- **Flow** (one per flow, in stage order): stage, persona, goal, sample data, done-when; the
  **needs first** panel linking to the flows that make them; the **storyboard**: one column per
  step (screen, user does, system shows, references) with its branches hanging below; previous /
  next flow.
- **Screen** (one per screen): state tabs, the source image beside the prototype ("compare"),
  purpose, notes, the flow steps that use it.
- **Screens** index by app, **Design system** (tokens with contrast pairs, type, spacing,
  radius, elevation, component gallery), **Checks** (errors, warnings, open CQs, review verdict).
Sketch boards say so on top and use a neutral palette.

`ux_board.py shots` renders the board and writes PNGs of every screen state and every board
view into `ux/shots/` with a local Chrome, Edge or Chromium (`BMAD_BROWSER` overrides the path).
It installs nothing; without a browser it prints the pages to capture by hand.
- Screen states: `S-05--cart.png`. Board views: `board--overview.png`, `board--flow-J-02.png`,
  `board--directions.png`, `board--system.png`, `board--checks.png`; a view taller than one
  screen comes as bands `board--flow-J-02--2.png`, `--3` … (at most 8).
- `shots/report.json` = `{hash, clipped, bands}`. `clipped` lists states whose content is taller
  than the viewport; `check` warns about them while the hash matches, and says "shots older than
  the board" once the board changed.

`ux_board.py capture <url> --name DS-2 [--size 1440x900]` saves a public web page as
`<output>/design-sources/DS-2.png` for a source or reference (http / https only; it asks first).
`render --out <path>` outside `ux/` embeds the images so the one file can be sent.

---

## §9 Review gate (checklist for readiness-auditor, domain `artifact`)

Inputs: `ux/board.json`, `ux/ux-board.html`, `ux/shots/`, `ux-research.md`, the sources (images,
Figma screenshots), DESIGN.md, EXPERIENCE.md, journeys.md / PRD. Attach `ux_board.py check` output.

Shots to Read, at least: `board--overview*` and every `board--flow-*` (all bands), one state of
every screen, every error / approval / empty state, `board--directions*` (Full), and every
binding screen beside its source image. The report lists the shot files read.

| # | Area | PASS when | FAIL when |
|---|---|---|---|
| G1 | Business fit | every must-have FR of the PRD appears on a step; steps follow the journeys and domain rules; the most important information of each step is the most visible | a must-have FR has no screen; a screen contradicts a domain rule or an accepted D-ID |
| G2 | Flow logic | stages in working order; every main flow's needs are made by an earlier flow, seed or outside; each main flow has its error branch; no dead end (every state has a way on or back) | a need nobody makes; a dead end; `check` exit 1 |
| G3 | Source fidelity | binding screens match their source (layout, hierarchy, states, copy) side by side; tokens come from the source | a binding screen visibly differs without a D-ID |
| G4 | Visual quality | one clear focal point per screen; aligned to a grid; consistent spacing; ≤ 2 type families; restrained colour; nothing clipped, overlapping or cramped in the shots | a shot shows clipping, overlap, unreadable text, or competing primary actions |
| G5 | Consistency | same pattern for the same job across screens; shared shells; same words for the same thing | two patterns for one job without a reason |
| G6 | States | every state the flows reach is drawn with real copy; empty and error say what to do next; a step where the user enters data shows editable fields (inputs, steppers), not plain text | a reached state is missing or says "TBD"; data entry drawn as static text |
| G7 | Accessibility | `check` has no contrast error; status never by colour alone; touch targets ≥ 44px on touch screens; focus visible on inputs | a contrast error; colour-only status |
| G8 | Presentation | the board reads in order (overview → flows → screens); names match EXPERIENCE.md and journeys.md; open CQs listed | the board and EXPERIENCE.md disagree on flows or screens |
| G9 | References used | `ux-research.md` has the sources with roles, 3–5 named references (with a URL or the source id) with take / avoid (unless `help.ux_references: off`), with a current UI the heuristic table, and §6 the shots the author read | no research at all behind a Full board; references with no name or link |
| G10 | Simplicity & customizability | main flows keep frequent actions directly reachable with one clear primary action, sensible defaults, and progressive disclosure for rare options; screens use modular kit blocks, shared shells, and semantic tokens (no unrequested end-user customization UI). On `binding` screens, G3 takes precedence and simplification ideas are logged as CQs | cluttered default screens, frequent actions buried behind extra clicks, unrequested settings/customization chrome outside FRs, or rigid/hardcoded styles that block token-level theming (except where mandated by a `binding` source under G3) |

Verdict: PASS = no FAIL and at most minor notes; CONCERNS = no FAIL, some majors with a fix;
FAIL = any FAIL row. CONCERNS the user accepts are recorded with `ux_board.py review --accept
"<their words>"`; unaccepted CONCERNS stay a `check` warning. Each finding names the screen / flow, the shot file and the fix. Sketch
boards skip G3 (unless binding sources exist) and the WCAG part of G7, and G4 is judged on
layout and hierarchy only.

---

## §10 Hand-off to stories

For each UI story, `story-author`:
- **Dev Notes**: `[Source: ux/board.json#S-05]` (+ `[Source: ux-research.md#DS-1 · Frame "…"]` for
  a binding source), the DESIGN.md tokens and the kit-to-project component mapping when
  `current-ui.md` exists; "build with the project's components; do not paste the prototype".
- **Acceptance Criteria**: "looks like screen S-05 (state cart) in the UX board: layout,
  hierarchy, states and copy", plus the behaviour from the journey step.
- **Testing**: a planned screenshot comparison of the built screen against
  `ux/shots/S-05--cart.png` (and the source image when binding), at the screen's viewport. The
  dev tool runs it.
- A screen `missing`, or a board whose review is not PASS / accepted CONCERNS or is stale →
  no UI story yet; tell the orchestrator.

---

# Appendix

> Defaults below apply only when no binding source or chosen direction says otherwise.

## Design Pattern Library

### Color System Patterns

**Monochromatic** — one hue at multiple lightness values. Simple, cohesive, easy to
keep WCAG-compliant. Best for utility-focused products.

**Complementary** — two hues opposite on the color wheel (e.g., blue + orange).
High visual impact. Use the secondary sparingly (CTAs, highlights). Contrast-check
every combination.

**Triadic / Split-Complementary** — three evenly-spaced hues. Rich; complex to
manage. Limit to illustration / data visualization, not UI chrome.

**Semantic color independence rule** — success/warning/error/info colors must convey
meaning through shape and label in addition to color (WCAG 1.4.1 — Use of Color).

### Typography Pattern Principles

- **Vertical rhythm** — all spacing is a multiple of the 8px base unit. Odd spacing
  values (e.g., 10px, 14px) break rhythm and indicate a token error.
- **Line-length** — body text: 60–80 characters. Headings: 40–60 characters. Enforce
  via `max-width` on the text container, not the element itself.
- **Heading hierarchy** — H1 is a page-level landmark; only one per page. H2 sections
  the page; H3 subsections an H2 block. Never skip levels (H1 → H3).
- **Font loading** — specify `font-display: swap` in the Dev Notes of any story that
  loads a web font.

### Spacing & Layout Patterns

**8px grid** — every margin, padding, gap, and size value must be divisible by 4 (half
step) or 8 (full step). Document exceptions in `decision-log.md`.

**Container nesting** — maximum two levels of horizontal padding (page container +
component padding). Deeper nesting collapses content on mobile.

**Sticky / fixed elements** — must not cover interactive content. Reserve a
`--height-header` token (e.g., 56px mobile / 64px desktop) and use it as
`scroll-margin-top` on all anchor targets.

### Animation & Motion Patterns

| Category | Duration | Easing | Notes |
|----------|----------|--------|-------|
| Micro (icon, badge) | 100–150ms | ease-out | Nearly instant |
| Element enter / exit | 150–250ms | ease-out / ease-in | Fade, slide, scale |
| Page transition | 200–300ms | ease-in-out | Fade preferred |
| Loader / spinner | 800ms loop | linear | Must respect `prefers-reduced-motion` |
| Complex sequence | 300–500ms | custom cubic-bezier | Avoid for core flows |

`prefers-reduced-motion: reduce` behavior:
- Disable all decorative animations.
- Keep meaningful transitions (modal open) as instant visibility change.
- Spinners: show static version; do not spin.

---

## Full Breakpoint Reference

| Name | Min-width | Max-width | Columns | Container max | Padding |
|------|-----------|-----------|---------|---------------|---------|
| Mobile | 320px | 767px | 1 | 100% | 16px |
| Tablet | 768px | 1023px | 2 | 100% | 24px |
| Desktop | 1024px | 1439px | 3–4 | 1200px | 32px |
| Desktop XL | 1440px | — | 4–6 | 1440px | 32px |

### Touch vs. Pointer targets

| Breakpoint | Input type | Min target size | Min spacing |
|------------|------------|-----------------|-------------|
| Mobile | Touch | 44×44px | 8px |
| Tablet | Touch + mouse | 44×44px | 8px |
| Desktop | Mouse | 40×40px | 4px |

### Typography scale (per breakpoint)

See `responsive-breakpoints.sh` for the machine-readable version.
Run: `bash "${CLAUDE_PLUGIN_ROOT}/skills/ux/scripts/responsive-breakpoints.sh"`

| Role | 320px | 768px | 1024px | 1440px |
|------|-------|-------|--------|--------|
| H1 | 28px | 36px | 48px | 56px |
| H2 | 24px | 28px | 36px | 40px |
| H3 | 20px | 22px | 24px | 28px |
| H4 | 18px | 18px | 20px | 22px |
| Body | 16px | 16px | 18px | 18px |
| Small | 14px | 14px | 16px | 16px |

---

## Component State Matrix

Every interactive component must have every state below defined in DESIGN.md.
Mark N/A only when a state is genuinely impossible for that component.

| Component | Default | Hover | Focus | Active | Disabled | Loading | Error | Success | Empty |
|-----------|---------|-------|-------|--------|----------|---------|-------|---------|-------|
| Button (primary) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | — | — | — |
| Button (secondary) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | — | — | — |
| Button (destructive) | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | — | — | — |
| Text input | ✓ | — | ✓ | — | ✓ | — | ✓ | ✓ | — |
| Select | ✓ | ✓ | ✓ | ✓ | ✓ | — | ✓ | — | — |
| Checkbox | ✓ | ✓ | ✓ | ✓ | ✓ | — | ✓ | — | — |
| Radio | ✓ | ✓ | ✓ | ✓ | ✓ | — | ✓ | — | — |
| Card | ✓ | ✓ | ✓ | — | — | ✓ | ✓ | — | — |
| Modal / dialog | ✓ (open) | — | ✓ | — | — | ✓ | ✓ | ✓ | — |
| Nav item | ✓ | ✓ | ✓ | ✓ (current) | — | — | — | — | — |
| Toast / banner | ✓ | — | ✓ | — | — | — | ✓ | ✓ | — |
| Data table | ✓ | ✓ (row) | ✓ | — | — | ✓ | ✓ | — | ✓ |
| List view | ✓ | ✓ | ✓ | — | — | ✓ | ✓ | — | ✓ |

### Accessibility annotations per component

| Component | Required ARIA | Focus behavior | Screen reader note |
|-----------|---------------|----------------|-------------------|
| Button | `aria-disabled`, `aria-busy` (loading) | Receives focus; Enter/Space activates | Announce state changes |
| Text input | `aria-describedby` (error/helper), `aria-invalid` | Tab in; Enter submits form | Error announced via `role="alert"` |
| Select | `aria-expanded`, `aria-controls` (listbox) | Tab in; arrow keys navigate options | Selected option announced |
| Modal | `role="dialog"`, `aria-modal`, `aria-labelledby` | Focus moves to modal on open; trapped | Dismiss with Escape |
| Nav | `aria-label="Main navigation"`, `aria-current="page"` | Tab through items; Enter activates | Current page announced |
| Toast | `role="alert"` (error) or `role="status"` (info) | Non-focusable; auto-dismiss | Announced immediately |
| Loading | `aria-live="polite"`, `aria-label="Loading..."` | Non-focusable | Announced when content loads |
| Empty state | — | CTA button receives focus | CTA must describe the action |

---

## WCAG 2.1 AA Quick Reference

Full interactive checklist:
```bash
bash "${CLAUDE_PLUGIN_ROOT}/skills/ux/scripts/wcag-checklist.sh"
```

Color pair verification:
```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/ux/scripts/contrast-check.py" #foreground #background
```

### Key thresholds

| Criterion | Threshold | Notes |
|-----------|-----------|-------|
| Normal text contrast (1.4.3) | ≥ 4.5:1 | Text < 18px (or bold < 14px) |
| Large text contrast (1.4.3) | ≥ 3:1 | Text ≥ 18px (or bold ≥ 14px) |
| UI component contrast (1.4.11) | ≥ 3:1 | Borders, icons, focus rings |
| Touch target size (2.5.5 advisory) | ≥ 44×44px | Mobile and tablet |
| Reflow (1.4.10) | No H-scroll at 320px | Must plan for this explicitly |
| Text resize (1.4.4) | 200% without loss | Avoid fixed heights on text containers |
| Focus visible (2.4.7) | 2px solid outline minimum | Never `outline: none` unresolved |

### Common planning failures to avoid

- Specifying a color pair without verifying contrast — always run `contrast-check.py`.
- Specifying hover-only interactions (not keyboard-reachable).
- Designing empty states or error states as "TBD" — they must be fully specified in
  EXPERIENCE.md before stories are created.
- Missing focus-trap spec on modals.
- Animations without a `prefers-reduced-motion` fallback.

---

## Decisions

Every UX decision (direction chosen, go / no-go, board approved, a new token or component, a
change to an existing screen) is a D-ID: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/update-status.sh" decision`
(strategic = the user decides, full record; tactical = one line). Cite it in the board
(`decision`, step `refs`) and in DESIGN.md / EXPERIENCE.md. See
`${CLAUDE_PLUGIN_ROOT}/resources/decision-traceability.md`.

*Part of the BMAD Planning & Orchestrator plugin. Extended reference for the `bmad:ux` skill.*
