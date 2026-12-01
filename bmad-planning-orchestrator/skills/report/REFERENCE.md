# bmad:report — Reference

Layouts below are in English; write the report in `report.language`. Headings may be
translated; the order stays. `{…}` = fill from facts. Leave out a section that has nothing
true to say, except **Evidence** and **Not verified**, which are always present.

## 1. Story / task comment

### Markdown
```markdown
**{Story title}** — {Ticket: KEY | TMP-1.4a (temporary) | No ticket} · Status: {status}

**Goal:** {one sentence from the story}

**What changed**
- {change, in plain words} ({files or module})
- …

**Acceptance criteria**
| # | Criterion | Result | Evidence |
|---|-----------|--------|----------|
| 1 | {AC text, shortened} | ✅ / ❌ / ⚠️ / ❔ | {test name / commit / Dev Agent Record line} |

**Migrations:** {file — what it does — rollback} | none
**Outside planned scope:** {files} | none
**How to check:** {steps or command the team can run}
**Follow-ups / open:** {items} | none
**Not verified:** {what has no evidence} | nothing
**Evidence:** commits {short shas} on `{branch}` · Dev Agent Record · {test report}
```

### Jira wiki
```
*{Story title}* — {Ticket …} · Status: {status}

*Goal:* {…}

h4. What changed
* {change} ({files})

h4. Acceptance criteria
||#||Criterion||Result||Evidence||
|1|{AC}|(/) / (x) / (!) / (?)|{evidence}|

*Migrations:* {…}
*Outside planned scope:* {…}
*How to check:* {…}
*Follow-ups / open:* {…}
*Not verified:* {…}
*Evidence:* commits {shas} on {{branch}} · Dev Agent Record · {test report}
```
Jira icons: `(/)` done, `(x)` not done, `(!)` partial, `(?)` not verified.

## 2. Epic summary
```markdown
**{Epic title}** — {Ticket} · {done}/{total} stories done

**Delivered:** {user-visible outcomes, 3–6 bullets}
**In progress / left:** {story titles with status}
**Scope changes:** {stories split, added, dropped — with the reason in plain words}
**Decisions that matter to the team:** {plain sentences}
**Risks / blockers:** {…} | none
**Not verified:** {…}
**Stories:** {table: story · ticket · status · report link}
```

## 3. Wave / branch note
```markdown
**Wave {N}** on `{integration branch}` — stories {titles}
- Merge: {clean | conflicts in …}
- Conflict-zone checks: {result from the dev tool's record | not verified}
- Shared surfaces touched: {API / schema / events / config}
- Next wave: {stories}, starts after {condition}
```

## 4. PR description (integration branch → main, or story PR)
```markdown
## Summary
{≤5 lines: what this delivers and why}

## Tickets
{KEY — story title} (one line each; "No ticket" when none)

## Changes by story
### {Story title} ({KEY})
- {change} · AC {n}/{m} ✅ · {link to story report}

## Database / migrations
{file — change — rollback} | none

## Testing
{what ran, from the dev tool's evidence} · **Not verified:** {…}

## Rollback
{steps}

## Follow-ups
{…} | none
```
Before writing it, `tickets.py scan --base main` must be clean. No temporary key may appear
in the title or body.

## 5. Release notes
User-visible changes only, grouped as New / Changed / Fixed. No file names, no internal
ids, and one line per item in the users' language.

## 6. Wording rules
- Plain words, short sentences, active voice. Name the thing ("refund history is saved for
  every buyback settle"), not the activity ("worked on history").
- Numbers only from facts: number of routes, files, tests.
- No praise and no blame. "Not verified" is a fact, not an accusation.
- `publish.mention_bmad: false`: no "BMAD", no `bmad:` names, no planning ids. A decision
  becomes a sentence: "Refunds over 50M VND need a second approver."

## 7. Temporary keys: lifecycle
1. Story created → `**Ticket:** TMP-<story>` (or the real key if the user gives one, or `none`).
2. Waves run, and reports carry "TMP-1.4a (temporary)".
3. Before the final PR, run `tickets.py csv`. The user imports the file into Jira, writes the
   real keys into `jira-map.md`, and runs `tickets.py resolve`. The stories now show the real
   keys and new reports use them.
4. `tickets.py scan --base main` must be clean. The PR title and body carry the real keys,
   and the merge commit lists them, so Jira links everything.
5. No Jira at all (`tickets.system: none`): skip steps 3–4. Reports use story titles.
