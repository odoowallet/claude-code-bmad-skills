#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — UX board: check, render, screenshot, record review.

The UX board is the review surface of bmad:ux: one self-contained HTML page that shows the
business flows in the order people work (setup / master data first, then the main flows),
each flow as a storyboard of real-looking prototype screens with their branches, and every
screen with its states, its design source and the flows that use it.

Inputs (planning artifacts, all under <output>/ux/ by default):
  board.json         the data (schema: skills/ux/REFERENCE.md §UX board)
  screens/<ID>.html  one prototype screen per file, states split by <!-- state: name | Label -->
  ../DESIGN.md, ../EXPERIENCE.md, ../journeys.md  read for consistency checks only

Commands:
  check   [--board B] [--json]            exit 0 clean · 1 errors (FAIL) · 2 warnings (CONCERNS)
  render  [--board B] [--embed] [--out F]  writes ux/ux-board.html (self-contained)
  shots   [--board B]                      renders, then PNGs of every screen state and board view
                                           into ux/shots/ with a local Chrome / Edge / Chromium
  review  [--board B] --verdict V --report R [--round N]   records the audit verdict + content hash
  new     [--board B] [--lang vi|en]       scaffolds an empty board.json + screens/ (never overwrites)
  capture <url> --name N [--size WxH]      screenshot of a public page into <output>/design-sources/
  --sample                                 use the bundled sample board (templates/board-sample)

It reads and writes planning files only: it never touches application code and never installs
anything. Only `capture` opens a web page (a public URL the user gave; it always prompts).
Run it through scripts/py.sh.
"""
import argparse
import base64
import datetime
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
KIT = SKILL / "templates" / "ux-kit.css"
SAMPLE = SKILL / "templates" / "board-sample" / "board.json"
ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()

VIEWPORTS = {"desktop": (1280, 800), "laptop": (1440, 900), "tablet": (1024, 768),
             "tablet-portrait": (768, 1024), "phone": (390, 844)}
STATE_RE = re.compile(r"<!--\s*state:\s*([a-z0-9][a-z0-9-]*)\s*(?:\|\s*(.*?))?\s*-->", re.I)
RAW_COLOR_RE = re.compile(r"(?<![\w&])#[0-9a-f]{3,8}\b|\brgba?\(|\bhsla?\(", re.I)
RAW_FONT_RE = re.compile(r"font-size\s*:\s*\d", re.I)
STYLE_ATTR_RE = re.compile(r"""\bstyle\s*=\s*["']([^"']*)["']""", re.I)
STYLE_TAG_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.I | re.S)
KINDS_SOURCE = {"figma", "image", "web", "current-ui", "domain", "other"}
ROLES = {"binding", "colors", "reference"}
STATUSES = {"from-source", "drawn", "missing", "approved"}
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
TOKEN_KEY_RE = re.compile(r"^--[a-z0-9-]+$")
BAD_VALUE_RE = re.compile(r"[<>{};]")
SAFE_LINK_RE = re.compile(r"^(https?:|file:|\.{0,2}/|[\w.-]+/)", re.I)
DENSITY_KEYS = ("--text-", "--control-h", "--cell-py", "--topbar-h")
BRANCH_KINDS = {"error", "empty", "approval", "alt", "loading", "offline"}

# Text pairs must reach 4.5:1, UI pairs 3:1 (WCAG 2.1 AA 1.4.3 / 1.4.11).
TEXT_PAIRS = [("--color-text", "--color-bg"), ("--color-text", "--color-surface"),
              ("--color-text-muted", "--color-surface"), ("--color-text-muted", "--color-bg"),
              ("--color-text-muted", "--color-surface-2"), ("--color-on-primary", "--color-primary"),
              ("--color-primary-text", "--color-primary-soft"), ("--color-primary-text", "--color-surface"),
              ("--color-nav-text", "--color-nav-bg"), ("--color-nav-active-text", "--color-nav-active-bg"),
              ("--color-success", "--color-success-soft"), ("--color-warning", "--color-warning-soft"),
              ("--color-danger", "--color-danger-soft"), ("--color-info", "--color-info-soft"),
              ("--color-danger", "--color-surface"), ("--color-on-danger", "--color-danger")]
UI_PAIRS = [("--color-control-border", "--color-surface"), ("--color-focus", "--color-surface"),
            ("--color-focus", "--color-bg")]

T = {
    "vi": {"overview": "Tổng quan", "map": "Bản đồ nghiệp vụ", "map_sub": "Đi từ trái sang phải: phần chuẩn bị (dữ liệu nền, mở ngày…) có trước, rồi mới tới luồng chính.",
           "offboard": "không có trên board", "out_scope": "Ngoài phạm vi board này", "deps": "Mỗi luồng cần gì có trước", "deps_sub": "Mỗi dòng: thứ một luồng cần, và luồng nào tạo ra nó.",
           "flow": "Luồng", "setup": "Chuẩn bị", "main": "Luồng chính", "setup_flows": "Luồng chuẩn bị", "main_flows": "Luồng chính", "steps": "bước", "needs": "Cần có trước",
           "made_by": "Tạo bởi", "blocked": "Chặn", "ok": "Đã có", "user_does": "Người dùng", "system_does": "Hệ thống",
           "branches": "Nhánh", "persona": "Ai làm", "goal": "Mục tiêu", "data": "Dữ liệu mẫu", "done": "Xong khi",
           "screens": "Màn hình", "system": "Hệ thống giao diện", "directions": "Hướng thiết kế", "checks": "Kiểm tra",
           "sources": "Nguồn thiết kế", "binding": "Làm đúng theo", "colors": "Chỉ lấy màu", "reference": "Tham khảo",
           "from-source": "Theo nguồn", "drawn": "Tự vẽ", "missing": "Còn thiếu", "approved": "Đã duyệt",
           "states": "Trạng thái", "compare": "So với nguồn", "used_in": "Dùng ở", "purpose": "Mục đích",
           "notes": "Ghi chú", "open_q": "Câu hỏi còn mở", "review": "Cổng duyệt", "no_review": "Chưa duyệt",
           "stale": "đã đổi sau lần duyệt", "chosen": "Đã chọn", "pros": "Hợp vì", "cons": "Đánh đổi",
           "colors": "Màu", "type": "Chữ", "spacing": "Khoảng cách", "radius": "Bo góc", "shadow": "Đổ bóng",
           "components": "Thành phần", "prev": "Luồng trước", "next": "Luồng sau", "errors": "Lỗi", "warnings": "Cảnh báo",
           "clean": "Không có vấn đề.", "sketch_note": "Bản phác: phong cách trung tính, chưa chốt hướng thiết kế. Dùng để quyết định làm hay không, chưa phải giao diện để dựng.",
           "legend": "Chú giải", "stage": "Giai đoạn", "flows": "luồng", "screens_n": "màn", "source_img": "Nguồn",
           "prototype": "Bản dựng", "take": "Lấy gì", "planning": "Bản kế hoạch để duyệt. Ứng dụng thật dựng bằng component của dự án theo DESIGN.md, nhìn phải giống bản này.",
           "no_source": "Không có nguồn: tự vẽ theo phong cách đã chốt", "app": "Ứng dụng", "contrast": "Độ tương phản",
           "step": "Bước", "kind": {"error": "Lỗi", "empty": "Rỗng", "approval": "Cần duyệt", "alt": "Nhánh khác", "loading": "Đang tải", "offline": "Mất mạng"}},
    "en": {"overview": "Overview", "map": "Business flow map", "map_sub": "Left to right: what must be prepared first (master data, opening the day…), then the main flows.",
           "offboard": "not on this board", "out_scope": "Outside this board", "deps": "What each flow needs first", "deps_sub": "Each row: what a flow needs, and which flow makes it.",
           "flow": "Flow", "setup": "Setup", "main": "Main flow", "setup_flows": "Setup flows", "main_flows": "Main flows", "steps": "steps", "needs": "Needs first",
           "made_by": "Made by", "blocked": "Blocked", "ok": "Ready", "user_does": "User", "system_does": "System",
           "branches": "Branches", "persona": "Who", "goal": "Goal", "data": "Sample data", "done": "Done when",
           "screens": "Screens", "system": "Design system", "directions": "Design directions", "checks": "Checks",
           "sources": "Design sources", "binding": "Match exactly", "colors": "Colours only", "reference": "Reference",
           "from-source": "From source", "drawn": "Drawn", "missing": "Missing", "approved": "Approved",
           "states": "States", "compare": "Compare with source", "used_in": "Used in", "purpose": "Purpose",
           "notes": "Notes", "open_q": "Open questions", "review": "Review gate", "no_review": "Not reviewed",
           "stale": "changed since the review", "chosen": "Chosen", "pros": "Fits because", "cons": "Trade-offs",
           "colors": "Colour", "type": "Type", "spacing": "Spacing", "radius": "Radius", "shadow": "Elevation",
           "components": "Components", "prev": "Previous flow", "next": "Next flow", "errors": "Errors", "warnings": "Warnings",
           "clean": "No issues.", "sketch_note": "Sketch: neutral style, no design direction chosen yet. For the go / no-go decision, not a UI to build from.",
           "legend": "Legend", "stage": "Stage", "flows": "flows", "screens_n": "screens", "source_img": "Source",
           "prototype": "Prototype", "take": "What we take", "planning": "Planning artifact for review. The app is built with the project's own components and DESIGN.md tokens, and must look like this.",
           "no_source": "No source: drawn in the chosen style", "app": "App", "contrast": "Contrast",
           "step": "Step", "kind": {"error": "Error", "empty": "Empty", "approval": "Approval", "alt": "Alternative", "loading": "Loading", "offline": "Offline"}},
}


# ------------------------------------------------------------------ paths & loading

def out_dir():
    for c in [ROOT / "bmad-output" / "config.yaml"] + sorted(ROOT.glob("*/config.yaml")):
        try:
            t = c.read_text(encoding="utf-8")
        except OSError:
            continue
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        if m and "{{" not in m.group(1):
            p = re.sub(r"^\{project-root\}/?", "", m.group(1))
            return Path(p) if os.path.isabs(p) else ROOT / p
    return ROOT / "bmad-output"


def doc_lang():
    for c in [out_dir() / "config.yaml"]:
        try:
            t = c.read_text(encoding="utf-8")
        except OSError:
            continue
        m = re.search(r"^\s*document_output:\s*['\"]?([^'\"#\n]+)", t, re.M)
        if m and re.search(r"viet|tiếng việt|\bvi\b", m.group(1), re.I):
            return "vi"
    return "en"


def board_path(a):
    if a.sample:
        return SAMPLE
    return Path(a.board).resolve() if a.board else out_dir() / "ux" / "board.json"


def load_board(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"ux_board: {p} not found. Create it with: ux_board.py new")
    except json.JSONDecodeError as e:
        sys.exit(f"ux_board: {p} is not valid JSON: {e}")


def kit_tokens():
    css = KIT.read_text(encoding="utf-8")
    block = css[css.index(".ui-root {"):css.index("/* ---- Base ---- */")]
    return dict(re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", block))


def effective_tokens(board, extra=None):
    t = kit_tokens()
    t.update((board.get("style") or {}).get("tokens") or {})
    t.update(extra or {})
    return t


def parse_states(text):
    """Screen file → [(state, label, html)] split on <!-- state: name | Label --> markers."""
    marks = list(STATE_RE.finditer(text))
    if not marks:
        return [("default", "Default", text.strip())]
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out.append((m.group(1).lower(), (m.group(2) or m.group(1)).strip(), text[m.end():end].strip()))
    return out


def load_screens(board, base):
    """{screen id: [(state, label, html)] or None when the file is missing}. A screen with
    "shell": "<name>" is wrapped in screens/_shell-<name>.html at {{content}}; {{title}} becomes
    the screen name and the element with data-nav="<screen nav>" is marked active."""
    res, shells = {}, {}
    for s in board.get("screens", []):
        f = s.get("file") or f"screens/{s.get('id')}.html"
        try:
            lst = parse_states((base / f).read_text(encoding="utf-8"))
        except OSError:
            res[s.get("id")] = None
            continue
        sh = s.get("shell")
        if sh:
            if sh not in shells:
                try:
                    shells[sh] = (base / "screens" / f"_shell-{sh}.html").read_text(encoding="utf-8")
                except OSError:
                    shells[sh] = None
            tpl = shells[sh]
            if tpl is not None:
                nav = s.get("nav")
                if nav:
                    tpl = tpl.replace('data-nav="%s"' % nav, 'data-nav="%s" data-active' % nav)
                tpl = tpl.replace("{{title}}", html.escape(str(s.get("title") or s.get("name") or "")))
                lst = [(n, lab, tpl.replace("{{content}}", body)) for n, lab, body in lst]
        res[s.get("id")] = lst
    return res


def shell_missing(board, base):
    return sorted({s["shell"] for s in board.get("screens", []) if s.get("shell")
                   and not (base / "screens" / f"_shell-{s['shell']}.html").is_file()})


def viewport(s):
    v = (s.get("viewport") or "desktop").lower()
    if v in VIEWPORTS:
        return VIEWPORTS[v]
    m = re.match(r"^(\d{3,4})x(\d{3,4})$", v)
    return (int(m.group(1)), int(m.group(2))) if m else VIEWPORTS["desktop"]


def content_hash(board, base):
    h = hashlib.sha256()
    b = dict(board)
    b.pop("review", None)
    h.update(json.dumps(b, sort_keys=True, ensure_ascii=False).encode())
    files = [base / (s.get("file") or f"screens/{s.get('id')}.html") for s in board.get("screens", [])]
    files += sorted((base / "screens").glob("_shell-*.html"))
    imgs = [x.get("image") for x in board.get("sources", [])] + [(s.get("source") or {}).get("image") for s in board.get("screens", [])]
    files += [base / i for i in imgs if i]
    for p in sorted(set(files), key=str):
        if p.is_file():
            h.update(str(p.name).encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


# ------------------------------------------------------------------ contrast

def norm_val(v):
    return re.sub(r"[\s'\"]", "", str(v)).lower()


def _lum(hexv):
    hexv = hexv.strip().lstrip("#")
    if len(hexv) == 3:
        hexv = "".join(c * 2 for c in hexv)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", hexv):
        return None
    rgb = [int(hexv[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    rgb = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def contrast(a, b):
    la, lb = _lum(a), _lum(b)
    if la is None or lb is None:
        return None
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ------------------------------------------------------------------ check

def maker_of(text, flow_ids, offboard=()):
    """'J-00 step 2' → ('flow', 'J-00', 2); a journey not drawn on this board → ('offboard', 'J-11', 4);
    'seed' → ('other', …); unknown → ('unknown', …)."""
    t = (text or "").strip()
    m = re.match(r"^([A-Za-z0-9][\w.-]*)", t)
    st = re.search(r"\b(?:steps?|bước)\s+(\d+)", t, re.I)
    if m and m.group(1) in flow_ids:
        return ("flow", m.group(1), int(st.group(1)) if st else None)
    if m and m.group(1) in offboard:
        return ("offboard", m.group(1), int(st.group(1)) if st else None)
    if re.match(r"^(seed|import|outside|ngoài|bên ngoài|cq-\d+|migration)", t, re.I):
        return ("other", t, None)
    return ("unknown", t, None)


def journey_ids(base):
    """Journey ids (J-NN) in the output folder's journeys.md, empty when there is none."""
    jr = Path(base).parent / "journeys.md"
    if not jr.is_file():
        return set()
    return set(re.findall(r"^##\s+(J-\d+)\b", jr.read_text(encoding="utf-8"), re.M))


def out_of_scope(board):
    """outOfScope: ["J-02", {"id": "J-11", "why": "…"}] → {id: why}. Journeys left off this board on purpose."""
    res = {}
    for x in board.get("outOfScope") or []:
        if isinstance(x, dict) and x.get("id"):
            res[str(x["id"])] = str(x.get("why") or "")
        elif isinstance(x, str) and x:
            res[x] = ""
    return res


def run_checks(board, base):
    errs, warns = [], []
    E, W = errs.append, warns.append
    if board.get("schemaVersion") != 1:
        E("schemaVersion must be 1")
    screens = {s.get("id"): s for s in board.get("screens", []) if s.get("id")}
    flows = {f.get("id"): f for f in board.get("flows", []) if f.get("id")}
    sources = {s.get("id"): s for s in board.get("sources", []) if s.get("id")}
    if not flows:
        E("no flows: the board needs at least one flow (setup flows first, then the main flows)")
    oos = out_of_scope(board)
    jids = journey_ids(base)
    offboard = (set(oos) | jids) - set(flows)
    for i in sorted(set(oos) & set(flows)):
        W(f"outOfScope lists {i}, but {i} is drawn on the board")
    for kind, items in (("screen", board.get("screens", [])), ("flow", board.get("flows", [])),
                        ("source", board.get("sources", [])), ("stage", board.get("stages", []))):
        seen = set()
        for it in items:
            i = it.get("id")
            if not i:
                E(f"a {kind} has no id")
            elif not ID_RE.match(str(i)):
                E(f"{kind} id '{i}': use letters, digits, '-', '_' or '.' only (it becomes a link and a file name)")
            elif i in seen:
                E(f"duplicate {kind} id {i}")
            seen.add(i)
    for s in board.get("sources", []):
        if s.get("role") not in ROLES:
            E(f"source {s.get('id')}: role must be binding, colors or reference")
        if s.get("kind") not in KINDS_SOURCE:
            W(f"source {s.get('id')}: kind '{s.get('kind')}' is not one of {sorted(KINDS_SOURCE)}")
        img = s.get("image")
        if img and not (base / img).is_file():
            W(f"source {s.get('id')}: image {img} not found")

    states = load_screens(board, base)
    for sh in shell_missing(board, base):
        E(f"shell '{sh}': screens/_shell-{sh}.html not found")
    # stages
    stage_of, order = {}, {}
    for i, st in enumerate(board.get("stages", [])):
        for fid in st.get("flows", []):
            if fid not in flows:
                E(f"stage {st.get('id')}: flow {fid} does not exist")
            if fid in stage_of:
                E(f"flow {fid} is in two stages ({stage_of[fid]} and {st.get('id')}): one stage per flow")
            stage_of[fid] = st.get("id")
            order[fid] = i
    for fid in flows:
        if fid not in stage_of:
            E(f"flow {fid} is in no stage: every flow belongs to one stage of the business flow map")

    # screens
    used = {}
    for sid, s in screens.items():
        if states.get(sid) is None:
            E(f"screen {sid}: file {s.get('file') or f'screens/{sid}.html'} not found")
            continue
        st = s.get("status")
        if st not in STATUSES:
            E(f"screen {sid}: status must be one of {sorted(STATUSES)}")
        if st == "missing":
            W(f"screen {sid}: status missing — no source and not drawn yet")
        src = s.get("source") or {}
        if src.get("id") and src["id"] not in sources:
            E(f"screen {sid}: source {src['id']} is not in sources")
        if src.get("id") in sources and sources[src["id"]].get("role") == "binding":
            img = src.get("image") or sources[src["id"]].get("image")
            if not img:
                W(f"screen {sid}: binding source {src['id']} but no source image to compare with")
            elif not (base / img).is_file():
                W(f"screen {sid}: source image {img} not found")
        if src.get("id") in sources and sources[src["id"]].get("role") == "colors":
            E(f"screen {sid}: source {src['id']} gives colours only; it cannot be the source of a screen")
        if st == "from-source" and not src.get("id"):
            E(f"screen {sid}: status from-source but no source id")
        for name, _, body in states[sid]:
            css = " ".join(STYLE_ATTR_RE.findall(body) + STYLE_TAG_RE.findall(body))
            for m in RAW_COLOR_RE.finditer(css):
                W(f"screen {sid} [{name}]: raw colour '{m.group(0)}' in a style — use a token var(--color-…)")
                break
            if RAW_FONT_RE.search(css):
                W(f"screen {sid} [{name}]: raw font-size in a style — use var(--text-…)")
        if not s.get("purpose"):
            W(f"screen {sid}: no purpose")

    def state_ok(sid, state, where):
        if sid not in screens:
            E(f"{where}: screen {sid} does not exist")
            return
        used.setdefault(sid, []).append(where)
        if states.get(sid) and state and state not in [n for n, _, _ in states[sid]]:
            E(f"{where}: screen {sid} has no state '{state}' (has: {', '.join(n for n, _, _ in states[sid])})")

    # flows, steps, needs
    edges = {}
    step_edges = []
    has_setup = any(f.get("kind") == "setup" for f in flows.values())
    for fid, f in flows.items():
        if f.get("kind") not in ("setup", "main"):
            E(f"flow {fid}: kind must be setup or main")
        steps = f.get("steps") or []
        if not steps:
            E(f"flow {fid}: no steps")
        nums = [s.get("n") for s in steps]
        if nums != list(range(1, len(steps) + 1)):
            E(f"flow {fid}: steps must be numbered 1..{len(steps)} in order")
        branches = 0
        for s in steps:
            where = f"{fid} step {s.get('n')}"
            state_ok(s.get("screen"), s.get("state"), where)
            if not s.get("user") or not s.get("system"):
                W(f"{where}: say what the user does and what the system shows")
            for b in s.get("branches") or []:
                branches += 1
                if b.get("kind") not in BRANCH_KINDS:
                    W(f"{where} branch {b.get('id')}: kind should be one of {sorted(BRANCH_KINDS)}")
                state_ok(b.get("screen") or s.get("screen"), b.get("state"), f"{where} branch {b.get('id') or b.get('label')}")
        kinds_b = {b.get("kind") for s in steps for b in s.get("branches") or []}
        if f.get("kind") == "main" and not kinds_b & {"error", "offline"} and not f.get("noErrorBranch"):
            E(f"flow {fid}: no error branch — draw what happens when it fails (or set noErrorBranch with the reason)")
        needs = f.get("needs") or []
        if f.get("kind") == "main" and has_setup and not needs:
            W(f"flow {fid}: main flow with no 'needs' — say what must exist first (or write a need with madeBy 'seed')")
        for n in needs:
            k, ref, step = maker_of(n.get("madeBy"), flows, offboard)
            if k == "offboard" and ref not in oos:
                W(f"flow {fid}: need '{n.get('what')}' is made by {ref}, a journey not drawn on this board — draw it or list it in outOfScope")
            if k == "unknown":
                E(f"flow {fid}: need '{n.get('what')}' made by '{n.get('madeBy')}' — no such flow (use a flow id, 'seed', 'import', 'outside: …' or a CQ id)")
            elif k == "flow":
                if ref == fid:
                    E(f"flow {fid}: need '{n.get('what')}' is made by the flow itself")
                if step is not None and not 1 <= step <= len(flows[ref].get("steps") or []):
                    E(f"flow {fid}: need '{n.get('what')}' points at {ref} step {step}, which does not exist")
                edges.setdefault(fid, set()).add(ref)
                fs = n.get("forStep")
                nsteps = len(steps)
                if fs is not None and not (isinstance(fs, int) and 1 <= fs <= nsteps):
                    E(f"flow {fid}: need '{n.get('what')}' has forStep {fs}, which is not a step of {fid}")
                    fs = None
                step_edges.append(((fid, fs or 1), (ref, step if step and 1 <= step <= len(flows[ref].get("steps") or []) else len(flows[ref].get("steps") or []) or 1)))
                if fid in order and ref in order and order[ref] > order[fid]:
                    E(f"flow {fid}: needs '{n.get('what')}' from {ref}, which sits in a LATER stage — move {ref} earlier")
    # cycles, step by step: step k of a flow comes after its step k-1 and after what its needs
    # name (forStep says from which step a need applies, default the first) — so two setup flows
    # that interleave (A step 3 → B step 5 → A step 6) are not a cycle, a real deadlock is.
    deps = {}
    for fid, f in flows.items():
        for i in range(2, len(f.get("steps") or []) + 1):
            deps.setdefault((fid, i), set()).add((fid, i - 1))
    for a, b in step_edges:
        deps.setdefault(a, set()).add(b)
    seen, stack, reported = set(), [], set()

    def dfs(n):
        if n in stack:
            loop = stack[stack.index(n):] + [n]
            fl = []
            for x in loop:
                if not fl or fl[-1] != x[0]:
                    fl.append(x[0])
            key = frozenset(fl)
            if len(key) > 1 and key not in reported:
                reported.add(key)
                links = ["%s step %d needs %s step %d" % (x + y) for x, y in zip(loop, loop[1:]) if x[0] != y[0]]
                E("dependency cycle between flows: " + " → ".join(fl) + " (" + "; ".join(links)
                  + ") — set forStep on a need if it applies only from a later step")
            return
        if n in seen:
            return
        seen.add(n)
        stack.append(n)
        for m in sorted(deps.get(n, ()), key=str):
            dfs(m)
        stack.pop()
    for n in sorted(deps, key=str):
        dfs(n)
    for sid in screens:
        if sid not in used and states.get(sid) is not None:
            W(f"screen {sid}: no flow step or branch uses it")

    # tokens
    for where, tks in [("style.tokens", (board.get("style") or {}).get("tokens") or {}), ("style.touch", (board.get("style") or {}).get("touch") or {})] + \
            [("direction %s" % d.get("id"), d.get("tokens") or {}) for d in board.get("directions") or []]:
        for k, v in tks.items():
            if not safe_token(k, v):
                E(f"{where}: token {k!r} = {v!r} — names are --lowercase-dashes, values must not contain < > {{ }} ;")
    for d in board.get("directions") or []:
        if not ID_RE.match(str(d.get("id") or "")):
            E(f"direction id '{d.get('id')}': letters, digits, '-', '_' or '.' only")
    for s in board.get("sources", []):
        if s.get("link") and not SAFE_LINK_RE.match(str(s["link"])):
            E(f"source {s.get('id')}: link must be http(s), file: or a relative path")
    tok = effective_tokens(board)
    unread = sorted({x for a, b in TEXT_PAIRS + UI_PAIRS for x in (a, b) if tok.get(x) and _lum(tok[x]) is None and x != "--color-backdrop"})
    for x in unread:
        W(f"tokens: cannot check contrast for {x} = {tok[x]} — write colours as #rrggbb")
    for a, b in TEXT_PAIRS:
        r = contrast(tok.get(a, ""), tok.get(b, ""))
        if r is not None and r < 4.5:
            E(f"tokens: {a} on {b} is {r:.2f}:1 — text needs 4.5:1")
    for a, b in UI_PAIRS:
        r = contrast(tok.get(a, ""), tok.get(b, ""))
        if r is not None and r < 3:
            E(f"tokens: {a} on {b} is {r:.2f}:1 — UI needs 3:1")
    dirs = board.get("directions") or []
    for d in dirs:
        dt = effective_tokens({}, d.get("tokens"))
        for a, b in TEXT_PAIRS:
            r = contrast(dt.get(a, ""), dt.get(b, ""))
            if r is not None and r < 4.5:
                W(f"direction {d.get('id')}: {a} on {b} is {r:.2f}:1")
                break
    for i, d1 in enumerate(dirs):
        for d2 in dirs[i + 1:]:
            t1, t2 = effective_tokens({}, d1.get("tokens")), effective_tokens({}, d2.get("tokens"))
            diff = [k for k in set(t1) | set(t2) if norm_val(t1.get(k, "")) != norm_val(t2.get(k, ""))]
            if len(diff) < 6:
                W(f"directions {d1.get('id')} and {d2.get('id')} differ in only {len(diff)} token(s) — make them genuinely different (surfaces, type, shape, not just the accent)")
    if dirs and board.get("directionState") and board.get("directionScreen") in screens and states.get(board["directionScreen"]) \
            and board["directionState"] not in [n for n, _, _ in states[board["directionScreen"]]]:
        E(f"directionState {board['directionState']} is not a state of {board['directionScreen']}")
    if dirs and not (board.get("style") or {}).get("direction") and board.get("depth") != "sketch":
        W("directions exist but style.direction is empty — the user has not chosen one")
    if dirs and board.get("directionScreen") and board["directionScreen"] not in screens:
        E(f"directionScreen {board['directionScreen']} does not exist")

    # documents around the board
    out = base.parent
    design = out / "DESIGN.md"
    if design.is_file() and board.get("depth") != "sketch":
        dtext = design.read_text(encoding="utf-8")
        for name, val in re.findall(r"`(--[a-z0-9-]+)`\s*\|\s*`([^`]+)`", dtext):
            if name in tok and norm_val(val) != norm_val(tok[name]):
                E(f"DESIGN.md {name} = {val} but the board uses {tok[name]} — one source of truth")
        for name in (board.get("style") or {}).get("tokens") or {}:
            if name.startswith(("--color-", "--font-", "--radius-", "--shadow-")) and f"`{name}`" not in dtext:
                W(f"DESIGN.md does not list {name}")
    exp = out / "EXPERIENCE.md"
    if exp.is_file():
        etext = exp.read_text(encoding="utf-8")
        for i in list(flows) + list(screens):
            if not re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", etext):
                W(f"EXPERIENCE.md does not mention {i}")
    if jids:
        for j in sorted(jids - set(flows) - set(oos)):
            W(f"journeys.md has {j} but the board has no such flow (draw it, or list it in outOfScope with the reason)")
        for j in sorted(i for i in flows if re.fullmatch(r"J-\d+", i) and i not in jids):
            W(f"board flow {j} is not in journeys.md")

    # clipping found by the last `shots`
    rep = base / "shots" / "report.json"
    if rep.is_file():
        try:
            r = json.loads(rep.read_text(encoding="utf-8"))
        except ValueError:
            r = {}
        if r.get("hash") == content_hash(board, base):
            for c in r.get("clipped") or []:
                W(f"screen {c.get('screen')} [{c.get('state')}]: content is {c.get('content')}px in a {c.get('viewport')}px viewport — clipped in the shot")
            for v in r.get("truncated") or []:
                W(f"board view {v} is longer than the shots take ({MAX_BANDS} bands) — split it, or the reviewer reads the rest in ux-board.html")
        else:
            W("shots are older than the board — run ux_board.py shots before the review")

    # review gate
    rv = board.get("review") or {}
    if not rv.get("verdict") or rv.get("verdict") == "none":
        W("review gate: not reviewed yet (readiness-auditor, REFERENCE.md §Review gate)")
    else:
        if rv.get("hash") and rv["hash"] != content_hash(board, base):
            W(f"review gate: {rv['verdict']} on {rv.get('date')} but the board or a screen changed since — review again")
        if rv.get("verdict") == "FAIL":
            E("review gate: last verdict FAIL")
        elif rv.get("verdict") == "CONCERNS" and not rv.get("accepted"):
            W("review gate: last verdict CONCERNS — fix, or record the user's acceptance with review --accept")
    return errs, warns


# ------------------------------------------------------------------ render

def esc(x):
    return html.escape(str(x if x is not None else ""), quote=True)


def safe_token(k, v):
    return bool(TOKEN_KEY_RE.match(str(k))) and not BAD_VALUE_RE.search(str(v))


def token_css(selector, tokens):
    if not tokens:
        return ""
    return selector + "{" + "".join(f"{k}:{v};" for k, v in tokens.items() if safe_token(k, v)) + "}\n"


ANCHOR_RE = re.compile(r"<(/?)a(?=[\s>])", re.I)


def frame(s, body, width=None, cls=""):
    """One screen state at its viewport size; scaled to `width` for a thumbnail, fitted by JS otherwise.
    Links inside a prototype do nothing and would nest inside the board's own links: <a> → <span>."""
    body = ANCHOR_RE.sub(lambda m: "<%sspan" % m.group(1), body)
    vw, vh = viewport(s)
    dens = esc(s.get("density") or ("touch" if vw <= 1024 else "office"))
    root = f'<div class="ui-root{cls}" data-density="{dens}" style="width:{vw}px;height:{vh}px">{body}</div>'
    if width is None:
        return f'<div class="b-fit" data-vw="{vw}" data-vh="{vh}"><div class="b-zoom">{root}</div></div>'
    z = width / vw
    return (f'<div class="b-shot" style="width:{width}px;height:{round(vh * z)}px">'
            f'<div class="b-zoom" style="zoom:{z:.4f}">{root}</div></div>')


def img_src(path, base, embed):
    p = base / path
    if embed and p.is_file():
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp", "gif": "image/gif", "svg": "image/svg+xml"}.get(p.suffix.lower().lstrip("."), "image/png")
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
    return esc(path)


def when(cond, s):
    return s if cond else ""


def tag(name, cls, body, **attrs):
    a = "".join(' %s="%s"' % (k.rstrip("_").replace("_", "-"), esc(v)) for k, v in attrs.items() if v is not None)
    c = ' class="%s"' % cls if cls else ""
    return "<%s%s%s>%s</%s>" % (name, c, a, body, name)


def render(board, base, embed=False, errs=(), warns=()):
    board = dict(board)
    board["screens"] = [x for x in board.get("screens", []) if x.get("id")]
    board["flows"] = [x for x in board.get("flows", []) if x.get("id")]
    L = T.get(board.get("lang") or doc_lang(), T["en"])
    K = L["kind"]
    screens = {s["id"]: s for s in board.get("screens", []) if s.get("id")}
    flows = {f["id"]: f for f in board.get("flows", []) if f.get("id")}
    sources = {s["id"]: s for s in board.get("sources", []) if s.get("id")}
    states = load_screens(board, base)
    stages = board.get("stages", [])
    flow_order = [fid for st in stages for fid in st.get("flows", []) if fid in flows]
    stage_name = {fid: st.get("name") for st in stages for fid in st.get("flows", [])}
    sketch = board.get("depth") == "sketch"

    def st_html(sid, state=None):
        lst = states.get(sid) or []
        for n, _, b in lst:
            if state is None or n == state:
                return b
        return lst[0][2] if lst else '<div class="b-missing">-</div>'

    def thumb(sid, state=None, width=264):
        s = screens.get(sid)
        if not s:
            return '<div class="b-missing" style="width:%dpx">%s?</div>' % (width, esc(sid))
        return frame(s, st_html(sid, state), width)

    def cover_of(f):
        """The flow card picture: its cover, else the first step state without a dialog or drawer on top."""
        if f.get("cover"):
            return f["cover"]
        for st in f.get("steps") or []:
            body = st_html(st.get("screen"), st.get("state"))
            if "ui-overlay" not in body and "ui-drawer" not in body:
                return st
            for n, _, b in states.get(st.get("screen")) or []:
                if "ui-overlay" not in b and "ui-drawer" not in b:
                    return {"screen": st.get("screen"), "state": n}
        return (f.get("steps") or [{}])[0]

    apps = board.get("apps") or {}

    def app_name(a):
        return apps.get(a) or a

    def badge(cls, text):
        return '<span class="b-badge %s">%s</span>' % (esc(cls), esc(text))

    def status_badge(st):
        return badge("s-" + str(st), L.get(st, st))

    def ref_chips(refs):
        return "".join('<span class="b-ref">%s</span>' % esc(r) for r in refs or [])

    def screen_href(sid, state=None):
        return "#screen-%s%s" % (esc(sid), ("~" + esc(state)) if state else "")

    def flow_label(fid):
        return "%s · %s" % (esc(fid), esc(flows[fid].get("name")))

    used_in = {}
    for fid in flow_order:
        for s in flows[fid].get("steps") or []:
            used_in.setdefault(s.get("screen"), []).append((fid, s.get("n"), None))
            for b in s.get("branches") or []:
                if b.get("screen"):
                    used_in.setdefault(b["screen"], []).append((fid, s.get("n"), b.get("id") or b.get("label")))

    oos = out_of_scope(board)
    offboard = (set(oos) | journey_ids(base)) - set(flows)

    def need_rows(f):
        rows = []
        for n in f.get("needs") or []:
            k, ref, step = maker_of(n.get("madeBy"), flows, offboard)
            blocked = n.get("status") == "blocked" or k == "unknown"
            if k == "flow":
                ss = [x.get("screen") for x in flows[ref].get("steps") or [] if step is None or x.get("n") == step]
                blocked = blocked or any((screens.get(x) or {}).get("status") == "missing" for x in ss)
                tail = (" · %s %s" % (esc(L["step"]), step)) if step else ""
                link = '<a href="#flow-%s">%s%s</a>' % (esc(ref), flow_label(ref), tail)
            elif k == "offboard":
                link = '<span class="b-muted">%s · %s</span>' % (esc(n.get("madeBy")), esc(L["offboard"]))
            else:
                link = '<span class="b-muted">%s</span>' % esc(n.get("madeBy"))
            rows.append((n, link, blocked))
        return rows

    rv = board.get("review") or {}
    verdict = rv.get("verdict") or "none"
    stale = bool(rv.get("hash")) and rv.get("hash") != content_hash(board, base)
    vtext = "%s: %s%s" % (L["review"], verdict if verdict != "none" else L["no_review"], (" · " + L["stale"]) if stale else "")
    vbadge = badge("v-" + verdict + (" v-CONCERNS" if stale else ""), vtext)

    # ---- sidebar
    nav = ['<a class="b-nav" href="#overview">%s</a>' % esc(L["overview"])]
    if board.get("directions"):
        nav.append('<a class="b-nav" href="#directions">%s</a>' % esc(L["directions"]))
    for i, st in enumerate(stages, 1):
        nav.append('<div class="b-nav-stage"><span class="b-num">%d</span>%s</div>' % (i, esc(st.get("name"))))
        for fid in st.get("flows", []):
            f = flows.get(fid)
            if f:
                nav.append('<a class="b-nav sub" href="#flow-%s"><span class="b-dot k-%s"></span>%s</a>'
                           % (esc(fid), esc(f.get("kind")), flow_label(fid)))
    nav.append('<div class="b-nav-sep"></div>')
    nav.append('<a class="b-nav" href="#screens">%s <span class="b-count">%d</span></a>' % (esc(L["screens"]), len(screens)))
    nav.append('<a class="b-nav" href="#system">%s</a>' % esc(L["system"]))
    ccls = " bad" if errs else (" warn" if warns else "")
    nav.append('<a class="b-nav" href="#checks">%s <span class="b-count%s">%d</span></a>' % (esc(L["checks"]), ccls, len(errs) + len(warns)))

    views = []
    # ---- overview
    counts = {k: sum(1 for s in screens.values() if s.get("status") == k) for k in STATUSES}
    n_setup = sum(1 for f in flows.values() if f.get("kind") == "setup")
    oq = board.get("openQuestions") or []

    def stat(v, label, cls=""):
        return '<div class="b-stat%s"><b>%s</b><span>%s</span></div>' % (cls, v, esc(label))
    stats = "".join([stat(n_setup, L["setup_flows"]), stat(len(flows) - n_setup, L["main_flows"]), stat(len(screens), L["screens"]),
                     stat(counts["approved"], L["approved"]), stat(counts["from-source"], L["from-source"]),
                     stat(counts["drawn"], L["drawn"]), stat(counts["missing"], L["missing"], " bad" if counts["missing"] else ""),
                     stat(len(oq), L["open_q"])])
    cols = []
    for i, st in enumerate(stages, 1):
        cards = []
        kinds = set()
        for fid in st.get("flows", []):
            f = flows.get(fid)
            if not f:
                continue
            kinds.add(f.get("kind"))
            nr = need_rows(f)
            blocked = sum(1 for _, _, b in nr if b)
            first = cover_of(f)
            meta2 = "%d %s · %d %s" % (len(f.get("steps") or []), esc(L["steps"]), len(nr), esc(L["needs"].lower()))
            if blocked:
                meta2 += ' · <b class="bad">%d %s</b>' % (blocked, esc(L["blocked"].lower()))
            kind_l = L.get(f.get("kind"), "") if f.get("kind") in ("setup", "main") else ""
            cards.append('<a class="b-flowcard k-%s" href="#flow-%s">%s<div class="b-fc-body"><div class="b-fc-id">%s · %s</div>'
                         '<div class="b-fc-name">%s</div><div class="b-fc-meta">%s</div><div class="b-fc-meta">%s</div></div></a>'
                         % (esc(f.get("kind")), esc(fid), thumb(first.get("screen"), first.get("state"), 248), esc(fid), esc(kind_l),
                            esc(f.get("name")), esc(f.get("persona")), meta2))
        cols.append('<div class="b-stage%s"><div class="b-stage-head"><span class="b-num">%d</span><div><div class="b-stage-name">%s</div>'
                    '<div class="b-muted b-small">%s</div></div></div>%s</div>'
                    % (" setup" if kinds == {"setup"} else "", i, esc(st.get("name")), esc(st.get("note", "")), "".join(cards)))
    stage_row = '<div class="b-arrow">→</div>'.join(cols)
    dep_rows = []
    for fid in flow_order:
        f = flows[fid]
        for n, link, blocked in need_rows(f):
            state_b = badge("s-missing", L["blocked"]) if blocked else badge("s-approved", L["ok"])
            dep_rows.append('<tr><td><a href="#flow-%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>'
                            % (esc(fid), flow_label(fid), esc(n.get("what")), link, state_b))
    src_cards = []
    for s in board.get("sources", []):
        takes = when(s.get("takes"), '<div class="b-muted">%s: %s</div>' % (esc(L["take"]), esc(s.get("takes"))))
        lk = str(s.get("link") or "")
        link = ('<a class="b-link" href="%s">%s</a>' % (esc(lk), esc(lk))) if lk and SAFE_LINK_RE.match(lk) else \
            when(lk, '<span class="b-link">%s</span>' % esc(lk))
        src_cards.append('<div class="b-src"><div class="b-row"><b>%s</b>%s<span class="b-muted">%s</span></div>'
                         '<div class="b-src-title">%s</div>%s%s</div>'
                         % (esc(s.get("id")), badge("r-" + str(s.get("role")), L.get(s.get("role"), s.get("role"))),
                            esc(s.get("kind")), esc(s.get("title")) + when(s.get("variant"), " · " + esc(s.get("variant"))), takes, link))
    oos_list = when(oos, '<h2>%s</h2><ul class="b-oos">%s</ul>' % (esc(L["out_scope"]), "".join(
        '<li><b>%s</b>%s</li>' % (esc(i), when(w, ' · <span class="b-muted">%s</span>' % esc(w))) for i, w in oos.items())))
    deps_table = when(dep_rows, '<h2>%s</h2><p class="b-muted">%s</p><table class="b-table"><thead><tr><th>%s</th><th>%s</th><th>%s</th><th></th></tr></thead>'
                      '<tbody>%s</tbody></table>' % (esc(L["deps"]), esc(L["deps_sub"]), esc(L["flow"]), esc(L["needs"]), esc(L["made_by"]), "".join(dep_rows)))
    views.append(
        '<section class="b-view" id="v-overview"><header class="b-hero"><div class="b-eyebrow">UX · %s · %s</div><h1>%s</h1>'
        '<p class="b-lead">%s</p><div class="b-row wrap">%s%s</div>%s</header><div class="b-stats">%s</div>'
        '<h2>%s</h2><p class="b-muted">%s</p><div class="b-map">%s</div>%s%s<p class="b-foot">%s</p></section>'
        % (esc(board.get("version", "")), esc(board.get("date", "")), esc(board.get("project", "")), esc(board.get("summary", "")),
           vbadge, badge("", "Sketch" if sketch else "Full"), when(sketch, '<div class="b-note">%s</div>' % esc(L["sketch_note"])),
           stats, esc(L["map"]), esc(L["map_sub"]), stage_row, deps_table + oos_list,
           when(src_cards, '<h2>%s</h2><div class="b-srcs">%s</div>' % (esc(L["sources"]), "".join(src_cards))), esc(L["planning"])))

    # ---- directions
    if board.get("directions"):
        ds = board.get("directionScreen") or (board.get("screens") or [{}])[0].get("id")
        chosen = (board.get("style") or {}).get("direction")
        cards = []
        for d in board["directions"]:
            s = screens.get(ds)
            body = frame(s, st_html(ds, board.get("directionState")), 560, " dir-" + esc(d.get("id"))) if s else ""
            pros = "".join("<li>%s</li>" % esc(x) for x in d.get("pros") or [])
            cons = "".join("<li>%s</li>" % esc(x) for x in d.get("cons") or [])
            is_c = d.get("id") == chosen
            cards.append('<div class="b-dir%s">%s<div class="b-dir-body"><div class="b-row"><b class="b-dir-name">%s · %s</b>%s</div>'
                         '<p>%s</p><div class="b-grid2"><div><b>%s</b><ul>%s</ul></div><div><b>%s</b><ul>%s</ul></div></div>%s</div></div>'
                         % (" chosen" if is_c else "", body, esc(d.get("id")), esc(d.get("name")), when(is_c, badge("s-approved", L["chosen"])),
                            esc(d.get("idea")), esc(L["pros"]), pros, esc(L["cons"]), cons,
                            when(d.get("basedOn"), '<div class="b-muted">%s: %s</div>' % (esc(L["sources"]), esc(", ".join(d.get("basedOn") or []))))))
        ds_state = board.get("directionState") or ((states.get(ds) or [("", "", "")])[0][0])
        ds_label = next((lb or n for n, lb, _ in states.get(ds) or [] if n == ds_state), "")
        lead = " · ".join(x for x in [(screens.get(ds) or {}).get("name", ""), ds_label, board.get("decision", "")] if x)
        views.append('<section class="b-view" id="v-directions"><h1>%s</h1><p class="b-lead">%s</p><div class="b-dirs">%s</div></section>'
                     % (esc(L["directions"]), esc(lead), "".join(cards)))

    # ---- flows
    for idx, fid in enumerate(flow_order):
        f = flows[fid]
        needs = "".join('<li class="%s"><span class="b-need-what">%s</span><span class="b-need-by">← %s</span>%s</li>'
                        % ("bad" if b else "", esc(n.get("what")), link, when(b, badge("s-missing", L["blocked"])))
                        for n, link, b in need_rows(f))
        cols = []
        for s in f.get("steps") or []:
            brs = []
            for b in s.get("branches") or []:
                brs.append('<a class="b-branch k-%s" href="%s"><div class="b-branch-head">%s<b>%s</b></div><div class="b-branch-label">%s</div>%s%s</a>'
                           % (esc(b.get("kind")), screen_href(b.get("screen") or s.get("screen"), b.get("state")),
                              badge("kb-" + str(b.get("kind")), K.get(b.get("kind"), b.get("kind"))), esc(b.get("id", "")), esc(b.get("label")),
                              thumb(b["screen"], b.get("state"), 238) if b.get("screen") else "",
                              when(b.get("note"), '<div class="b-muted b-small">%s</div>' % esc(b.get("note")))))
            sc = screens.get(s.get("screen")) or {}
            cols.append('<div class="b-step" id="flow-%s-%s"><div class="b-step-head"><span class="b-num big">%s</span><div>'
                        '<div class="b-step-title">%s</div><div class="b-muted b-small">%s%s</div></div></div>'
                        '<a class="b-step-shot" href="%s">%s</a><dl class="b-step-text"><dt>%s</dt><dd>%s</dd><dt>%s</dt><dd>%s</dd></dl>'
                        '<div class="b-refs">%s</div>%s</div>'
                        % (esc(fid), s.get("n"), s.get("n"), esc(s.get("title") or sc.get("name", "")), esc(s.get("screen")),
                           (" · " + esc(app_name(sc.get("app")))) if sc.get("app") else "", screen_href(s.get("screen"), s.get("state")),
                           thumb(s.get("screen"), s.get("state"), 262), esc(L["user_does"]), esc(s.get("user")), esc(L["system_does"]),
                           esc(s.get("system")), ref_chips(s.get("refs")),
                           when(brs, '<div class="b-branches"><div class="b-branches-label">↳ %s</div>%s</div>' % (esc(L["branches"]), "".join(brs)))))
        prev_f = flow_order[idx - 1] if idx > 0 else None
        next_f = flow_order[idx + 1] if idx + 1 < len(flow_order) else None
        pager = '<div class="b-pager">%s%s</div>' % (
            '<a href="#flow-%s">← %s: %s</a>' % (esc(prev_f), esc(L["prev"]), flow_label(prev_f)) if prev_f else "<span></span>",
            when(next_f, '<a href="#flow-%s">%s: %s →</a>' % (esc(next_f), esc(L["next"]), flow_label(next_f) if next_f else "")))
        meta = "".join('<div><dt>%s</dt><dd>%s</dd></div>' % (esc(L[k]), esc(f.get(k2)))
                       for k, k2 in (("persona", "persona"), ("goal", "goal"), ("data", "data"), ("done", "doneWhen")) if f.get(k2))
        views.append('<section class="b-view" id="v-flow-%s"><div class="b-crumb">%s ›</div><div class="b-row"><h1>%s</h1>%s</div>'
                     '<dl class="b-meta">%s</dl>%s<div class="b-board">%s</div>%s</section>'
                     % (esc(fid), esc(stage_name.get(fid, "")), flow_label(fid), badge("k-" + str(f.get("kind")), L.get(f.get("kind"), "")),
                        meta, when(needs, '<div class="b-needs"><h3>%s</h3><ul>%s</ul></div>' % (esc(L["needs"]), needs)),
                        '<div class="b-step-arrow">→</div>'.join(cols), pager))

    # ---- screens index + one view per screen
    groups = {}
    for s in board.get("screens", []):
        groups.setdefault(s.get("app") or "-", []).append(s)
    grid = []
    for app, lst in groups.items():
        cards = "".join('<a class="b-scard" href="#screen-%s">%s<div class="b-scard-body"><div class="b-row"><b>%s</b>%s</div><div>%s</div>'
                        '<div class="b-muted b-small">%d %s · %s</div></div></a>'
                        % (esc(s["id"]), thumb(s["id"], None, 264), esc(s["id"]), status_badge(s.get("status")), esc(s.get("name")),
                           len(states.get(s["id"]) or []), esc(L["states"].lower()), esc(s.get("route", "")))
                        for s in lst)
        grid.append('<h2>%s</h2><div class="b-sgrid">%s</div>' % (esc(app_name(app)), cards))
    views.append('<section class="b-view" id="v-screens"><h1>%s</h1>%s</section>' % (esc(L["screens"]), "".join(grid)))
    for s in board.get("screens", []):
        sid = s["id"]
        lst = states.get(sid) or []
        tabs = "".join('<button class="b-tab" data-state="%s">%s</button>' % (esc(n), esc(lab)) for n, lab, _ in lst)
        src = s.get("source") or {}
        src_img = src.get("image") or (sources.get(src.get("id")) or {}).get("image")
        panes = []
        for n, lab, body in lst:
            fig_src = when(src_img, '<figure class="b-srcimg"><figcaption>%s · %s · %s</figcaption><img src="%s" alt=""></figure>'
                           % (esc(L["source_img"]), esc(src.get("id")), esc(src.get("frame", "")), img_src(src_img, base, embed) if src_img else ""))
            panes.append('<div class="b-pane" data-state="%s"><div class="b-cmp">%s<figure class="b-proto"><figcaption>%s · %s</figcaption>%s</figure></div></div>'
                         % (esc(n), fig_src, esc(L["prototype"]), esc(lab), frame(s, body)))
        uses = "".join('<li><a href="#flow-%s-%s">%s · %s %s%s</a></li>' % (esc(fid), n, flow_label(fid), esc(L["step"]), n, (" · " + esc(b)) if b else "")
                       for fid, n, b in used_in.get(sid, []))
        notes = "".join("<li>%s</li>" % esc(x) for x in s.get("notes") or [])
        if src.get("id"):
            role = (sources.get(src.get("id")) or {}).get("role")
            srcline = "%s: %s · %s · %s" % (esc(L["source_img"]), esc(src.get("id")), esc(src.get("frame", "")), esc(L.get(role, role or "")))
        else:
            srcline = esc(L["no_source"])
        toggle = when(src_img, '<label class="b-toggle"><input type="checkbox" class="b-cmp-toggle" checked> %s</label>' % esc(L["compare"]))
        views.append('<section class="b-view b-screen" id="v-screen-%s"><div class="b-crumb"><a href="#screens">%s</a> ›</div>'
                     '<div class="b-row"><h1>%s · %s</h1>%s</div><div class="b-muted">%s %s · %s · %s · %s</div>'
                     '<div class="b-row wrap b-tabs">%s%s</div>%s<div class="b-grid3"><div><h3>%s</h3><p>%s</p><div class="b-refs">%s</div></div>'
                     '<div><h3>%s</h3><ul class="b-ul">%s</ul></div><div><h3>%s</h3><ul class="b-ul">%s</ul></div></div></section>'
                     % (esc(sid), esc(L["screens"]), esc(sid), esc(s.get("name")), status_badge(s.get("status")), esc(app_name(s.get("app", ""))),
                        esc(s.get("route", "")), esc(s.get("viewport", "desktop")), esc(s.get("density", "")), srcline, tabs, toggle,
                        "".join(panes), esc(L["purpose"]), esc(s.get("purpose")), ref_chips(s.get("refs")), esc(L["used_in"]), uses,
                        esc(L["notes"]), notes))

    # ---- system
    tok = effective_tokens(board)
    sw = "".join('<div class="b-swatch"><div class="b-chip" style="background:%s"></div><div><b>%s</b><div class="b-muted b-mono">%s</div></div></div>'
                 % (esc(v), esc(k[8:]), esc(v)) for k, v in tok.items() if k.startswith("--color-"))
    pairs = []
    for a, b in TEXT_PAIRS:
        r = contrast(tok.get(a, ""), tok.get(b, ""))
        if r is not None:
            pairs.append('<div class="b-pair%s" style="background:%s;color:%s">Aa <span>%s / %s</span><b>%.1f:1</b></div>'
                         % (" bad" if r < 4.5 else "", esc(tok[b]), esc(tok[a]), esc(a[8:]), esc(b[8:]), r))
    type_rows = "".join('<div style="font-size:var(%s);font-weight:var(--weight-semibold);line-height:1.3">%s · %s — Aa Bb Cc 0123</div>'
                        % (k, esc(k[7:]), esc(tok.get(k))) for k in ("--text-3xl", "--text-2xl", "--text-xl", "--text-lg", "--text-base", "--text-sm", "--text-xs"))
    spacing = "".join('<div class="b-space"><span style="width:%s"></span>%s · %s</div>' % (esc(tok[k]), esc(k[8:]), esc(tok[k])) for k in tok if k.startswith("--space-"))
    radii = "".join('<div class="b-rad" style="border-radius:%s">%s</div>' % (esc(tok[k]), esc(k[9:])) for k in tok if k.startswith("--radius-"))
    shadows = "".join('<div class="b-rad" style="box-shadow:%s;border-color:transparent">%s</div>' % (esc(tok[k]), esc(k[9:])) for k in tok if k.startswith("--shadow-"))
    views.append('<section class="b-view" id="v-system"><h1>%s</h1><p class="b-lead">%s</p><h2>%s</h2><div class="b-swatches">%s</div>'
                 '<h3 style="margin-top:16px">%s</h3><div class="b-pairs">%s</div><h2>%s</h2>'
                 '<div class="ui-root b-types" data-density="office">%s</div><div class="b-grid3"><div><h2>%s</h2>%s</div>'
                 '<div><h2>%s</h2><div class="b-rads">%s</div></div><div><h2>%s</h2><div class="b-rads">%s</div></div></div><h2>%s</h2>%s</section>'
                 % (esc(L["system"]), esc((board.get("style") or {}).get("summary", "")), esc(L["colors"]), sw, esc(L["contrast"]), "".join(pairs),
                    esc(L["type"]), type_rows, esc(L["spacing"]), spacing, esc(L["radius"]), radii, esc(L["shadow"]), shadows,
                    esc(L["components"]), GALLERY))

    # ---- checks
    def lis(xs, c):
        return "".join('<li class="%s">%s</li>' % (c, esc(x)) for x in xs) or "<li>%s</li>" % esc(L["clean"])
    oql = "".join('<li><b>%s</b> %s <span class="b-muted">%s</span></li>' % (esc(q.get("id")), esc(q.get("title")), esc(q.get("status", ""))) for q in oq)
    views.append('<section class="b-view" id="v-checks"><h1>%s</h1><div class="b-row wrap">%s%s</div><h2>%s · %d</h2><ul class="b-checks">%s</ul>'
                 '<h2>%s · %d</h2><ul class="b-checks">%s</ul>%s</section>'
                 % (esc(L["checks"]), vbadge, when(rv.get("report"), '<span class="b-muted">%s</span>' % esc(rv.get("report"))),
                    esc(L["errors"]), len(errs), lis(errs, "bad"), esc(L["warnings"]), len(warns), lis(warns, "warn"),
                    when(oql, '<h2>%s</h2><ul class="b-checks">%s</ul>' % (esc(L["open_q"]), oql))))

    return PAGE.format(title=esc(board.get("project", "UX")), lang=esc(board.get("lang") or doc_lang()), kit=KIT.read_text(encoding="utf-8"),
                       tokens=board_token_css(board), chrome=CHROME_CSS, nav="".join(nav), views="".join(views), js=JS,
                       project=esc(board.get("project", "")), meta=esc("%s · %s" % (board.get("version", ""), board.get("date", ""))), verdict=vbadge)


def board_token_css(board, directions=True):
    style = board.get("style") or {}
    css = ""
    if board.get("depth") == "sketch" and not style.get("tokens"):
        css += token_css(".ui-root", SKETCH_TOKENS)
    css += token_css(".ui-root", style.get("tokens")) + token_css('.ui-root[data-density="touch"]', style.get("touch"))
    if directions:
        for d in board.get("directions") or []:
            # each direction starts from the kit defaults, not from the chosen style
            # (density-driven sizes stay with data-density unless the direction sets them)
            dt = {k: v for k, v in kit_tokens().items() if not k.startswith(DENSITY_KEYS)}
            dt.update(d.get("tokens") or {})
            if ID_RE.match(str(d.get("id") or "")):
                css += token_css(".ui-root.dir-%s" % d.get("id"), dt)
    return css


GALLERY = (
    '<div class="ui-root" data-density="office" style="padding:24px;border-radius:12px;border:1px solid var(--color-border)"><div class="ui-stack loose">'
    '<div class="ui-row wrap"><span class="ui-btn primary"><i class="ui-i ui-i-plus"></i>Primary</span><span class="ui-btn">Secondary</span>'
    '<span class="ui-btn soft">Soft</span><span class="ui-btn ghost">Ghost</span><span class="ui-btn danger">Danger</span><span class="ui-btn primary disabled">Disabled</span></div>'
    '<div class="ui-form"><div class="ui-field"><label>Label<span class="ui-req">*</span></label><div class="ui-input">Value</div><div class="ui-help">Helper text</div></div>'
    '<div class="ui-field"><label>Label</label><div class="ui-input invalid">Wrong value</div><div class="ui-error-text"><i class="ui-i sm ui-i-alert"></i>Error message</div></div>'
    '<div class="ui-field"><label>Select</label><div class="ui-select">Option</div></div><div class="ui-field"><label>Search</label><div class="ui-search"><i class="ui-i ui-i-search"></i><div class="ui-input placeholder">Search…</div></div></div></div>'
    '<div class="ui-row wrap"><span class="ui-badge">Neutral</span><span class="ui-badge primary">Primary</span><span class="ui-badge success dot">Success</span>'
    '<span class="ui-badge warning dot">Warning</span><span class="ui-badge danger dot">Danger</span><span class="ui-badge info">Info</span>'
    '<span class="ui-check on">Checked</span><span class="ui-check">Unchecked</span><span class="ui-switch on"></span></div>'
    '<div class="ui-grid c2"><div class="ui-alert"><i class="ui-i ui-i-info"></i><div><b class="ui-title">Info</b><span class="ui-muted">Message</span></div></div>'
    '<div class="ui-alert danger"><i class="ui-i ui-i-alert"></i><div><b class="ui-title">Error</b><span class="ui-muted">What went wrong and how to fix it</span></div></div></div>'
    '<div class="ui-card"><table class="ui-table"><thead><tr><th>Name</th><th>Status</th><th class="ui-num">Amount</th></tr></thead>'
    '<tbody><tr><td><b>Row one</b><p class="ui-sub">Secondary line</p></td><td><span class="ui-badge success dot">Active</span></td><td class="ui-num">1.250.000</td></tr>'
    '<tr class="selected"><td><b>Selected row</b></td><td><span class="ui-badge warning dot">Waiting</span></td><td class="ui-num">980.000</td></tr></tbody></table></div>'
    '</div></div>')

SKETCH_TOKENS = {"--color-primary": "#3f4652", "--color-primary-hover": "#2d333c", "--color-primary-soft": "#eceef1",
                 "--color-primary-text": "#2d333c", "--color-nav-active-bg": "#eceef1", "--color-nav-active-text": "#2d333c",
                 "--color-focus": "#3f4652", "--color-info": "#3f4652", "--color-info-soft": "#eceef1"}

PAGE = """<!doctype html>
<!-- UX board: generated from board.json and screens/. Review material only; the app is built with the project's own components. -->
<html class="no-js" lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — UX</title>
<style>{kit}</style><style>{tokens}</style><style>{chrome}</style></head>
<body><div class="b-app"><aside class="b-side"><div class="b-proj">{project}</div><div class="b-muted b-small">{meta}</div>
<div class="b-side-verdict">{verdict}</div><nav>{nav}</nav></aside><main class="b-main">{views}</main></div>
<script>{js}</script></body></html>"""

CHROME_CSS = r"""
:root{--b-bg:#f4f5f7;--b-panel:#fff;--b-line:#e3e6eb;--b-ink:#161a21;--b-mute:#5d6673;--b-acc:#3b5bdb;--b-acc-soft:#edf1ff;
--b-ok:#157347;--b-ok-soft:#e3f4ea;--b-warn:#8a5300;--b-warn-soft:#fff2d4;--b-bad:#b42318;--b-bad-soft:#fdeceb;--b-setup:#6941c6;--b-setup-soft:#f1ecfd}
*{box-sizing:border-box}html,body{margin:0;background:var(--b-bg);color:var(--b-ink);font:14px/1.5 "Inter","Segoe UI",system-ui,-apple-system,sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}.b-app{display:grid;grid-template-columns:272px minmax(0,1fr);min-height:100vh}
.b-side{position:sticky;top:0;height:100vh;overflow:auto;background:var(--b-panel);border-right:1px solid var(--b-line);padding:20px 14px}
.b-proj{font-weight:700;font-size:16px;padding:0 8px}.b-side>.b-muted{padding:0 8px}.b-side-verdict{padding:10px 8px 14px}
.b-nav{display:flex;align-items:center;gap:8px;padding:7px 10px;border-radius:8px;text-decoration:none;color:#3a414c;font-weight:500}
.b-nav:hover{background:#f2f4f7}.b-nav.on{background:var(--b-acc-soft);color:#2443b8}.b-nav.sub{padding-left:16px;font-size:13px;font-weight:450}
.b-nav-stage{display:flex;align-items:center;gap:8px;margin:14px 0 4px;padding:0 10px;font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;color:var(--b-mute)}
.b-nav-sep{height:1px;background:var(--b-line);margin:14px 8px}.b-count{margin-left:auto;font-size:12px;background:#eef0f3;border-radius:99px;padding:0 8px;color:var(--b-mute)}
.b-count.bad{background:var(--b-bad-soft);color:var(--b-bad)}.b-count.warn{background:var(--b-warn-soft);color:var(--b-warn)}
.b-dot{width:8px;height:8px;border-radius:50%;flex:none;background:var(--b-acc)}.b-dot.k-setup{background:var(--b-setup)}
.b-main{padding:32px 40px 64px;min-width:0}.b-view{display:none;max-width:1480px}.b-view.on{display:block}
.no-js .b-view{display:block;border-bottom:1px dashed var(--b-line);padding-bottom:40px;margin-bottom:40px}
h1{font-size:26px;line-height:1.2;margin:0 0 6px;letter-spacing:-.015em}h2{font-size:17px;margin:36px 0 6px}h3{font-size:14px;margin:0 0 8px}
.b-muted{color:var(--b-mute)}.b-small{font-size:12px}.b-mono{font-family:ui-monospace,Menlo,monospace;font-size:12px}.b-lead{font-size:15px;color:#3a414c;max-width:80ch;margin:4px 0 12px}
.b-eyebrow{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--b-mute)}
.b-row{display:flex;align-items:center;gap:10px}.b-row.wrap{flex-wrap:wrap}.b-row h1{margin:0}
.b-badge{display:inline-flex;align-items:center;height:22px;padding:0 9px;border-radius:99px;font-size:12px;font-weight:600;background:#eef0f3;color:#3a414c;white-space:nowrap}
.s-approved,.v-PASS{background:var(--b-ok-soft);color:var(--b-ok)}.s-from-source,.r-binding,.r-colors{background:var(--b-acc-soft);color:#2443b8}
.s-drawn,.r-reference{background:#f2f4f7;color:#3a414c}.s-missing,.v-FAIL{background:var(--b-bad-soft);color:var(--b-bad)}.v-CONCERNS{background:var(--b-warn-soft);color:var(--b-warn)}
.v-none{background:#f2f4f7;color:var(--b-mute)}.k-setup.b-badge{background:var(--b-setup-soft);color:var(--b-setup)}.k-main.b-badge{background:var(--b-acc-soft);color:#2443b8}
.kb-error,.kb-offline{background:var(--b-bad-soft);color:var(--b-bad)}.kb-approval{background:var(--b-warn-soft);color:var(--b-warn)}.kb-empty,.kb-loading{background:#f2f4f7;color:#3a414c}.kb-alt{background:var(--b-acc-soft);color:#2443b8}
.b-hero{background:var(--b-panel);border:1px solid var(--b-line);border-radius:16px;padding:24px 28px}
.b-note{margin-top:12px;padding:10px 14px;border-radius:10px;background:var(--b-warn-soft);color:#5c3a00}
.b-stats{display:grid;grid-template-columns:repeat(8,minmax(0,1fr));gap:12px;margin-top:16px}
.b-stat{background:var(--b-panel);border:1px solid var(--b-line);border-radius:12px;padding:12px 14px;display:flex;flex-direction:column}
.b-stat b{font-size:22px;line-height:1.2}.b-stat span{font-size:12px;color:var(--b-mute)}
.b-map{display:flex;align-items:stretch;gap:0;overflow-x:auto;padding:6px 2px 14px}
.b-stage{flex:none;width:280px;background:#eceff3;border-radius:16px;padding:12px;display:flex;flex-direction:column;gap:12px}
.b-stage.setup{background:var(--b-setup-soft)}.b-stage-head{display:flex;gap:10px;align-items:center;padding:2px 4px}.b-stage-name{font-weight:700}
.b-arrow{flex:none;align-self:center;font-size:22px;color:#9aa3b0;padding:0 10px}
.b-num{width:22px;height:22px;border-radius:50%;display:inline-grid;place-items:center;background:var(--b-ink);color:#fff;font-size:12px;font-weight:700;flex:none}
.b-num.big{width:30px;height:30px;font-size:14px}
.b-flowcard{display:block;background:var(--b-panel);border:1px solid var(--b-line);border-radius:12px;padding:8px;text-decoration:none;transition:box-shadow .15s}
.b-flowcard:hover{box-shadow:0 6px 18px rgba(16,20,28,.1)}.b-flowcard.k-setup{border-top:3px solid var(--b-setup)}.b-flowcard.k-main{border-top:3px solid var(--b-acc)}
.b-fc-body{padding:8px 4px 2px}.b-fc-id{font-size:12px;font-weight:700;color:var(--b-mute)}.b-fc-name{font-weight:650;margin:2px 0}.b-fc-meta{font-size:12px;color:var(--b-mute)}.bad{color:var(--b-bad)}
.b-shot{overflow:hidden;border-radius:8px;border:1px solid var(--b-line);background:#fff;flex:none;pointer-events:none}
.b-shot .ui-root{pointer-events:none}.b-zoom{transform-origin:0 0}
.b-oos{margin:0 0 8px;padding-inline-start:20px;line-height:1.9}
.b-table{width:100%;border-collapse:separate;border-spacing:0;background:var(--b-panel);border:1px solid var(--b-line);border-radius:12px;overflow:hidden}
.b-table th{text-align:left;font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--b-mute);background:#f7f8fa;padding:8px 14px;border-bottom:1px solid var(--b-line)}
.b-table td{padding:10px 14px;border-bottom:1px solid var(--b-line)}.b-table tr:last-child td{border-bottom:0}.b-table a{text-decoration:none;font-weight:600}
.b-srcs{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px}.b-src{background:var(--b-panel);border:1px solid var(--b-line);border-radius:12px;padding:14px;display:flex;flex-direction:column;gap:4px}
.b-src-title{font-weight:600}.b-link{color:#2443b8;font-size:12px;word-break:break-all}
.b-foot{margin-top:40px;color:var(--b-mute);font-size:12px}
.b-crumb{color:var(--b-mute);font-size:13px;margin-bottom:4px}.b-crumb a{text-decoration:none}
.b-meta{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:14px 0}.b-meta>div{background:var(--b-panel);border:1px solid var(--b-line);border-radius:12px;padding:10px 14px}
.b-meta dt{font-size:12px;font-weight:700;color:var(--b-mute);text-transform:uppercase;letter-spacing:.04em}.b-meta dd{margin:2px 0 0}
.b-needs{background:var(--b-setup-soft);border-radius:12px;padding:12px 16px;margin-bottom:18px}.b-needs ul{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:6px 18px}
.b-needs li{display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}.b-needs li::before{content:"✓";color:var(--b-ok);font-weight:700}.b-needs li.bad::before{content:"!";color:var(--b-bad)}
.b-need-what{font-weight:600}.b-need-by a{color:var(--b-setup);text-decoration:none;font-size:13px}.b-need-by{font-size:13px}
.b-board{display:flex;flex-wrap:wrap;align-items:flex-start;row-gap:28px;padding:4px 2px 20px}
.b-step{flex:none;width:292px;background:var(--b-panel);border:1px solid var(--b-line);border-radius:14px;padding:14px;display:flex;flex-direction:column;gap:12px;scroll-margin:20px}
.b-step:target{box-shadow:0 0 0 3px var(--b-acc-soft),0 0 0 1px var(--b-acc)}
.b-step-head{display:flex;gap:10px;align-items:center}.b-step-title{font-weight:700}.b-step-arrow{flex:none;align-self:flex-start;margin-top:150px;font-size:20px;color:#9aa3b0;padding:0 6px}
.b-step-shot{display:block;border-radius:8px;text-decoration:none}.b-step-shot:hover .b-shot{box-shadow:0 0 0 2px var(--b-acc)}
.b-step-text{margin:0;display:grid;gap:2px}.b-step-text dt{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:var(--b-mute);margin-top:4px}.b-step-text dd{margin:0}
.b-refs{display:flex;flex-wrap:wrap;gap:4px}.b-ref{font-size:11px;font-family:ui-monospace,Menlo,monospace;background:#f2f4f7;border-radius:6px;padding:1px 6px;color:#3a414c}
.b-branches{border-top:1px dashed var(--b-line);padding-top:10px;display:flex;flex-direction:column;gap:10px}.b-branches-label{font-size:12px;font-weight:700;color:var(--b-mute)}
.b-branch{display:flex;flex-direction:column;gap:6px;padding:10px;border-radius:10px;background:#f8f9fb;border-left:3px solid #c3c9d2;text-decoration:none}
.b-branch.k-error,.b-branch.k-offline{border-left-color:var(--b-bad)}.b-branch.k-approval{border-left-color:#d99a00}.b-branch.k-alt{border-left-color:var(--b-acc)}
.b-branch-head{display:flex;gap:8px;align-items:center}.b-branch-label{font-weight:600;font-size:13px}
.b-pager{display:flex;justify-content:space-between;margin-top:18px}.b-pager a{text-decoration:none;font-weight:600;color:#2443b8}
.b-sgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(282px,1fr));gap:14px}.b-scard{background:var(--b-panel);border:1px solid var(--b-line);border-radius:12px;padding:8px;text-decoration:none}
.b-scard:hover{box-shadow:0 6px 18px rgba(16,20,28,.1)}.b-scard-body{padding:8px 4px 2px;display:flex;flex-direction:column;gap:2px}
.b-tabs{margin:16px 0 12px}.b-tab{font:inherit;font-weight:600;padding:6px 14px;border-radius:99px;border:1px solid var(--b-line);background:var(--b-panel);cursor:pointer}
.b-tab.on{background:var(--b-ink);color:#fff;border-color:var(--b-ink)}.b-toggle{margin-left:auto;display:flex;gap:6px;align-items:center;font-weight:500}
.b-pane{display:none}.b-pane.on{display:block}.no-js .b-pane{display:block;margin-bottom:16px}
.b-cmp{display:flex;gap:16px;align-items:flex-start}.b-cmp>figure{margin:0;flex:1;min-width:0}.b-cmp figcaption{font-size:12px;font-weight:700;color:var(--b-mute);margin-bottom:6px;text-transform:uppercase;letter-spacing:.04em}
.b-cmp.solo .b-srcimg{display:none}.b-srcimg img{width:100%;border-radius:10px;border:1px solid var(--b-line);display:block}
.b-fit{border-radius:10px;border:1px solid var(--b-line);overflow:hidden;background:#fff;box-shadow:0 8px 28px rgba(16,20,28,.08)}
.b-grid3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:24px;margin-top:24px}.b-grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.b-ul{margin:0;padding-left:18px}.b-ul a{color:#2443b8;text-decoration:none}
.b-dirs{display:grid;grid-template-columns:repeat(auto-fill,minmax(580px,1fr));gap:18px}.b-dir{background:var(--b-panel);border:1px solid var(--b-line);border-radius:16px;padding:10px}
.b-dir.chosen{border:2px solid var(--b-ok)}.b-dir-body{padding:12px 6px 4px}.b-dir-name{font-size:16px}.b-dir ul{margin:4px 0;padding-left:18px}
.b-swatches{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}.b-swatch{display:flex;gap:10px;align-items:center;background:var(--b-panel);border:1px solid var(--b-line);border-radius:10px;padding:8px}
.b-chip{width:40px;height:40px;border-radius:8px;border:1px solid rgba(0,0,0,.08);flex:none}
.b-pairs{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:8px}.b-pair{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:10px;border:1px solid var(--b-line);font-weight:700;font-size:18px}
.b-pair span{font-size:12px;font-weight:500;flex:1}.b-pair b{font-size:13px}.b-pair.bad{outline:2px solid var(--b-bad)}
.b-types{display:flex;flex-direction:column;gap:6px;background:var(--b-panel);border:1px solid var(--b-line);border-radius:12px;padding:16px}
.b-space{display:flex;align-items:center;gap:10px;font-size:12px;margin:4px 0}.b-space span{display:inline-block;height:12px;background:var(--b-acc);border-radius:3px}
.b-rads{display:flex;flex-wrap:wrap;gap:10px}.b-rad{width:72px;height:56px;border:1.5px solid #9aa3b0;background:#fff;display:grid;place-items:center;font-size:12px}
.b-checks{padding-left:18px}.b-checks li{margin:4px 0}.b-checks li.bad{color:var(--b-bad)}.b-checks li.warn{color:var(--b-warn)}
.b-missing{display:grid;place-items:center;height:120px;border:1.5px dashed var(--b-bad);border-radius:8px;color:var(--b-bad);font-weight:700}
@media print{.b-side{display:none}.b-app{display:block}.b-view{display:block!important;page-break-after:always}}
"""

JS = r"""
(function(){
  var BAND=900;
  document.documentElement.classList.remove('no-js');
  function fit(){document.querySelectorAll('.b-view.on .b-fit').forEach(function(f){
    var vw=+f.dataset.vw, vh=+f.dataset.vh, w=f.parentElement.clientWidth||vw, z=Math.min(1,w/vw);
    f.firstChild.style.zoom=z; f.style.width=(vw*z)+'px'; f.style.height=(vh*z)+'px';});}
  function show(){
    var h=decodeURIComponent((location.hash||'#overview').slice(1)), state=null, anchor=null;
    if(h.indexOf('~')>0){state=h.split('~')[1];h=h.split('~')[0];}
    var m=h.match(/^(flow-.+)-(\d+)$/); if(m&&document.getElementById('v-'+m[1])){anchor=h;h=m[1];}
    var v=document.getElementById('v-'+h)||document.getElementById('v-overview');
    document.querySelectorAll('.b-view').forEach(function(x){x.classList.toggle('on',x===v);});
    document.querySelectorAll('.b-nav').forEach(function(a){a.classList.toggle('on',a.getAttribute('href')==='#'+h);});
    var tabs=v.querySelectorAll('.b-tab');
    if(tabs.length){var pick=state||tabs[0].dataset.state;
      if(![].some.call(tabs,function(t){return t.dataset.state===pick;})) pick=tabs[0].dataset.state;
      tabs.forEach(function(t){t.classList.toggle('on',t.dataset.state===pick);});
      v.querySelectorAll('.b-pane').forEach(function(p){p.classList.toggle('on',p.dataset.state===pick);});}
    fit(); if(anchor){var a=document.getElementById(anchor); if(a) a.scrollIntoView({block:'nearest',inline:'center'});} else window.scrollTo(0,0);
  }
  document.addEventListener('click',function(e){var t=e.target.closest('.b-tab'); if(!t) return;
    var v=t.closest('.b-view'); history.replaceState(null,'','#'+v.id.slice(2)+'~'+t.dataset.state); show();});
  document.addEventListener('change',function(e){if(!e.target.classList.contains('b-cmp-toggle')) return;
    e.target.closest('.b-view').querySelectorAll('.b-cmp').forEach(function(c){c.classList.toggle('solo',!e.target.checked);}); fit();});
  window.addEventListener('hashchange',show); window.addEventListener('resize',fit); show();
  // ux_board.py shots: ?measure writes the page height for --dump-dom, ?band=N shifts the page up N bands (headless shots do not scroll reliably)
  var q=new URLSearchParams(location.search);
  if(q.has('measure')) document.body.setAttribute('data-board-h', document.documentElement.scrollHeight);
  if(q.has('band')){var mn=document.querySelector('.b-main'); mn.style.marginTop=(-(+q.get('band'))*BAND)+'px';}
})();
"""


# ------------------------------------------------------------------ shots

def find_browser():
    env = os.environ.get("BMAD_BROWSER")
    if env and Path(env).exists():
        return env
    cands = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Chromium.app/Contents/MacOS/Chromium",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
             "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
             os.path.expanduser("~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
             os.path.expanduser("~/Applications/Chromium.app/Contents/MacOS/Chromium")]
    for pf in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMFILES(X86)"), os.environ.get("LOCALAPPDATA")):
        if pf:
            cands += [os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
                      os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe")]
    for c in cands:
        if Path(c).exists():
            return c
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "msedge", "chrome"):
        w = shutil.which(n)
        if w:
            return w
    return None


def _chrome(browser, args, timeout=90):
    cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--no-default-browser-check",
           "--force-device-scale-factor=1", "--virtual-time-budget=3000"] + args
    try:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.TimeoutExpired):
        return None


def shoot(browser, url, png, w, h):
    if Path(png).exists():
        Path(png).unlink()
    _chrome(browser, [f"--window-size={w},{h}", f"--screenshot={png}", url])
    return Path(png).is_file()


def dump_dom(browser, url, w=1600, h=1000):
    return _chrome(browser, [f"--window-size={w},{h}", "--dump-dom", url]) or ""


BAND, BAND_H, MAX_BANDS = 900, 1000, 24


def page_bands(browser, board_html, view):
    """How many 1000px bands a board view needs (measured by the page itself) → (shot, needed)."""
    m = re.search(r'data-board-h="(\d+)"', dump_dom(browser, board_html.as_uri() + "?measure=1#" + view))
    hgt = int(m.group(1)) if m else BAND_H
    need = max(1, -(-(hgt - BAND_H) // BAND) + 1 if hgt > BAND_H else 1)
    return min(MAX_BANDS, need), need


def measure_states(browser, board, base, kit, tcss, pages):
    """Content height of every screen state laid out at its viewport width → {(id, state): height}."""
    parts = []
    states = load_screens(board, base)
    for s in board.get("screens", []):
        vw, vh = viewport(s)
        dens = s.get("density") or ("touch" if vw <= 1024 else "office")
        for n, _, body in states.get(s.get("id")) or []:
            parts.append(f'<div class="ui-root" data-key="{esc(s["id"])}~{esc(n)}" data-density="{esc(dens)}" '
                         f'style="width:{vw}px;min-height:{vh}px;height:auto;overflow:visible">{ANCHOR_RE.sub(lambda m: "<%sspan" % m.group(1), body)}</div>')
    p = pages / "_measure.html"
    p.write_text('<!doctype html><html><head><meta charset="utf-8"><style>' + kit + '</style><style>' + tcss +
                 '.ui-root .ui-main{overflow:visible}</style></head><body>' + "".join(parts) +
                 "<script>document.querySelectorAll('.ui-root').forEach(function(r){r.setAttribute('data-h',r.scrollHeight);});</script></body></html>",
                 encoding="utf-8")
    dom = dump_dom(browser, p.as_uri(), 1600, 1000)
    return {tuple(k.split("~", 1)): int(h) for k, h in re.findall(r'data-key="([^"]+)"[^>]*data-h="(\d+)"', dom)}


def do_shots(board, base, board_html):
    board = dict(board)
    board["screens"] = [x for x in board.get("screens", []) if x.get("id") and ID_RE.match(str(x["id"]))]
    board["flows"] = [x for x in board.get("flows", []) if x.get("id") and ID_RE.match(str(x["id"]))]
    browser = find_browser()
    shots = base / "shots"
    pages = shots / "html"
    pages.mkdir(parents=True, exist_ok=True)
    kit = KIT.read_text(encoding="utf-8")
    tcss = board_token_css(board, directions=False)
    jobs = []
    states = load_screens(board, base)
    sizes = {}
    for s in board.get("screens", []):
        vw, vh = viewport(s)
        for n, _, body in states.get(s.get("id")) or []:
            p = pages / f"{s['id']}--{n}.html"
            dens = s.get("density") or ("touch" if vw <= 1024 else "office")
            p.write_text(f'<!doctype html><html><head><meta charset="utf-8"><style>{kit}</style><style>{tcss}</style>'
                         f'<style>html,body{{margin:0}}</style></head><body><div class="ui-root" data-density="{dens}" '
                         f'style="width:{vw}px;height:{vh}px">{ANCHOR_RE.sub(lambda m: "<%sspan" % m.group(1), body)}</div></body></html>', encoding="utf-8")
            jobs.append((p.as_uri(), shots / f"{s['id']}--{n}.png", vw, vh))
            sizes[(s["id"], n)] = vh
    if not browser:
        print("shots: no Chrome / Edge / Chromium found (set BMAD_BROWSER to its path). Pages for manual screenshots are in", pages)
        return 2
    views = ["overview", "screens", "system", "checks"] + (["directions"] if board.get("directions") else []) + \
            [f"flow-{f['id']}" for f in board.get("flows", [])]
    bands, cut = {}, []
    for v in views:
        bands[v], need = page_bands(browser, board_html, v)
        if need > bands[v]:
            cut.append(v)
            print(f"TRUNCATED view {v}: needs {need} bands, shots stop at {MAX_BANDS} — split the flow, or read the rest in ux-board.html")
        for k in range(bands[v]):
            suffix = "" if k == 0 else f"--{k + 1}"
            jobs.append((board_html.as_uri() + (f"?band={k}" if k else "") + "#" + v, shots / f"board--{v}{suffix}.png", 1600, BAND_H))
    for old in shots.glob("board--*.png"):
        old.unlink()
    ok = 0
    for url, png, w, h in jobs:
        if shoot(browser, url, str(png), w, h):
            ok += 1
            print("shot", png.relative_to(base))
        else:
            print("shot FAILED", png.name)
    clipped = []
    for (sid, n), hgt in sorted(measure_states(browser, board, base, kit, tcss, pages).items()):
        vh = sizes.get((sid, n))
        if vh and hgt > vh + 8:
            clipped.append({"screen": sid, "state": n, "content": hgt, "viewport": vh})
            print(f"CLIPPED screen {sid} [{n}]: content {hgt}px in a {vh}px viewport — shorten it, or make it a scroll area on purpose and say so in notes")
    (shots / "report.json").write_text(json.dumps({"hash": content_hash(board, base), "clipped": clipped, "bands": bands, "truncated": cut},
                                                  indent=2) + "\n", encoding="utf-8")
    print(f"shots: {ok}/{len(jobs)} written to {shots} (board views in 1000px bands: " +
          ", ".join(f"{v} {n}" for v, n in bands.items()) + ")")
    return 0 if ok == len(jobs) and not clipped else 2


def capture(url, name, size):
    """A design source from a public web page → <output>/design-sources/<name>.png (network: prompts)."""
    browser = find_browser()
    if not browser:
        sys.exit("capture: no Chrome / Edge / Chromium found (set BMAD_BROWSER)")
    if not re.match(r"^https?://", url):
        sys.exit("capture: give an http(s) URL of a public page (never a page behind a login)")
    m = re.fullmatch(r"(\d{3,4})x(\d{3,4})", size or "1440x900")
    if not m:
        sys.exit("capture: --size is WIDTHxHEIGHT, e.g. 1440x900")
    w, h = int(m.group(1)), int(m.group(2))
    dst = out_dir() / "design-sources"
    dst.mkdir(parents=True, exist_ok=True)
    png = dst / (re.sub(r"[^\w.-]+", "-", name).strip("-") + ".png")
    ok = shoot(browser, url, str(png), w, h)
    print(("captured " + str(png)) if ok else "capture FAILED")
    return 0 if ok else 2


# ------------------------------------------------------------------ main

def write_render(board, base, a, errs, warns):
    out = Path(a.out).resolve() if getattr(a, "out", None) else base / "ux-board.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    embed = getattr(a, "embed", False) or out.parent.resolve() != base.resolve()   # relative image paths only work next to board.json
    out.write_text(render(board, base, embed=embed, errs=errs, warns=warns), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    ap.add_argument("cmd", choices=["check", "render", "shots", "review", "new", "capture"])
    ap.add_argument("url", nargs="?")
    ap.add_argument("--name")
    ap.add_argument("--size")
    ap.add_argument("--accept", metavar="NOTE", help="the user accepts a CONCERNS verdict (their words)")
    ap.add_argument("--board")
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--embed", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--verdict", choices=["PASS", "CONCERNS", "FAIL"])
    ap.add_argument("--report")
    ap.add_argument("--round", type=int)
    ap.add_argument("--lang", choices=["vi", "en"])
    a = ap.parse_args()
    if a.cmd == "capture":
        if not a.url or not a.name:
            sys.exit("ux_board capture <url> --name <file> [--size 1440x900]")
        return capture(a.url, a.name, a.size)
    bp = board_path(a)
    base = bp.parent

    if a.cmd == "new":
        if bp.exists():
            sys.exit(f"ux_board: {bp} exists — not overwritten")
        (base / "screens").mkdir(parents=True, exist_ok=True)
        skel = {"schemaVersion": 1, "project": "", "lang": a.lang or doc_lang(), "depth": "full",
                "version": "0.1", "date": datetime.date.today().isoformat(), "summary": "",
                "sources": [], "style": {"direction": "", "summary": "", "tokens": {}, "touch": {}},
                "directions": [], "directionScreen": "", "decision": "", "stages": [], "flows": [], "screens": [],
                "openQuestions": [], "review": {"verdict": "none"}}
        bp.write_text(json.dumps(skel, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"created {bp} and {base / 'screens'}/ — see skills/ux/templates/board-sample/ for a full example")
        return 0

    board = load_board(bp)
    if a.sample and a.cmd in ("render", "shots") and not a.out:
        a.out = str(out_dir() / "ux-sample" / "ux-board.html") if a.cmd == "render" else None
    errs, warns = run_checks(board, base)

    if a.cmd == "check":
        if a.json:
            print(json.dumps({"errors": errs, "warnings": warns, "hash": content_hash(board, base)}, ensure_ascii=False, indent=2))
        else:
            for e in errs:
                print("ERROR  ", e)
            for w in warns:
                print("WARN   ", w)
            print(f"ux_board check: {len(errs)} error(s), {len(warns)} warning(s) · hash {content_hash(board, base)}")
        return 1 if errs else (2 if warns else 0)

    if a.cmd == "render":
        out = write_render(board, base, a, errs, warns)
        print(f"rendered {out} ({len(errs)} error(s), {len(warns)} warning(s))")
        return 1 if errs else 0

    if a.cmd == "shots":
        if a.sample:
            sys.exit("ux_board: shots writes next to the board; copy the sample into <output>/ux/ first")
        out = write_render(board, base, a, errs, warns)
        return do_shots(board, base, out)

    if a.cmd == "review":
        if a.sample:
            sys.exit("ux_board: the sample board is read-only")
        if not a.verdict or not a.report:
            sys.exit("ux_board review needs --verdict and --report")
        if a.accept and a.verdict != "CONCERNS":
            sys.exit("ux_board review: --accept is only for a CONCERNS verdict the user accepts")
        board["review"] = {"verdict": a.verdict, "date": datetime.date.today().isoformat(), "report": a.report,
                           "round": a.round or ((board.get("review") or {}).get("round") or 0) + 1,
                           "hash": content_hash(board, base)}
        if a.accept:
            board["review"].update({"accepted": True, "acceptNote": a.accept})
        bp.write_text(json.dumps(board, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"review recorded: {a.verdict} · {a.report} · hash {board['review']['hash']}")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
