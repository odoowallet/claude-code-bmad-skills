"""Does the built screen look like the drawn one? Pairs the screens of a story or a fix with the
pictures the UX plan holds (`<output>/ux/board.json`, `ux/shots/<screen>--<state>.png`).

Pure functions: runner.py (`look`, `ui`, the briefs and the merge check) does the rest. Nothing here
opens a browser or judges a picture; the developer shoots, an opus reviewer looks.
"""
import glob
import hashlib
import json
import os
import re

SIZES = {"desktop": (1280, 800), "laptop": (1440, 900), "tablet": (1024, 768),
         "tablet-portrait": (768, 1024), "phone": (390, 844)}
CITED = re.compile(r"board\.json#([A-Za-z0-9][\w-]*(?:\.\w+)*)(?:\s*\(\s*states?\s+([^)]+)\))?")
SHOT = re.compile(r"shots/([A-Za-z0-9][\w.-]*?)--([a-z0-9][a-z0-9-]*)\.png", re.I)
UI_FILE = re.compile(r"\.(?:[jt]sx|vue|svelte|astro|css|scss|sass|less|html?|dart|swift|kt|xaml|razor|cshtml|erb|"
                     r"blade\.php|twig|jinja2?|hbs|ejs|svg)$", re.I)
TEST_FILE = re.compile(r"(?:^|/)(?:tests?|__tests__|e2e|spec)/|\.(?:test|spec)\.\w+$|_test\.\w+$", re.I)
MAX_STATES = 3    # per screen: pictures cost tokens, the first states show the layout
MAX_ROWS = 12     # per reviewer of an audit: more pictures than this and the last ones get no real look


def board(out):
    """({id: screen}, the ux folder), or ({}, …) without a readable board."""
    base = os.path.join(out, "ux")
    try:
        data = json.load(open(os.path.join(base, "board.json"), encoding="utf-8"))
        return {str(s["id"]): s for s in data.get("screens") or [] if s.get("id")}, base
    except (OSError, ValueError, AttributeError, TypeError):
        return {}, base


def size(viewport):
    m = re.match(r"^(\d{3,4})\s*[x×]\s*(\d{3,4})$", str(viewport or ""))
    return (int(m.group(1)), int(m.group(2))) if m else SIZES.get(viewport, SIZES["desktop"])


def norm(route):
    """/orders/[id]/ , /orders/:id and /orders/{id} are one route."""
    r = re.sub(r"[?#].*$", "", str(route or "")).rstrip("/") or "/"
    return re.sub(r"\[[^\]]+\]|\{[^}]+\}|:[A-Za-z_]\w*", "*", r).lower()


def same_app(a, b):
    a, b = (str(x or "").strip("./").lower() for x in (a, b))
    return not a or not b or a == b or a.split("/")[-1] == b.split("/")[-1]


def cited(text):
    """{screen id: [states]} a story names, in its order."""
    out = {}
    for m in CITED.finditer(text or ""):
        have = out.setdefault(m.group(1), [])
        have += [s for s in re.split(r"[,\s/]+", (m.group(2) or "").lower()) if s and s not in have]
    for m in SHOT.finditer(text or ""):
        have = out.setdefault(m.group(1), [])
        if m.group(2).lower() not in have:
            have.append(m.group(2).lower())
    return out


def drawn_states(base, sid):
    names = [os.path.basename(p)[len(sid) + 2:-4] for p in glob.glob(os.path.join(glob.escape(base), "shots", glob.escape(sid) + "--*.png"))]
    return sorted((n for n in names if n), key=lambda n: (n != "default", n))


def rows(out, built_dir, text="", ui=(), ids=()):
    """One row per picture to take: {id, name, app, route, state, size, target, ref, built}.
    text: the story file; ui: its UI affected screens; ids: screens named outright (a fix, an audit),
    `S-05` or `S-05--cart` for one state."""
    screens, base = board(out)
    want = {}
    for i in ids:
        sid, _, state = i.partition("--")
        if sid in screens:
            want.setdefault(sid, []).extend([state.lower()] if state else [])
    if not ids:
        want.update({k: v for k, v in cited(text).items() if k in screens})
    loose = []
    for u in ui or ():
        hit = [k for k, s in screens.items() if s.get("route") and norm(s["route"]) == norm(u.get("route"))
               and same_app(s.get("app"), u.get("app"))]
        if not hit:     # the board may name the app differently: a route only one screen has is enough
            only = [k for k, s in screens.items() if s.get("route") and norm(s["route"]) == norm(u.get("route"))]
            hit = only if len(only) == 1 else []
        known = [k for k in hit if k in want]
        for k in known or hit[:1]:
            have = want.setdefault(k, [])
            have += [x.lower() for x in u.get("states") or [] if x.lower() not in have]
        if not hit:
            loose.append(u)
    res = []
    for sid, states in want.items():
        s, drawn = screens[sid], drawn_states(base, sid)
        pick = [x for x in states if x in drawn] or drawn[:1] or ["default"]
        for state in pick[:MAX_STATES]:
            target = os.path.join(base, "shots", f"{sid}--{state}.png")
            res.append({"id": sid, "name": s.get("name") or sid, "app": s.get("app", ""), "route": s.get("route", ""),
                        "state": state, "size": size(s.get("viewport")), "ref": "",
                        "target": target if os.path.isfile(target) else "",
                        "built": os.path.join(built_dir, f"{sid}--{state}.png")})
    if not ids:
        for u in loose:
            name = re.sub(r"[^a-z0-9]+", "-", f"{u.get('app', '')}-{u.get('route', '')}".lower()).strip("-") or "root"
            for state in (u.get("states") or ["default"])[:MAX_STATES]:
                res.append({"id": name, "name": u.get("route", ""), "app": u.get("app", ""), "route": u.get("route", ""),
                            "state": state, "size": SIZES["desktop"], "target": "", "ref": u.get("ref", ""),
                            "built": os.path.join(built_dir, f"{name}--{re.sub(r'[^a-z0-9]+', '-', state.lower())}.png")})
    return res


def row_line(r):
    where = f"{r['app'] + ':' if r['app'] else ''}{r['route'] or '(no route on the board)'}"
    return (f"- {r['name']} · state {r['state']} · {where} · {r['size'][0]}×{r['size'][1]}\n"
            f"    drawn: {r['target'] or ('none; same style as the screen ' + r['ref'] if r['ref'] else 'none; same style as the neighbouring screens')}\n"
            f"    built: {r['built']}")


def style_files(out):
    return [p for p in (os.path.join(out, f) for f in ("DESIGN.md", "EXPERIENCE.md", "current-ui.md", "ux-design.md"))
            if os.path.isfile(p)]


def ui_changed(files):
    return [f for f in files if UI_FILE.search(f) and not TEST_FILE.search(f)]


def verdict(text):
    """PASS / BLOCKING / NOT-VERIFIED from the first line of a look report, or ''."""
    first = next((ln.strip() for ln in (text or "").splitlines() if ln.strip()), "")
    m = re.match(r"^\W*(PASS|BLOCKING|NOT[- ]VERIFIED)\b", first)
    return m.group(1).replace(" ", "-") if m else ""


def opened(text):
    """How many pictures the reviewer says it opened: a PASS without any is not a PASS."""
    m = re.search(r"pictures opened\W+(\d+)", text or "", re.I)
    return int(m.group(1)) if m else 0


def result(text):
    """The verdict that counts."""
    v = verdict(text)
    return "NOT-VERIFIED" if v in ("PASS", "BLOCKING") and not opened(text) else v


def fingerprint(path):
    """Which drawing a screen was compared with, so a redrawn one is found later."""
    try:
        return hashlib.sha1(open(path, "rb").read()).hexdigest()
    except OSError:
        return ""
