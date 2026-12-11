#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — BPMN 2.0 builder for business-process maps.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/bpm/scripts/bpmn_build.py" [BP-file-or-folder ...]   default: <output>/business-processes/

For every BP-*.md that holds a "## BPMN model" ```json block, writes next to it:
  BP-NNN-<slug>.bpmn     BPMN 2.0 XML with diagram layout (BPMNDI), opens in Camunda
                         Modeler, the VS Code "BPMN Editor" extension, demo.bpmn.io
and, once per folder:
  bpmn-viewer.html       every diagram in one page: BPMN processes (bpmn-js: pan / zoom, click a
                         step for its explanation, rule and source) and the LC / INT / landscape
                         D2 diagrams (D2.js; served over http — `--serve` — else their Mermaid
                         fallback). `bpmn_build.py --serve [folder] [port]` serves the folder on
                         localhost

The model is the single source: step numbers, lanes, gateways, exceptions. Each node's
<documentation> is filled from the BP file's Steps / Exceptions row with the same number.
Writes only diagram files inside the business-processes folder. PLANNING ONLY.

Model (JSON):
  {"id": "BP-001", "name": "Place order",
   "lanes": [{"id": "L_CUST", "name": "Customer"}, ...],            pool lanes, top → bottom
   "participants": [{"id": "P_PAY", "name": "Payment gateway"}],    external systems (black-box pools)
   "nodes": [
     {"id": "S1", "n": "1", "type": "start", "event": "message", "lane": "L_CUST", "name": "..."},
     {"id": "S2", "n": "2", "type": "task", "task": "user", "lane": "L_SYS", "name": "..."},
     {"id": "D1", "n": "3", "type": "xor", "lane": "L_SYS", "name": "Total > 10M?"},
     {"id": "S7", "n": "7", "type": "call", "calls": "BP-003a", "lane": "L_SYS", "name": "..."},
     {"id": "W1", "n": "8", "type": "catch", "event": "timer", "lane": "L_SYS", "name": "Wait 24h"},
     {"id": "X1", "type": "boundary", "attachedTo": "S2", "event": "error", "name": "...",
      "interrupting": true},
     {"id": "E1", "type": "end", "event": "none", "lane": "L_SYS", "name": "Order approved"}],
   "flows": [["S1", "S2"], ["D1", "S4", "No"], ["D1", "S5", "Yes"]],
   "messages": [["S2", "P_PAY", "Create payment"], ["P_PAY", "S3", "Payment result"]]}

  types: start · end · task (task: user|service|script|send|receive|manual|rule|none) ·
         call · xor · and · or · eventgw · catch · throw · boundary
  events: none · message · timer · error · signal · escalation · conditional · terminate ·
          compensation
"""
import glob
import html
import json
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"

TASK_W, TASK_H = 110, 80
GW = 50
EV = 36
COL_W = 170
ROW_H = 140
POOL_X, POOL_Y = 40, 40
LABEL_W = 30           # pool label strip and lane label strip
EXT_H, EXT_GAP = 60, 70
BPMNJS = "https://unpkg.com/bpmn-js@17.11.1/dist/bpmn-navigated-viewer.production.min.js"

TASK_TAG = {"user": "userTask", "service": "serviceTask", "script": "scriptTask",
            "send": "sendTask", "receive": "receiveTask", "manual": "manualTask",
            "rule": "businessRuleTask", "none": "task", "": "task"}
GW_TAG = {"xor": "exclusiveGateway", "and": "parallelGateway", "or": "inclusiveGateway",
          "eventgw": "eventBasedGateway"}
EV_DEF = {"message": "messageEventDefinition", "timer": "timerEventDefinition",
          "error": "errorEventDefinition", "signal": "signalEventDefinition",
          "escalation": "escalationEventDefinition", "conditional": "conditionalEventDefinition",
          "terminate": "terminateEventDefinition", "compensation": "compensateEventDefinition"}
ID_OK = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")


def out_folder():
    cfg = os.path.join(ROOT, "bmad-output", "config.yaml")
    if not os.path.isfile(cfg):
        for c in glob.glob(os.path.join(ROOT, "*", "config.yaml")):
            if "bmad_version:" in open(c, encoding="utf-8").read():
                cfg = c
                break
    if os.path.isfile(cfg):
        m = re.search(r"^\s*output_folder:\s*[\"']?([^\"'\s#]+)", open(cfg, encoding="utf-8").read(), re.M)
        if m and "{{" not in m.group(1):
            return m.group(1)
        return os.path.basename(os.path.dirname(cfg))
    return "bmad-output"


# ---------------------------------------------------------------- reading the BP file

def model_of(text):
    """Return (model dict or None, error or None)."""
    m = re.search(r"^##\s+BPMN model.*?```json\s*\n(.*?)```", text, re.S | re.M | re.I)
    if not m:
        return None, "no '## BPMN model' section with a ```json block"
    try:
        return json.loads(m.group(1)), None
    except ValueError as e:
        return None, "BPMN model is not valid JSON: %s" % e


def table_rows(text, heading):
    m = re.search(r"^##\s+" + heading + r".*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M | re.I)
    if not m:
        return []
    rows = []
    for line in m.group(1).splitlines():
        if line.strip().startswith("|") and not re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows[1:] if rows else []


def docs_of(text):
    """Number / X-id → plain text documentation from the Steps and Exceptions tables."""
    d = {}
    for r in table_rows(text, "Steps"):
        if len(r) >= 5:
            d[r[0]] = "%s\nRule / data: %s\nSource: %s" % (r[2], r[3], r[4].strip("`"))
    for r in table_rows(text, "Exceptions"):
        if len(r) >= 4:
            d[r[0]] = "When: %s\n%s\nSource: %s" % (r[1], r[2], r[3].strip("`"))
    return d


def validate(model):
    """Structural problems that would make a broken or misleading diagram."""
    errs = []
    lanes = {l.get("id") for l in model.get("lanes", [])}
    parts = {p.get("id") for p in model.get("participants", [])}
    nodes = {n.get("id"): n for n in model.get("nodes", [])}
    if not lanes:
        errs.append("model has no lanes")
    for i in list(lanes) + list(parts) + list(nodes):
        if not i or not ID_OK.match(i):
            errs.append("id %r is not a valid XML id (letters, digits, _ -; not starting with a digit)" % i)
    if len(lanes) + len(parts) + len(nodes) != len(lanes | set(parts) | set(nodes)):
        errs.append("an id is used twice across lanes / participants / nodes")
    for n in nodes.values():
        t = n.get("type")
        if t not in ("start", "end", "task", "call", "xor", "and", "or", "eventgw", "catch", "throw", "boundary"):
            errs.append("%s: unknown type %r" % (n.get("id"), t))
        if t == "boundary":
            if n.get("attachedTo") not in nodes or nodes[n["attachedTo"]].get("type") not in ("task", "call"):
                errs.append("%s: attachedTo must name a task or call node" % n.get("id"))
        elif n.get("lane") not in lanes:
            errs.append("%s: lane %r is not in lanes" % (n.get("id"), n.get("lane")))
        if t == "task" and n.get("task", "none") not in TASK_TAG:
            errs.append("%s: unknown task kind %r" % (n.get("id"), n.get("task")))
        if n.get("event", "none") not in EV_DEF and n.get("event", "none") != "none":
            errs.append("%s: unknown event %r" % (n.get("id"), n.get("event")))
    outs, ins = {}, {}
    for f in model.get("flows", []):
        if len(f) < 2 or f[0] not in nodes or f[1] not in nodes:
            errs.append("flow %s: both ends must be nodes" % (f,))
            continue
        outs.setdefault(f[0], []).append(f)
        ins.setdefault(f[1], []).append(f)
    for nid, n in nodes.items():
        t = n.get("type")
        if t == "start" and nid in ins:
            errs.append("%s: a start event cannot have incoming flows" % nid)
        if t == "end" and nid in outs:
            errs.append("%s: an end event cannot have outgoing flows" % nid)
        if t not in ("start", "boundary") and nid not in ins:
            errs.append("%s: no incoming flow (unreachable)" % nid)
        if t != "end" and nid not in outs:
            errs.append("%s: no outgoing flow (dead end — add an end event)" % nid)
        if t in ("xor", "or") and len(outs.get(nid, [])) > 1:
            for f in outs[nid]:
                if len(f) < 3 or not str(f[2]).strip():
                    errs.append("%s → %s: gateway branch has no label (the condition)" % (nid, f[1]))
    ends = set(nodes) | set(parts)
    for m in model.get("messages", []):
        if len(m) < 2 or m[0] not in ends or m[1] not in ends:
            errs.append("message %s: ends must be nodes or participants" % (m,))
        elif (m[0] in parts) == (m[1] in parts):
            errs.append("message %s: one end must be an external participant" % (m,))
    return errs


# ---------------------------------------------------------------- layout

def size(n):
    t = n["type"]
    if t in ("task", "call"):
        return TASK_W, TASK_H
    if t in GW_TAG:
        return GW, GW
    return EV, EV


def layout(model):
    nodes = {n["id"]: n for n in model["nodes"]}
    flow_nodes = [n for n in model["nodes"] if n["type"] != "boundary"]
    host = {n["id"]: n["attachedTo"] for n in model["nodes"] if n["type"] == "boundary"}
    succ = {}
    for f in model.get("flows", []):
        src = host.get(f[0], f[0])          # a boundary event leaves from its host's column
        succ.setdefault(src, []).append(f[1])
    # back edges by DFS from the starts (then from anything not reached)
    order = [n["id"] for n in flow_nodes if n["type"] == "start"] + [n["id"] for n in flow_nodes]
    state, back = {}, set()

    def dfs(u):
        state[u] = 1
        for v in succ.get(u, []):
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    sys.setrecursionlimit(10000)
    for u in order:
        if u not in state:
            dfs(u)
    rank = {n["id"]: 0 for n in flow_nodes}
    for _ in range(len(flow_nodes)):           # longest path on the DAG (Bellman-style, small graphs)
        changed = False
        for u, vs in succ.items():
            for v in vs:
                if (u, v) not in back and rank.get(v, 0) < rank.get(u, 0) + 1:
                    rank[v] = rank.get(u, 0) + 1
                    changed = True
        if not changed:
            break
    # rows inside each lane: nodes sharing a lane and a column stack downwards
    sub, lane_rows = {}, {}
    used = {}
    for n in sorted(flow_nodes, key=lambda n: (rank[n["id"]], order.index(n["id"]))):
        k = (n["lane"], rank[n["id"]])
        sub[n["id"]] = used.get(k, 0)
        used[k] = sub[n["id"]] + 1
        lane_rows[n["lane"]] = max(lane_rows.get(n["lane"], 1), used[k])
    # boundary events that leave downwards need room under their host
    lanes = model["lanes"]
    lane_y, y = {}, POOL_Y
    for l in lanes:
        h = lane_rows.get(l["id"], 1) * ROW_H
        lane_y[l["id"]] = (y, h)
        y += h
    pool_h = y - POOL_Y
    max_rank = max(rank.values()) if rank else 0
    x0 = POOL_X + 2 * LABEL_W + 50
    pool_w = (x0 - POOL_X) + (max_rank + 1) * COL_W + 20
    box = {}
    for n in flow_nodes:
        w, h = size(n)
        cx = x0 + rank[n["id"]] * COL_W + TASK_W / 2
        ly, _ = lane_y[n["lane"]]
        cy = ly + sub[n["id"]] * ROW_H + ROW_H / 2
        box[n["id"]] = (cx - w / 2, cy - h / 2, w, h)
    per_host = {}
    for n in model["nodes"]:
        if n["type"] == "boundary":
            hx, hy, hw, hh = box[n["attachedTo"]]
            i = per_host.get(n["attachedTo"], 0)
            per_host[n["attachedTo"]] = i + 1
            cx = hx + hw - 22 - i * 40
            box[n["id"]] = (cx - EV / 2, hy + hh - EV / 2, EV, EV)
    ext, ey = {}, POOL_Y + pool_h + EXT_GAP
    for p in model.get("participants", []):
        ext[p["id"]] = (POOL_X, ey, pool_w, EXT_H)
        ey += EXT_H + 30
    return {"rank": rank, "back": back, "box": box, "lanes": lane_y, "pool": (POOL_X, POOL_Y, pool_w, pool_h),
            "ext": ext, "host": host}


def waypoints(f, L, nodes):
    s, t = f[0], f[1]
    sx, sy, sw, sh = L["box"][s]
    tx, ty, tw, th = L["box"][t]
    tcy = ty + th / 2
    if nodes[s]["type"] == "boundary":
        bx, by = sx + sw / 2, sy + sh
        drop = by + 8
        if tcy > drop and tx > bx:
            return [(bx, by), (bx, tcy), (tx, tcy)]
        mx = tx - 25 if tx > bx else tx + tw / 2
        if tx > bx:
            return [(bx, by), (bx, drop), (mx, drop), (mx, tcy), (tx, tcy)]
        return [(bx, by), (bx, drop), (mx, drop), (mx, ty + th)]
    src = L["host"].get(s, s)
    if (src, t) in L["back"] or L["rank"][t] <= L["rank"][src]:
        # loops go over the top: boundary events and their labels hang below the shapes
        high = min(sy, ty) - 18
        return [(sx + sw / 2, sy), (sx + sw / 2, high), (tx + tw / 2, high), (tx + tw / 2, ty)]
    scy = sy + sh / 2
    if abs(scy - tcy) < 1:
        return [(sx + sw, scy), (tx, tcy)]
    mx = tx - 30       # bend in the gap before the target's column, never through a shape
    return [(sx + sw, scy), (mx, scy), (mx, tcy), (tx, tcy)]


# ---------------------------------------------------------------- XML

def esc(s):
    return html.escape(str(s), quote=True)


def label(n):
    name = n.get("name", "")
    if n.get("n"):
        return "%s. %s" % (n["n"], name)
    if n["type"] == "boundary" and re.match(r"^X\d+$", n["id"]):
        return "%s. %s" % (n["id"], name)
    return name


def event_def(n, i):
    ev = n.get("event", "none")
    if ev in ("none", "") or ev not in EV_DEF:
        return ""
    if ev == "timer" and n.get("timer"):
        return ('<bpmn:timerEventDefinition id="%s_def"><bpmn:timeDuration xsi:type="bpmn:tFormalExpression">%s'
                '</bpmn:timeDuration></bpmn:timerEventDefinition>' % (n["id"], esc(n["timer"])))
    return '<bpmn:%s id="%s_def" />' % (EV_DEF[ev], n["id"])


def build_xml(text, declaration=True):
    """BP file text → (xml string, model) ; raises ValueError on a bad model."""
    model, err = model_of(text)
    if err:
        raise ValueError(err)
    errs = validate(model)
    if errs:
        raise ValueError("; ".join(errs))
    nodes = {n["id"]: n for n in model["nodes"]}
    docs = docs_of(text)
    L = layout(model)
    bp = re.sub(r"[^A-Za-z0-9_]", "_", model.get("id", "BP"))
    proc, coll, part = "Process_" + bp, "Collab_" + bp, "Pool_" + bp
    flows = [("Flow_%d" % (i + 1), f) for i, f in enumerate(model.get("flows", []))]
    msgs = [("Msg_%d" % (i + 1), m) for i, m in enumerate(model.get("messages", []))]
    inc, out = {}, {}
    for fid, f in flows:
        out.setdefault(f[0], []).append(fid)
        inc.setdefault(f[1], []).append(fid)

    x = []
    if declaration:
        x.append('<?xml version="1.0" encoding="UTF-8"?>')
    x.append('<bpmn:definitions xmlns:bpmn="%s" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
             'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:di="http://www.omg.org/spec/DD/20100524/DI" '
             'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" id="Defs_%s" '
             'targetNamespace="http://example.com/business-processes">' % (NS, bp))
    x.append('  <bpmn:collaboration id="%s">' % coll)
    x.append('    <bpmn:participant id="%s" name="%s" processRef="%s" />'
             % (part, esc("%s · %s" % (model.get("id", ""), model.get("name", ""))), proc))
    for p in model.get("participants", []):
        x.append('    <bpmn:participant id="%s" name="%s" />' % (p["id"], esc(p["name"])))
    for mid, m in msgs:
        x.append('    <bpmn:messageFlow id="%s" name="%s" sourceRef="%s" targetRef="%s" />'
                 % (mid, esc(m[2] if len(m) > 2 else ""), m[0], m[1]))
    x.append('  </bpmn:collaboration>')
    x.append('  <bpmn:process id="%s" name="%s" isExecutable="false">' % (proc, esc(model.get("name", ""))))
    x.append('    <bpmn:laneSet id="LaneSet_%s">' % bp)
    for l in model["lanes"]:
        x.append('      <bpmn:lane id="%s" name="%s">' % (l["id"], esc(l["name"])))
        for n in model["nodes"]:
            lane = nodes[n["attachedTo"]]["lane"] if n["type"] == "boundary" else n["lane"]
            if lane == l["id"]:
                x.append('        <bpmn:flowNodeRef>%s</bpmn:flowNodeRef>' % n["id"])
        x.append('      </bpmn:lane>')
    x.append('    </bpmn:laneSet>')
    for n in model["nodes"]:
        t = n["type"]
        if t == "start":
            tag = "startEvent"
        elif t == "end":
            tag = "endEvent"
        elif t == "task":
            tag = TASK_TAG[n.get("task", "none")]
        elif t == "call":
            tag = "callActivity"
        elif t in GW_TAG:
            tag = GW_TAG[t]
        elif t == "catch":
            tag = "intermediateCatchEvent"
        elif t == "throw":
            tag = "intermediateThrowEvent"
        else:
            tag = "boundaryEvent"
        attrs = 'id="%s" name="%s"' % (n["id"], esc(label(n)))
        if t == "call" and n.get("calls"):
            attrs += ' calledElement="%s"' % esc(n["calls"])
        if t == "boundary":
            attrs += ' attachedToRef="%s"' % n["attachedTo"]
            if n.get("interrupting") is False:
                attrs += ' cancelActivity="false"'
        x.append('    <bpmn:%s %s>' % (tag, attrs))
        doc = n.get("doc") or docs.get(n.get("n") or n["id"])
        if doc:
            x.append('      <bpmn:documentation>%s</bpmn:documentation>' % esc(doc))
        for fid in inc.get(n["id"], []):
            x.append('      <bpmn:incoming>%s</bpmn:incoming>' % fid)
        for fid in out.get(n["id"], []):
            x.append('      <bpmn:outgoing>%s</bpmn:outgoing>' % fid)
        if t in ("start", "end", "catch", "throw", "boundary"):
            d = event_def(n, 0)
            if d:
                x.append('      ' + d)
        x.append('    </bpmn:%s>' % tag)
    for fid, f in flows:
        name = ' name="%s"' % esc(f[2]) if len(f) > 2 and f[2] else ""
        x.append('    <bpmn:sequenceFlow id="%s"%s sourceRef="%s" targetRef="%s" />' % (fid, name, f[0], f[1]))
    x.append('  </bpmn:process>')

    # diagram interchange
    def bounds(b):
        return '<dc:Bounds x="%d" y="%d" width="%d" height="%d" />' % tuple(round(v) for v in b)

    def wps(pts):
        return "".join('<di:waypoint x="%d" y="%d" />' % (round(a), round(b)) for a, b in pts)

    x.append('  <bpmndi:BPMNDiagram id="Diagram_%s">' % bp)
    x.append('    <bpmndi:BPMNPlane id="Plane_%s" bpmnElement="%s">' % (bp, coll))
    x.append('      <bpmndi:BPMNShape id="%s_di" bpmnElement="%s" isHorizontal="true">%s</bpmndi:BPMNShape>'
             % (part, part, bounds(L["pool"])))
    px, _, pw, _ = L["pool"]
    for l in model["lanes"]:
        ly, lh = L["lanes"][l["id"]]
        x.append('      <bpmndi:BPMNShape id="%s_di" bpmnElement="%s" isHorizontal="true">%s</bpmndi:BPMNShape>'
                 % (l["id"], l["id"], bounds((px + LABEL_W, ly, pw - LABEL_W, lh))))
    for n in model["nodes"]:
        extra = ' isMarkerVisible="true"' if n["type"] == "xor" else ""
        x.append('      <bpmndi:BPMNShape id="%s_di" bpmnElement="%s"%s>%s</bpmndi:BPMNShape>'
                 % (n["id"], n["id"], extra, bounds(L["box"][n["id"]])))
    for p in model.get("participants", []):
        x.append('      <bpmndi:BPMNShape id="%s_di" bpmnElement="%s" isHorizontal="true">%s</bpmndi:BPMNShape>'
                 % (p["id"], p["id"], bounds(L["ext"][p["id"]])))
    for fid, f in flows:
        x.append('      <bpmndi:BPMNEdge id="%s_di" bpmnElement="%s">%s</bpmndi:BPMNEdge>'
                 % (fid, fid, wps(waypoints(f, L, nodes))))
    slot = {}
    for mid, m in msgs:
        node = m[1] if m[0] in L["ext"] else m[0]
        pool = m[0] if m[0] in L["ext"] else m[1]
        bx, by, bw, bh = L["box"][node]
        i = slot.get(node, 0)
        slot[node] = i + 1
        mx = bx + bw / 2 + (i - 0.5) * 16 if bw > EV else bx + bw / 2
        top = L["ext"][pool][1]
        pts = [(mx, by + bh), (mx, top)]
        below = [b for k, b in L["box"].items() if k != node and b[1] > by + bh
                 and b[0] - 4 < mx < b[0] + b[2] + 4]
        if below:          # a shape in a lower lane is in the way: step aside into the column gap
            gx = bx + bw / 2 + TASK_W / 2 + (COL_W - TASK_W) / 2 + (i - 0.5) * 8
            yy = by + bh + 10
            pts = [(mx, by + bh), (mx, yy), (gx, yy), (gx, top)]
        if m[0] in L["ext"]:
            pts.reverse()
        x.append('      <bpmndi:BPMNEdge id="%s_di" bpmnElement="%s">%s</bpmndi:BPMNEdge>' % (mid, mid, wps(pts)))
    x.append('    </bpmndi:BPMNPlane>')
    x.append('  </bpmndi:BPMNDiagram>')
    x.append('</bpmn:definitions>')
    return "\n".join(x) + "\n", model


# ---------------------------------------------------------------- viewer

D2JS = "https://esm.sh/@d2lang/d2@0.3.0"
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs"


def block(text, lang):
    m = re.search(r"```" + lang + r"\s*\n(.*?)```", text, re.S)
    return m.group(1) if m else ""


def text_diagrams(folder):
    """LC / INT maps and the index landscape: their D2 block (main) and Mermaid block (fallback)."""
    out = []
    for f in [os.path.join(folder, "index.md")] + sorted(glob.glob(os.path.join(folder, "LC-*.md"))) \
            + sorted(glob.glob(os.path.join(folder, "INT-*.md"))):
        if os.path.isfile(f):
            d = text_diagram(os.path.basename(f), open(f, encoding="utf-8").read())
            if d:
                out.append(d)
    return out


def text_diagram(fname, t):
    """One LC / INT / index file's text → a viewer entry, or None when it has no diagram block."""
    d2, mm = block(t, "d2"), block(t, "mermaid")
    if not d2 and not mm:
        return None
    h = re.search(r"^#\s+(.+)$", t, re.M)
    name = h.group(1).strip() if h else fname
    if fname == "index.md":
        name = "Landscape — how the processes fit together"
    return {"file": fname, "name": name, "kind": "d2", "d2": d2, "mermaid": mm}


def viewer_html(diagrams, title="Business processes"):
    """diagrams: BPMN entries (file, name, xml) or dicts {file, name, kind: bpmn|d2, xml | d2 + mermaid}.
    BPMN renders with bpmn-js; D2 with D2.js (needs the page served over http), falling back to the
    Mermaid block (works from file:// and is what GitHub shows)."""
    items = []
    for d in diagrams:
        if isinstance(d, dict):
            items.append(d)
        else:
            items.append({"file": d[0], "name": d[1], "kind": "bpmn", "xml": d[2]})
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>%(title)s</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  html, body { margin: 0; height: 100%%; font: 14px/1.45 system-ui, sans-serif; color: #1d2733; }
  header { display: flex; gap: 12px; align-items: center; padding: 8px 14px; border-bottom: 1px solid #d8dde3; flex-wrap: wrap; }
  header h1 { font-size: 15px; margin: 0 8px 0 0; }
  select, button { font: inherit; padding: 3px 8px; }
  main { display: flex; height: calc(100%% - 47px); }
  #canvas, #svgbox { flex: 1; min-width: 0; }
  #svgbox { overflow: auto; padding: 16px; display: none; }
  #svgbox svg { max-width: 100%%; height: auto; }
  aside { width: 340px; border-left: 1px solid #d8dde3; padding: 12px 14px; overflow: auto; background: #fafbfc; }
  aside h2 { font-size: 14px; margin: 0 0 6px; }
  aside pre { white-space: pre-wrap; font: inherit; margin: 0; }
  .hint { color: #5b6672; }
  .note { color: #8a5a00; background: #fff7e0; border: 1px solid #f1d58a; padding: 6px 10px; border-radius: 6px; margin-bottom: 10px; font-size: 13px; }
  #err { color: #b42318; padding: 14px; }
</style>
</head>
<body>
<header>
  <h1>%(title)s</h1>
  <select id="pick"></select>
  <button id="fit">Fit</button>
  <a id="dl" download>Download</a>
  <span class="hint" id="hint"></span>
</header>
<main>
  <div id="canvas"></div>
  <div id="svgbox"></div>
  <aside><h2 id="t">Details</h2><pre id="d" class="hint">Click a step, gateway or event.</pre></aside>
</main>
<script src="%(cdn)s"></script>
<script type="module">
const DIAGRAMS = %(data)s;
const pick = document.getElementById('pick');
DIAGRAMS.forEach((d, i) => { const o = document.createElement('option'); o.value = i;
  o.textContent = (d.kind === 'bpmn' ? 'BPMN · ' : 'D2 · ') + d.name; pick.appendChild(o); });
const canvas = document.getElementById('canvas'), box = document.getElementById('svgbox');
const viewer = new BpmnJS({ container: '#canvas' });
viewer.get('eventBus').on('element.click', e => {
  const bo = e.element.businessObject || {};
  document.getElementById('t').textContent = bo.name || bo.id || 'Details';
  const doc = (bo.documentation || []).map(x => x.text).join('\\n');
  const d = document.getElementById('d');
  d.textContent = doc || 'No explanation recorded for this element.';
  d.className = doc ? '' : 'hint';
});
let d2 = null, d2Broken = location.protocol === 'file:', mermaid = null, n = 0;
async function renderD2(src) {
  if (d2Broken) throw new Error('file');
  if (!d2) { const m = await import('%(d2js)s'); d2 = new m.D2(); }
  return await Promise.race([d2.renderSVG(src, { pad: 24 }),
    new Promise((_, no) => setTimeout(() => no(new Error('timeout')), 20000))]);
}
async function renderMermaid(src) {
  if (!mermaid) { mermaid = (await import('%(mermaid)s')).default; mermaid.initialize({ startOnLoad: false, theme: 'neutral' }); }
  return (await mermaid.render('m' + (++n), src)).svg;
}
function download(text, name, type) {
  const a = document.getElementById('dl');
  a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name;
}
async function show(i) {
  const d = DIAGRAMS[i];
  location.hash = encodeURIComponent(d.file);
  if (d.kind === 'bpmn') {
    canvas.style.display = ''; box.style.display = 'none';
    document.getElementById('hint').textContent = 'Scroll to zoom · drag to pan · click a step for details';
    try {
      await viewer.importXML(d.xml);
      viewer.get('canvas').zoom('fit-viewport');
      download(d.xml, d.file, 'application/xml');
    } catch (err) {
      canvas.innerHTML = '<div id="err">Could not render ' + d.file + ': ' + err.message + '</div>';
    }
    return;
  }
  canvas.style.display = 'none'; box.style.display = 'block';
  document.getElementById('hint').textContent = 'Explanations: the tables in ' + d.file;
  document.getElementById('t').textContent = d.name;
  document.getElementById('d').textContent = 'States / messages and their sources are in the tables of ' + d.file + '.';
  box.innerHTML = '<p class="hint">Rendering…</p>';
  let svg = '', note = '';
  if (d.d2) {
    try { svg = await renderD2(d.d2); }
    catch (e) {
      if (e.message !== 'file') d2Broken = true;
      note = location.protocol === 'file:'
        ? 'D2 needs this page served over http (run bpmn_build.py --serve, or open it with VS Code Live Preview). Showing the Mermaid version.'
        : 'D2 could not render here (' + e.message + '). Showing the Mermaid version.';
    }
  }
  if (!svg && d.mermaid) {
    try { svg = await renderMermaid(d.mermaid); } catch (e) { note += ' Mermaid failed too: ' + e.message; }
  }
  box.innerHTML = (note ? '<div class="note"></div>' : '') + (svg || '<div id="err">Nothing to show.</div>');
  if (note) box.querySelector('.note').textContent = note;
  download(svg || d.d2 || d.mermaid, d.file.replace(/\.md$/, '.svg'), 'image/svg+xml');
}
pick.onchange = () => show(+pick.value);
document.getElementById('fit').onclick = () => {
  if (canvas.style.display !== 'none') viewer.get('canvas').zoom('fit-viewport');
  else { const s = box.querySelector('svg'); if (s) s.style.maxWidth = s.style.maxWidth ? '' : '100%%'; }
};
const start = Math.max(0, DIAGRAMS.findIndex(d => encodeURIComponent(d.file) === location.hash.slice(1)));
pick.value = start;
if (DIAGRAMS.length) show(start);
</script>
</body>
</html>
""" % {"title": esc(title), "cdn": BPMNJS, "d2js": D2JS, "mermaid": MERMAID, "data": data}


def serve(folder, port=8765):
    """Serve the business-processes folder over http on localhost (D2 renders only over http)."""
    import functools
    import http.server
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=folder)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    print("open http://localhost:%d/bpmn-viewer.html  (Ctrl+C to stop)" % port, flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


# ---------------------------------------------------------------- main

def main():
    args = sys.argv[1:]
    if "--serve" in args:
        folder = next((a for a in args if a != "--serve" and not a.isdigit()), "") or \
            os.path.join(ROOT, out_folder(), "business-processes")
        folder = folder if os.path.isabs(folder) else os.path.join(ROOT, folder)
        port = int(next((a for a in args if a.isdigit()), "8765"))
        return serve(folder, port)
    targets = args or [os.path.join(ROOT, out_folder(), "business-processes")]
    files = []
    for t in targets:
        t = t if os.path.isabs(t) else os.path.join(ROOT, t)
        if os.path.isdir(t):
            files += sorted(glob.glob(os.path.join(t, "BP-*.md")))
        elif os.path.isfile(t):
            files.append(t)
    if not files:
        print("bpmn_build: no BP-*.md maps found in %s" % ", ".join(targets))
        return 1
    folders, bad = set(), 0
    for f in files:
        name = os.path.relpath(f, ROOT)
        try:
            xml, _ = build_xml(open(f, encoding="utf-8").read())
        except ValueError as e:
            bad += 1
            print("✗ %s\n    - %s" % (name, str(e).replace("; ", "\n    - ")))
            continue
        dst = f[:-3] + ".bpmn"
        with open(dst, "w", encoding="utf-8") as fh:
            fh.write(xml)
        folders.add(os.path.dirname(f))
        print("✓ %s → %s" % (name, os.path.basename(dst)))
    for d in sorted(folders):
        diagrams = []
        for b in sorted(glob.glob(os.path.join(d, "BP-*.bpmn"))):
            x = open(b, encoding="utf-8").read()
            m = re.search(r'<bpmn:participant id="Pool_[^"]*" name="([^"]*)"', x)
            diagrams.append((os.path.basename(b), html.unescape(m.group(1)) if m else os.path.basename(b), x))
        extra = text_diagrams(d)
        with open(os.path.join(d, "bpmn-viewer.html"), "w", encoding="utf-8") as fh:
            fh.write(viewer_html(diagrams + extra))
        print("✓ %s (%d process(es), %d D2 diagram(s))" % (os.path.relpath(os.path.join(d, "bpmn-viewer.html"), ROOT),
                                                         len(diagrams), len(extra)))
    print("bpmn_build: %d built, %d with model errors" % (len(files) - bad, bad))
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
