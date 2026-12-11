# Reading code that is broken, unfinished or hard to follow

Shared rules for the skills that rebuild the business from existing code, read-only:
`bmad:setup-map`, `bmad:bpm`, `bmad:journeys` (From code). Code does not have to compile to be
read, so broken code never crashes these skills; it makes the reader **guess** or **get lost**.
These rules stop both.

## 1. Never fix, never stop

When a step cannot be traced, or the code looks wrong, write what you found and move on to the
next step or flow. Never edit the code, never "assume it works", never stall on one flow.

| What you see | Write | Then |
|---|---|---|
| A handler that is `TODO`, `NotImplemented`, empty, or throws on purpose | the step with `[Broken: unfinished · path:line]` | next step |
| A route / menu that points at code that no longer exists | `[Broken: target missing · path:line]` | next step |
| A state no transition reaches, a guard that can never pass, a check that is missing (a permission nobody tests) | the step as the code does it + a **Code findings** row | next step |
| The trace breaks: dynamic dispatch, events, inheritance you cannot follow (§4) | `[Broken: trace lost at <symbol> · path:line]` | next step |
| The reading budget (§3) runs out | `[Broken: not traced — budget]` on the remaining steps | next flow |

A flow, map or journey with any `[Broken: …]` step adds **`(partial)`** to its Status
(`as-is (partial)` in a BP map, `as-built (partial)` in journeys.md, the setup map and the catalog).
Partial work is kept, shown to the user, and re-scanned first by Update. `bpm_check.py`,
`journeys_check.py` and `setup_check.py` accept `[Broken: …]` as a source, count the markers, and
ask for the `(partial)` Status and a `## Code findings` section.

## 2. Code findings (record, never fix)

Each output that holds `[Broken: …]` markers, or that saw something that looks wrong, gets a
`## Code findings` section:

| # | What looks wrong | Where | Confidence | Effect on the flow |
|---|---|---|---|---|
| 1 | Refund never reaches "closed": no code sets it | `src/refund/service.ts:88` | high · medium · low | the refund flow has no end |

Findings are **suspicions from reading**, not proven bugs. They are shown to the user at the end.
The user may pick some for `bmad:investigate` (a case file and a fix story); nothing is fixed
here, and a tour on the running app is the way to confirm one.

## 3. Reading budget and checkpoints

Agents fail on big code by reading too much, not by thinking badly: the context fills up and the
reader starts to loop or invent functions. So:

- **One flow (or one module) per pass.** On more than ~3 flows, one read-only subagent per flow,
  spawned in one message.
- **Budget:** about 40 files or 3,000 lines read for one flow. Read the hits a discovery script
  points at, with offset / limit; never a whole large file. Budget spent → stop that flow with
  `[Broken: not traced — budget]` and say where the trace stopped.
- **Checkpoint:** each pass writes its part file at once, so a lost session loses one flow, not
  the whole map: `.local/setup-parts/<module>.md` (setup-map, budget per module),
  `.local/bpm-parts/<process>.md` (bpm), `.local/journeys-parts/<part>.md` (journeys), all under
  `{outputFolder}`. The coordinator merges the parts, with their Code findings.
- **Resume:** Update (or a re-run) reads the parts and the Status lines, and re-scans only the
  flows marked `partial`.

## 4. When the trace breaks: where to look

| Stack | The call goes through | Look in |
|---|---|---|
| Odoo | `_inherit` / `_inherits`, overridden methods calling `super()`, `@api.onchange` / `@api.depends`, server actions, automated actions, XML views and menus | every module that `_inherit`s the model; `views/*.xml`, `data/*.xml`, `security/ir.model.access.csv` |
| Django | signals (`post_save`…), admin actions, middleware, `urls.py` include chains, Celery tasks | `signals.py`, `apps.py ready()`, `admin.py`, `tasks.py` |
| Spring | `@EventListener`, AOP aspects, `@Transactional` proxies, Spring Security config | `*Listener`, `*Aspect`, `SecurityConfig` |
| Laravel | events / listeners, observers, policies, jobs, route model binding | `EventServiceProvider`, `Observers/`, `Policies/`, `routes/*.php` |
| NestJS / Node | DI providers, guards, interceptors, event emitters, message patterns | `*.module.ts` providers, `@UseGuards`, `@OnEvent`, `@MessagePattern` |
| Rails | callbacks (`before_save`…), concerns, ActiveJob, Pundit / CanCan | models' callbacks, `app/models/concerns`, `app/policies`, `ability.rb` |
| Front end | the store / action that calls the API, not the component | store modules, API client, route guards |

Still lost → `[Broken: trace lost at …]` and move on (§1).

## 5. Steps outside the system

Code never shows what people do outside the app: a paper approval, a phone call, a check in a
spreadsheet. Ask once per `critical` flow, in the first skill that draws it: "is there a step
done outside the app here?" `bmad:bpm` draws the answer as an "Outside the system" lane;
`bmad:journeys` reuses that lane (a step with Screen `—`) and asks only when there is no BP map.
Mark it `[Source: user, <date>]`.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). All methodology credit belongs to the BMAD Code Organization.
