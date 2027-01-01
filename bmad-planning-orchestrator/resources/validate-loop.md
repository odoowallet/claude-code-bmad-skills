# Validate loop — bounded re-checks

Every planning skill's **Validate** goes to the `readiness-auditor` (a stronger model). Fixing
the findings and auditing again must end: an adversarial auditor can always find one more
concern, and each full audit is the most expensive call in planning. These rules are the same
on every host (Claude Code CLI and VS Code, Antigravity, Copilot): the count lives in the audit
reports on disk, not in the conversation, so a compacted or restarted session keeps it.

## Before every audit: ask the counter

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/audit_round.py" --artifact <name>
```

- `<name>`: what is validated, as in the report name (`prd`, `architecture`, `story-2.1`, `setup-map`…).
- Add `--fresh` only when the **user** asks for a validation (a new Validate request, or "audit it
  again from scratch"). The re-check after your own fixes never uses it.
- `ACTION=audit` → spawn the auditor with `MODE`, `PREVIOUS` and `REPORT` from the output.
- `ACTION=stop` → do not spawn. Tell the user `WHY` in one line and show the open FAIL / CONCERNS
  items of `PREVIOUS`. Recommend one way out and ask once: accept them and go on (usually best
  when none breaks a story that comes next), fix by hand, or a fresh audit.

## Rounds

| Round | Mode | The auditor checks |
|-------|------|--------------------|
| 1 | `full` | the whole checklist |
| 2 … `audit.max_rounds` | `delta` | only the FAIL / CONCERNS items of `PREVIOUS` (fixed or still open?), plus anything the fixes broke |

- `audit.max_rounds` in `config.yaml` (default **2**) counts all audits of one artifact in one day,
  the first included. While a night charter is open the cap is **2**.
- A delta audit adds **no new CONCERNS** about text the fixes did not touch: new ideas on old text
  wait for the next fresh audit. A new FAIL (a real defect) is always reported.
- Straight to code (decision-flow.md §8): add `--go`. One audit, no re-check.
- After a PASS there is nothing to re-check (`ACTION=stop`).

## Do not ask in between

- Findings you can fix from the documents: fix them and re-check, without asking "shall I fix them?".
- Findings that need the user: collect them over the rounds and ask once, at the end, as one table
  (`${CLAUDE_PLUGIN_ROOT}/resources/decision-flow.md`).
- The user accepted the open findings → record the D-ID (decision-flow.md §4). The artifact is done for
  every later step, whatever its last verdict: no skill audits it again or names it as a blocker.

## Many stories at once

`plan_go.py start --audit` (bmad:epics-and-stories, "The audited go") runs this loop for a batch: it names the stories to
audit with their MODE and REPORT, counts the rounds with the same files, and makes the ones that PASS `ready-for-dev`.
There, CONCERNS of round 1 are fixed and re-checked once; what is left goes to the user in the final table.

## Stop early

- Only CONCERNS left → stop and ask the user to accept them or name what to fix. Do not re-audit
  to make CONCERNS go away.
- An item the delta audit marks **REPEAT** (still open after a fix for it) → do not try the same
  fix again: raise a CQ with `bmad:cq` (it needs the user's facts or decision) and stop.
- A finding that needs the user's facts or decision (scope, priority, a business rule) is a CQ
  from the start, not something to fix and re-audit.
- Deterministic checks (`trace_check.py`, `scope-conflict-check.sh`, `story_size_check.py`,
  `journeys_check.py`…) are cheap and can run after every fix, but a finding that stays after
  **two** fix attempts becomes a CQ, and the story stays `backlog`.

## Hosts

- Claude Code: the auditor is the `readiness-auditor` subagent (opus).
- Antigravity / Copilot: the same agent (Antigravity: `bmad-readiness-auditor`), on the review
  model saved by `scripts/host_models.py`, or no model when none is saved; with no subagent
  support, run its checklist in a separate pass and write the report to `REPORT` the same way, so the counter still sees it.
- The report must keep its `**Verdict:**` line and the name `REPORT` gives: the counter reads both.
