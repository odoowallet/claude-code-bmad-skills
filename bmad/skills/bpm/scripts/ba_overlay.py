#!/usr/bin/env python3
"""BA compare: render BA markdown documents with the code-vs-BA notes laid over them.

  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/bpm/scripts/ba_overlay.py" [--output DIR] [--config config.yaml] [--ba-root DIR] [--all-files]

Reads  <output>/ba-compare/ba-notes.json (the notes) and the BA files the notes name.
Writes <output>/ba-compare/index.html (self-contained, file://, no CDN). The BA files are only read.
Each note is anchored by an exact QUOTE from the BA text (markdown, case and whitespace are ignored
when matching). A quote that is no longer found lands in the "quote moved or changed" list.
Stdlib only.
"""
import argparse, html, json, os, re, sys

E = html.escape
KINDS = {"missing": "missing in code", "extra": "code adds", "differs-rule": "rule differs", "differs-number": "number differs",
         "differs-order": "order differs", "differs-role": "role differs", "matches": "matches"}
CLS = {"missing": "red", "extra": "blue", "matches": "green"}


def read(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def output_folder(a):
    if a.output:
        return a.output
    import glob as _g
    proj = os.environ.get("CLAUDE_PROJECT_DIR", ".")
    cands = []
    if a.config:
        cands += [a.config, os.path.join(proj, a.config)]
    for base in (os.getcwd(), proj):
        cands += [os.path.join(base, "bmad-output", "config.yaml"),
                  os.path.join(base, "config.yaml"),
                  os.path.join(base, ".claude", "bmad", "config.yaml")]
        cands += sorted(_g.glob(os.path.join(base, "*", "config.yaml")))
    seen = set()
    for c in cands:
        ap = os.path.abspath(c)
        if ap in seen or not os.path.isfile(ap):
            continue
        seen.add(ap)
        m = re.search(r"^\s*output_folder:\s*[\"']?([^\"'#\n]+?)[\"']?\s*(?:#.*)?$", read(ap) or "", re.M)
        if m:
            p = re.sub(r"^\{project-root\}/?", "", m.group(1).strip())
            if os.path.isabs(p):
                return p
            for b in (os.getcwd(), proj, os.path.dirname(ap)):
                if os.path.isdir(os.path.join(b, p)):
                    return os.path.join(b, p)
            return os.path.join(proj, p)
    return "bmad-output"


# ---------- text normalising (quote matching) ----------

def norm_map(raw):
    """raw text -> (normalised string, list mapping each normalised char to its raw index).
    Markdown markers, link syntax, case, table pipes, curly quotes and whitespace do not matter."""
    skip = set()
    for m in re.finditer(r"\[[^\]]*\]\([^)]*\)", raw):          # keep the link text, drop "[" and "](url)"
        t = raw.index("](", m.start(), m.end())
        skip.add(m.start())
        skip.update(range(t, m.end()))
    out, idx, space = [], [], True
    tr = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "}
    for i, ch in enumerate(raw):
        if i in skip or ch in "*_`~\\#>":
            continue
        ch = tr.get(ch, ch)
        if ch.isspace() or ch == "|":
            if not space:
                out.append(" ")
                idx.append(i)
            space = True
            continue
        out.append(ch.casefold())
        idx.append(i)
        space = False
    while out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


# ---------- markdown -> blocks ----------

def inline(t):
    t = E(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?!\w)", r"<i>\1</i>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
               lambda m: '<a href="%s" target="_blank" rel="noopener">%s</a>' % (m.group(2), m.group(1))
               if re.match(r"^(https?://|#|[\w./-]+$)", html.unescape(m.group(2))) else m.group(1), t)
    return t


def fragment(t):
    """A piece of a block cut by a highlight: drop emphasis markers that lost their partner."""
    if t.count("**") % 2:
        t = t.replace("**", "")
    if t.count("`") % 2:
        t = t.replace("`", "")
    return t


def blocks_of(md):
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    lines, out, i = md.splitlines(), [], 0
    para = []

    def flush():
        if para:
            out.append({"t": "p", "raw": " ".join(x.strip() for x in para)})
            para.clear()
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if s.startswith("```") or s.startswith("~~~"):
            flush()
            fence, code, i = s[:3], [], i + 1
            while i < len(lines) and not lines[i].strip().startswith(fence):
                code.append(lines[i])
                i += 1
            out.append({"t": "code", "raw": "\n".join(code)})
        elif not s:
            flush()
        elif re.match(r"^#{1,6}\s", s):
            flush()
            lv = len(s) - len(s.lstrip("#"))
            out.append({"t": "h%d" % lv, "raw": s.lstrip("#").strip()})
        elif re.match(r"^([-*_])\1{2,}$", s):
            flush()
            out.append({"t": "hr", "raw": ""})
        elif s.startswith("|"):
            flush()
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not all(re.match(r"^:?-{2,}:?$", c) or not c for c in cells):
                first = not out or out[-1]["t"] != "tr"
                out.append({"t": "tr", "raw": s, "cells": cells, "head": first})
        elif re.match(r"^(\s*)([-*+]|\d+[.)])\s+", ln):
            flush()
            m = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", ln)
            out.append({"t": "li", "raw": m.group(3).strip(), "lv": min(len(m.group(1)) // 2, 4), "num": m.group(2)[0].isdigit()})
        elif s.startswith(">"):
            flush()
            out.append({"t": "q", "raw": s.lstrip("> ").strip()})
        else:
            if para and not ln.startswith((" ", "\t")) and False:
                flush()
            para.append(s)
        i += 1
    flush()
    return out


# ---------- anchoring ----------

def anchor(blocks, notes):
    """Sets b['hits'] = [(note, raw_start, raw_end)] on blocks; returns {note id: (status, count)}."""
    pos, parts, off = [], [], 0
    for b in blocks:
        txt, idx = norm_map(b["raw"] if b["t"] != "tr" else " ".join(b["cells"]))
        if b["t"] == "tr":
            idx = None
        b["_n"], b["_i"], b["hits"] = txt, idx, []
        parts.append(txt)
        pos.append((off, off + len(txt)))
        off += len(txt) + 1
    doc = " ".join(parts)
    res = {}
    for n in notes:
        q, _ = norm_map(n.get("quote", ""))
        if len(q) < 3:
            res[n["id"]] = ("noquote", 0)
            continue
        k = doc.find(q)
        if k < 0:
            res[n["id"]] = ("stale", 0)
            continue
        cnt = doc.count(q)
        res[n["id"]] = ("ok", cnt)
        for b, (s, e) in zip(blocks, pos):
            if s <= k + len(q) and k < e + 1 and e > s and not (k >= e or k + len(q) <= s):
                a, z = max(k, s) - s, min(k + len(q), e) - s
                if b["t"] == "tr" or b["_i"] is None:
                    b["hits"].append((n, None, None))
                elif z > a:
                    b["hits"].append((n, b["_i"][a], b["_i"][z - 1] + 1))
    return res


def mark(n, body):
    k = n.get("kind", "differs-rule")
    return '<mark class="%s" data-n="%s" data-sev="%s" data-k="%s">%s</mark>' % (
        CLS.get(k, "yellow"), E(n["id"]), E(n.get("severity", "medium")), E(k), body)


def render_inline_hits(b):
    raw = b["raw"]
    hits = sorted([h for h in b["hits"] if h[1] is not None], key=lambda h: h[1])
    if not hits:
        return inline(raw)
    out, cur = [], 0
    for n, s, e in hits:
        if s < cur:
            continue
        out.append(inline(fragment(raw[cur:s])))
        out.append(mark(n, inline(fragment(raw[s:e]))))
        cur = e
    out.append(inline(fragment(raw[cur:])))
    return "".join(out)


def render_block(b):
    t = b["t"]
    if t == "hr":
        return "<hr>"
    if t == "code":
        txt, hits = b["raw"], [h for h in b["hits"]]
        body = E(txt)
        if hits:
            return '<pre class="hit">%s</pre>' % mark(hits[0][0], body)
        return "<pre>%s</pre>" % body
    body = render_inline_hits(b)
    if t == "p":
        return "<p>%s</p>" % body
    if t.startswith("h"):
        return "<h%s>%s</h%s>" % (t[1], body, t[1])
    if t == "li":
        return '<div class="li" style="margin-left:%dpx">%s %s</div>' % (14 + 18 * b["lv"], "&#8226;" if not b["num"] else "&#9702;", body)
    if t == "q":
        return "<blockquote>%s</blockquote>" % body
    return ""


def render_table(rows):
    o = ["<table>"]
    for r in rows:
        tag = "th" if r["head"] else "td"
        cls = ""
        if r["hits"]:
            n = r["hits"][0][0]
            cls = ' class="row-%s" data-n="%s" data-sev="%s" data-k="%s"' % (CLS.get(n.get("kind"), "yellow"), E(n["id"]), E(n.get("severity", "medium")), E(n.get("kind", "")))
        o.append("<tr%s>%s</tr>" % (cls, "".join("<%s>%s</%s>" % (tag, inline(c), tag) for c in r["cells"])))
    o.append("</table>")
    return "".join(o)


def card(n, status, cnt):
    k = n.get("kind", "differs-rule")
    sev = n.get("severity", "medium")
    why = n.get("why") or {}
    if isinstance(why, dict) and why.get("evidence"):
        w = '<div class="why"><b>Why (recorded):</b> %s</div>' % E(str(why["evidence"]))
    else:
        w = '<div class="why none"><b>Why:</b> no recorded reason found</div>'
    code = n.get("code") or []
    if isinstance(code, str):
        code = [code]
    if k == "matches":
        w = ""
    bits = []
    if n.get("what_code_does"):
        bits.append('<div><b>Code:</b> %s</div>' % E(str(n["what_code_does"])))
    if code:
        bits.append('<div class="src">%s</div>' % " ".join("<code>%s</code>" % E(str(c)) for c in code))
    bits.append(w)
    if n.get("searched"):
        bits.append('<div class="mute"><b>Searched:</b> %s</div>' % E(str(n["searched"])))
    if n.get("cq"):
        cq = str(n["cq"])
        bits.append('<div><b>Question:</b> <a class="chip" href="../cq-log.md" target="_blank">%s</a></div>' % E(cq))
    if n.get("journey_step"):
        js = str(n["journey_step"])
        jm = re.match(r"^([a-z0-9-]+/\d+)$", js.strip())
        href = "../evidence/tours/guide.html#" + jm.group(1) if jm else "../evidence/tours/guide.html"
        bits.append('<div><b>In a tour:</b> <a class="chip" href="%s" target="_blank">%s</a></div>' % (E(href), E(js)))
    flags = ""
    if n.get("inference"):
        flags += '<span class="chip">inference (read from code)</span> '
    if status == "ok" and cnt > 1:
        flags += '<span class="chip warn">quote found %d times, first one used</span> ' % cnt
    return ('<div class="note %s" id="%s" data-n="%s" data-sev="%s" data-k="%s"><div class="nh"><b>%s</b> '
            '<span class="pill %s">%s</span> <span class="pill s-%s">%s</span></div>%s%s</div>' % (
                CLS.get(k, "yellow"), E(n["id"]), E(n["id"]), E(sev), E(k), E(n["id"]), CLS.get(k, "yellow"),
                E(KINDS.get(k, k)), E(sev), E(sev), "".join(bits), flags))


CSS = """
:root{--l:#d8dde3;--m:#5b6672}*{box-sizing:border-box}
body{margin:0;font:14px/1.55 system-ui,-apple-system,Segoe UI,sans-serif;color:#1c2630;background:#f6f7f9}
header{position:sticky;top:0;z-index:5;background:#fff;border-bottom:1px solid var(--l);padding:8px 16px;display:flex;gap:14px;flex-wrap:wrap;align-items:center}
header label{font-size:13px;margin-right:6px}select{font:inherit}
#side{position:fixed;top:48px;bottom:0;left:0;width:260px;overflow:auto;background:#fff;border-right:1px solid var(--l);padding:10px}
#side a{display:block;padding:5px 8px;border-radius:6px;color:#1c2630;text-decoration:none;font-size:13px;word-break:break-all}
#side a.on{background:#e8f0fe}#side .cnt{float:right;color:var(--m);font-size:12px}
main{margin-left:260px;padding:14px 22px 60px}
.doc{display:none}.doc.on{display:block}
.row{display:grid;grid-template-columns:minmax(0,1fr) 340px;gap:18px;align-items:start}
.m{min-height:1px}.c table{border-collapse:collapse;width:100%;background:#fff;margin:6px 0}.c th,.c td{border:1px solid var(--l);padding:3px 8px;vertical-align:top}
.c th{background:#eef1f5}.c pre{background:#f1f3f6;padding:8px;overflow:auto;border-radius:6px}.c p{margin:6px 0}.c h1,.c h2,.c h3{margin:16px 0 6px}
mark{padding:0 1px;border-radius:2px;cursor:pointer;color:inherit}mark.yellow,tr.row-yellow td{background:#fff1a8}mark.red,tr.row-red td{background:#ffd0cc}
mark.blue,tr.row-blue td{background:#cfe2ff}mark.green,tr.row-green td{background:#d4f0dd}mark.green::after{content:" \\2713";color:#1f7a4d;font-weight:700}
.off{background:transparent!important}.note{background:#fff;border:1px solid var(--l);border-left:5px solid #e0b400;border-radius:6px;padding:6px 9px;margin:6px 0;font-size:13px}
.note.red{border-left-color:#d64545}.note.blue{border-left-color:#3b7ddd}.note.green{border-left-color:#2a9d5c}.note.hl{box-shadow:0 0 0 2px #2f6fde}
.pill{font-size:11px;border-radius:9px;padding:0 7px;border:1px solid var(--l)}.pill.yellow{background:#fff1a8}.pill.red{background:#ffd0cc}.pill.blue{background:#cfe2ff}.pill.green{background:#d4f0dd}
.pill.s-high{background:#b42318;color:#fff;border-color:#b42318}.pill.s-medium{background:#fde9b8}.pill.s-low{background:#eef1f5}
.why.none{color:#b42318}.mute,.src{color:var(--m)}.src code{background:#f1f3f6;padding:0 4px;border-radius:4px;font-size:12px}
.chip{display:inline-block;border:1px solid var(--l);background:#f1f4f8;border-radius:10px;padding:0 8px;font-size:12px}.chip.warn{background:#fff4cc}
.box{background:#fff;border:1px solid var(--l);border-radius:8px;padding:10px 14px;margin:10px 0}.hide{display:none!important}
.legend span{margin-right:10px;font-size:12px}
@media(max-width:1000px){.row{grid-template-columns:1fr}#side{position:static;width:auto}main{margin:0}}
"""

JS = """
const $=(s,r=document)=>[...r.querySelectorAll(s)];
function show(i){$('.doc').forEach(d=>d.classList.toggle('on',d.id==='doc'+i));$('#side a').forEach(a=>a.classList.toggle('on',a.dataset.i==i));}
function apply(){const sv=$('input[name=sev]').filter(x=>x.checked).map(x=>x.value),k=$('#kind')[0].value;
 $('[data-n]').forEach(e=>{const ok=sv.includes(e.dataset.sev)&&(!k||e.dataset.k===k);
  if(e.matches('.note,.box .note'))e.classList.toggle('hide',!ok);else e.classList.toggle('off',!ok);});}
$('input[name=sev]').forEach(x=>x.onchange=apply);$('#kind')[0].onchange=apply;
$('#side a').forEach(a=>a.onclick=e=>{e.preventDefault();show(a.dataset.i);scrollTo(0,0)});
$('mark[data-n],tr[data-n]').forEach(m=>m.onclick=()=>{const n=document.getElementById(m.dataset.n);if(n){n.classList.add('hl');n.scrollIntoView({block:'center'});setTimeout(()=>n.classList.remove('hl'),1500)}});
function openHash(){const id=location.hash.slice(1);if(!id)return;const n=document.getElementById(id);if(n){const d=n.closest('.doc');if(d)show(d.id.slice(3));n.scrollIntoView({block:'center'});}}
addEventListener('hashchange',openHash);
show(0);openHash();
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render the BA documents with code-vs-BA notes over them.")
    ap.add_argument("--output")
    ap.add_argument("--config")
    ap.add_argument("--ba-root", help="folder the note files are relative to (default: ba_root in ba-notes.json)")
    ap.add_argument("--all-files", action="store_true", help="also render every .md under the BA root, not only the noted ones")
    a = ap.parse_args(argv)
    out_dir = os.path.join(output_folder(a), "ba-compare")
    raw = read(os.path.join(out_dir, "ba-notes.json"))
    if raw is None:
        print("ba_overlay: %s not found" % os.path.join(out_dir, "ba-notes.json"))
        return 1
    try:
        data = json.loads(raw)
    except ValueError as e:
        print("ba_overlay: ba-notes.json is not valid JSON: %s" % e)
        return 1
    meta = data if isinstance(data, dict) else {}
    notes = [n for n in (meta.get("notes", []) if isinstance(data, dict) else data) if isinstance(n, dict)]
    seen = set()
    for k, n in enumerate(notes, 1):
        if not n.get("id") or n["id"] in seen:
            n["id"] = n.get("id") if n.get("id") and n["id"] not in seen else "BA-%03d" % (900 + k)
        seen.add(n["id"])
    root = a.ba_root or meta.get("ba_root") or ""
    proj = os.environ.get("CLAUDE_PROJECT_DIR", ".")

    def resolve(f):
        for base in ([root] if os.path.isabs(root) else [os.path.join(b, root) for b in (os.getcwd(), proj, os.path.dirname(out_dir), out_dir)] if root else []) + ["", proj, os.path.dirname(out_dir)]:
            p = os.path.normpath(os.path.join(base, f))
            if os.path.isfile(p):
                return p
        return None
    files = []
    for n in notes:
        if n.get("file") and n["file"] not in files:
            files.append(n["file"])
    if a.all_files and root:
        rb = root if os.path.isabs(root) else next(
            (os.path.join(b, root) for b in (os.getcwd(), proj, os.path.dirname(out_dir)) if os.path.isdir(os.path.join(b, root))),
            os.path.join(proj, root))
        for dp, _, fs in os.walk(rb):
            for f in sorted(fs):
                if f.endswith(".md"):
                    rel = os.path.relpath(os.path.join(dp, f), rb)
                    if rel not in files:
                        files.append(rel)
    docs, stale, codeonly, counts = [], [], [], {}
    status = {}
    for fi, f in enumerate(files):
        p = resolve(f)
        mine = [n for n in notes if n.get("file") == f and (n.get("quote") or "").strip()]
        text = read(p) if p else None
        if text is None:
            for n in mine:
                stale.append((n, "file not found: %s" % f))
                status[n["id"]] = ("stale", 0)
            docs.append((f, None, []))
            continue
        bl = blocks_of(text)
        res = anchor(bl, mine)
        status.update(res)
        for n in mine:
            if res[n["id"]][0] != "ok":
                stale.append((n, "quote not found in the file now"))
        docs.append((f, bl, mine))
    for n in notes:
        if not (n.get("quote") or "").strip():
            codeonly.append(n)
            status[n["id"]] = ("noquote", 0)
        elif n.get("file") not in files:
            stale.append((n, "no file named"))
    unmatched_ids = {n["id"] for n, _ in stale}

    o = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>BA documents vs code</title>'
         '<meta name="viewport" content="width=device-width,initial-scale=1"><style>%s</style></head><body>' % CSS]
    kinds = sorted({n.get("kind", "") for n in notes if n.get("kind")})
    o.append('<header><b>BA documents vs code</b>'
             '<span>' + "".join('<label><input type="checkbox" name="sev" value="%s" checked> %s</label>' % (s, s) for s in ("high", "medium", "low")) + '</span>'
             '<label>Kind <select id="kind"><option value="">all</option>%s</select></label>'
             '<span class="legend"><mark class="yellow">differs</mark> <mark class="red">missing in code</mark> <mark class="blue">code adds</mark> <mark class="green">matches</mark></span>'
             '<span class="mute">code compared: %s</span></header>' % (
                 "".join('<option value="%s">%s</option>' % (E(k), E(KINDS.get(k, k))) for k in kinds),
                 E(str(meta.get("code_commit") or meta.get("commit") or "not recorded"))))
    o.append('<nav id="side">')
    for fi, (f, bl, mine) in enumerate(docs):
        c = [n for n in notes if n.get("file") == f]
        diff = sum(1 for n in c if n.get("kind") != "matches")
        o.append('<a href="#" data-i="%d">%s<span class="cnt">%d / %d</span></a>' % (fi, E(f), diff, len(c)))
    if not docs:
        o.append('<span class="mute">No BA files named by the notes.</span>')
    o.append('<div class="mute" style="margin-top:8px;font-size:12px">differences / all notes</div></nav><main>')
    un = [n for n in notes if n.get("kind") != "matches"]
    o.append('<div class="box"><b>%d notes</b> · %d differences (%d high, %d medium, %d low) · %d match · %d quote(s) moved or changed · %d with no BA text (code adds)</div>' % (
        len(notes), len(un), *(sum(1 for n in un if n.get("severity", "medium") == s) for s in ("high", "medium", "low")),
        len(notes) - len(un), len(stale), len(codeonly)))
    if stale:
        o.append('<div class="box"><b>Quote moved or changed (%d)</b><div class="mute">The BA text was edited since the note was written. Re-read the passage and update the quote.</div>' % len(stale))
        for n, why in stale:
            o.append(card(n, "stale", 0) +
                     '<div class="mute">%s · file <code>%s</code> · was: &ldquo;%s&rdquo;</div>' % (E(why), E(str(n.get("file", ""))), E(str(n.get("quote", ""))[:200])))
        o.append("</div>")
    if codeonly:
        o.append('<div class="box"><b>Code adds, no BA text to anchor (%d)</b>%s</div>' % (len(codeonly), "".join(card(n, "noquote", 0) for n in codeonly)))
    for fi, (f, bl, mine) in enumerate(docs):
        o.append('<section class="doc" id="doc%d"><h2>%s</h2>' % (fi, E(f)))
        if bl is None:
            o.append('<p class="mute">File not found, so its notes are in the list above.</p></section>')
            continue
        k = 0
        while k < len(bl):
            b = bl[k]
            if b["t"] == "tr":
                grp = []
                while k < len(bl) and bl[k]["t"] == "tr":
                    grp.append(bl[k])
                    k += 1
                ids = []
                for r in grp:
                    for n, _, _ in r["hits"]:
                        if n["id"] not in ids:
                            ids.append(n["id"])
                body, hits = render_table(grp), [n for n in mine if n["id"] in ids]
            else:
                body, hits = render_block(b), []
                for n, _, _ in b["hits"]:
                    if n not in hits:
                        hits.append(n)
                k += 1
            side = "".join(card(n, *status.get(n["id"], ("ok", 1))) for n in hits)
            o.append('<div class="row"><div class="c">%s</div><div class="m">%s</div></div>' % (body, side))
        o.append("</section>")
    o.append("</main><script>%s</script></body></html>" % JS)
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, "index.html")
    with open(dst, "w", encoding="utf-8") as fh:
        fh.write("".join(o))
    print("ba_overlay: %s  (%d notes, %d files, %d quote(s) not found, %d code-only)" % (dst, len(notes), len(docs), len(stale), len(codeonly)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
