# Current UI — {{PROJECT_NAME}}

**Date:** {{DATE}} · **Apps:** {{fe-admin, fe-web}} · **Sources:** ui_inventory ({{ux-inventory.json}}), {{N}} screenshots, component source

> The UI **as built today**. New UX work inherits from this document. It records what
> exists. It does not plan any cleanup: drift is listed for the user to decide on.

## 1. Stack

| App | Framework | Styling | UI libraries |
|-----|-----------|---------|--------------|
| {{fe-admin}} | {{Next 16 / React 19}} | {{Tailwind v4 @theme + CSS Modules}} | {{own components; react-hook-form + zod}} |

## 2. Canonical tokens

Use these in new screens. Anything else needs a CQ.

| Role | Token / class | Value | Source |
|------|---------------|-------|--------|
| Page background | {{bg-paper / --color-paper}} | {{#F9F2E8}} | {{[Source: …/globals.css:9]}} |
| Card | | | |
| Text — primary / secondary / muted | | | |
| Border / divider | | | |
| Accent / brand | | | |
| Success / warning / danger | | | |
| Font family | | | |
| Text sizes in use | {{text-xs, text-sm (body), text-lg (title)}} | | {{[Source: inventory usage]}} |
| Radius | {{rounded (default)}} | | |
| Spacing rhythm | {{gap-2 / gap-3, mt-1 / mt-2, px-5}} | | |
| Motion | {{--ease-silk}} | | |

## 3. Canonical components

| Component | Use for | Key props | Used | Reference screen |
|-----------|---------|-----------|------|------------------|
| {{`<Button>`}} | {{every action}} | {{variant, size, look}} | {{952×}} | {{/orders}} |
| {{`<Field>`}} | {{every form field with label}} | {{label, required}} | | |
| {{`<Modal>` / `<Drawer>`}} | {{confirm / detail side panel}} | | | |
| {{`<ListFoot>`}} | {{pagination under lists}} | | | |

## 4. Screen archetypes

| Archetype | Layout and density (from screenshots) | Reference route / screenshot |
|-----------|--------------------------------------|------------------------------|
| List + filters | {{…}} | {{/orders · e2e-shots/orders.png}} |
| Detail | | |
| Form / wizard | | |
| Modal / drawer flow | | |
| Empty / loading / error | | |

**Voice and labels:** {{tone, language(s), how errors and confirmations are worded}}

## 5. Drift (observations only)

| Observation | Scale | Where | Note |
|-------------|-------|-------|------|
| {{Hard-coded muted text `#8b8173` instead of a token}} | {{218 uses}} | {{globals.css, *.module.css}} | {{close to --color-ink-mute #796D62}} |

Cleanup is not planned here. If the user wants it, it becomes its own decision (CQ) and its
own stories. It is never bundled into a feature.

## 6. Rules for new UI (inherit)

1. Use only the tokens in §2 and the components in §3.
2. Each new screen names its archetype and its reference screen (§4).
3. A new token or component needs a reason and a decided CQ.
4. Do not copy drift values into new code. Use the token closest to it.
5. Stories cite this file and plan a screenshot comparison with the reference screen.
