# bmad-journeys — Reference

## 1. Needs: what must be true before a journey can run

A journey only works when the world is already in a certain shape. Selling needs something to
sell, a seller allowed to sell there, a price that is valid today. Lending needs a product, an
approver with a limit, a funded account. A clinic visit needs a doctor's schedule, an open slot,
a registered patient. The domain changes; the shape of the question does not. Needs are
**derived**, never copied from a list: read what each step's code (or document) checks, then
find what makes each of those things true.

### Five kinds (every domain has them)

| Kind | What it covers | Code signals (`prereq-discover.sh`) |
|---|---|---|
| `people` | who may do the step, where, with what limit; who approves | role / permission / policy checks, scope ids (tenant, branch, org, owner), 403 |
| `records` | reference and master data the step reads | not-found errors, lookups that throw, foreign keys / relations |
| `state` | what must already have happened (open, approved, active, funded, in stock) | status comparisons, invalid-state / conflict / 409 / 422 errors |
| `outside` | config, feature flags, outside systems and their test accounts | env / config reads, flags, HTTP / SDK clients, webhooks |
| `time` | dates and windows (valid until, cut-off, period open, business day) | expiry / validity fields, cut-offs, `now()` comparisons |

The kinds are prompts so nothing is missed. They never add a need the code or the document
does not show.

### Finding needs

| Source | How |
|---|---|
| Code exists | For each step, find the handler behind its screen (route → handler → service). Run `prereq-discover.sh <handler files>`, read each hit, keep the guards that can stop this step. One need per guard: what must be true, in plain words, with `[Source: path:line]`. |
| Only documents | BP maps (`as-documented` / `to-be`), PRD rules, the source document: "only when…", "requires…", "after… is approved". Cite the document. |
| Neither answers | A CQ. Do not ask the user what the code or a document can answer. |

Merge needs that several journeys share; keep one row per need per journey (the check needs it).

### Finding the maker of each need

`prereq-discover.sh --creates <Name>` (Name = the record or state behind the need: `Shift`,
`PriceList`, `LoanProduct`) lists the screens / routes, writes, seeds and events that create it.

| What makes it | Made by | Becomes |
|---|---|---|
| A person on a screen, as part of the business (grant a role, approve a price, receive stock, open a period) | `J-00 step N` | a step of a setup journey: it has an E2E and a tour like any journey |
| A seed, fixture, migration or import, no person involved | `seed` | the Demo data line; `evidence.seed` must create it |
| Another main journey (a refund needs a sale) | `J-NN` | a dependency; the tour runs J-NN first |
| An outside system | `outside: <system> sandbox` or `outside: stub` | a test account / stub to arrange; none known → CQ |
| Nothing found | `CQ-NNN` | an open question; the journey is not ready |

### Makers from the setup map (`bmad-setup-map`)

`system-setup.md` writes makers in its own grammar. Translate them; never copy them as they are
(`journeys_check.py` warns on a maker outside the journeys grammar).

| Setup map Made by | Need's Made by |
|---|---|
| `screen: app:/route` (also `· runtime`) | `J-00 step N` (the setup step on that screen) |
| `screen: … · seed (x)` | `J-00 step N · seed` |
| `seed (x)`, `migration`, `cli: <data command>` | `seed` (the command goes on the Demo data line / `evidence.seed`) |
| `env: NAME`, `cli: <start / ops command>` | `outside: environment (NAME)` |
| `outside: <system>` | `outside: <system> sandbox` or `outside: stub` |
| `runtime` (no screen) | `outside: set in the app's database` when the value is known, else the row's CQ |
| `CQ-NNN` | `CQ-NNN` |
| any maker (this row wins over all the others, `env:` included), when the item is a secret (password, token, key…) | `outside: set by <who> (secret)`: never a `J-00` step, the tour cannot type it |

A person-made need is a setup step even when a seed could fake it: the people who will run the
product must see how it is set up. Add `seed` beside it (`J-00 step 3 · seed`) when the seed
also creates it, so tours can skip ahead.

### Setup journeys

- Written like any journey (`Kind: setup`), one persona per step allowed (the admin creates a
  person, the owner approves the grant). Steps in the order the needs allow: a need's maker
  comes before the step that needs it.
- One setup journey per independent chain is fine: `J-00` for configuration, the next free
  number for another (`J-08` opening a period). Never a letter suffix: `J-00b` reads as branch b
  of J-00. They do not count toward the 3–7 main journeys.
- Each setup step names the main journeys it unlocks in its "The app shows" column only when
  that helps the reader; the Needs tables carry the real links.
- Priority: the highest priority of the journeys that need it.

### Needs table format (per journey, under the Data line)

```
**Needs:**

| Need | Kind | Made by | Source |
|---|---|---|---|
| Cashier "Lan" may sell at branch "Central" | people | J-00 step 3 | `[Source: src/sales/guard.ts:40]` |
| Sale price for "Ring 18K" valid today | time | J-00 step 5 · seed | `[Source: src/pricing/quote.ts:88]` |
| Payment gateway test account | outside | outside: gateway sandbox | `[Source: src/pay/client.ts:12]` |
```

`journeys_check.py` checks: every need has a maker; a `J-…` maker exists (and its step); no
cycle between journeys; a `seed` maker has a seed (`evidence.seed` or a Demo data command);
a critical journey with an unmade need → FAIL, any other gap → CONCERNS.

## 2. Personas

One row per person, with **Scope**: where they act and what they may do (branch, tenant,
department, limit, approver of what). A person who never logs in (a walk-in customer, a
patient at the desk, a shipper) gets a row with `—` as the account. One person in several roles
is one row with all the roles: a check "nobody approves their own request" needs it.

## 3. Fan-out and merge (large projects)

| Problem without it | Rule |
|---|---|
| Each subagent invents its own people ("the manager" gets three names) | Personas, demo location and the main-journey titles are written in `journeys.md` first and copied into every brief |
| Makers come back in free text | The brief's maker grammar: `SETUP: what · who · app:/route [· also seed: x]`, `J:<title> [(step N)]`, `seed: x`, `outside: x`, `CQ: question` |
| Setup steps duplicated across parts | Each part lists its `### Setup makers`; the coordinator writes the setup journey(s) once, one step per screen, before merging |
| Hand mapping of makers to step numbers | `journeys_assemble.py` matches a SETUP maker's route with the Screen of a setup step (longest path prefix, same app), titles with ids, and lists the rest as unresolved; `--map` settles the few left |

Guards beyond the step's own files:
- a handler that calls another service: follow the call and run `prereq-discover.sh` there;
- permissions stored as data (migrations, seeds, policy files): `prereq-discover.sh --grants
  <permission>` shows which roles hold it and what grants it, so the need names the role.

> ---
> Part of the **BMAD Planning & Orchestrator** plugin — a Claude Code harness for the **BMAD Method** by the **BMAD Code Organization** (https://github.com/bmad-code-org/BMAD-METHOD). All methodology credit belongs to the BMAD Code Organization.

## 4. Guide fields: Say, Repeat, Pronunciation

`/dev-runner-tour --guide` turns the journeys into a user guide (one page per step, a clip, a voice
line, the data to enter). Three optional fields feed it; `journeys_check.py` reads them too.

- **Say** (5th column of the step table): the voice-over of the step, approved with the journeys.
  One or two sentences, ≤ ~25 words: what the person does and what it is for. No markdown, no
  codes the voice cannot read. Missing → the guide reads a draft made from the step and marks it.
- **Repeat step N** (right under the step table): the step is filmed once with the journey's data;
  the table lists the other records a person enters the same way.

  ```markdown
  **Repeat step 2:** the other staff, same screen, same approval
  | # | Person | Role | Unit |
  |---|---|---|---|
  | 1 | Maya | Advisor | Central |
  | 2 | Karim | Cashier | Central |
  ```
- **`## Pronunciation`** (once, after the journeys): `| Text | Say as |` rows applied before the voice
  reads a line: `| MLRO | em-eo-rô |`, `| AED | đi-ram |`.

Checks (`journeys_check.py`, concerns): a step naming 3+ personas or over ~220 characters (split it
or use a Repeat table); a step whose text leans on the seed ("empty because seeded"). Info: steps
without Say.

