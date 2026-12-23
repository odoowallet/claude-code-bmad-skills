---
name: bmad-bpm
description: "Business Process Mapping (read-only). Scans code & docs to draw BPMN 2.0 swimlanes (.bpmn + offline SVG viewer), D2 state/sequence diagrams (with Mermaid fallback), and BA-vs-code compare overlays, citing `[Source: file:line]`. Plans only — never edits or runs app code. Use when the user says \"map the business processes\", \"draw the business flow\", \"vẽ lại quy trình nghiệp vụ\", \"quét code vẽ flow\", \"sơ đồ nghiệp vụ\", \"BPM\", \"process map\", \"BPMN\", \"vẽ BPMN\", \"chuyển sang BPMN\", \"xuất file .bpmn\", \"D2\", \"vẽ bằng D2\", \"chuyển sang D2\", \"state diagram\", \"vòng đời đơn hàng\", \"sequence diagram tích hợp\", \"how does checkout actually work\", \"as-is / to-be process\", \"/bpm\", \"map from this document\", \"import the flow doc\", \"vẽ từ tài liệu phân tích\", \"đưa tài liệu luồng nghiệp vụ vào\", \"BA compare\", \"đối chiếu tài liệu BA\". Intents: Create, From doc, Update, Validate, To-be, BA compare."
---

> **Antigravity:** this skill's own files (REFERENCE.md, scripts/, templates/, examples) are in `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/`; a relative path below means that folder.

# BMAD BPM — Business Process Maps from Code

The code is the truth about how the business runs today; the docs are what people
believe. This skill draws what the code does, explains it so a non-developer can follow
it, and shows where it differs from the plan.

**Persona flavor:** Mary (Business Analyst) explains each step and rule; Winston
(Architect) checks the system boundaries and integrations.

## Scope Law (read first)

Planning only. Read code with Read / Grep / Glob and the read-only discovery script.
Never run, build, test, or edit code. Never "fix" a gap you find — record it (CQ, claim,
or a to-be proposal). Output goes only to `{outputFolder}/business-processes/`, `{outputFolder}/ba-compare/`, `{outputFolder}/map.html`, part files under
`{outputFolder}/.local/bpm-parts/`, the BP column of `flow-catalog.md` when `bmad-setup-map` ran,
and (in From doc) an unchanged copy of the source under `{outputFolder}/sources/`. Broken or
unfinished code is marked and skipped, never fixed:
[reading-broken-code.md](${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/reading-broken-code.md).

## Inputs

| Source | Why |
|---|---|
| Codebase (read-only) | The as-is truth: entry points, rules, states, calls |
| `project-documentation.md` | Stack, modules, flows already found (run `bmad-document-project` first on large brownfield code) |
| `prd.md` / `tech-spec.md`, `sdd-map.md` + SDD specs | What the process is supposed to be (to compare) |
| `architecture.md`, `ux/EXPERIENCE.md` | System boundaries, user journeys |
| `decision-log.md`, `cq-log.md` | Decisions and open questions already recorded |

## Outputs

```
{outputFolder}/business-processes/
  index.md                     ← process landscape, process × module × FR matrix, glossary
  BP-NNN-<slug>.md             ← one business process (steps table + rules + exceptions + BPMN model)
  BP-NNN-<slug>.bpmn           ← BPMN 2.0 XML generated from the model (never edited by hand)
  bpmn-viewer.html             ← every diagram in one browser page: BPMN drawn as swimlanes, offline
                                 (click a step for its explanation), D2 lifecycles / integrations / landscape
  LC-NNN-<entity>.md           ← one entity lifecycle (D2 state diagram + Mermaid fallback + transitions table)
  INT-NNN-<slug>.md            ← one integration (D2 sequence diagram + Mermaid fallback + messages table)
```
Templates: `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/templates/`. Write in
`languages.document_output` from `config.yaml`. Diagram rules (BPMN model, element
choice, D2 + Mermaid for LC / INT, numbering, size limits): [REFERENCE.md](REFERENCE.md).

**Why BPMN for processes:** developers and BAs open the same `.bpmn` in standard tools
(Camunda Modeler, the VS Code "BPMN Editor" extension, demo.bpmn.io) or in
`bpmn-viewer.html` (drawn by the page itself, no internet; long labels wrap and boxes grow to fit,
so text never overlaps; `bpm_check.py` reports any overlap); each element carries its plain-language explanation, rule and source
as BPMN documentation. Lifecycles, integrations and the landscape are drawn in **D2**
(BPMN has no state machine; sequence diagrams show message order better; D2 lays them out
more cleanly than Mermaid), each followed by a **Mermaid fallback** with the same states /
numbers, because GitHub and a page opened from `file://` show only Mermaid. The viewer
renders D2 (D2.js, WebAssembly) when served over http: `bpmn_build.py --serve` or VS Code
"Live Preview"; opened as a file it shows the Mermaid version with a note.

## Create

Use TodoWrite with these steps.

1. **Discover entry points.**
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/scripts/bpm-discover.sh" [src-dir]` lists
   candidate routes, jobs/crons, event consumers/producers, status enums / state fields,
   workflow / saga definitions, and outbound HTTP / SDK clients (read-only grep).
2. **Agree the process list with the user.** Group entry points into business processes
   (e.g. "Place order", "Approve order", "Refund"), entities with a lifecycle (Order,
   Invoice), and integrations (Payment gateway, ERP). Propose IDs and names; the user
   trims or renames. A `flow-catalog.md` (`bmad-setup-map`) exists: start from its flows and
   keep their names (no second naming round), take lanes from its L3 roles in
   `system-setup.md`, cite the L5 setting behind a gateway, and write each BP id into the
   catalog's BP column. No catalog yet: name the processes here; a later `bmad-setup-map`
   keeps these names. Big codebase → fan out one read-only subagent per module/process,
   each with a reading budget, writing its steps table with citations to
   `{outputFolder}/.local/bpm-parts/<process>.md` at once (a lost session loses one process).
3. **Trace each process** from its trigger to every end state: actors (lanes), numbered
   steps, decisions with their **business rule** (thresholds, roles, time limits), data
   read/written, state changes, external calls, exception paths (failure, cancel,
   timeout, retry, compensation), SLAs / timers. Cite every step `[Source: path:line]`;
   anything not visible in code or docs is `[Inference]`. A step whose code is unfinished,
   missing or impossible to follow (dynamic dispatch: see the guide's §4) is drawn as the business
   would do it with `[Broken: … · path:line]` in Source; the map's Status becomes
   `as-is (partial)` and what looked wrong goes under `## Code findings`. Never stop on one
   process: move to the next. For a `critical` process, ask once about steps done outside the
   app and draw them in an "Outside the system" lane.
4. **Draw** with the templates. BP: write the **BPMN model** (JSON at the end of the BP
   file: lanes = actors, participants = external systems, typed tasks, gateways with
   labeled branches, boundary events for exceptions / timeouts, message flows), then
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/scripts/bpmn_build.py"`
   writes the `.bpmn` (with layout) and `bpmn-viewer.html` (BPMN + every D2 block). LC: a
   ```` ```d2 ```` state diagram (every state, transition `T#`, guard, and who/what triggers
   it), then the `stateDiagram-v2` fallback. INT: a D2 `sequence_diagram` with numbered
   messages (sync vs async, retries, idempotency, error replies), then the `sequenceDiagram`
   fallback with `autonumber`. Numbers in diagrams match the rows of the tables; D2 and
   Mermaid carry the same numbers.
5. **Explain.** Under each diagram: the steps / transitions / messages table with a
   plain-language explanation per row, a **Business rules** list (BR-NN, each cited),
   **Exceptions**, and **Open points**.
6. **Compare** with PRD / SDD / UX (if present): a **Gap table** — as documented vs as
   built — per process.
7. **Route what you found:**
   - Contradiction or unclear rule → `bmad-cq` Raise (then Auto-decide per `cq.preflight`).
   - Load-bearing fact the plan will rely on → `## Claims` row, `checked` at the current
     commit with the file(s) (`resources/claims-table.md`).
   - Rule missing from the PRD → propose an FR (do not edit the PRD without the user).
   - Sensitive data / trust boundary crossed → note for `bmad-threat-model`.
   - Code findings (suspected defects) → shown to the user at the end; `bmad-investigate`
     only for the ones the user picks. Update re-traces `partial` maps first.
   - Decision taken while mapping (scope, naming) → D-ID.
8. **Index.** Fill `index.md`: landscape diagram (processes and how they hand off), the
   process × module × FR matrix, and a glossary of business terms used in the maps.
9. **Check:** `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/scripts/bpm_check.py"`
   (BPMN model sound, numbering, sources, D2 + Mermaid blocks in step, cited files exist,
   `.bpmn` not stale), then Validate. Tell the user how to open the result:
   `bpmn_build.py --serve` (prints a localhost link; D2 renders) or `bpmn-viewer.html` in a
   browser (D2 falls back to Mermaid), or a `.bpmn` in Camunda Modeler / VS Code "BPMN Editor".
10. **Project map.** `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/project_map.py"`
    writes `{outputFolder}/map.html`: one page linking phases, flows, journeys, maps, setup items
    ([REFERENCE.md §8](REFERENCE.md)). Run it again after Update. Tell the user the path.

**Existing Mermaid-only LC / INT maps** (made before D2): on "chuyển sang D2" / "convert to
D2", write the D2 block from each Mermaid block (same state IDs, same `T#` / message
numbers), keep the Mermaid block below it as the fallback, rebuild, check.

**Existing Mermaid BP maps** (made before BPMN): on "chuyển sang BPMN" / "convert to
BPMN", read each BP flowchart and write the BPMN model from it (lanes → lanes, external
lanes → participants, diamonds → gateways, dashed exception edges → boundary events),
keep the step numbers, remove the Mermaid block, build, check.

## From doc (a flow analysis written outside BMAD)

A BA, the client or another tool already analysed the flows: an HTML page with lanes and
rules, Markdown per flow, a JSON data file, an SOP, a spreadsheet. Turn it into BP / LC maps
so `bmad-journeys`, the PRD and stories read one set of maps. The document is the source;
the code (if any) is only compared with it. Mapping rules: [REFERENCE.md §7](REFERENCE.md).

1. **Locate the source.** Prefer the data behind a page (the `.md` per flow, the `.json`)
   over the rendered HTML. A source outside the project: with the user's OK, copy it
   unchanged into `{outputFolder}/sources/<slug>/` and write `SOURCE.md` there (where it came
   from, who wrote it, version / date). Never edit, reformat or "fix" the source.
2. **Inventory** and show it: flows, roles, steps per flow, rules, the document's own open
   points ("not stated yet", "?", "TBD"), waits on other flows, timing (time of day, shifts).
   Agree the process list with the user: usually one BP per flow; a flow over ~25 steps
   splits into sub-processes. Keep the document's numbering in the BP name or a column.
3. **Draw each BP** (Create step 4) with `Status: as-documented`:
   - lanes = the document's roles, external systems = participants;
   - each step keeps the document's wording in the explanation, and every rule becomes a
     BR-NN that quotes the document's own reference (handbook section, SOP line, meeting
     note) **verbatim**;
   - Source cell: `{outputFolder}/sources/<slug>/<file>#<anchor>`, plus the original reference;
   - a wait on another flow → message flow / call to that BP; "done when" → end events.
4. **Open points become CQs.** Every "not stated yet" item in the document → `bmad-cq` Raise
   (with its source), listed under **Open points**. Never fill one with a guess.
5. **Compare with the code** when code exists (read-only, Create step 3): a Gap table "as
   documented vs as built". A contradiction is a CQ, never a silent pick. No code yet → say
   so in the header; the maps are the target.
6. **Index** (Create step 8): the landscape follows the document's order (e.g. the hours of
   a working day) and lists the source documents. Then build, `bpm_check.py`, Validate.

**Next:** `bmad-journeys` reads `business-processes/` and turns the main flows into 3–7
journeys with concrete data. Flows the document marks as groundwork (master data, opening a
period, granting access, receiving stock) are the makers of the journeys' Needs: they become
setup journeys. Keep their BRs, so the setup steps carry the same rules.

## BA compare (BA documents vs the code)

The BA wrote requirements in markdown, often in another repo. Show where the code differs, on the
BA text itself, without touching it. The BA files are a cited source: never edit, reformat or
"fix" them. Output: `{outputFolder}/ba-compare/ba-notes.json` + `index.html`.

1. Ask where the BA folder is (`ba_root`); list its files; agree the scope (a folder, a module).
2. Read BA text, then the code for it. Money, compliance and permissions first (severity high);
   wording-only differences go in ONE low note per section.
3. One note per difference: an exact **quote** from the BA text (never line numbers), the file,
   `kind`, `severity`, code `file:line`, what the code does. Why it differs: `git log -S` /
   `git blame` on the code, then commits, stories, D-IDs, CQs, comments. Found → `why.evidence`.
   Not found → `why.none`, shown as "no recorded reason found". Never invent a reason.
   Never decide who is right: raise a `bmad-cq` per important difference and put its id in `cq`.
4. Write the notes, then
   `bash "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/skills/bpm/scripts/ba_overlay.py"`.
   Quotes no longer found are listed as "quote moved or changed": re-read, fix the quote.
   Then run `project_map.py` so the map shows the note counts per flow.

Note fields, schema example and the severity / kind rules: [REFERENCE.md §9](REFERENCE.md).

## Update

Re-run discovery on changed paths (`git diff --name-only <last-mapped-commit>` — the
commit is recorded in each map's header), re-trace affected maps only, bump their
version line, keep IDs stable. `as-documented` maps: a new version of the source document →
copy it into `sources/<slug>/`, diff it with the old copy, re-trace the flows it changed. Edit BP models, then re-run `bpmn_build.py`. `scripts/claims-lint.sh <map> --decay` shows which
checked facts went stale.

## To-be

For new work: draw the target process from PRD / UX / architecture with the same
templates and `Status: to-be`, mark new or changed steps **[NEW]** / **[CHANGED]** (in
the BPMN model: a name prefix, e.g. `"[NEW] Send OTP"`), and
link the as-is map. Each new or changed step should trace to an FR and later to a story.

## Validate runs on a stronger model

The planning session runs on sonnet. **Validate** (and any "review / check this
artifact" request) is delegated to the `readiness-auditor` subagent, which runs on opus
in its own context: spawn it with domain `artifact`, the artifact path(s), this skill's
`SKILL.md` (and `REFERENCE.md` if it holds the checklist) as the checklist source, and a
report path `{outputFolder}/audit/validate-<artifact>-<date>.md`. Present its verdict and
findings; apply fixes only after the user agrees. Do not validate inline on the session
model. Before each audit run `audit_round.py` and follow `${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/validate-loop.md`: at most `audit.max_rounds` audits (default 3), re-checks only the open items, and only-CONCERNS or a repeated finding goes to the user.

## Existing projects (brownfield)

If `brownfield.enabled` is `true` in `config.yaml`, read and follow
`${CLAUDE_PLUGIN_ROOT:-$HOME/.gemini/config/plugins/bmad}/resources/brownfield-guide.md`. Maps describe the legacy zone as it
is; they never propose changing it except as a to-be map tied to a decided CQ.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). Extension of the analysis phase (Mary, Business Analyst; builds on `bmad-document-project`). All methodology credit belongs to the BMAD Code Organization.
