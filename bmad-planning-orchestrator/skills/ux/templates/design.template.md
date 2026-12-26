# DESIGN.md — Visual System

> **LOCKED PLANNING ARTIFACT.** The dev tool reads this document but must not edit it. Design
> changes go through `bmad:ux` and are recorded in `decision-log.md`.
>
> Token names are the UX kit's (`skills/ux/templates/ux-kit.css`), so the prototype screens on
> the UX board and this file are one source of truth: `ux_board.py check` fails when a value
> here differs from `ux/board.json` `style.tokens`. The app maps these names to its own stack.

**Project:** {{PROJECT_NAME}} · **Track:** {{TRACK}} · **Date:** {{DATE}} · **Version:** {{VERSION}}
**Direction:** {{B · Paper and ink}} ({{D-NNN}}) · **Sources:** {{DS-1 Figma "…" (binding) · ux-research.md §5}}

---

## 0. Visual language

> From the style profile (`ux-research.md` §5) and the chosen direction. Say how screens should
> feel and be laid out, so a new screen looks like it belongs.

- **Personality:** {{3 adjectives, e.g. calm, warm, exact}}
- **Hierarchy:** {{one focal point per screen: the amount / the primary action; headings in --font-display}}
- **Layout:** {{admin: sidebar + topbar, content max 1200px; counter: list left, order right, primary action fixed bottom-right}}
- **Density:** {{touch (counter, 48px controls) · office (admin, 36px controls)}}
- **Shape and depth:** {{radius md for controls, lg for cards; borders first, shadow only for overlays}}
- **Colour use:** {{primary only for the main action and the current place; status colours only for status, always with a label or icon}}
- **Imagery and icons:** {{line icons 18px, no illustrations except empty states}}
- **Copy:** {{the users' words; verbs on buttons ("Take payment"); numbers with units and thousands separators}}

---

## 1. Design Tokens

> Values come from the binding source or the chosen direction, never from defaults alone.
> Every text pair is checked by `ux_board.py check` (4.5:1 text, 3:1 UI).

### 1.1 Colour

| Token | Value | Use |
|-------|-------|-----|
| `--color-bg` | `{{#…}}` | Page background |
| `--color-surface` | `{{#…}}` | Cards, tables, inputs, dialogs |
| `--color-surface-2` | `{{#…}}` | Table headers, panels, card footers |
| `--color-border` | `{{#…}}` | Dividers, card borders (decorative) |
| `--color-border-strong` | `{{#…}}` | Section dividers |
| `--color-control-border` | `{{#…}}` | Input, select, secondary button borders (≥ 3:1) |
| `--color-text` | `{{#…}}` | Headings, values, body |
| `--color-text-muted` | `{{#…}}` | Secondary text, labels, hints (≥ 4.5:1 on surface-2) |
| `--color-primary` | `{{#…}}` | Primary action, current place |
| `--color-primary-hover` | `{{#…}}` | Primary hover / pressed |
| `--color-primary-soft` | `{{#…}}` | Selected rows, soft buttons |
| `--color-primary-text` | `{{#…}}` | Links, text on primary-soft |
| `--color-on-primary` | `{{#…}}` | Text on primary |
| `--color-on-danger` | `{{#…}}` | Text on danger |
| `--color-nav-bg` | `{{#…}}` | Navigation background |
| `--color-nav-text` | `{{#…}}` | Navigation text |
| `--color-nav-active-bg` | `{{#…}}` | Current navigation item |
| `--color-nav-active-text` | `{{#…}}` | Text of the current item |
| `--color-success` | `{{#…}}` | Success text, icons |
| `--color-success-soft` | `{{#…}}` | Success background |
| `--color-warning` | `{{#…}}` | Warning text, icons |
| `--color-warning-soft` | `{{#…}}` | Warning background |
| `--color-danger` | `{{#…}}` | Error text, destructive |
| `--color-danger-soft` | `{{#…}}` | Error background |
| `--color-info` | `{{#…}}` | Information text |
| `--color-info-soft` | `{{#…}}` | Information background |
| `--color-focus` | `{{#…}}` | Focus ring (≥ 3:1) |

> One token per row: `ux_board.py check` compares each row with `ux/board.json`.

### 1.2 Typography

| Token | Value | Use |
|-------|-------|-----|
| `--font-sans` | `{{"Inter", system-ui, sans-serif}}` | UI text |
| `--font-display` | `{{same, or a display face}}` | Page titles, big numbers |
| `--font-mono` | `{{ui-monospace, Menlo}}` | Codes, ids |

| Token | Office | Touch | Use |
|-------|--------|-------|-----|
| `--text-xs` | {{12px}} | {{12px}} | Table headers, captions |
| `--text-sm` | {{13px}} | {{14px}} | Secondary text |
| `--text-base` | {{14px}} | {{16px}} | Body, controls |
| `--text-lg` | {{16px}} | {{18px}} | Card titles |
| `--text-xl` | {{18px}} | {{20px}} | Section titles |
| `--text-2xl` | {{22px}} | {{24px}} | Page titles |
| `--text-3xl` | {{28px}} | {{32px}} | Key numbers |

Weights `--weight-regular / medium / semibold / bold`; line heights `--leading-tight` 1.25,
`--leading-normal` 1.5. Numbers use tabular figures.

### 1.3 Spacing, shape, elevation, sizes

| Token | Value | Use |
|-------|-------|-----|
| `--space-1 … --space-12` | {{4 · 8 · 12 · 16 · 20 · 24 · 32 · 40 · 48px}} | Gaps and padding (4px steps) |
| `--radius-sm` | `{{6px}}` | Chips, small controls |
| `--radius-md` | `{{8px}}` | Inputs, buttons |
| `--radius-lg` | `{{12px}}` | Cards, dialogs |
| `--radius-full` | `999px` | Pills, avatars |
| `--shadow-sm` | `{{…}}` | Cards |
| `--shadow-md` | `{{…}}` | Hover, popovers |
| `--shadow-lg` | `{{…}}` | Dialogs, drawers, toasts |
| `--control-h` | {{36px office · 48px touch}} | Buttons, inputs |

### 1.4 Viewports and breakpoints

| Name | Width | Used by |
|------|-------|---------|
| {{tablet}} | {{1024 × 768}} | {{counter app}} |
| {{desktop}} | {{1280 × 800}} | {{admin web}} |
| {{phone}} | {{390 × 844}} | {{customer web}} |

Responsive rules: {{what changes below 768px; no horizontal scroll at 320px}}.

---

## 2. Component Specifications

> For each component: visual defaults, all states, responsive behavior, accessibility.
> The external dev tool implements exactly what is specified here.

### 2.1 Button — Primary

**Visual**

| Property | Value |
|----------|-------|
| Background | `--color-primary` |
| Text       | White |
| Height     | 48px (mobile/tablet) · 40px (desktop) |
| Padding    | 16px 32px |
| Border-radius | `--radius-md` |
| Font       | 16px, weight 600 |
| Min-width  | 120px |

**States**

| State    | Visual change |
|----------|---------------|
| Default  | Primary-500 background |
| Hover    | Primary-600 background |
| Focus    | 2px solid outline, Primary-300, 2px offset |
| Active   | Primary-700 background |
| Disabled | 50% opacity, cursor not-allowed |
| Loading  | Spinner icon + "Loading..." text, disabled |

**Accessibility**

- Touch target min 44×44px.
- Clear focus ring (never removed, only styled).
- `aria-busy="true"` when loading; `aria-disabled="true"` when disabled.
- Never use `<div>` — use `<button>`.

---

### 2.2 Button — Secondary

> Shares size/radius with Primary. Contrast-check border against background.

| State | Visual |
|-------|--------|
| Default  | Transparent bg, Primary-500 border + text |
| Hover    | Primary-50 background |
| Focus    | Same ring as Primary |
| Active   | Primary-100 background |
| Disabled | 50% opacity |

---

### 2.3 Button — Destructive

> Used for delete, remove, cancel-with-consequence. Must be distinct from Primary.

| State | Visual |
|-------|--------|
| Default  | Error color background, white text |
| Hover    | Darker error shade |
| Focus    | Error-color focus ring |

---

### 2.4 Text Input

| Property | Value |
|----------|-------|
| Height   | 48px |
| Border   | 1px solid `--color-control-border` |
| Border-radius | `--radius-sm` |
| Padding  | 12px 16px |
| Font     | 16px (prevents iOS zoom) |

**States**

| State   | Border / Shadow |
|---------|-----------------|
| Default | Neutral-300 border |
| Focus   | Primary-500 border + 3px Primary-100 ring |
| Error   | Error-500 border + 3px Error-100 ring |
| Success | Success-500 border + check icon |
| Disabled| Neutral-100 bg, not-allowed cursor |

**Label / helper / error**

- Label: 14px medium, 8px margin-bottom. Required = asterisk (*).
- Helper: 14px Neutral-600, 4px margin-top.
- Error msg: 14px Error-600, error icon, `role="alert"`, `aria-describedby` on input.

---

### 2.5 Card

| Property | Value |
|----------|-------|
| Background | White |
| Border-radius | `--radius-md` |
| Padding  | 24px |
| Shadow   | `--shadow-sm` default, `--shadow-md` on hover |
| Image aspect | 16:9 |

**Structure:** [Image optional] → Title (H3) → Description (2-3 lines) → Action.

**Responsive:** 1 col (mobile) · 2 col (tablet) · 3-4 col (desktop).

---

### 2.6 Modal / Dialog

| Property | Value |
|----------|-------|
| Mobile  | Full screen or bottom-sheet |
| Tablet  | 80% width, centered |
| Desktop | Max 600px, centered, `--shadow-lg` |

**Accessibility contract:**

- `role="dialog"` + `aria-modal="true"` + `aria-labelledby`.
- Focus moves to modal on open.
- Focus trapped inside (Tab cycles within).
- Escape closes modal; focus returns to trigger.

---

### 2.7 Navigation

| Breakpoint | Pattern |
|------------|---------|
| Mobile     | Hamburger (>=) icon → full-screen overlay |
| Tablet     | Expanded horizontal or collapsible sidebar |
| Desktop    | Horizontal bar, optional dropdowns |

Keyboard: All nav items reachable via Tab / arrow keys. `aria-label="Main navigation"`.

---

### 2.8 Loading / Skeleton State

- Inline spinner: `aria-label="Loading..."` + `aria-live="polite"`.
- Skeleton screens: match layout shape; no real content until loaded.
- Full-page loader: `role="status"` + visible label.

---

### 2.9 Error Banner

- Full-width band, Error semantic color.
- Icon + title ("Something went wrong") + optional detail.
- Action button ("Retry" or "Dismiss").
- `role="alert"` — announced immediately by screen readers.

---

## 3. WCAG 2.1 AA Contract

> Run the full checklist:
> `bash "${CLAUDE_PLUGIN_ROOT}/skills/ux/scripts/wcag-checklist.sh"`

This visual system commits to the following:

**Color contrast — verified pairs**

| Pair | Ratio | AA Normal | AA Large | Notes |
|------|-------|-----------|----------|-------|
| Body text on page bg       | {{RATIO_BODY}}   | [ ] | — | |
| Primary btn text on btn bg | {{RATIO_BTN}}    | [ ] | — | |
| Link text on page bg       | {{RATIO_LINK}}   | [ ] | — | |
| Placeholder on input bg    | {{RATIO_PLACEHOLDER}} | [ ] | — | 4.5:1 required |
| Error text on input bg     | {{RATIO_ERROR_TEXT}}  | [ ] | — | |

Verify each:
```
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/ux/scripts/contrast-check.py" #fg #bg
```

**Keyboard & focus**

- All interactive elements reachable via Tab. Tab order follows reading order.
- Focus indicator: 2px solid outline, 2px offset. Never `outline: none` without a custom visible replacement.
- Skip-to-content link at top of every page.
- Modal/dialog focus trap active when open; Escape closes.

**Touch & sizing**

- Minimum touch target: 44×44px (mobile and tablet).
- Minimum target spacing: 8px.
- No horizontal scroll at 320px viewport width (WCAG 1.4.10).
- Text resizable to 200% without loss of functionality.

**Semantic structure (spec for dev)**

- One H1 per page. Heading hierarchy: H1 → H2 → H3 (no skips).
- Landmark regions: `<header>`, `<nav>`, `<main>`, `<footer>`.
- Lists use `<ul>` / `<ol>`. Tables have `<th scope>` + `<caption>`.
- Buttons for actions (`<button>`); links for navigation (`<a>`).
- All images: descriptive `alt` or `alt=""` for decorative.
- Form inputs: `<label for>` or `aria-label`. Error via `aria-describedby`.
- Dynamic content: `aria-live="polite"` for updates; `role="alert"` for errors.
- `prefers-reduced-motion`: disable or reduce animations where specified.

---

## 4. Design Decisions

> Record rationale here. Link to `decision-log.md` for full thread.

| Decision | Rationale | Alternatives considered |
|----------|-----------|------------------------|
| {{DECISION_1}} | {{RATIONALE_1}} | {{ALTERNATIVES_1}} |

---

*Part of the BMAD Planning & Orchestrator plugin. Produced by the `bmad:ux` skill.*
