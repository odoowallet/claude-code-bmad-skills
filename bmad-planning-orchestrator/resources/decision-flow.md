# Decision flow — decide once, then move

How every skill asks, records and stops asking. The same on Claude Code, Antigravity and Copilot.
Planning is finished when stories are `ready-for-dev`, not when every document is perfect.

## 1. Find the finite list

Before asking anything, collect everything undecided, from files and not from memory:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/cq/scripts/cq_sync.py" <output-folder> --fix
```

It ticks boxes that are already decided and prints DECIDE, RAISE, AUDIT and PARKED. Add the project's
own open questions (an SDD's clarify file, sign-off lines) and the findings that need the user.
That list is the whole agenda. "Nothing left to decide" = do not open the subject again.

## 2. Ask once

- One table, all items: number · question · **recommended option** · why · cost to change later.
  Then one question card for them all (a host limit of 4 per card = consecutive cards in the same turn).
  "ok" accepts every recommendation; "2B, 5A" changes only those.
- Every question has a recommendation. Never a menu without one, and never recommend against an
  option in the text and then offer it as if it were equal.
- Never ask whether to do what the user just asked for, whether to fix findings you can fix, or
  who the decider is when the user already said it (`cq.decider`, "I am the lead").
- The answer is written down in the same turn, before anything else runs.

## 3. "Decide it all"

"chốt hết", "duyệt hết", "chốt giúp", "gợi ý duyệt luôn", "mình và bạn quyết hết", "approve all",
"you decide", or the same thing in other words, means: **yes to every recommendation on the list**.

1. Decide every item on its recommended option. Decided by: the user, delegated. No extra card.
2. Offer nothing back except a short list: what was decided, and what could not be (section 5).
3. The delegation holds for the rest of this session: a new question is decided on its
   recommendation, recorded, and shown in the next summary. When the user says it for the project
   ("always", "từ giờ"), set `cq.preflight: all` in `config.yaml`.
4. Two limits: an accepted D-ID or an explicit earlier statement of the user is not overruled
   (choose the best option that respects it), and evidence is never invented (section 5).

## 4. Accepting a gate that did not pass

The user owns planning gates (readiness, an audit, the project's own spec sign-off). When the
user accepts one with findings open:

- Say in one message what stays open and what it can cost. Asked and answered once is enough: no second
  confirmation, no "are you sure", no request for the name again.
- Record one strategic D-ID: `Gate <name> accepted by <user> with open findings: <list>`. The
  report keeps its verdict; **never rewrite FAIL as PASS**.
- From then on the gate counts as passed for the next step. Later skills cite the D-ID and go on.
  They do not re-audit it or list it as a blocker again. Only new evidence reopens it.
- Each accepted finding goes where it will be handled: a Dev Note, a story, or a parked item.

Not accepted this way: an Open CQ on a story (decide it instead: that is the same one answer), a
story missing its scope or acceptance criteria (complete it), a dev tool's failing tests, and anything at night.

## 5. What a decision cannot create

A test run, a person's own review, a third party's contract, a legal approval. Do not ask the user to
"decide" these and never record them as done. Name who does it, as a task or as an outside wait,
and hold only the stories that truly depend on it.

## 6. Stuck = park, not repeat

Park a CQ when its audit failed twice, when its answer would open another question about the same
story for the **second** time, or when it waits for section 5:

**"Compare it with the base code / contract / app first" is not a reason to park.** Look in the code now, or decide on the
recommendation and make that check the story's first task. A CQ the AI parked for it is decided by the next "decide it all".

- add `- **Parked:** YYYY-MM-DD — <reason>; needs: <who / what>` under its Status (it stays Open);
- its stories stay `backlog`; everything else goes on. `bmad:next` no longer leads back to it;
- first try the cheaper way out: narrow the story so that the question disappears, and move the rest
  to a later story.
- It is reopened when the user names it or the missing fact arrives: delete the Parked line.

## 7. Before you end a turn

Compare with the last turn. The same blocker with nothing decided, fixed or parked in between means
you are in a loop: apply section 3 or 6 now instead of reporting it again.

## 8. Go: straight to code

Once epics exist, `bmad:parallel-plan` One go drives this with `plan_go.py`: it names the next step, makes complete
stories ready and does not let the turn end before the handoff. Go skips the story audits; `bmad:epics-and-stories`
(audited go) is the one that audits every story. A story whose last audit says FAIL is fixed first in both.

The user asked for speed ("go", "chạy thẳng tới code", "làm luôn", "muốn code nhanh"). It is section 3
for every planning step up to the handoff. It replaces the softer "ask / confirm" lines of each skill:

| Normally asked | In go |
|---|---|
| track, epic map, output shape, models at handoff | the recommendation or the current config; said in the final summary |
| CQs | decided on the recommendation, Provisional, recorded |
| audit of a document | one round (`audit_round.py --go`): fix what the documents answer, carry the rest as Dev Notes, go on. No re-audit |
| optional documents (brief, research, journeys / UX for work without a screen, devops, threat model) | skipped and listed; when the work touches login, money or personal data, the stories carry security ACs and `**Security:** sensitive` |
| every story complete before handoff | complete ones go now; the others are parked or follow later |

- **Smallest scope.** Plan the feature the user named. A big repository does not make a small feature
  Enterprise: size the track on the stories of this work.
- **A spec already exists** (the project's own spec / plan / tasks): it is the requirements. Shard it
  straight into stories that cite it. Do not write a PRD or an architecture that repeats it.
- Still not skipped, because the dev run breaks without them: testable acceptance criteria, Owned
  Scope and its conflict check, dependencies, brownfield zones, and section 5. An accepted D-ID is
  not overruled: park that item.
