# Flow catalog — {{PROJECT_NAME}}

**Status:** as-built (from code at commit {{COMMIT_SHA}}) <!-- add (partial) while [Broken: …] flows remain --> · names confirmed {{DATE}} ({{D-ID}})

The business flows of the app, named the way the people who use it say them. One name per flow:
`bmad:bpm`, `bmad:journeys`, the tours and the user guide all use these names.

## Flows

<!-- Flow: verb + business object, in the users' language, taken from menus, page titles and buttons
     ("Create sales order", "Approve refund"), never a class name. Name precedence: decided D-ID > SDD
     feature > existing BP > UI words; a disagreement is a CQ. Code alias: the route / controller /
     module. Spec: the SDD spec id (— without an SDD). Needs setup: S-ids the flow cannot run without,
     each with why: "S-02 (guard: path:line)" or "S-02 [Inference]"; they become J-00 steps. BP and
     Journey are filled by bmad:bpm and bmad:journeys. A flow whose trace broke has [Broken: …] in
     Source (see resources/reading-broken-code.md). -->

| ID | Flow | Module | Actor | Starts at | Ends when | Priority | Needs setup | Spec | Code alias | BP | Journey | Source |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F-01 | {{FLOW_NAME}} | {{MODULE}} | {{ROLE}} | `app:{{/route}}` | {{END_STATE}} | critical | {{S-ID (guard: path:line)}} | {{spec id or —}} | `{{route / controller}}` | — | — | `[Source: {{path:line}}]` |

## Modules

| Module | Flows | Menu / area in the app |
|---|---|---|
| {{MODULE}} | F-01, F-02 | {{MENU_LABEL}} |

## Code findings

<!-- What looked wrong while reading (record only, never fixed). The user may send some to
     bmad:investigate. -->

| # | What looks wrong | Where | Confidence | Effect on the flow |
|---|---|---|---|---|

## Entry points in no flow

<!-- Routes, jobs and events that belong to no flow above. The user decides: a new flow, internal
     (no person uses it), or obsolete. -->

| Entry point | Kind | Decision | Source |
|---|---|---|---|
| `{{route or job}}` | route | {{new flow · internal · obsolete · ?}} | `[Source: {{path:line}}]` |
