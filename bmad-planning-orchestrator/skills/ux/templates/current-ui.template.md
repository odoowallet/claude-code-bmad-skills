# Current UI — {{PROJECT_NAME}}

**Date:** {{DATE}} · **Apps:** {{app names}} · **Sources:** ui_inventory ({{ux-inventory.json}}), {{N}} screenshots, component source

> The UI **as built today**. New UX work inherits from this document. It records what
> exists. It does not plan any cleanup: drift is listed for the user to decide on.

## 1. Stack

| App | Framework | Styling | UI libraries |
|-----|-----------|---------|--------------|
| {{app}} | {{framework / version}} | {{Tailwind config or @theme, CSS Modules, …}} | {{component and form libraries}} |

## 2. Canonical tokens

Use these in new screens. Anything else needs a CQ.

| Role | Token / class | Value | Source |
|------|---------------|-------|--------|
| Page background | {{token or class}} | {{value}} | {{[Source: <app>/…/globals.css:<line>]}} |
| Card | | | |
| Text — primary / secondary / muted | | | |
| Border / divider | | | |
| Accent / brand | | | |
| Success / warning / danger | | | |
| Font family | | | |
| Text sizes in use | {{most-used sizes, with the body and title size}} | | {{[Source: inventory usage]}} |
| Radius | {{most-used radius}} | | |
| Spacing rhythm | {{most-used gap / margin / padding classes}} | | |
| Motion | {{easing / duration tokens}} | | |

## 3. Canonical components

| Component | Use for | Key props | Used | Reference screen |
|-----------|---------|-----------|------|------------------|
| {{`<Button>`}} | {{every action}} | {{variant, size}} | {{N×}} | {{route}} |
| {{`<FormField>`}} | {{every form field with label}} | {{label, required}} | | |
| {{`<Dialog>` / side panel}} | {{confirm / detail}} | | | |
| {{`<Pagination>`}} | {{pagination under lists}} | | | |

## 4. Screen archetypes

| Archetype | Layout and density (from screenshots) | Reference route / screenshot |
|-----------|--------------------------------------|------------------------------|
| List + filters | {{…}} | {{route · screenshot path}} |
| Detail | | |
| Form / wizard | | |
| Modal / drawer flow | | |
| Empty / loading / error | | |

**Voice and labels:** {{tone, language(s), how errors and confirmations are worded}}

## 5. Drift (observations only)

| Observation | Scale | Where | Note |
|-------------|-------|-------|------|
| {{Hard-coded colour used instead of a token}} | {{N uses}} | {{files}} | {{nearest token}} |

Cleanup is not planned here. If the user wants it, it becomes its own decision (CQ) and its
own stories. It is never bundled into a feature.

## 6. Rules for new UI (inherit)

1. Use only the tokens in §2 and the components in §3.
2. Each new screen names its archetype and its reference screen (§4).
3. A new token or component needs a reason and a decided CQ.
4. Do not copy drift values into new code. Use the token closest to it.
5. Stories cite this file and plan a screenshot comparison with the reference screen.
