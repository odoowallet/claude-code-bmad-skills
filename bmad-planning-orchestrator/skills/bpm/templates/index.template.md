# Business Processes — {{PROJECT_NAME}}

Mapped at commit `{{COMMIT_SHA}}` · {{DATE}} · by `bmad:bpm`. Maps describe what the code
does (as-is) unless marked to-be or as-documented (drawn from a source document).

## Landscape

```d2
direction: right
BP1: "BP-001 {{Register customer}}"
BP2: "BP-002 {{Place order}}"
BP3: "BP-003 {{Approve order}}"
BP4: "BP-004 {{Ship order}}"
BP7: "BP-007 {{Refund}}"
BP1 -> BP2 -> BP3 -> BP4
BP3 -> BP7: "{{rejected}}" {style.stroke-dash: 4}
```

```mermaid
flowchart LR
  BP1["BP-001 {{Register customer}}"] --> BP2["BP-002 {{Place order}}"]
  BP2 --> BP3["BP-003 {{Approve order}}"]
  BP3 --> BP4["BP-004 {{Ship order}}"]
  BP3 -. "{{rejected}}" .-> BP7["BP-007 {{Refund}}"]
```

## Maps

Open [bpmn-viewer.html](bpmn-viewer.html) in a browser to see every process diagram (BPMN):
click a step for its explanation and source. Each `.bpmn` also opens in Camunda Modeler,
the VS Code "BPMN Editor" extension or demo.bpmn.io.

| ID | Name | Kind | Status | Actors / systems | File |
|----|------|------|--------|------------------|------|
| BP-001 | {{…}} | process | as-is | {{…}} | [BP-001-{{slug}}.md](BP-001-{{slug}}.md) · [.bpmn](BP-001-{{slug}}.bpmn) |
| LC-001 | {{Order}} | lifecycle | as-is | — | [LC-001-{{entity}}.md](LC-001-{{entity}}.md) |
| INT-001 | {{Payment gateway}} | integration | as-is | {{…}} | [INT-001-{{slug}}.md](INT-001-{{slug}}.md) |

## Process × module × requirement

| Process | Code modules | PRD requirements | Stories |
|---|---|---|---|
| BP-003 | {{src/order, src/inventory}} | {{FR-021, FR-022}} | {{2.3, 2.4}} |

## Source documents

<!-- From doc only; delete otherwise. -->
| Document | Copy | Version / date | Written by |
|---|---|---|---|
| {{Business flows of one day}} | `{{sources/<slug>/}}` | {{v3 · 2026-12-01}} | {{BA team}} |

## Rules for every process

<!-- Rules the source document states once for all flows; each BP cites them. Delete if none. -->
| BR | Rule (plain words) | Source |
|---|---|---|
| {{BR-G1}} | {{Nobody approves their own request}} | {{sources/<slug>/rules.md#general — "Handbook 2246"}} |

## Glossary

| Term | Meaning | In code |
|---|---|---|
| {{Giữ hàng}} | {{stock reserved but not yet deducted}} | {{stock.reserved}} |

## Open points across processes

- {{CQ-NNN — …}}
