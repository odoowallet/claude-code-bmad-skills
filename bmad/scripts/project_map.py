#!/usr/bin/env python3
"""One page that links every planning output: <output>/map.html (self-contained, works from file://).

  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/project_map.py" [--output DIR] [--config config.yaml]

Reads (all optional, parsed defensively): journeys.md, flow-catalog.md, system-setup.md,
business-processes/{BP,LC,INT}-*.md (+ bpmn-viewer.html), evidence/tours/guide.html,
ba-compare/ba-notes.json, cq-log.md, decision-log.md. Writes only map.html. Stdlib only, read-only
on every input. Tier 1 overview (phases, roles), tier 2 per flow / journey (BP maps, steps, setup
needs), tier 3 detail links; every link goes both ways; cheap mismatches are listed on top.
"""
import argparse, html, json, os, re, sys
from urllib.parse import quote

E = html.escape
S_ID, BP_ID, J_ID = re.compile(r"\bS-\d+\b"), re.compile(r"\b(?:BP|LC|INT)-[A-Za-z0-9]+\b"), re.compile(r"\bJ-\d+[a-z]?\b")


def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def slug(s):                       # same rule as the dev-runner tours
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "root"


def plain(s):
    return re.sub(r"\s+", " ", re.sub(r"<!--.*?-->|[`*_]", "", s or "", flags=re.S)).strip()


def output_folder(args):
    if args.output:
        return args.output
    import glob as _g
    proj = os.environ.get("CLAUDE_PROJECT_DIR", ".")
    cands = []
    if args.config:
        cands += [args.config, os.path.join(proj, args.config)]
    for base in (os.getcwd(), proj):
        cands += [os.path.join(base, "bmad-output", "config.yaml"),
                  os.path.join(base, "config.yaml"),
                  os.path.join(base, ".claude", "bmad", "config.yaml")]
        cands += sorted(_g.glob(os.path.join(base, "*", "config.yaml")))
    seen = set()
    for cand in cands:
        ap = os.path.abspath(cand)
        if ap in seen or not os.path.isfile(ap):
            continue
        seen.add(ap)
        m = re.search(r"^\s*output_folder:\s*[\"']?([^\"'#\n]+?)[\"']?\s*(?:#.*)?$", read(ap), re.M)
        if m:
            p = re.sub(r"^\{project-root\}/?", "", m.group(1).strip())
            if os.path.isabs(p):
                return p
            for b in (os.getcwd(), proj, os.path.dirname(ap)):
                if os.path.isdir(os.path.join(b, p)):
                    return os.path.join(b, p)
            return os.path.join(proj, p)
    return "bmad-output"


def table_rows(text):
    """Every markdown table row → list of cell lists (separator rows dropped)."""
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("|") and s.count("|") >= 2:
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                out.append(cells)
    return out


# ---------- parsers ----------

REPEAT_HEAD = re.compile(r"^\s*[-*]?\s*\*\*(?:Repeat step|Lặp lại bước)\s+\d+[^*]*\*\*:?.*$", re.M | re.I)


def strip_repeats(body):
    """Remove `**Repeat step N:**` tables so their data rows are never mistaken for journey steps."""
    cut = []
    for m in REPEAT_HEAD.finditer(body):
        tail = body[m.end():]
        seen_tbl, used = False, 0
        for ln in tail.splitlines(keepends=True):
            if not ln.strip():
                if seen_tbl:
                    break
                used += len(ln)
                continue
            if not ln.lstrip().startswith("|"):
                break
            seen_tbl = True
            used += len(ln)
        cut.append((m.start(), m.end() + used))
    out = body
    for a, b in reversed(cut):
        out = out[:a] + out[b:]
    return out


def parse_journeys(text):
    out = []
    parts = re.split(r"^##\s+(J-\d+)\s*·\s*(.+)$", text, flags=re.M)
    for i in range(1, len(parts) - 2, 3):
        jid, title, body = parts[i], parts[i + 1].strip(), parts[i + 2]
        body = re.split(r"^##\s", body, maxsplit=1, flags=re.M)[0]

        def field(*names):
            for name in names:
                m = re.search(r"^\s*-\s*\*\*" + name + r":\*\*\s*(.+)$", body, re.M | re.I)
                if m:
                    return plain(m.group(1))
            return ""
        nm = re.search(r"\*\*(?:Needs|Cần có trước):?\*\*:?\s*\n(.*?)(?=^\s*\|\s*(?:#|Bước|STT)\s*\||^##\s|^\s*-\s*\*\*|\Z)", body, re.S | re.M | re.I)
        needs = []
        for c in table_rows(nm.group(1) if nm else ""):
            if len(c) >= 3 and c[0].lower() not in ("need", "cần có", "cần có trước"):
                needs.append({"need": plain(c[0]), "by": plain(c[2]), "s": S_ID.findall(" ".join(c)),
                              "made_j": [x for x in J_ID.findall(c[2])]})
        steps = []
        lines = strip_repeats(body).splitlines()
        for k, ln in enumerate(lines):
            m = re.match(r"^\|\s*(\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|", ln)
            if m and not any(s["n"] == int(m.group(1)) for s in steps):
                note = lines[k + 1] if k + 1 < len(lines) and lines[k + 1].lstrip().startswith("<!--") else ""
                steps.append({"n": int(m.group(1)), "do": plain(m.group(2)), "shows": plain(m.group(3)),
                              "screen": plain(m.group(4)), "bp": sorted(set(BP_ID.findall(ln + " " + note)))})
        out.append({"id": jid, "title": plain(title), "slug": slug(field("Slug") or title),
                    "kind": (field("Kind", "Loại") or "main").split()[0].lower(), "persona": field("Persona", "Nhân vật", "Vai trò"),
                    "needs": needs, "steps": steps, "bp": sorted(set(BP_ID.findall(body)))})
    return out


def parse_personas(text):
    """## Personas table: | Persona | Role | … → [(persona, role)]."""
    m = re.search(r"^##\s+(?:Personas|Nhân vật)[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    rows = table_rows(m.group(1)) if m else []
    return [(plain(r[0]), plain(r[1])) for r in rows[1:] if len(r) >= 2 and r[0]]


def parse_catalog(text):
    rows = table_rows(text)
    head = next((r for r in rows if r and r[0].lower() == "id"), None)
    if not head:
        return []
    col = {h.lower(): i for i, h in enumerate(head)}

    def g(r, *names):
        for n in names:
            if n in col and col[n] < len(r):
                return r[col[n]]
        return ""
    out = []
    for r in rows[rows.index(head) + 1:]:
        fid = plain(r[0])
        if re.match(r"^F-\d+", fid):
            out.append({"id": fid, "name": plain(g(r, "flow", "luồng")), "group": plain(g(r, "module", "group", "phân hệ")),
                        "actor": plain(g(r, "actor", "vai trò")), "s": S_ID.findall(g(r, "needs setup", "cần setup")),
                        "bp": sorted(set(BP_ID.findall(g(r, "bp")))), "j": J_ID.findall(g(r, "journey", "hành trình"))})
    return out


def parse_setup(text):
    rows = table_rows(text)
    head = next((r for r in rows if r and plain(r[0]).lower() == "id" and len(r) > 3), None)
    if not head:
        return {}
    col = {plain(h).lower(): i for i, h in enumerate(head)}
    out = {}
    for r in rows[rows.index(head) + 1:]:
        sid = plain(r[0])
        if re.match(r"^S-\d+$", sid):
            def g(*names):
                for n in names:
                    if n in col and col[n] < len(r):
                        return r[col[n]]
                return ""
            out[sid] = {"layer": plain(g("layer", "tầng")), "what": plain(g("what must be set", "cần thiết lập")) or plain(r[2] if len(r) > 2 else ""),
                        "maker": plain(g("made by", "tạo bởi")), "flows": re.findall(r"F-\d+", g("affects flows", "ảnh hưởng luồng"))}
    return out


def parse_bps(folder):
    out = {}
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for n in names:
        m = re.match(r"^((?:BP|LC|INT)-[A-Za-z0-9]+?)(?:-[a-z0-9].*)?\.md$", n)
        if not m:
            continue
        bid = re.match(r"^(?:BP|LC|INT)-[A-Za-z0-9]+", n).group(0)
        t = read(os.path.join(folder, n))
        h = re.search(r"^#\s+(.+)$", t, re.M)
        title = plain(h.group(1)) if h else n
        title = re.sub(r"^(?:BP|LC|INT)-[A-Za-z0-9]+\s*[·:\-]\s*", "", title)
        status = re.search(r"\*\*Status\*\*\s*\|\s*([^|\n]+)", t)
        out[bid] = {"file": n, "title": title, "status": plain(status.group(1)) if status else "",
                    "bpmn": n[:-3] + ".bpmn" if os.path.isfile(os.path.join(folder, n[:-3] + ".bpmn")) else "",
                    "refs_bp": sorted(set(BP_ID.findall(t)) - {bid}), "text": t}
    return out


def load_notes(folder):
    try:
        d = json.loads(read(os.path.join(folder, "ba-compare", "ba-notes.json")) or "{}")
    except ValueError:
        return []
    notes = d.get("notes", d) if isinstance(d, dict) else d
    return [n for n in notes if isinstance(n, dict)] if isinstance(notes, list) else []


# ---------- build ----------

def build(folder):
    J = parse_journeys(read(os.path.join(folder, "journeys.md")))
    personas = parse_personas(read(os.path.join(folder, "journeys.md")))
    F = parse_catalog(read(os.path.join(folder, "flow-catalog.md")))
    S = parse_setup(read(os.path.join(folder, "system-setup.md")))
    bdir = os.path.join(folder, "business-processes")
    B = parse_bps(bdir)
    viewer = os.path.isfile(os.path.join(bdir, "bpmn-viewer.html"))
    guide = os.path.isfile(os.path.join(folder, "evidence", "tours", "guide.html"))
    notes = load_notes(folder)
    jid = {j["id"]: j for j in J}

    def bp_href(b):
        e = B.get(b)
        if not e:
            return ""
        if viewer and (e["bpmn"] or not b.startswith("BP-")):
            return "business-processes/bpmn-viewer.html#" + quote(e["bpmn"] or e["file"], safe="")
        return "business-processes/" + quote(e["file"])

    def step_href(j, n):
        return "evidence/tours/guide.html#%s/%s" % (j["slug"], n) if guide else ""

    # links both ways
    bp_to_j, bp_to_f, s_to_j, s_to_f = {}, {}, {}, {}
    for f in F:
        for b in f["bp"]:
            bp_to_f.setdefault(b, []).append(f["id"])
            for j in f["j"]:
                bp_to_j.setdefault(b, set()).add(j)
        for s in f["s"]:
            s_to_f.setdefault(s, []).append(f["id"])
            for j in f["j"]:
                s_to_j.setdefault(s, set()).add(j)
    for j in J:
        for b in j["bp"]:
            bp_to_j.setdefault(b, set()).add(j["id"])
        for st in j["steps"]:
            for b in st["bp"]:
                bp_to_j.setdefault(b, set()).add(j["id"])
        for nd in j["needs"]:
            for s in nd["s"]:
                s_to_j.setdefault(s, set()).add(j["id"])
    # Also attach flow-level S-NN setup items to journeys that belong to those flows
    for f in F:
        for jj in f["j"]:
            if jj in jid:
                jid[jj]["bp"] = sorted(set(jid[jj]["bp"]) | set(f["bp"]))
                jid[jj].setdefault("setup_ids", [])
                jid[jj]["setup_ids"] = sorted(set(jid[jj]["setup_ids"]) | set(f["s"]))
    j_flows = {}
    for f in F:
        for jj in f["j"]:
            j_flows.setdefault(jj, []).append(f["id"])

    # BA notes per flow
    ba = {}
    for n in notes:
        if n.get("kind") == "matches":
            continue
        key = n.get("flow") or ""
        if not key and n.get("bp"):
            key = (bp_to_f.get(n["bp"]) or [""])[0]
        if not key:
            mj = J_ID.search(str(n.get("journey_step", "")))
            if mj:
                key = (j_flows.get(mj.group(0)) or ["J:" + mj.group(0)])[0]
        ba.setdefault(key or "unassigned", []).append(n)

    # phases
    phases = []                     # [(label, [journey ids], [flow ids])]
    setup_j = [j for j in J if j["kind"] == "setup"]
    if setup_j or S:
        phases.append(("Setup", [j["id"] for j in setup_j], []))
    order = []
    for j in J:
        if j["kind"] in ("setup", "branch"):
            continue
        g = next((f["group"] for f in F if j["id"] in f["j"] and f["group"]), "") or "Main flows"
        order.append((g, j["id"]))
    seen = {}
    for g, i in order:
        seen.setdefault(g, []).append(i)
    for g, ids in seen.items():
        phases.append((g, ids, [f["id"] for f in F if f["group"] == g]))
    for g in dict.fromkeys(f["group"] for f in F if f["group"]):
        if g not in seen:
            phases.append((g, [], [f["id"] for f in F if f["group"] == g]))

    # roles
    roles = {}
    role_of = {}
    for p, r in personas:
        if len((r or p).split()) > 5:                 # a note row of the table, not a role
            continue
        role_of[p] = r or p
    for j in J:
        flat = j["persona"]
        while re.search(r"\([^()]*\)", flat):          # drop "(notes, with commas)"
            flat = re.sub(r"\s*\([^()]*\)", "", flat)
        names = [x.strip() for x in re.split(r",|;| and ", flat) if len(x.strip()) > 2]
        for nme in names:
            hit = next((r for p, r in role_of.items() if p == nme or p in nme or nme in p), None)
            if role_of and hit is None:
                continue                                  # not a persona of the table: free text
            r = hit or nme
            roles.setdefault(r, {}).setdefault(j["id"], set())
        for p, r in role_of.items():
            first = p.split()[-1] if p.split() else p
            for st in j["steps"]:
                if re.search(r"\b" + re.escape(first) + r"\b", st["do"]):
                    roles.setdefault(r, {}).setdefault(j["id"], set()).add(st["n"])

    # mismatches
    mm = []
    for f in F:
        if not f["bp"]:
            mm.append(("flow-no-bp", "%s %s has no BP map" % (f["id"], f["name"]), "#f-" + f["id"]))
        else:
            for b in f["bp"]:
                if b not in B and B:
                    mm.append(("flow-no-bp", "%s names %s but no such map file exists" % (f["id"], b), "#f-" + f["id"]))
        if F and not f["j"] and f["id"]:
            mm.append(("flow-no-journey", "%s %s is in no journey" % (f["id"], f["name"]), "#f-" + f["id"]))
    for j in J:
        if j["kind"] != "setup" and not [b for b in j["bp"] if b in B]:
            mm.append(("journey-no-bp", "%s %s links to no BP map" % (j["id"], j["title"]), "#j-" + j["id"]))
    for b, e in B.items():
        if b.startswith("BP-") and not bp_to_j.get(b) and not bp_to_f.get(b) and (J or F):
            mm.append(("bp-no-journey", "%s %s is in no journey or flow" % (b, e["title"]), "#b-" + b))
    for j in J:
        for nd in j["needs"]:
            low = nd["by"].lower().strip(" -—")
            if not low or low in ("none", "?", "tbd", "n/a"):
                mm.append(("need-no-maker", "%s needs \"%s\" with no maker" % (j["id"], nd["need"][:70]), "#j-" + j["id"]))
            for s in nd["s"]:
                if S and s not in S:
                    mm.append(("need-no-maker", "%s needs %s, which is not in system-setup.md" % (j["id"], s), "#j-" + j["id"]))
    for s, e in S.items():
        if s_to_j.get(s) and (not e["maker"] or plain(e["maker"]) in ("—", "-")):
            mm.append(("need-no-maker", "%s is needed by %s but system-setup.md names no maker" % (s, ", ".join(sorted(s_to_j[s]))), "#s-" + s))
    return dict(J=J, jid=jid, F=F, S=S, B=B, viewer=viewer, guide=guide, notes=notes, ba=ba, phases=phases,
                roles=roles, mm=mm, bp_to_j=bp_to_j, bp_to_f=bp_to_f, s_to_j=s_to_j, s_to_f=s_to_f,
                j_flows=j_flows, bp_href=bp_href, step_href=step_href)


# ---------- render ----------

CSS = """
:root{--l:#d8dde3;--m:#5b6672;--bg:#f6f7f9;--ok:#1f7a4d;--bad:#b42318;--warn:#9a6700;--a:#2f6fde}
*{box-sizing:border-box}body{margin:0;font:14px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;color:#1c2630;background:var(--bg)}
header{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--l);padding:8px 20px;z-index:5;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header b{font-size:16px}header a{color:var(--a);text-decoration:none}main{max-width:1250px;margin:0 auto;padding:16px 20px 60px}
h2{margin:30px 0 10px;font-size:18px;border-bottom:2px solid var(--l);padding-bottom:4px}h3{margin:0 0 6px;font-size:15px}
.card{background:#fff;border:1px solid var(--l);border-radius:8px;padding:12px 14px;margin:10px 0}
.phases{display:flex;gap:10px;overflow-x:auto;align-items:stretch;padding-bottom:6px}
.phase{min-width:210px;flex:1;background:#fff;border:1px solid var(--l);border-top:4px solid var(--a);border-radius:8px;padding:10px}
.phase .n{color:var(--m);font-size:12px;text-transform:uppercase}.phase ul{margin:6px 0 0;padding-left:16px}
a{color:var(--a)}.chip{display:inline-block;border:1px solid var(--l);background:#f1f4f8;border-radius:10px;padding:0 8px;margin:1px 2px;font-size:12px;text-decoration:none;color:#1c2630}
.chip.bp{background:#eaf2ff;border-color:#b9d1f7}.chip.s{background:#f3efe2;border-color:#e0d6a8}.chip.j{background:#e8f5ee;border-color:#b6dcc6}
.chip.miss{background:#fde8e6;border-color:#f0b4ae;color:var(--bad)}.chip.ba{background:#fff4cc;border-color:#ecd47a}
table{border-collapse:collapse;width:100%;background:#fff}th,td{border:1px solid var(--l);padding:4px 8px;text-align:left;vertical-align:top}
th{background:#eef1f5;font-weight:600}.mute{color:var(--m)}.mm li{margin:2px 0}.mm .t{font-size:11px;font-weight:600;color:var(--bad);text-transform:uppercase;margin-right:6px}
.dot{display:inline-block;min-width:18px;text-align:center;border-radius:9px;background:#dff0e6;color:var(--ok);font-size:12px;padding:0 4px}
details>summary{cursor:pointer;font-weight:600}.grid{overflow-x:auto}.empty{color:var(--m);font-style:italic}
"""


def chips(ids, kind, d, extra=""):
    out = []
    for i in ids:
        if kind == "bp":
            h = d["bp_href"](i)
            if h:
                out.append('<a class="chip bp" href="%s" title="%s" target="_blank">%s</a>' % (E(h), E(d["B"][i]["title"]), E(i)))
            else:
                out.append('<span class="chip miss" title="no map file">%s</span>' % E(i))
        elif kind == "j":
            t = d["jid"][i]["title"] if i in d["jid"] else ""
            out.append('<a class="chip j" href="#j-%s" title="%s">%s</a>' % (E(i), E(t), E(i)))
        elif kind == "s":
            known = i in d["S"]
            out.append('<a class="chip s%s" href="#s-%s" title="%s">%s</a>' % ("" if known else " miss", E(i), E(d["S"].get(i, {}).get("what", "not in system-setup.md")[:120]), E(i)))
        elif kind == "f":
            out.append('<a class="chip" href="#f-%s">%s</a>' % (E(i), E(i)))
    return " ".join(out) or '<span class="empty">none</span>'


def ba_chip(d, key):
    n = d["ba"].get(key, [])
    if not n:
        return ""
    hi = sum(1 for x in n if x.get("severity") == "high")
    return '<a class="chip ba" href="ba-compare/index.html" title="BA vs code notes">BA vs code: %d%s</a>' % (len(n), " (%d high)" % hi if hi else "")


def render(d, folder):
    J, F, S, B = d["J"], d["F"], d["S"], d["B"]
    o = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Project map</title>'
         '<meta name="viewport" content="width=device-width,initial-scale=1"><style>%s</style></head><body>' % CSS]
    o.append('<header><b>Project map</b><a href="#over">Overview</a><a href="#flows">Flows</a><a href="#journeys">Journeys</a>'
             '<a href="#setup">Setup</a><a href="#maps">Process maps</a><a href="#files">All files</a>'
             + ('<a href="#mm">Mismatches (%d)</a>' % len(d["mm"]) if d["mm"] else "") + '</header><main>')
    # mismatches
    if d["mm"]:
        o.append('<div class="card mm" id="mm"><h3>Mismatches found (%d)</h3><ul>' % len(d["mm"]))
        for t, msg, href in d["mm"]:
            o.append('<li><span class="t">%s</span><a href="%s">%s</a></li>' % (E(t.replace("-", " ")), E(href), E(msg)))
        o.append('</ul></div>')
    if d["notes"]:
        un = [n for n in d["notes"] if n.get("kind") != "matches"]
        o.append('<div class="card"><h3>BA documents vs code</h3>%d difference note(s), %d high. <a href="ba-compare/index.html">Open the annotated BA documents</a>.</div>'
                 % (len(un), sum(1 for n in un if n.get("severity") == "high")))
    if not (J or F or S or B):
        o.append('<div class="card empty">Nothing to map yet: no journeys.md, flow-catalog.md, system-setup.md or business-processes/ in this folder.</div>')
    # tier 1
    o.append('<h2 id="over">1 · Overview: the phases in order</h2><div class="phases">')
    for k, (label, jids, fids) in enumerate(d["phases"], 1):
        o.append('<div class="phase"><div class="n">Phase %d</div><h3>%s</h3><ul>' % (k, E(label)))
        for i in jids:
            o.append('<li><a href="#j-%s">%s · %s</a></li>' % (E(i), E(i), E(d["jid"][i]["title"])))
        if label == "Setup" and S:
            o.append('<li class="mute">%d setup items (<a href="#setup">list</a>)</li>' % len(S))
        for i in fids:
            f = next(x for x in F if x["id"] == i)
            if not f["j"]:
                o.append('<li class="mute"><a href="#f-%s">%s %s</a> (no journey)</li>' % (E(i), E(i), E(f["name"])))
        o.append('</ul></div>')
    o.append('</div>')
    if d["roles"]:
        o.append('<h3 style="margin-top:18px">Roles and where each one acts</h3><div class="grid"><table><tr><th>Role</th>%s</tr>' %
                 "".join('<th><a href="#j-%s">%s</a></th>' % (E(j["id"]), E(j["id"])) for j in J))
        for r, per in sorted(d["roles"].items()):
            cells = []
            for j in J:
                if j["id"] in per:
                    ns = sorted(per[j["id"]])
                    links = " ".join(('<a href="%s" target="_blank">%d</a>' % (E(d["step_href"](j, n)), n)) if d["step_href"](j, n) else str(n) for n in ns[:8])
                    cells.append('<td><span class="dot" title="acts in %s">●</span> %s</td>' % (E(j["id"]), links))
                else:
                    cells.append("<td></td>")
            o.append("<tr><td>%s</td>%s</tr>" % (E(r), "".join(cells)))
        o.append("</table></div>")
    # tier 2: flows
    o.append('<h2 id="flows">2 · Flows</h2>')
    if not F:
        o.append('<p class="empty">No flow-catalog.md: each journey stands alone below.</p>')
    for f in F:
        o.append('<div class="card" id="f-%s"><h3>%s · %s</h3><div class="mute">%s%s</div>' % (
            E(f["id"]), E(f["id"]), E(f["name"]), E(f["group"]), (" · " + E(f["actor"])) if f["actor"] else ""))
        o.append('<div>Process maps: %s</div><div>Journeys: %s</div><div>Needs setup: %s</div><div>%s</div></div>' % (
            chips(f["bp"], "bp", d), chips(f["j"], "j", d), chips(f["s"], "s", d), ba_chip(d, f["id"])))
    # journeys
    o.append('<h2 id="journeys">Journeys, step by step</h2>')
    for j in J:
        fl = d["j_flows"].get(j["id"], [])
        o.append('<div class="card" id="j-%s"><h3>%s · %s <span class="chip">%s</span></h3>' % (E(j["id"]), E(j["id"]), E(j["title"]), E(j["kind"])))
        o.append('<div>Flows: %s · Process maps: %s %s</div>' % (chips(fl, "f", d), chips(j["bp"], "bp", d), ba_chip(d, "J:" + j["id"])))
        if j["steps"]:
            o.append('<details><summary>%d steps</summary><table><tr><th>#</th><th>The user does</th><th>Screen</th><th>Map</th></tr>' % len(j["steps"]))
            for st in j["steps"]:
                h = d["step_href"](j, st["n"])
                num = '<a href="%s" target="_blank" title="open this step in the guide">%d</a>' % (E(h), st["n"]) if h else str(st["n"])
                o.append("<tr><td>%s</td><td>%s</td><td><code>%s</code></td><td>%s</td></tr>" % (
                    num, E(st["do"][:220]), E(st["screen"]), chips(st["bp"], "bp", d) if st["bp"] else ""))
            o.append("</table></details>")
        if j["needs"]:
            o.append('<details><summary>%d things this journey needs first</summary><table><tr><th>Need</th><th>Setup</th><th>Made by</th></tr>' % len(j["needs"]))
            for nd in j["needs"]:
                mk = E(nd["by"][:160]) if nd["by"] else '<span class="chip miss">no maker</span>'
                if nd["made_j"]:
                    mk += " " + chips(nd["made_j"], "j", d)
                o.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (E(nd["need"][:200]), chips(nd["s"], "s", d) if nd["s"] else "", mk))
            o.append("</table></details>")
        o.append("</div>")
    if not J:
        o.append('<p class="empty">No journeys.md yet (run bmad:journeys).</p>')
    # setup
    o.append('<h2 id="setup">Setup items and who needs them</h2>')
    if S:
        o.append("<table><tr><th>ID</th><th>Layer</th><th>What must be set</th><th>Made by</th><th>Needed by journeys</th><th>Affects flows</th></tr>")
        for s, e in S.items():
            fl = sorted(set(e["flows"]) | set(d["s_to_f"].get(s, [])))
            o.append('<tr id="s-%s"><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                E(s), E(s), E(e["layer"]), E(e["what"][:200]), E(e["maker"][:140]) or '<span class="chip miss">no maker</span>',
                chips(sorted(d["s_to_j"].get(s, [])), "j", d), chips(fl, "f", d)))
        o.append("</table>")
    else:
        o.append('<p class="empty">No system-setup.md (run bmad:setup-map).</p>')
    # maps
    o.append('<h2 id="maps">Process maps</h2>')
    if B:
        o.append("<table><tr><th>Map</th><th>Title</th><th>Status</th><th>Open</th><th>In journeys</th><th>In flows</th><th>Calls</th></tr>")
        for b, e in B.items():
            h = d["bp_href"](b)
            o.append('<tr id="b-%s"><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                E(b), E(b), E(e["title"]), E(e["status"]),
                ('<a href="%s" target="_blank">diagram</a> · ' % E(h) if h and d["viewer"] else "") + '<a href="business-processes/%s" target="_blank">.md</a>' % E(quote(e["file"])),
                chips(sorted(d["bp_to_j"].get(b, [])), "j", d), chips(sorted(set(d["bp_to_f"].get(b, []))), "f", d),
                chips([x for x in e["refs_bp"] if x in B][:8], "bp", d)))
        o.append("</table>")
    else:
        o.append('<p class="empty">No business-processes/ folder (run bmad:bpm).</p>')
    # files
    o.append('<h2 id="files">3 · All files</h2><div class="card"><ul>')
    for rel, label in [("journeys.md", "Journeys"), ("flow-catalog.md", "Flow catalog"), ("system-setup.md", "System setup"),
                       ("business-processes/index.md", "Process landscape"), ("business-processes/bpmn-viewer.html", "Diagram viewer"),
                       ("evidence/tours/guide.html", "Tour guide"), ("evidence/tours/index.html", "Tour report"),
                       ("ba-compare/index.html", "BA vs code overlay"), ("cq-log.md", "Open questions (CQ log)"),
                       ("decision-log.md", "Decision log"), ("prd.md", "PRD"), ("architecture.md", "Architecture")]:
        ok = os.path.isfile(os.path.join(folder, rel))
        o.append("<li>%s</li>" % (('<a href="%s" target="_blank">%s</a> <span class="mute">%s</span>' % (E(quote(rel)), E(label), E(rel))) if ok
                                  else '<span class="mute">%s (%s): not there</span>' % (E(label), E(rel))))
    o.append("</ul></div></main></body></html>")
    return "".join(o)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Write <output>/map.html, one page linking every planning output.")
    ap.add_argument("--output", help="the planning output folder (default: output_folder from config.yaml)")
    ap.add_argument("--config", help="config.yaml path (default ./config.yaml)")
    a = ap.parse_args(argv)
    folder = output_folder(a)
    if not os.path.isdir(folder):
        print("project_map: output folder not found: %s" % folder)
        return 1
    d = build(folder)
    dst = os.path.join(folder, "map.html")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(render(d, folder))
    print("project_map: %s  (%d journeys, %d flows, %d setup items, %d maps, %d mismatches)" % (
        dst, len(d["J"]), len(d["F"]), len(d["S"]), len(d["B"]), len(d["mm"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
