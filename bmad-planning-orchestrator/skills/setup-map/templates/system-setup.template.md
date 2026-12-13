# System setup — {{PROJECT_NAME}}

**Status:** as-built (from code at commit {{COMMIT_SHA}}) <!-- add (partial) while [Broken: …] rows remain -->
**Sources:** {{SOURCES}} <!-- code only · code + SDD (<path>) · code + documents (<paths>) -->

What must exist before anyone can use the app, in the order it must be done. Each item says
where it is set, who sets it, and which flows it changes. Secrets are never written here: only
their names.

## How it starts (L0)

- **UI language:** {{UI_LANGUAGES_AND_SWITCH}} <!-- e.g. vi / en — switcher in top-right user menu, stored in localStorage `locale` [Source: path:line] -->
- **Bootstrap:** `{{BOOTSTRAP_COMMAND}}` <!-- command that initializes only what has no screen (migrations, first admin) on an empty DB; never the full demo seed -->

| App | Start command | URL / port | Services it needs | Source |
|---|---|---|---|---|
| {{APP}} | `{{START_COMMAND}}` | {{URL}} | {{SERVICES}} | `[Source: {{path:line}}]` |

**Environment variables** (names only):

| Name | What it is for | Required | Source |
|---|---|---|---|
| {{ENV_NAME}} | {{PURPOSE}} | yes | `[Source: {{path:line}}]` |

## Setup items

<!-- One row per thing that must be set. Made by: screen: app:/route [· J-00 step N] · seed (<cmd or file>)
     · env: NAME · cli: <command> · migration · outside: <system> · runtime (only in the database: not a
     secret → the user gives the value, or a CQ when nobody knows it; a secret → "secret, set by <who>") · CQ-NNN. After: the S-ids that must be done first. Affects flows: F-ids from flow-catalog.md,
     "all", or —. Secret-looking names (password, token, key, secret, DSN…): Default is "secret, set by
     <who>", never a value; URLs without user / password / key. Code that could not be traced or looks
     wrong: [Broken: … · path:line] in Source and a row in Code findings. -->

| ID | Layer | What must be set | Required | Default | Made by | After | Affects flows | Source |
|---|---|---|---|---|---|---|---|---|
| S-01 | L1 bootstrap | {{FIRST_ADMIN}} | yes | — | {{MAKER}} | — | all | `[Source: {{path:line}}]` |
| S-02 | L2 organization | {{ORG_ITEM}} | yes | — | {{MAKER}} | S-01 | {{F-IDS}} | `[Source: {{path:line}}]` |

## Roles and permissions (L3)

<!-- One row per role; one column per permission group (module). ✓ = holds it; scope = limited (own
     branch, up to an amount). Big matrices: group by module here, the full list in an appendix. -->

| Role | {{MODULE_1}} | {{MODULE_2}} | Scope | Granted by | Source |
|---|---|---|---|---|---|
| {{ROLE}} | ✓ | — | {{SCOPE}} | {{S-ID or seed}} | `[Source: {{path:line}}]` |

## Settings that change a flow (L5)

| Setting | Values | Default | What changes | Flows | Source |
|---|---|---|---|---|---|
| {{SETTING}} | {{VALUES}} | {{DEFAULT}} | {{EFFECT}} <!-- e.g. "on: orders over 50,000,000 wait for a manager" --> | {{F-IDS}} | `[Source: {{path:line}}]` |

## Setup order

<!-- Printed by setup_check.py from the After column; paste it here after each change. -->

{{SETUP_ORDER}}

## Code findings

<!-- What looked wrong while reading (record only, never fixed). The user may send some to
     bmad:investigate. -->

| # | What looks wrong | Where | Confidence | Effect on the flow |
|---|---|---|---|---|

## Open questions

<!-- CQ ids for what neither the code nor a document answers. -->
