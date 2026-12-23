#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — BPMN 2.0 builder for business-process maps.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/bpm/scripts/bpmn_build.py" [BP-file-or-folder ...]   default: <output>/business-processes/

For every BP-*.md that holds a "## BPMN model" ```json block, writes next to it:
  BP-NNN-<slug>.bpmn     BPMN 2.0 XML with diagram layout (BPMNDI), opens in Camunda
                         Modeler, the VS Code "BPMN Editor" extension, demo.bpmn.io
and, once per folder:
  bpmn-viewer.html       every diagram in one page: BPMN processes drawn by the page itself as SVG
                         swimlanes (no internet, works from file://; click a step for its
                         explanation, rule and source; bpmn-js stays as an optional second view)
                         and the LC / INT / landscape
                         D2 diagrams (D2.js; served over http — `--serve` — else their Mermaid
                         fallback). `bpmn_build.py --serve [folder] [port]` serves the folder on
                         localhost

The model is the single source: step numbers, lanes, gateways, exceptions. Each node's
<documentation> is filled from the BP file's Steps / Exceptions row with the same number.
Layout is computed once from the text: labels wrap to ~180 px, boxes / columns / lanes grow to fit,
edges are routed around boxes and their labels get a free spot. The same boxes go into the .bpmn
(BPMNDI incl. label bounds) and the HTML. `overlaps()` lists any boxes that still overlap.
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
import math
import os
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
NS = "http://www.omg.org/spec/BPMN/20100524/MODEL"

TASK_W, TASK_H = 110, 80       # minimum task box; real size grows with the wrapped label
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


# ---------------------------------------------------------------- text measuring

FONT, LH = 13, 16            # node text size and line height (px)
TASK_WRAP = 168              # a task's text wraps at this width (box = text + 16, at most ~184)
LABEL_WRAP = 140             # outside labels of events and gateways
EDGE_WRAP = 130              # gateway conditions and message names
BOUND_WRAP = 110             # boundary-event labels
_NARROW = set("iljtfI.,:;'|!()[]/\\ -\"`")


def _cw(ch, px):
    if unicodedata.combining(ch):
        return 0.0
    if ch == " ":
        return .28 * px
    if ch in _NARROW:
        return .32 * px
    if ch in "MW@%":
        return .90 * px
    if ch in "mw":
        return .84 * px
    if ch.isupper():
        return .68 * px
    return .56 * px


def tw(s, px=FONT):
    """Width estimate in px; deliberately a little wide, so the browser never needs more lines."""
    return int(math.ceil(sum(_cw(c, px) for c in unicodedata.normalize("NFC", s)) * 1.07))


def wrap(text, maxw, px=FONT):
    """Greedy word wrap on the width estimate; a word longer than the line is cut."""
    lines = []
    for para in str(text).split("\n"):
        cur = ""
        for word in para.split():
            while tw(word, px) > maxw and len(word) > 1:
                k = len(word)
                while k > 1 and tw(word[:k], px) > maxw:
                    k -= 1
                if cur:
                    lines.append(cur)
                    cur = ""
                lines.append(word[:k])
                word = word[k:]
            cand = (cur + " " + word) if cur else word
            if tw(cand, px) <= maxw:
                cur = cand
            else:
                lines.append(cur)
                cur = word
        lines.append(cur)
    return lines or [""]


def even(v):
    return int(math.ceil(v / 2.0)) * 2


def tbox(lines, px=FONT):
    """(w, h) of a block of text lines with a little padding."""
    return even(max(tw(l, px) for l in lines) + 8), len(lines) * LH + 6


# ---------------------------------------------------------------- layout

def size(n):
    t = n["type"]
    if t in ("task", "call"):
        return TASK_W, TASK_H
    if t in GW_TAG:
        return GW, GW
    return EV, EV


def _hit(p, q, b, m=2):
    """Does the axis-aligned segment p-q cross box b (grown by m px)?"""
    x, y, w, h = b
    x0, x1 = min(p[0], q[0]), max(p[0], q[0])
    y0, y1 = min(p[1], q[1]), max(p[1], q[1])
    return x1 > x - m and x0 < x + w + m and y1 > y - m and y0 < y + h + m


def _same_line(p, q, r, s):
    """Do two axis-aligned segments run along each other (shared stretch longer than 2 px)?"""
    if abs(p[1] - q[1]) < 1 and abs(r[1] - s[1]) < 1 and abs(p[1] - r[1]) < 3:
        return min(max(p[0], q[0]), max(r[0], s[0])) - max(min(p[0], q[0]), min(r[0], s[0])) > 2
    if abs(p[0] - q[0]) < 1 and abs(r[0] - s[0]) < 1 and abs(p[0] - r[0]) < 3:
        return min(max(p[1], q[1]), max(r[1], s[1])) - max(min(p[1], q[1]), min(r[1], s[1])) > 2
    return False


def _clean(pts):
    out = []
    for p in pts:
        p = (int(round(p[0])), int(round(p[1])))
        if out and out[-1] == p:
            continue
        out.append(p)
    i = 1
    while i < len(out) - 1:       # drop a middle point on a straight run
        a, b, c = out[i - 1], out[i], out[i + 1]
        if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
            del out[i]
        else:
            i += 1
    return out


def layout(model):
    """Text-aware layout. Every box is measured from its wrapped label, columns are as wide as their
    widest node (plus the room edge labels need), lanes as tall as their tallest row. Edges are routed
    around the boxes and every label gets a free place. Deterministic."""
    nodes = {n["id"]: n for n in model["nodes"]}
    parts = {p["id"]: p for p in model.get("participants", [])}
    flow_nodes = [n for n in model["nodes"] if n["type"] != "boundary"]
    host = {n["id"]: n["attachedTo"] for n in model["nodes"] if n["type"] == "boundary"}
    flows = model.get("flows", [])
    succ = {}
    for f in flows:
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
    for _ in range(len(flow_nodes)):           # longest path on the DAG (small graphs)
        changed = False
        for u, vs in succ.items():
            for v in vs:
                if (u, v) not in back and rank.get(v, 0) < rank.get(u, 0) + 1:
                    rank[v] = rank.get(u, 0) + 1
                    changed = True
        if not changed:
            break
    # rows inside each lane: nodes sharing a lane and a column stack downwards
    sub, lane_rows, used = {}, {}, {}
    for n in sorted(flow_nodes, key=lambda n: (rank[n["id"]], order.index(n["id"]))):
        k = (n["lane"], rank[n["id"]])
        sub[n["id"]] = used.get(k, 0)
        used[k] = sub[n["id"]] + 1
        lane_rows[n["lane"]] = max(lane_rows.get(n["lane"], 1), used[k])

    # ---- measure every node and its label
    msg_nodes = set()
    for m in model.get("messages", []):
        msg_nodes.add(m[1] if m[0] in parts else m[0])
    bounds_of = {}
    for n in model["nodes"]:
        if n["type"] == "boundary":
            bounds_of.setdefault(n["attachedTo"], []).append(n)
    info = {}
    for n in flow_nodes:
        t, text = n["type"], label(n)
        d = {"n": n}
        if t in ("task", "call"):
            lines = wrap(text, TASK_WRAP)
            nb = len(bounds_of.get(n["id"], []))
            d["lines"] = lines
            d["w"] = max(TASK_W, even(max(tw(l) for l in lines) + 16), 44 + 40 * max(nb - 1, 0) + 44)
            d["h"] = max(TASK_H, even(len(lines) * LH + 24))
            d["l"] = d["r"] = d["w"] // 2
            d["t"] = d["b"] = d["h"] // 2
        elif t in GW_TAG:
            lines = wrap(text, LABEL_WRAP) if n.get("name") else []
            lw, lh = tbox(lines) if lines else (0, 0)
            d.update(lines=lines, w=GW, h=GW, lw=lw, lh=lh, l=max(GW // 2, lw + 4) if lines else GW // 2,
                     r=GW // 2, t=max(GW // 2, 26 + lh), b=GW // 2)
        else:
            lines = wrap(text, LABEL_WRAP) if n.get("name") or n.get("n") else []
            lw, lh = tbox(lines) if lines else (0, 0)
            right = n["id"] in msg_nodes          # the message line leaves downwards: keep the label beside it
            d.update(lines=lines, w=EV, h=EV, lw=lw, lh=lh, right=right, t=EV // 2, b=EV // 2 + (lh + 4 if lines else 0))
            if right:
                d["l"], d["r"] = EV // 2, max(EV // 2, 6 + lw)
            else:
                d["l"] = d["r"] = max(EV // 2, lw // 2 + 1)
        info[n["id"]] = d
    for hid, bl in bounds_of.items():       # boundary-event labels hang under the host
        h = info[hid]
        stack = 0
        for i, b in enumerate(bl):
            lines = wrap(label(b), BOUND_WRAP) if b.get("name") else []
            lw, lh = tbox(lines) if lines else (0, 0)
            info[b["id"]] = {"n": b, "lines": lines, "w": EV, "h": EV, "lw": lw, "lh": lh, "i": i, "stack": stack}
            stack += lh + 2 if lines else 0
            h["l"] = max(h["l"], lw + 25 + 40 * i - h["w"] // 2)
        h["b"] = h["h"] // 2 + 20 + stack + 8
    # edge labels
    elines = {}
    for i, f in enumerate(flows):
        if len(f) > 2 and f[2]:
            elines[("f", i)] = wrap(f[2], EDGE_WRAP)
    for i, m in enumerate(model.get("messages", [])):
        if len(m) > 2 and m[2]:
            elines[("m", i)] = wrap(m[2], EDGE_WRAP)
    ebox = {k: tbox(v) for k, v in elines.items()}

    # ---- columns
    max_rank = max(rank.values()) if rank else 0
    col_l = {j: max([info[i]["l"] for i in rank if rank[i] == j] or [20]) for j in range(max_rank + 1)}
    col_r = {j: max([info[i]["r"] for i in rank if rank[i] == j] or [20]) for j in range(max_rank + 1)}
    gap = {j: 52 for j in range(max_rank + 1)}
    for i, f in enumerate(flows):
        if ("f", i) in ebox:
            j = rank[host.get(f[0], f[0])]
            gap[j] = max(gap[j], 44 + ebox[("f", i)][0])
    # pool and lane name strips take 2 lines of 12 px
    x0 = POOL_X + 2 * LABEL_W + 28
    col_start, col_cx, col_end, x = {}, {}, {}, x0
    for j in range(max_rank + 1):
        col_start[j] = x
        col_cx[j] = x + col_l[j]
        col_end[j] = col_cx[j] + col_r[j]
        x = col_end[j] + gap[j]
    pool_w = col_end[max_rank] + 40 - POOL_X
    n_ext = len(parts)
    if n_ext:
        pool_w = max(pool_w, n_ext * 150 + (n_ext - 1) * 20 + 20)

    # ---- rows and lanes
    CH = 28                                # room for loop / detour channels at the top and bottom of a lane
    row_t, row_b = {}, {}
    for n in flow_nodes:
        k = (n["lane"], sub[n["id"]])
        row_t[k] = max(row_t.get(k, 0), info[n["id"]]["t"])
        row_b[k] = max(row_b.get(k, 0), info[n["id"]]["b"])
    lanes = model["lanes"]
    lane_y, row_cy, y = {}, {}, POOL_Y
    for li, l in enumerate(lanes):
        yy = y + CH
        for r in range(lane_rows.get(l["id"], 1)):
            t, b = row_t.get((l["id"], r), 40), row_b.get((l["id"], r), 40)
            yy += 14 + t
            row_cy[(l["id"], r)] = yy
            yy += b + 14
        h = yy + CH - y
        h = max(h, int(tw(l["name"], 12) / 2.0) + 24)
        lane_y[l["id"]] = (y, h)
        y += h
    pname = "%s · %s" % (model.get("id", ""), model.get("name", ""))
    need = int(tw(pname, 12) / 2.0) + 24
    if y - POOL_Y < need:                  # a long process name still fits the pool strip
        l = lanes[-1]
        lane_y[l["id"]] = (lane_y[l["id"]][0], lane_y[l["id"]][1] + need - (y - POOL_Y))
        y = POOL_Y + need
    pool_h = y - POOL_Y

    # ---- shapes and labels
    box, lbl = {}, {}
    for n in flow_nodes:
        d = info[n["id"]]
        cx, cy = col_cx[rank[n["id"]]], row_cy[(n["lane"], sub[n["id"]])]
        w, h = d["w"], d["h"]
        box[n["id"]] = (cx - w // 2, cy - h // 2, w, h)
        if n["type"] in GW_TAG and d["lines"]:
            lbl[n["id"]] = (cx - 3 - d["lw"], cy - 26 - d["lh"], d["lw"], d["lh"])
        elif n["type"] in ("start", "end", "catch", "throw") and d["lines"]:
            lbl[n["id"]] = (cx + 6 if d["right"] else cx - d["lw"] // 2, cy + EV // 2 + 2, d["lw"], d["lh"])
    for hid, bl in bounds_of.items():
        hx, hy, hw, hh = box[hid]
        for b in bl:
            d = info[b["id"]]
            bx = hx + hw - 22 - 40 * d["i"]
            box[b["id"]] = (bx - EV // 2, hy + hh - EV // 2, EV, EV)
            if d["lines"]:
                lbl[b["id"]] = (bx - 3 - d["lw"], hy + hh + EV // 2 + 2 + d["stack"], d["lw"], d["lh"])
    ext = {}
    pool_x = POOL_X
    if n_ext:
        each = (pool_w - (n_ext - 1) * 20) // n_ext
        ext_lines = {pid: wrap(p["name"], each - 24) for pid, p in parts.items()}
        ext_h = max([len(v) * LH + 20 for v in ext_lines.values()] + [EXT_H])
        n_msg = len(model.get("messages", []))
        top_gap = 30 + 8 * n_msg + max([ebox[k][1] for k in ebox if k[0] == "m"] or [0])
        ey = POOL_Y + pool_h + top_gap
        for i, p in enumerate(model.get("participants", [])):
            ext[p["id"]] = (POOL_X + i * (each + 20), ey, each, ext_h)
    else:
        ext_lines, top_gap = {}, 0

    # ---- obstacles: every shape and label a line or a new label must stay clear of
    obst = []                      # (owner, box)
    for nid, b in box.items():
        obst.append((nid, b))
    for nid, b in lbl.items():
        obst.append(("L:" + nid, b))
    lane_top = {l["id"]: lane_y[l["id"]][0] for l in lanes}
    lane_bot = {l["id"]: lane_y[l["id"]][0] + lane_y[l["id"]][1] for l in lanes}

    def lane_of(nid):
        n = nodes[host.get(nid, nid)]
        return n["lane"]

    def hits(pts, ignore):
        c = 0
        for p, q in zip(pts, pts[1:]):
            for owner, b in obst:
                if owner in ignore:
                    continue
                if _hit(p, q, b):
                    c += 1
        return c

    routes, taken = {}, {}         # flow index -> points; source id -> segments already used
    mx_slot, ch_used = {}, {}

    def clash(src, pts):
        n = 0
        for p, q in zip(pts, pts[1:]):
            for r, s in taken.get(src, []):
                if _same_line(p, q, r, s):
                    n += 1
        return n

    def channel(lane, top, key):
        k = ch_used.get((lane, top), 0)
        ch_used[(lane, top)] = k + 1
        return (lane_top[lane] + 9 + 7 * (k % 3)) if top else (lane_bot[lane] - 9 - 7 * (k % 3))

    def pick(src, cands, ignore):
        best = None
        for pts in cands:
            pts = _clean(pts)
            score = hits(pts, ignore) * 10 + clash(src, pts) * 10 + len(pts)
            if best is None or score < best[0]:
                best = (score, pts)
            if hits(pts, ignore) == 0 and clash(src, pts) == 0:
                return pts
        return best[1]

    def route(i, f):
        s, t = f[0], f[1]
        sx, sy, sw, sh = box[s]
        tx, ty, tw_, th = box[t]
        scx, scy, tcx, tcy = sx + sw / 2.0, sy + sh / 2.0, tx + tw_ / 2.0, ty + th / 2.0
        h = host.get(s, s)
        ignore = {s, t, h}
        is_b = nodes[s]["type"] == "boundary"
        is_gw = nodes[s]["type"] in GW_TAG
        forward = rank[t] > rank[h] and (h, t) not in back
        c = []
        if forward:
            j = rank[t]
            slot = mx_slot.setdefault(t, len(mx_slot))
            span = max(1, (gap[j - 1] - 24) // 7) if j > 0 else 1
            mx = col_start[j] - 12 - 7 * (slot % span)
            x1 = col_end[rank[h]] + 10 + 6 * (i % 3)
            if is_b:
                bb = sy + sh
                c.append([(scx, bb), (scx, tcy), (tx, tcy)] if tcy > bb + 4 and tx > scx else [(scx, bb)])
                yy = bb + 8 + 7 * info[s]["i"]
                c.append([(scx, bb), (scx, yy), (mx, yy), (mx, tcy), (tx, tcy)])
                for top in (False, True):
                    ch = channel(lane_of(s), top, i)
                    c.append([(scx, bb), (scx, ch), (mx, ch), (mx, tcy), (tx, tcy)])
                return pick(s, [p for p in c if len(p) > 1], ignore)
            right = (sx + sw, scy)
            if abs(scy - tcy) < 1:
                c.append([right, (tx, tcy)])
            if is_gw and abs(scy - tcy) >= 1:
                vy = sy if tcy < scy else sy + sh
                c.append([(scx, vy), (scx, tcy), (tx, tcy)])
            c.append([right, (mx, scy), (mx, tcy), (tx, tcy)])
            for lane, top in ((lane_of(s), True), (lane_of(s), False), (lane_of(t), True), (lane_of(t), False)):
                ch = channel(lane, top, i)
                c.append([right, (x1, scy), (x1, ch), (mx, ch), (mx, tcy), (tx, tcy)])
            return pick(s, c, ignore)
        # loops and back edges: over the top or under the bottom of a lane, never through a shape
        order_ = ((lane_of(s), False), (lane_of(t), False), (lane_of(s), True), (lane_of(t), True)) if is_b \
            else ((lane_of(s), True), (lane_of(t), True), (lane_of(s), False), (lane_of(t), False))
        for lane, top in order_:
            ch = channel(lane, top, i)
            sy_ = sy if (ch < scy and not is_b) else (sy + sh)
            ty_ = ty if ch < tcy else ty + th
            c.append([(scx, sy_), (scx, ch), (tcx, ch), (tcx, ty_)])
        return pick(s, c, ignore)

    # edges leaving one source: straight ones first, then nearest rows first
    todo = sorted(range(len(flows)), key=lambda i: (abs((box[flows[i][0]][1] + box[flows[i][0]][3] / 2.0)
                                                      - (box[flows[i][1]][1] + box[flows[i][1]][3] / 2.0)), i))
    for i in todo:
        routes[i] = route(i, flows[i])
        taken.setdefault(flows[i][0], []).extend(zip(routes[i], routes[i][1:]))

    # ---- message flows to the external pools
    mroutes, msg_cnt = {}, {}
    for i, m in enumerate(model.get("messages", [])):
        node = m[1] if m[0] in parts else m[0]
        pid = m[0] if m[0] in parts else m[1]
        bx, by, bw, bh = box[node]
        px, py, pw, ph = ext[pid]
        k_ = msg_cnt.get(node, 0)
        msg_cnt[node] = k_ + 1
        nx = bx + bw // 2 + (k_ % 3 - 1) * 8 if bw > GW else bx + bw // 2
        tx_ = min(max(nx, px + 12), px + pw - 12)
        yj = POOL_Y + pool_h + 14 + 8 * i
        j = rank.get(host.get(node, node), 0)
        gaps_x = [col_end[j] + 10 + 5 * (i % 3), col_start[j] - 10 - 5 * (i % 3)]
        c = [[(nx, by + bh), (nx, yj), (tx_, yj), (tx_, py)]]
        for gx in gaps_x:
            c.append([(nx, by + bh), (nx, by + bh + 8), (gx, by + bh + 8), (gx, yj), (tx_, yj), (tx_, py)])
        pts = pick("msg%d" % i, c, {node, host.get(node, node)})
        mroutes[i] = pts if m[0] not in parts else list(reversed(pts))

    # ---- labels on edges: first free place along the route, never on a shape or on another label
    placed = [b for b in lbl.values()]
    elbl = {}
    allsegs = []
    for k, pts in list(((("f", i), p) for i, p in routes.items())) + list(((("m", i), p) for i, p in mroutes.items())):
        allsegs.append((k, list(zip(pts, pts[1:]))))

    def free(b, key, strict):
        for owner, ob in obst:
            if _boxes(b, ob, -2):
                return False
        for pb in placed:
            if _boxes(b, pb, -2):
                return False
        if strict:                 # also keep clear of other flows' lines
            for kk, segs in allsegs:
                if kk != key:
                    for p, q in segs:
                        if _hit(p, q, b, 0):
                            return False
        return True

    for k in sorted(ebox):
        key = k
        pts = routes[k[1]] if k[0] == "f" else mroutes[k[1]]
        lw, lh = ebox[k]
        segs = list(zip(pts, pts[1:]))
        if k[0] == "m":
            segs = [(q, p) for p, q in reversed(segs)]          # start from the pool end
        found = None
        for strict in (True, False):
            for lift in range(0, 6):
                for p, q in segs:
                    L_ = abs(q[0] - p[0]) + abs(q[1] - p[1])
                    if p[1] == q[1]:
                        if L_ < lw + 8:
                            continue
                        dx = 1 if q[0] > p[0] else -1
                        for off in range(4, L_ - lw - 3, 6):
                            x = p[0] + dx * off if dx > 0 else p[0] - off - lw
                            for yy in (p[1] - lh - 2 - lift * (lh + 2), p[1] + 3 + lift * (lh + 2)):
                                b = (x, yy, lw, lh)
                                if free(b, key, strict):
                                    found = b
                                    break
                            if found:
                                break
                    else:
                        if L_ < lh + 6:
                            continue
                        dy = 1 if q[1] > p[1] else -1
                        for off in range(3, L_ - lh - 2, 6):
                            yy = p[1] + dy * off if dy > 0 else p[1] - off - lh
                            for x in (p[0] + 5 + lift * (lw + 4), p[0] - 5 - lw - lift * (lw + 4)):
                                b = (x, yy, lw, lh)
                                if free(b, key, strict):
                                    found = b
                                    break
                            if found:
                                break
                    if found:
                        break
                if found:
                    break
            if found:
                break
        if not found:
            p, q = segs[0]
            found = (min(p[0], q[0]) + 4, min(p[1], q[1]) - lh - 2, lw, lh)
        found = tuple(int(round(v)) for v in found)
        elbl[k] = found
        placed.append(found)

    ext_lines_out = ext_lines
    return {"rank": rank, "back": back, "box": box, "lbl": lbl, "info": info, "lanes": lane_y,
            "pool": (POOL_X, POOL_Y, pool_w, pool_h), "ext": ext, "ext_lines": ext_lines_out, "host": host,
            "routes": routes, "mroutes": mroutes, "elbl": elbl, "elines": elines, "pname": pname}


def _boxes(a, b, m=1):
    """Do two boxes (x, y, w, h) overlap (touching does not count)?"""
    return a[0] < b[0] + b[2] - m and b[0] < a[0] + a[2] - m and a[1] < b[1] + b[3] - m and b[1] < a[1] + a[3] - m


def _boxes_seg(p, q, b):
    return _hit(p, q, b, 0)


def overlaps(L, model=None):
    """Every pair of node boxes / label boxes that overlap in the computed layout (empty list = clean)."""
    items = []
    host = L["host"]
    for nid, b in L["box"].items():
        items.append((nid, nid, b))
    for nid, b in L["lbl"].items():
        items.append(("label of " + nid, nid, b))
    for k, b in L["elbl"].items():
        items.append(("flow label " + ("%s#%d" % (k[0], k[1] + 1)), None, b))
    out = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if (a[1] and b[1] and a[1] == b[1]) or (host.get(a[1]) == b[1] and a[0] == a[1]) \
                    or (host.get(b[1]) == a[1] and b[0] == b[1]):
                continue          # a shape and its own label; a boundary event on its host
            if _boxes(a[2], b[2]):
                out.append("%s overlaps %s" % (a[0], b[0]))
    for nid, b in L["box"].items():       # every shape sits inside the pool
        px, py, pw, ph = L["pool"]
        if b[0] < px or b[1] < py or b[0] + b[2] > px + pw or b[1] + b[3] > py + ph:
            out.append("%s sticks out of the pool" % nid)
    return out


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
        doc = n.get("doc") or docs.get(str(n["n"]) if n.get("n") is not None else n["id"])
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

    def lab(b):
        return '<bpmndi:BPMNLabel>%s</bpmndi:BPMNLabel>' % bounds(b) if b else ""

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
        x.append('      <bpmndi:BPMNShape id="%s_di" bpmnElement="%s"%s>%s%s</bpmndi:BPMNShape>'
                 % (n["id"], n["id"], extra, bounds(L["box"][n["id"]]), lab(L["lbl"].get(n["id"]))))
    for p in model.get("participants", []):
        x.append('      <bpmndi:BPMNShape id="%s_di" bpmnElement="%s" isHorizontal="true">%s</bpmndi:BPMNShape>'
                 % (p["id"], p["id"], bounds(L["ext"][p["id"]])))
    for i, (fid, f) in enumerate(flows):
        x.append('      <bpmndi:BPMNEdge id="%s_di" bpmnElement="%s">%s%s</bpmndi:BPMNEdge>'
                 % (fid, fid, wps(L["routes"][i]), lab(L["elbl"].get(("f", i)))))
    for i, (mid, m) in enumerate(msgs):
        x.append('      <bpmndi:BPMNEdge id="%s_di" bpmnElement="%s">%s%s</bpmndi:BPMNEdge>'
                 % (mid, mid, wps(L["mroutes"][i]), lab(L["elbl"].get(("m", i)))))
    x.append('    </bpmndi:BPMNPlane>')
    x.append('  </bpmndi:BPMNDiagram>')
    x.append('</bpmn:definitions>')
    return "\n".join(x) + "\n", model


# ---------------------------------------------------------------- scene for the HTML renderer

def scene_of_xml(xml):
    """The generated .bpmn (diagram part included) -> the drawing the HTML page renders: boxes,
    wrapped text lines, routed lines, label boxes. The .bpmn stays the single source."""
    root = ET.fromstring(xml.encode("utf-8"))
    loc = lambda e: e.tag.rsplit("}", 1)[-1]
    byid = {e.get("id"): e for e in root.iter() if e.get("id")}
    bx = lambda e: tuple(int(float(e.get(k))) for k in ("x", "y", "width", "height"))
    nodes, lanes, ext, edges, pool = [], [], [], [], None
    W = H = 0
    for sh in root.iter("{http://www.omg.org/spec/BPMN/20100524/DI}BPMNShape"):
        e = byid.get(sh.get("bpmnElement"))
        if e is None:
            continue
        tag = loc(e)
        b = bx(sh.find("{http://www.omg.org/spec/DD/20100524/DC}Bounds"))
        lb = sh.find("{http://www.omg.org/spec/BPMN/20100524/DI}BPMNLabel")
        lbb = bx(lb.find("{http://www.omg.org/spec/DD/20100524/DC}Bounds")) if lb is not None else None
        name = e.get("name", "")
        if tag == "participant":
            if e.get("processRef"):
                pool = {"box": b, "lines": wrap(name, max(60, b[3] - 16), 12)[:3]}
                W, H = max(W, b[0] + b[2]), max(H, b[1] + b[3])
            else:
                ext.append({"box": b, "lines": wrap(name, b[2] - 24)})
                H = max(H, b[1] + b[3])
            continue
        if tag == "lane":
            lanes.append({"box": b, "lines": wrap(name, max(60, b[3] - 12), 12)[:3]})
            continue
        doc = e.find("{%s}documentation" % NS)
        ev = ""
        for c in e:
            if loc(c).endswith("EventDefinition"):
                ev = loc(c)[:-len("EventDefinition")]
        d = {"id": e.get("id"), "kind": tag, "box": b, "name": name, "ev": ev,
             "doc": doc.text if doc is not None and doc.text else "",
             "cancel": e.get("cancelActivity") != "false"}
        if lbb:
            d["lbl"] = lbb
            d["lines"] = wrap(name, lbb[2] - 8)
        else:
            d["lines"] = wrap(name, b[2] - 16)
        nodes.append(d)
    for ed in root.iter("{http://www.omg.org/spec/BPMN/20100524/DI}BPMNEdge"):
        e = byid.get(ed.get("bpmnElement"))
        if e is None:
            continue
        pts = [[int(float(w.get("x"))), int(float(w.get("y")))]
               for w in ed.findall("{http://www.omg.org/spec/DD/20100524/DI}waypoint")]
        lb = ed.find("{http://www.omg.org/spec/BPMN/20100524/DI}BPMNLabel")
        lbb = bx(lb.find("{http://www.omg.org/spec/DD/20100524/DC}Bounds")) if lb is not None else None
        name = e.get("name", "")
        edges.append({"id": e.get("id"), "msg": loc(e) == "messageFlow", "pts": pts, "name": name,
                      "lbl": lbb, "lines": wrap(name, lbb[2] - 8) if lbb else [],
                      "from": e.get("sourceRef"), "to": e.get("targetRef")})
    for d in nodes:
        W = max(W, d["box"][0] + d["box"][2])
    return {"w": W + 40, "h": H + 40, "pool": pool, "lanes": lanes, "ext": ext, "nodes": nodes, "edges": edges}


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
    BPMN is drawn by the page itself (SVG swimlanes from the .bpmn layout: no network, works from
    file://); bpmn-js (needs internet) stays as an optional second view. D2 renders with D2.js (page
    served over http), falling back to the Mermaid block, then to the plain text."""
    items = []
    for d in diagrams:
        if not isinstance(d, dict):
            d = {"file": d[0], "name": d[1], "kind": "bpmn", "xml": d[2]}
        if d.get("kind") == "bpmn" and "scene" not in d:
            try:
                d = dict(d, scene=scene_of_xml(d["xml"]))
            except Exception:           # a model the drawing code cannot read: bpmn-js view still works
                d = dict(d, scene=None)
        items.append(d)
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    return (VIEWER.replace("__TITLE__", esc(title)).replace("__CDN__", BPMNJS).replace("__D2JS__", D2JS)
            .replace("__MERMAID__", MERMAID).replace("__DATA__", data))


VIEWER = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  html, body { margin: 0; height: 100%; font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; color: #1d2733; }
  header { display: flex; gap: 10px; align-items: center; padding: 8px 14px; border-bottom: 1px solid #d8dde3; flex-wrap: wrap; }
  header h1 { font-size: 15px; margin: 0 8px 0 0; }
  select, button { font: inherit; padding: 3px 8px; }
  main { display: flex; height: calc(100% - 47px); }
  #stage, #canvas, #svgbox { flex: 1; min-width: 0; overflow: auto; }
  #canvas { display: none; }
  #svgbox { padding: 16px; display: none; }
  #svgbox svg { max-width: 100%; height: auto; }
  aside { width: 340px; border-left: 1px solid #d8dde3; padding: 12px 14px; overflow: auto; background: #fafbfc; }
  aside h2 { font-size: 14px; margin: 0 0 6px; }
  aside pre { white-space: pre-wrap; font: inherit; margin: 0; }
  .hint { color: #5b6672; }
  .note { color: #8a5a00; background: #fff7e0; border: 1px solid #f1d58a; padding: 6px 10px; border-radius: 6px; margin-bottom: 10px; font-size: 13px; }
  #err { color: #b42318; padding: 14px; }
  #stage svg { display: block; background: #fff; }
  #stage text { font-family: Arial, Helvetica, "Segoe UI", sans-serif; fill: #1d2733; pointer-events: none; }
  .node { cursor: pointer; }
  .node:hover .shape { stroke: #0b66c3; }
  .node.sel .shape { stroke: #0b66c3; stroke-width: 3; }
  .badge { font-size: 12px; color: #5b6672; }
  @media print {
    header, aside, .note { display: none !important; }
    main { display: block; height: auto; }
    #stage { overflow: visible; }
    #stage svg { width: 100% !important; height: auto !important; }
    @page { size: landscape; margin: 10mm; }
  }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <select id="pick"></select>
  <button id="zout" title="Zoom out">&minus;</button><button id="zin" title="Zoom in">+</button>
  <button id="fit">Fit</button>
  <button id="alt" style="display:none">bpmn-js view</button>
  <a id="dl" download>Download</a>
  <span class="hint" id="hint"></span>
</header>
<main>
  <div id="stage"></div>
  <div id="canvas"></div>
  <div id="svgbox"></div>
  <aside><h2 id="t">Details</h2><pre id="d" class="hint">Click a step, gateway or event.</pre></aside>
</main>
<script>
const DIAGRAMS = __DATA__;
const NS = 'http://www.w3.org/2000/svg';
const $ = id => document.getElementById(id);
const pick = $('pick'), stage = $('stage'), canvas = $('canvas'), box = $('svgbox');
DIAGRAMS.forEach((d, i) => { const o = document.createElement('option'); o.value = i;
  o.textContent = (d.kind === 'bpmn' ? 'BPMN · ' : 'D2 · ') + d.name; pick.appendChild(o); });
function el(tag, attrs, parent, text) {
  const e = document.createElementNS(NS, tag);
  for (const k in (attrs || {})) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
function lines(g, ls, cx, cy, px, opts) {          // centred block of text lines
  opts = opts || {};
  const lh = opts.lh || 16, y0 = cy - (ls.length - 1) * lh / 2;
  ls.forEach((l, i) => { const t = el('text', { x: cx, y: y0 + i * lh, 'text-anchor': opts.anchor || 'middle',
    'dominant-baseline': 'central', 'font-size': px || 13 }, g, l); if (opts.maxw) t.dataset.maxw = opts.maxw; });
}
function icon(g, d, x, y, w, h) {
  const cx = x + w / 2, cy = y + h / 2, s = { fill: 'none', stroke: '#444', 'stroke-width': 1.4 };
  const throwing = /^(end|intermediateThrow)/.test(d.kind) || d.kind === 'endEvent';
  const f = throwing ? '#444' : '#fff', fs = throwing ? '#fff' : '#444';
  switch (d.ev) {
    case 'message': el('rect', { x: cx - 8, y: cy - 5.5, width: 16, height: 11, fill: f, stroke: '#444', 'stroke-width': 1.3 }, g);
      el('polyline', { points: [cx - 8, cy - 5.5, cx, cy + 1, cx + 8, cy - 5.5].join(','), fill: 'none', stroke: fs, 'stroke-width': 1.3 }, g); break;
    case 'timer': el('circle', { cx, cy, r: 9, fill: '#fff', stroke: '#444', 'stroke-width': 1.3 }, g);
      el('path', { d: 'M' + cx + ' ' + (cy - 6) + 'V' + cy + 'L' + (cx + 4) + ' ' + (cy + 3), ...s }, g); break;
    case 'error': el('polyline', { points: [cx - 7, cy + 7, cx - 3, cy - 6, cx + 2, cy + 2, cx + 7, cy - 7].join(','), fill: f, stroke: '#444', 'stroke-width': 1.4 }, g); break;
    case 'signal': el('polygon', { points: [cx, cy - 8, cx + 8, cy + 6, cx - 8, cy + 6].join(','), fill: f, stroke: '#444', 'stroke-width': 1.3 }, g); break;
    case 'terminate': el('circle', { cx, cy, r: 9, fill: '#444' }, g); break;
    case 'escalation': el('polygon', { points: [cx, cy - 9, cx + 6, cy + 7, cx, cy + 3, cx - 6, cy + 7].join(','), fill: f, stroke: '#444', 'stroke-width': 1.3 }, g); break;
    case 'conditional': el('rect', { x: cx - 6, y: cy - 8, width: 12, height: 16, fill: '#fff', stroke: '#444', 'stroke-width': 1.2 }, g);
      [-4, 0, 4].forEach(o => el('line', { x1: cx - 3.5, x2: cx + 3.5, y1: cy + o, y2: cy + o, stroke: '#444' }, g)); break;
    case 'compensation': el('polygon', { points: [cx - 1, cy, cx + 7, cy - 6, cx + 7, cy + 6].join(','), fill: f, stroke: '#444' }, g);
      el('polygon', { points: [cx - 9, cy, cx - 1, cy - 6, cx - 1, cy + 6].join(','), fill: f, stroke: '#444' }, g); break;
  }
}
function taskIcon(g, d) {
  const [x, y] = d.box, s = { fill: 'none', stroke: '#555', 'stroke-width': 1.2 };
  if (d.kind === 'userTask') { el('circle', { cx: x + 14, cy: y + 11, r: 3.5, ...s }, g); el('path', { d: 'M' + (x + 8) + ' ' + (y + 21) + 'q0 -7 6 -7 q6 0 6 7z', ...s }, g); }
  else if (d.kind === 'serviceTask') { el('circle', { cx: x + 14, cy: y + 14, r: 5.5, ...s }, g); el('circle', { cx: x + 14, cy: y + 14, r: 2, ...s }, g); }
  else if (d.kind === 'scriptTask') { el('path', { d: 'M' + (x + 9) + ' ' + (y + 8) + 'h11v13h-11z M' + (x + 11) + ' ' + (y + 12) + 'h7 M' + (x + 11) + ' ' + (y + 16) + 'h7', ...s }, g); }
  else if (d.kind === 'sendTask' || d.kind === 'receiveTask') { el('rect', { x: x + 8, y: y + 9, width: 13, height: 9, ...s }, g); el('polyline', { points: [x + 8, y + 9, x + 14.5, y + 14, x + 21, y + 9].join(','), ...s }, g); }
  else if (d.kind === 'businessRuleTask') { el('rect', { x: x + 8, y: y + 8, width: 13, height: 11, ...s }, g); el('path', { d: 'M' + (x + 8) + ' ' + (y + 12) + 'h13 M' + (x + 14) + ' ' + (y + 8) + 'v11', ...s }, g); }
  else if (d.kind === 'manualTask') { el('path', { d: 'M' + (x + 8) + ' ' + (y + 18) + 'v-6 l3 -3 h8 l2 3 v6z', ...s }, g); }
}
function renderBpmn(d) {
  const S = d.scene, svg = el('svg', { width: S.w, height: S.h, viewBox: '0 0 ' + S.w + ' ' + S.h, xmlns: NS });
  const defs = el('defs', {}, svg);
  const mk = (id, path, fill) => { const m = el('marker', { id, viewBox: '0 0 10 10', refX: 9, refY: 5, markerWidth: 9, markerHeight: 9, orient: 'auto-start-reverse', markerUnits: 'userSpaceOnUse' }, defs);
    el('path', { d: path, fill: fill || '#333', stroke: '#333', 'stroke-linejoin': 'round' }, m); };
  mk('arr', 'M0 1L10 5L0 9z'); mk('arrm', 'M0 1L10 5L0 9z', '#fff');
  const dot = el('marker', { id: 'dot', viewBox: '0 0 8 8', refX: 4, refY: 4, markerWidth: 8, markerHeight: 8, markerUnits: 'userSpaceOnUse' }, defs);
  el('circle', { cx: 4, cy: 4, r: 3, fill: '#fff', stroke: '#333' }, dot);
  const P = S.pool;
  if (P) {
    const [x, y, w, h] = P.box;
    el('rect', { x, y, width: w, height: h, fill: '#fff', stroke: '#333', 'stroke-width': 1.5 }, svg);
    el('line', { x1: x + 30, y1: y, x2: x + 30, y2: y + h, stroke: '#333' }, svg);
    const g = el('g', { transform: 'rotate(-90 ' + (x + 15) + ' ' + (y + h / 2) + ')' }, svg);
    lines(g, P.lines, x + 15, y + h / 2, 12, { lh: 13, maxw: h - 8 });
  }
  S.lanes.forEach((l, i) => {
    const [x, y, w, h] = l.box;
    el('rect', { x, y, width: w, height: h, fill: i % 2 ? '#fafbfc' : '#fff', stroke: '#333' }, svg);
    el('line', { x1: x + 30, y1: y, x2: x + 30, y2: y + h, stroke: '#999' }, svg);
    const g = el('g', { transform: 'rotate(-90 ' + (x + 15) + ' ' + (y + h / 2) + ')' }, svg);
    lines(g, l.lines, x + 15, y + h / 2, 12, { lh: 13, maxw: h - 8 });
  });
  S.ext.forEach(p => {
    const [x, y, w, h] = p.box;
    el('rect', { x, y, width: w, height: h, rx: 2, fill: '#eceff3', stroke: '#333', 'stroke-width': 1.5 }, svg);
    lines(el('g', {}, svg), p.lines, x + w / 2, y + h / 2, 13, { maxw: w - 8 });
  });
  const byId = {};
  S.nodes.forEach(n => byId[n.id] = n);
  const eg = el('g', {}, svg), ng = el('g', {}, svg), lg = el('g', {}, svg);
  S.edges.forEach(e => {
    const path = el('path', { d: 'M' + e.pts.map(p => p.join(' ')).join('L'), fill: 'none', stroke: '#333', 'stroke-width': 1.5,
      'stroke-linejoin': 'round', 'marker-end': e.msg ? 'url(#arrm)' : 'url(#arr)' }, eg);
    if (e.msg) { path.setAttribute('stroke-dasharray', '7 4'); path.setAttribute('marker-start', 'url(#dot)'); }
    if (e.lbl) {
      const [x, y, w, h] = e.lbl, g = el('g', {}, lg);
      el('rect', { x, y, width: w, height: h, rx: 3, fill: '#fff', 'fill-opacity': .94, stroke: e.msg ? '#999' : '#d0d5db', 'stroke-width': .8 }, g);
      lines(g, e.lines, x + w / 2, y + h / 2, 12, { lh: 15, maxw: w - 4 });
    }
  });
  S.nodes.forEach(n => {
    const [x, y, w, h] = n.box, cx = x + w / 2, cy = y + h / 2, g = el('g', { class: 'node', 'data-id': n.id }, ng);
    const k = n.kind, ev = /Event$/.test(k);
    if (/Task$|^task$|callActivity/.test(k)) {
      el('rect', { class: 'shape', x, y, width: w, height: h, rx: 9, fill: '#fff', stroke: '#222', 'stroke-width': k === 'callActivity' ? 3.5 : 1.8 }, g);
      taskIcon(g, n);
      if (k === 'callActivity') { el('rect', { x: cx - 6, y: y + h - 15, width: 12, height: 12, fill: 'none', stroke: '#222' }, g);
        el('path', { d: 'M' + (cx - 3) + ' ' + (y + h - 9) + 'h6 M' + cx + ' ' + (y + h - 12) + 'v6', stroke: '#222' }, g); }
      lines(g, n.lines, cx, cy + (n.lines.length > 2 ? 3 : 4), 13, { maxw: w - 12 });
    } else if (/Gateway$/.test(k)) {
      el('polygon', { class: 'shape', points: [cx, y, x + w, cy, cx, y + h, x, cy].join(','), fill: '#fff', stroke: '#222', 'stroke-width': 1.8 }, g);
      const s = { stroke: '#222', 'stroke-width': 2.5, fill: 'none' };
      if (k === 'exclusiveGateway') { el('path', { d: 'M' + (cx - 8) + ' ' + (cy - 8) + 'L' + (cx + 8) + ' ' + (cy + 8) + 'M' + (cx + 8) + ' ' + (cy - 8) + 'L' + (cx - 8) + ' ' + (cy + 8), ...s }, g); }
      else if (k === 'parallelGateway') { el('path', { d: 'M' + (cx - 9) + ' ' + cy + 'h18M' + cx + ' ' + (cy - 9) + 'v18', ...s }, g); }
      else if (k === 'inclusiveGateway') { el('circle', { cx, cy, r: 9, ...s }, g); }
      else { el('circle', { cx, cy, r: 9, ...s, 'stroke-width': 1.3 }, g); el('circle', { cx, cy, r: 6, ...s, 'stroke-width': 1.3 }, g); }
    } else if (ev) {
      const stroke = k === 'startEvent' ? '#2e7d32' : k === 'endEvent' ? '#b3261e' : '#222';
      const sw = k === 'endEvent' ? 4 : 1.8;
      el('circle', { class: 'shape', cx, cy, r: w / 2, fill: k === 'boundaryEvent' ? '#fff' : '#fff', stroke, 'stroke-width': sw,
        'stroke-dasharray': k === 'boundaryEvent' && !n.cancel ? '4 3' : '' }, g);
      if (/^intermediate|boundary/.test(k)) el('circle', { cx, cy, r: w / 2 - 4, fill: 'none', stroke, 'stroke-width': 1.2, 'stroke-dasharray': k === 'boundaryEvent' && !n.cancel ? '4 3' : '' }, g);
      icon(g, n, x, y, w, h);
    }
    if (n.lbl && n.lines.length) {
      const [lx, ly, lw, lh] = n.lbl, lgp = el('g', {}, g);
      el('rect', { x: lx, y: ly, width: lw, height: lh, fill: 'transparent' }, lgp);
      lines(lgp, n.lines, lx + lw / 2, ly + lh / 2, 13, { maxw: lw - 2 });
    }
    g.addEventListener('click', () => select(n, g));
  });
  svg.addEventListener('click', e => { if (e.target === svg) select(null); });
  return svg;
}
function select(n, g) {
  document.querySelectorAll('.node.sel').forEach(e => e.classList.remove('sel'));
  const t = $('t'), d = $('d');
  if (!n) { t.textContent = 'Details'; d.textContent = 'Click a step, gateway or event.'; d.className = 'hint'; return; }
  g.classList.add('sel');
  t.textContent = n.name || n.id;
  d.textContent = n.doc || 'No explanation recorded for this element.';
  d.className = n.doc ? '' : 'hint';
}
function shrinkText(root) {          // safety: never let a line run past its box, whatever font the browser picked
  root.querySelectorAll('text[data-maxw]').forEach(t => {
    const m = +t.dataset.maxw;
    try { if (t.getComputedTextLength() > m) { t.setAttribute('textLength', m); t.setAttribute('lengthAdjust', 'spacingAndGlyphs'); } } catch (e) {}
  });
}
let cur = null, zoom = 1, viewer = null, altOn = false, bpmnjsTried = false;
function applyZoom() {
  const s = stage.querySelector('svg');
  if (s && cur && cur.scene) { s.setAttribute('width', Math.round(cur.scene.w * zoom)); s.setAttribute('height', Math.round(cur.scene.h * zoom)); }
}
function fit() {
  if (!cur || !cur.scene) return;
  zoom = Math.max(.15, Math.min(1.25, (stage.clientWidth - 8) / cur.scene.w));
  applyZoom();
}
$('zin').onclick = () => { if (altOn && viewer) viewer.get('canvas').zoom(viewer.get('canvas').zoom() * 1.2); else { zoom = Math.min(3, zoom * 1.2); applyZoom(); } };
$('zout').onclick = () => { if (altOn && viewer) viewer.get('canvas').zoom(viewer.get('canvas').zoom() / 1.2); else { zoom = Math.max(.15, zoom / 1.2); applyZoom(); } };
$('fit').onclick = () => {
  if (altOn && viewer) viewer.get('canvas').zoom('fit-viewport');
  else if (stage.style.display !== 'none') fit();
  else { const s = box.querySelector('svg'); if (s) s.style.maxWidth = s.style.maxWidth ? '' : '100%'; }
};
stage.addEventListener('wheel', e => { if (e.ctrlKey || e.metaKey) { e.preventDefault(); zoom = Math.max(.15, Math.min(3, zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1))); applyZoom(); } }, { passive: false });
function loadScript(src) { return new Promise((ok, no) => { const s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = () => no(new Error('could not load ' + src + ' (no internet?)')); document.head.appendChild(s); }); }
async function showAlt() {
  altOn = !altOn;
  stage.style.display = altOn ? 'none' : ''; canvas.style.display = altOn ? 'block' : 'none';
  $('alt').textContent = altOn ? 'HTML view' : 'bpmn-js view';
  if (!altOn || !cur) return;
  try {
    if (!window.BpmnJS) await loadScript('__CDN__');
    if (!viewer) {
      viewer = new BpmnJS({ container: '#canvas' });
      viewer.get('eventBus').on('element.click', e => { const bo = e.element.businessObject || {};
        $('t').textContent = bo.name || bo.id || 'Details'; const doc = (bo.documentation || []).map(x => x.text).join('\n');
        $('d').textContent = doc || 'No explanation recorded for this element.'; });
    }
    await viewer.importXML(cur.xml); viewer.get('canvas').zoom('fit-viewport');
  } catch (err) { canvas.innerHTML = '<div id="err">bpmn-js view failed: ' + err.message + '</div>'; }
}
$('alt').onclick = showAlt;
let d2 = null, d2Broken = location.protocol === 'file:', mermaid = null, n = 0;
async function renderD2(src) {
  if (d2Broken) throw new Error('file');
  if (!d2) { const m = await import('__D2JS__'); d2 = new m.D2(); }
  return await Promise.race([d2.renderSVG(src, { pad: 24 }),
    new Promise((_, no) => setTimeout(() => no(new Error('timeout')), 20000))]);
}
async function renderMermaid(src) {
  return await Promise.race([renderMermaid2(src),
    new Promise((_, no) => setTimeout(() => no(new Error('timeout, no internet?')), 15000))]);
}
async function renderMermaid2(src) {
  if (!mermaid) { mermaid = (await import('__MERMAID__')).default; mermaid.initialize({ startOnLoad: false, theme: 'neutral' }); }
  return (await mermaid.render('m' + (++n), src)).svg;
}
function download(text, name, type) {
  const a = $('dl');
  a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name;
}
async function show(i) {
  const d = DIAGRAMS[i]; cur = d;
  location.hash = encodeURIComponent(d.file);
  select(null);
  if (d.kind === 'bpmn') {
    box.style.display = 'none'; altOn = false; $('alt').textContent = 'bpmn-js view'; $('alt').style.display = '';
    stage.style.display = ''; canvas.style.display = 'none';
    $('zin').style.display = $('zout').style.display = '';
    $('hint').textContent = 'Click a step for its explanation, rule and source · Ctrl + scroll to zoom';
    download(d.xml, d.file, 'application/xml');
    stage.innerHTML = '';
    if (!d.scene) { stage.innerHTML = '<div id="err">Could not draw ' + d.file + '. Try the bpmn-js view.</div>'; return; }
    stage.appendChild(renderBpmn(d)); shrinkText(stage); fit(); if (zoom < .6) { zoom = .6; applyZoom(); }
    return;
  }
  stage.style.display = 'none'; canvas.style.display = 'none'; box.style.display = 'block'; $('alt').style.display = 'none';
  document.getElementById('hint').textContent = 'Explanations: the tables in ' + d.file;
  $('t').textContent = d.name;
  $('d').textContent = 'States / messages and their sources are in the tables of ' + d.file + '.';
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
    try { svg = await renderMermaid(d.mermaid); } catch (e) { note += ' Mermaid failed too (' + e.message + '). Showing the text.'; }
  }
  box.innerHTML = '';
  if (note) { const nd = document.createElement('div'); nd.className = 'note'; nd.textContent = note; box.appendChild(nd); }
  if (svg) { const w = document.createElement('div'); w.innerHTML = svg; box.appendChild(w); }
  else { const pre = document.createElement('pre'); pre.textContent = d.mermaid || d.d2 || 'Nothing to show.'; box.appendChild(pre); }
  download(svg || d.d2 || d.mermaid, d.file.replace(/\.md$/, '.svg'), 'image/svg+xml');
}
pick.onchange = () => show(+pick.value);
const openFromHash = () => {
  const idx = DIAGRAMS.findIndex(d => encodeURIComponent(d.file) === location.hash.slice(1));
  if (idx >= 0 && (!cur || cur.file !== DIAGRAMS[idx].file)) { pick.value = idx; show(idx); }
};
window.addEventListener('hashchange', openFromHash);
const start = Math.max(0, DIAGRAMS.findIndex(d => encodeURIComponent(d.file) === location.hash.slice(1)));
pick.value = start;
if (DIAGRAMS.length) show(start);
</script>
</body>
</html>
"""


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
        ov = overlaps(layout(model_of(open(f, encoding="utf-8").read())[0]))
        if ov:
            print("  ! %d overlapping box(es): %s" % (len(ov), "; ".join(ov[:3])))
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
