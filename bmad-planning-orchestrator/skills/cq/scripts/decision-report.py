#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — decision report.

  decision-report.py [--output <folder>] [--since YYYY-MM-DD] [--by ai|any]
                     [--lang en|vi] [--out <file>] [--check]

Builds <output>/reports/decisions-<date>.md from cq-log.md, so a developer who was not
there can see every decision the AI made: where it sits (epic, stories, feature, flow,
scenario), the options with their pros and cons, what was chosen and why, why not the
others, the risk if it is wrong, the assumption, the isolation, the review trigger and the
opus audit verdict.

  --since   only CQs decided on or after this date (a History line with "decided")
  --by      ai (default): decided by the AI · any: every decided CQ
  --check   print the record gaps (missing Where / Why / Audit fields) and exit 1 if any;
            writes nothing
  --brief   after writing the report, print Markdown bullets for the facts to check and
            the audits not passed (the morning report embeds them)

Grouped epic → feature. On top: a summary table, CHECK THESE FACTS (assumptions about
facts only the user has), AUDIT NOT PASSED, and RECORD GAPS.

Planning only: it reads cq-log.md and config.yaml and writes one report file.
Exit 0 ok · 1 gaps found (--check) · 2 no cq-log.md.
"""
import argparse
import datetime as dt
import os
import re
import sys

WHERE = ["Epic", "Stories", "Feature", "Flow", "Scenario", "Kind"]
WHY = ["Choice", "Why chosen", "Why not the others", "Risk if wrong", "Assumption",
       "Assumption kind", "Isolation", "Decided by", "Reversal cost", "Review trigger",
       "Propagated to", "Audit"]
REQUIRED = ["Epic", "Feature", "Flow", "Scenario", "Choice", "Why chosen",
            "Why not the others", "Risk if wrong", "Assumption", "Reversal cost",
            "Review trigger", "Audit"]

L = {
    "en": dict(title="Decision report", intro="Every decision below names where it applies, the options, why it was chosen "
               "and its opus audit. Nothing here asks to be confirmed; reverse one with `bmad:cq` Reverse if you "
               "disagree.", summary="Summary", facts="CHECK THESE FACTS (assumed by the AI, only you know them)",
               audit="AUDIT NOT PASSED", gaps="RECORD GAPS (fields the record leaves empty)", none="_(none)_",
               where="Where", options="Options", decision="Decision", history="History",
               no_epic="(no epic)", no_feature="(no feature)", cols="| CQ | Epic | Feature | Flow | Choice | Cost | Audit |",
               context="Context", rec="Recommendation", status="Status", n="decisions", since="since",
               opt="| # | Option | Pros | Cons | Reversal cost |"),
    "vi": dict(title="Báo cáo quyết định", intro="Mỗi quyết định dưới đây ghi rõ nó thuộc đâu, các phương án, vì sao chọn "
               "và kết quả opus audit. Không cần xác nhận lại; không đồng ý thì đảo bằng `bmad:cq` Reverse.",
               summary="Tóm tắt", facts="KIỂM TRA CÁC SỰ THẬT NÀY (AI giả định, chỉ bạn biết)",
               audit="AUDIT CHƯA ĐẠT", gaps="HỒ SƠ CÒN THIẾU (trường bị bỏ trống)", none="_(không có)_",
               where="Ở đâu", options="Các phương án", decision="Quyết định", history="Lịch sử",
               no_epic="(chưa gắn epic)", no_feature="(chưa gắn tính năng)",
               cols="| CQ | Epic | Tính năng | Luồng | Lựa chọn | Chi phí đảo | Audit |",
               context="Bối cảnh", rec="Khuyến nghị", status="Trạng thái", n="quyết định", since="từ",
               opt="| # | Phương án | Ưu điểm | Khuyết điểm | Chi phí đảo ngược |"),
}
VI_FIELD = {"Epic": "Epic", "Stories": "Story", "Feature": "Tính năng", "Flow": "Luồng",
            "Scenario": "Tình huống", "Kind": "Loại", "Choice": "Lựa chọn", "Why chosen": "Vì sao chọn",
            "Why not the others": "Vì sao không chọn phương án khác", "Risk if wrong": "Rủi ro nếu sai",
            "Assumption": "Giả định", "Assumption kind": "Loại giả định", "Isolation": "Cô lập",
            "Decided by": "Người quyết", "Reversal cost": "Chi phí đảo ngược",
            "Review trigger": "Điều kiện xem lại", "Propagated to": "Đã cập nhật vào", "Audit": "Audit"}

FIELD = re.compile(r"^\s*-\s+\*\*([^*:]+):\*\*[ \t]*(.*)$")
BLANK = re.compile(r"^\s*(<[^>]*>|—|-|tbd|n/a)?\s*$", re.I)


def read(path):
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            return f.read().replace("\r\n", "\n")
    except OSError:
        return ""


def find_output(given):
    if given:
        return given
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if os.path.isfile(os.path.join(root, "bmad-output", "config.yaml")):
        return os.path.join(root, "bmad-output")
    for name in sorted(os.listdir(root)):
        if os.path.isfile(os.path.join(root, name, "config.yaml")) and \
                os.path.isfile(os.path.join(root, name, "cq-log.md")):
            return os.path.join(root, name)
    return os.path.join(root, "bmad-output")


def config_value(cfg, section, key):
    sec = None
    for line in cfg.split("\n"):
        m = re.match(r"^([A-Za-z_]+):\s*(#.*)?$", line)
        if m:
            sec = m.group(1)
            continue
        m = re.match(r"^\s+([A-Za-z_]+):\s*\"?([^\"#\n]*)\"?", line)
        if m and sec == section and m.group(1) == key:
            return m.group(2).strip()
    return ""


def blank(v):
    return v is None or bool(BLANK.match(v))


def parse(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    cqs = []
    for m in re.finditer(r"^## (CQ-\d+):?\s*(.*?)\s*$(.*?)(?=^## |\Z)", text, re.M | re.S):
        cq = {"id": m.group(1), "title": m.group(2), "fields": {}, "options": [], "history": []}
        part = None
        for line in m.group(3).split("\n"):
            h = re.match(r"^###\s+(.*)$", line)
            if h:
                part = h.group(1).strip().lower()
                continue
            f = FIELD.match(line)
            if f and part != "history":
                cq["fields"].setdefault(f.group(1).strip(), f.group(2).strip())
                continue
            if part == "options" and line.lstrip().startswith("|"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if cells and cells[0] not in ("#", "") and not set(cells[0]) <= set("-: "):
                    cq["options"].append(cells)
            elif part == "history" and re.match(r"^\s*-\s+\d{4}-\d{2}-\d{2}", line):
                cq["history"].append(line.strip()[2:])
        cqs.append(cq)
    return cqs


def decided_on(cq):
    """Date of the LAST History line that records a decision (re-decided after a Reverse
    counts from the new date; "to be decided" / "undecided" are not decisions)."""
    day = ""
    for h in cq["history"]:
        low = h.lower()
        to_decided = re.search(r"(→|->)\s*(provisional|confirmed)\b", low)
        said = re.search(r"(?<![\w-])(auto-|re-)?decided\b", low) and not re.search(r"\b(to be|un)\s*decided", low) \
            and re.search(r"provisional|confirmed", low)
        if to_decided or said:
            day = h[:10]
    return day


def pick(cqs, since, by):
    res = []
    for cq in cqs:
        status = cq["fields"].get("Status", "").split()[0:1]
        if not status or status[0].lower() not in ("provisional", "confirmed"):
            continue
        if by == "ai" and "ai" not in re.findall(r"[a-z]+", cq["fields"].get("Decided by", "").lower()):
            continue
        day = decided_on(cq)
        if since and (not day or day < since):
            continue
        res.append(cq)
    return res


def gaps(cq):
    return [k for k in REQUIRED if blank(cq["fields"].get(k))]


def label(k, lang):
    return VI_FIELD.get(k, k) if lang == "vi" else k


def short(v, n=60):
    v = (v or "—").replace("|", "/")
    return v if len(v) <= n else v[: n - 1] + "…"


def render(sel, lang, since):
    t = L[lang]
    f = lambda cq, k: cq["fields"].get(k, "")
    out = [f"# {t['title']} — {dt.date.today().isoformat()}", ""]
    out += [t["intro"], "", f"{len(sel)} {t['n']}" + (f" · {t['since']} {since}" if since else ""), ""]
    out += [f"## {t['summary']}", "", t["cols"], "|---|---|---|---|---|---|---|"]
    for cq in sel:
        out.append(f"| [{cq['id']}](#{cq['id'].lower()}) | {short(f(cq, 'Epic'), 30)} | {short(f(cq, 'Feature'), 30)} | "
                   f"{short(f(cq, 'Flow'), 30)} | {short(f(cq, 'Choice'))} | {short(f(cq, 'Reversal cost'), 10)} | "
                   f"{short(f(cq, 'Audit').split('·')[0].strip(), 10)} |")
    out.append("")
    facts = [cq for cq in sel if "user fact" in f(cq, "Assumption kind").lower()]
    out += [f"## {t['facts']}", ""]
    out += [f"- **{cq['id']}** {cq['title']}: {f(cq, 'Assumption')} ({label('Isolation', lang)}: {f(cq, 'Isolation') or '—'})"
            for cq in facts] or [t["none"]]
    out.append("")
    bad = [cq for cq in sel if not f(cq, "Audit").upper().startswith("PASS")]
    out += [f"## {t['audit']}", ""]
    out += [f"- **{cq['id']}** {cq['title']}: {f(cq, 'Audit') or '—'}" for cq in bad] or [t["none"]]
    out.append("")
    gl = [(cq, gaps(cq)) for cq in sel]
    out += [f"## {t['gaps']}", ""]
    out += [f"- **{cq['id']}**: " + ", ".join(label(k, lang) for k in g) for cq, g in gl if g] or [t["none"]]
    out.append("")

    groups = {}
    for cq in sel:
        e = f(cq, "Epic") if not blank(f(cq, "Epic")) else t["no_epic"]
        fe = f(cq, "Feature") if not blank(f(cq, "Feature")) else t["no_feature"]
        groups.setdefault(e, {}).setdefault(fe, []).append(cq)
    for e in sorted(groups, key=lambda x: (x == t["no_epic"], x)):
        out += [f"## {e}", ""]
        for fe in sorted(groups[e], key=lambda x: (x == t["no_feature"], x)):
            out += [f"### {fe}", ""]
            for cq in groups[e][fe]:
                out += [f'<a id="{cq["id"].lower()}"></a>', f"#### {cq['id']} · {cq['title']}", ""]
                out.append(f"- **{t['status']}:** {f(cq, 'Status') or '—'}")
                if f(cq, "Context"):
                    out.append(f"- **{t['context']}:** {f(cq, 'Context')}")
                out += ["", f"**{t['where']}**", ""]
                out += [f"- **{label(k, lang)}:** {f(cq, k) or '—'}" for k in WHERE]
                if cq["options"]:
                    out += ["", f"**{t['options']}**", "", t["opt"], "|---|---|---|---|---|"]
                    out += ["| " + " | ".join((c + [""] * 5)[:5]) + " |" for c in cq["options"]]
                if f(cq, "Recommendation"):
                    out += ["", f"- **{t['rec']}:** {f(cq, 'Recommendation')}"]
                out += ["", f"**{t['decision']}**", ""]
                out += [f"- **{label(k, lang)}:** {f(cq, k) or '—'}" for k in WHY]
                if cq["history"]:
                    out += ["", f"**{t['history']}**", ""] + [f"- {h}" for h in cq["history"]]
                out.append("")
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--output")
    ap.add_argument("--since", default="")
    ap.add_argument("--by", choices=["ai", "any"], default="ai")
    ap.add_argument("--lang", choices=["en", "vi"])
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--brief", action="store_true")
    a = ap.parse_args()

    out = find_output(a.output)
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    log = config_value(read(os.path.join(out, "config.yaml")), "paths", "cq_log")
    log = (log if os.path.isabs(log) else os.path.join(root, log)) if log and "{{" not in log else ""
    if not log or not os.path.isfile(log):
        log = os.path.join(out, "cq-log.md")   # paths.cq_log (as bmad:cq writes it) first
    text = read(log)
    if not text:
        print(f"No cq-log.md ({log}).", file=sys.stderr)
        return 2
    sel = pick(parse(text), a.since, a.by)

    if a.check:
        bad = [(cq["id"], gaps(cq)) for cq in sel if gaps(cq)]
        for i, g in bad:
            print(f"{i}: missing {', '.join(g)}")
        print(f"decision records: {len(sel)} checked, {len(bad)} with gaps")
        return 1 if bad else 0

    lang = a.lang
    if not lang:
        comm = config_value(read(os.path.join(out, "config.yaml")), "languages", "communication").lower()
        lang = "vi" if comm.startswith(("vi", "tiếng việt", "tieng viet")) else "en"
    path = a.out or os.path.join(out, "reports", f"decisions-{a.since or dt.date.today().isoformat()}.md")
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(render(sel, lang, a.since))
    if a.brief:
        rel = os.path.relpath(path, os.path.dirname(out))
        print(f"- Full record ({len(sel)} decisions: where, options, why, risk, audit): `{rel}`")
        for cq in sel:
            fl = cq["fields"]
            if "user fact" in fl.get("Assumption kind", "").lower():
                print(f"- CHECK FACT {cq['id']} {cq['title']}: {fl.get('Assumption', '—')}")
            if not fl.get("Audit", "").upper().startswith("PASS"):
                print(f"- AUDIT {cq['id']} {cq['title']}: {fl.get('Audit') or 'not audited'}")
            if gaps(cq):
                print(f"- RECORD GAP {cq['id']}: missing {', '.join(gaps(cq))}")
        return 0
    print(f"Decision report → {path} ({len(sel)} decisions, "
          f"{sum(1 for cq in sel if gaps(cq))} with record gaps)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
