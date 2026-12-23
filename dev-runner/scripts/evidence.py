#!/usr/bin/env python3
"""dev-runner — UI evidence helpers (imported by runner.py; reads files only, runs nothing).

detect_apps(root)        find each front-end app and how to run it: start command, URL / port,
                         login state, viewports, test tool — from playwright / cypress / vite
                         config, package.json scripts, pixi tasks, .env PORT and .auth files
parse_ui(text)           the story's `UI affected` line → [{app, route, states, ref}]
shots(...)               the screenshot list for a batch: story × screen × state × viewport ×
                         before / after (+ the reference screen once)
index_md(...)            evidence/index.md from the PNGs that exist
tour_md / tours_html     evidence/tours/<slug>.md (checklist per step, values to enter) and
                         tours/index.html (the full report: summary, setup, results, why a tour
                         stopped, each tour's video with a clickable step list and the values entered)
"""
import glob
import html
import json
import os
import re
import subprocess

SKIP = {"node_modules", ".git", ".worktrees", ".claude", ".pixi", "dist", "build", ".next", "coverage",
        "bmad-output", "vendor", ".venv", "venv"}
FRAMEWORK_PORT = [("next", 3000), ("nuxt", 3000), ("@remix-run", 3000), ("react-scripts", 3000),
                  ("@angular/core", 4200), ("astro", 4321), ("@sveltejs/kit", 5173), ("vite", 5173)]
DEFAULT_VIEWPORTS = [{"name": "desktop", "width": 1440, "height": 900},
                     {"name": "mobile", "width": 390, "height": 844}]


def read(p):
    try:
        return open(p, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        return ""


def first(rx, text, flags=0):
    m = re.search(rx, text, flags)
    return m.group(1) if m else ""


def candidate_dirs(root):
    out = []
    for d in [root] + sorted(glob.glob(os.path.join(root, "*"))) + sorted(glob.glob(os.path.join(root, "*", "*"))):
        if not os.path.isdir(d) or any(part in SKIP for part in os.path.relpath(d, root).split(os.sep)):
            continue
        pkg = os.path.join(d, "package.json")
        if os.path.isfile(pkg) or glob.glob(os.path.join(d, "playwright.config.*")) or glob.glob(os.path.join(d, "cypress.config.*")):
            out.append(d)
    return out


def pm_run(d, root):
    if os.path.exists(os.path.join(d, "pnpm-lock.yaml")) or os.path.exists(os.path.join(root, "pnpm-lock.yaml")):
        return "pnpm run"
    if os.path.exists(os.path.join(d, "yarn.lock")) or os.path.exists(os.path.join(root, "yarn.lock")):
        return "yarn"
    return "npm run"


def pixi_task(root, app_dir, rel):
    """A pixi task that starts this app: same cwd, or a name with the app folder and dev/start."""
    t = read(os.path.join(root, "pixi.toml"))
    if not t:
        return ""
    base = os.path.basename(app_dir)
    best = ""
    for m in re.finditer(r'^\s*([A-Za-z0-9_.-]+)\s*=\s*(\{[^}\n]*\}|"[^"\n]*")', t, re.M):
        name, body = m.group(1), m.group(2)
        cwd = first(r'cwd\s*=\s*"([^"]+)"', body)
        cmd = first(r'cmd\s*=\s*"([^"]+)"', body) or body.strip('"')
        devish = re.search(r"\b(dev|start|serve)\b", name + " " + cmd)
        if not devish or re.search(r"\b(test|build|lint|e2e)\b", name):
            continue
        if (cwd and os.path.normpath(cwd) == os.path.normpath(rel)) or (rel != "." and base in name):
            return f"pixi run {name}"
        if rel == "." and not best:
            best = f"pixi run {name}"
    return best


def detect_app(root, d):
    rel = os.path.relpath(d, root)
    pkg_text = read(os.path.join(d, "package.json"))
    try:
        pkg = json.loads(pkg_text) if pkg_text else {}
    except ValueError:
        pkg = {}
    deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
    scripts = pkg.get("scripts", {})
    src = []
    pw_file = (glob.glob(os.path.join(d, "playwright.config.*")) or [""])[0]
    cy_file = (glob.glob(os.path.join(d, "cypress.config.*")) or [""])[0]
    pw, cy = read(pw_file), read(cy_file)
    tool = "playwright" if (pw or "@playwright/test" in deps) else "cypress" if (cy or "cypress" in deps) else ""

    # URL
    url = ""
    for rx in (r"baseURL\s*:\s*[^,\n]*?\|\|\s*['\"`]([^'\"`]+)", r"baseURL\s*:\s*['\"`]([^'\"`$]+)"):
        url = url or first(rx, pw)
    if url:
        src.append(f"baseURL in {os.path.basename(pw_file)}")
    ws = first(r"webServer\s*:\s*(\{[\s\S]*?\n\s*\})", pw) or first(r"webServer\s*:\s*(\{[^}]*\})", pw)
    if not url and ws:
        url = first(r"url\s*:\s*['\"`]([^'\"`]+)", ws)
        port = first(r"port\s*:\s*(\d+)", ws)
        if not url and port:
            url = f"http://localhost:{port}"
        if url:
            src.append(f"webServer in {os.path.basename(pw_file)}")
    if not url and cy:
        url = first(r"baseUrl\s*:\s*['\"`]([^'\"`]+)", cy)
        if url:
            src.append(f"baseUrl in {os.path.basename(cy_file)}")
    port = ""
    if not url:
        dev = scripts.get("dev") or scripts.get("start") or ""
        port = first(r"(?:-p|--port)[ =](\d+)", dev)
        if port:
            src.append("--port in package.json dev script")
        if not port:
            for vf in glob.glob(os.path.join(d, "vite.config.*")):
                port = first(r"port\s*:\s*(\d+)", read(vf))
                if port:
                    src.append(f"server.port in {os.path.basename(vf)}")
                    break
        if not port:
            for ef in (".env.local", ".env.development", ".env"):
                port = first(r"^PORT\s*=\s*['\"]?(\d+)", read(os.path.join(d, ef)), re.M)
                if port:
                    src.append(f"PORT in {ef}")
                    break
        if not port:
            for name, p in FRAMEWORK_PORT:
                if name in deps:
                    port = str(p)
                    src.append(f"{name} default port")
                    break
        if port:
            url = f"http://localhost:{port}"

    # start command
    start = first(r"command\s*:\s*['\"`]([^'\"`]+)", ws) if ws else ""
    if start:
        src.append("webServer.command")
    if not start:
        start = pixi_task(root, d, rel)
        if start:
            src.append("pixi task")
    if not start and ("dev" in scripts or "start" in scripts):
        start = f"{pm_run(d, root)} {'dev' if 'dev' in scripts else 'start'}"
        src.append("package.json script")

    # login state
    login = first(r"storageState\s*:\s*['\"`]([^'\"`]+)", pw)
    if not login:
        found = sorted(glob.glob(os.path.join(d, "**", ".auth", "*.json"), recursive=True))
        found = [f for f in found if "node_modules" not in f]
        if found:
            login = os.path.relpath(found[0], d)
    auth_setup = sorted(glob.glob(os.path.join(d, "**", "*auth*.setup.*"), recursive=True))
    auth_setup = [os.path.relpath(f, d) for f in auth_setup if "node_modules" not in f][:1]

    # viewports
    devices = re.findall(r"devices\[\s*['\"]([^'\"]+)['\"]\s*\]", pw)
    viewports = [{"name": x, "device": x} for x in dict.fromkeys(devices)] or DEFAULT_VIEWPORTS

    return {"app": "" if rel == "." else rel, "dir": rel, "tool": tool, "start": start, "url": url,
            "login": login, "auth_setup": auth_setup[0] if auth_setup else "", "viewports": viewports,
            "sources": src, "has_node_modules": os.path.isdir(os.path.join(d, "node_modules"))}


def detect_apps(root, overrides=None):
    apps = []
    for d in candidate_dirs(root):
        a = detect_app(root, d)
        if a["start"] or a["url"] or a["tool"]:
            apps.append(a)
    # a root package.json that only wraps sub-apps (workspaces) is not an app of its own
    if len(apps) > 1:
        apps = [a for a in apps if a["dir"] != "." or a["tool"]]
    for a in apps:
        o = (overrides or {}).get(a["app"] or ".", {}) or ((overrides or {}).get("*", {}) if len(apps) == 1 else {})
        for k in ("start", "url", "login"):
            if o.get(k):
                a[k] = o[k]
                a["sources"].append(f"{k} set by the user")
    return apps


ITEM = re.compile(r"`(?:(?P<app>[A-Za-z0-9_.\-/]+):)?(?P<route>/[^`]*)`\s*(?:\[(?P<states>[^\]]*)\])?\s*(?:ref\s*`(?P<ref>[^`]+)`)?")


def parse_ui(text):
    m = re.search(r"^\s*[-*]?\s*\*\*UI affected:\*\*\s*(.+)$", text, re.M)
    if not m or m.group(1).strip().lower().startswith("none"):
        return []
    out = []
    for it in ITEM.finditer(m.group(1)):
        states = [s.strip() for s in (it.group("states") or "default").split(",") if s.strip()]
        out.append({"app": it.group("app") or "", "route": it.group("route").strip(),
                    "states": states, "ref": (it.group("ref") or "").split(":")[-1]})
    return out


def slug(s):
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "root"


def shots(stories, apps, before=True):
    """stories: [(short, title, [ui items])]. Returns the shot list and the problems found."""
    by_app = {a["app"]: a for a in apps}
    problems, out, refs = [], [], set()
    for short, title, items in stories:
        for it in items:
            app = by_app.get(it["app"]) or (apps[0] if len(apps) == 1 and not it["app"] else None)
            if not app:
                problems.append(f"{short} {it['route']}: app '{it['app'] or '?'}' not found — prefix the route with the app "
                                f"({', '.join(a['app'] or '.' for a in apps) or 'no app detected'})")
                continue
            for st in it["states"]:
                for vp in app["viewports"]:
                    for when in (("before", "after") if before else ("after",)):
                        name = f"{slug(app['app'] or 'app')}-{slug(it['route'])}-{slug(st)}-{slug(vp['name'])}-{when}.png"
                        out.append({"story": short, "app": app["app"], "route": it["route"], "state": st,
                                    "viewport": vp, "when": when, "file": f"{short}/{name}"})
            if it["ref"]:
                refs.add((app["app"], it["ref"]))
    for app_name, ref in sorted(refs):
        app = by_app.get(app_name) or apps[0]
        out.append({"story": "reference", "app": app_name, "route": ref, "state": "default",
                    "viewport": app["viewports"][0], "when": "after",
                    "file": f"reference/{slug(app_name or 'app')}-{slug(ref)}.png"})
    return out, problems


def index_md(ev_dir, shot_list, stories):
    lines = ["# UI evidence", "", "Before = base branch, after = integration branch. Images stay on this machine; "
             "attach them to the PR / ticket by hand.", ""]
    missing = 0
    for short, title, items in stories:
        if not items:
            continue
        lines += [f"## {short} {title}", "", "| Screen | State | Viewport | Before | After |", "|---|---|---|---|---|"]
        rows = {}
        for s in shot_list:
            if s["story"] != short:
                continue
            key = (s["app"], s["route"], s["state"], s["viewport"]["name"])
            rows.setdefault(key, {})[s["when"]] = s["file"]
        for (app, route, st, vp), files in rows.items():
            cells = []
            for w in ("before", "after"):
                f = files.get(w)
                if not f:
                    cells.append("—")
                elif os.path.isfile(os.path.join(ev_dir, f)):
                    cells.append(f"![{w}]({f})")
                else:
                    cells.append("**missing**")
                    missing += 1
            lines.append(f"| `{(app + ':') if app else ''}{route}` | {st} | {vp} | {cells[0]} | {cells[1]} |")
        lines.append("")
    refs = [s for s in shot_list if s["story"] == "reference"]
    if refs:
        lines += ["## Reference screens", ""]
        lines += [f"- `{s['route']}`: " + (f"![ref]({s['file']})" if os.path.isfile(os.path.join(ev_dir, s["file"])) else "**missing**")
                  for s in refs]
        lines.append("")
    return "\n".join(lines), missing


# ---------------------------------------------------------------- journeys → tours
def parse_journeys(text):
    """journeys.md (planning) → [{id, title, slug, persona, goal, priority, start, data, done, steps, branches}].
    Same format as the planning plugin's journeys_check.py (kept in sync by hand)."""
    out = []
    parts = re.split(r"^##\s+(J-\d+)\s*·\s*(.+)$", text, flags=re.M)
    for i in range(1, len(parts) - 2, 3):
        jid, title, body = parts[i], parts[i + 1].strip(), parts[i + 2]
        body = re.split(r"^##\s", body, maxsplit=1, flags=re.M)[0]   # a journey ends at any ## heading (Code findings, Open questions)

        def field(*names):
            for name in names:
                m = re.search(r"^\s*-\s*\*\*" + name + r":\*\*\s*(.+)$", body, re.M | re.I)
                if m:
                    return re.sub(r"<!--.*?-->", "", m.group(1)).strip()
            return ""
        # | # | The user does | The app shows | Screen | Say (optional: the guide's voice-over line) |
        repeats, plain = parse_repeats(body)   # a repeat table's rows are data, not steps
        steps = [{"n": int(r.group(1)), "do": r.group(2).strip(), "expect": r.group(3).strip(),
                  "screen": r.group(4).strip().strip("`"), "say": (r.group(5) or "").strip()}
                 for r in re.finditer(r"^\|\s*(\d+)\s*\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|(?:([^|\n]*)\|)?", plain, re.M)]
        for s in steps:
            if s["n"] in repeats:
                s["repeat"] = repeats[s["n"]]
        needs = []
        nm = re.search(r"\*\*(?:Needs|Cần có trước):?\*\*:?\s*\n(.*?)(?=^\s*\|\s*(?:#|Bước|STT)\s*\||^##\s|^\s*-\s*\*\*|\Z)", body, re.S | re.M | re.I)
        for r in re.finditer(r"^\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|", nm.group(1) if nm else "", re.M):
            c = [x.strip() for x in r.groups()]
            if c[0].lower() not in ("need", "cần có", "cần có trước") and not set(c[0]) <= set("-: "):
                needs.append({"need": c[0], "kind": c[1].lower(), "by": c[2], "source": c[3]})
        out.append({"id": jid, "title": title, "slug": slug(field("Slug") or title), "persona": field("Persona", "Nhân vật", "Vai trò"),
                    "kind": (field("Kind", "Loại") or "main").split()[0].lower(), "needs": needs,
                    "goal": field("Goal", "Mục tiêu"), "priority": (field("Priority", "Ưu tiên") or "important").split()[0].lower(),
                    "start": field("Start", "Bắt đầu"), "data": field("Data", "Dữ liệu"), "done": field("Done when", "Xong khi"), "steps": steps,
                    "branches": [{"id": b[0], "name": b[1].strip(), "text": b[2].strip()}
                                 for b in re.findall(r"\*\*(J-\d+[a-z])\s*·\s*([^:*]+):\*\*\s*(.+)", body)]})
    return out


REPEAT_HEAD = re.compile(r"^\s*[-*]?\s*\*\*(?:Repeat step|Lặp lại bước)\s+(\d+)[^*]*\*\*:?\s*(.*)$", re.M | re.I)


def parse_repeats(body):
    """`**Repeat step 1:** the other 16 roles, same screens` + a table under it → ({1: {"note", "head", "rows"}}, body without those blocks).
    The tour films the step once with the journey's data (the pattern); the guide lists the rows to do the
    same way, so a long setup (17 roles, 40 products) is taught once and handed over as data."""
    out, cut = {}, []
    for m in REPEAT_HEAD.finditer(body):
        tail = body[m.end():]
        lines, used = [], 0
        for ln in tail.splitlines(keepends=True):
            if not ln.strip():
                if lines:
                    break
                used += len(ln)
                continue
            if not ln.lstrip().startswith("|"):
                break
            used += len(ln)
            lines.append(ln)
        cells = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in lines]
        cells = [c for c in cells if not all(set(x) <= set("-: ") for x in c)]
        out[int(m.group(1))] = {"note": m.group(2).strip(), "head": cells[0] if cells else [], "rows": cells[1:]}
        cut.append((m.start(), m.end() + used))
    plain = body
    for a, b in reversed(cut):
        plain = plain[:a] + plain[b:]
    return out, plain


BRANCH_AT = re.compile(r"(?i)^\s*(?:at|from)\s+step\s+(\d+)|^\s*(?:ở|tại|từ)\s+bước\s+(\d+)")


def branch_tours(j):
    """A journey's branches (`**J-01a · Out of stock:** at step 2, stock 0 → "Hết hàng"`) as tours of their
    own: the main steps before the branch point, replayed with the same kind of data, then the branch step
    (the main step done under the condition, expecting what the branch says). Tour fields as parse_journeys,
    plus kind "branch", parent, at, condition. → (tours, problems)."""
    out, problems = [], []
    if j.get("kind") == "branch":
        return out, problems
    for b in j.get("branches") or []:
        m = BRANCH_AT.match(b["text"])
        rest = b["text"][m.end():] if m else ""
        cond, arrow, expect = rest.lstrip(" ,:").partition("→") if "→" in rest else rest.lstrip(" ,:").partition("->")
        at = int(m.group(1) or m.group(2)) if m else 0
        main = {s["n"]: s for s in j["steps"]}
        if not m or not arrow or at not in main:
            problems.append(f"branch {b['id']} {b['name']}: write it as \"at step N, condition → what the user sees\" "
                            f"with N a step of {j['id']} (planning tab: bmad:journeys Update)")
            continue
        letter = b["id"][len(j["id"]):]
        steps = [dict(s) for s in j["steps"] if s["n"] < at]
        steps.append({"n": at, "do": f"{main[at]['do']} — {cond.strip()}", "expect": expect.strip(),
                      "screen": main[at]["screen"]})
        out.append(dict(j, id=b["id"], title=f"{j['title']} — {b['name']}", slug=f"{j['slug']}-{letter}",
                        kind="branch", parent=j["id"], at=at, condition=cond.strip(), steps=steps, branches=[],
                        done=expect.strip(), goal=f"{b['name']}: {b['text']}"))
    return out, problems


def add_branches(order, alljs, want_branch_ids, all_of):
    """Insert branch tours right after their main journey. want_branch_ids: branch ids asked for by name;
    all_of: main journey ids whose every branch is wanted (--branches). → (tours, problems)."""
    out, problems = [], []
    for j in order:
        out.append(j)
        bt, pr = branch_tours(j)
        bt = [b for b in bt if b["id"] in want_branch_ids or j["id"] in all_of]
        if bt or j["id"] in all_of:
            problems += pr
        out += bt
    return out, problems


def with_makers(alljs, chosen, seed):
    """The chosen journeys plus the journeys their Needs say make the data first, in dependency order.
    A need made by `J-00 step 3 · seed` is left to the seed when there is a seed command.
    → (ordered journeys, {added id: [ids that need it]}, problems)."""
    by_id = {j["id"]: j for j in alljs}

    def deps(j):
        out = []
        for n in j.get("needs") or []:
            if seed and re.search(r"\bseed\b", n["by"], re.I):
                continue
            for mid in re.findall(r"J-\d+[a-z]?", n["by"]):
                if mid != j["id"] and mid in by_id and mid not in out:
                    out.append(mid)
        return out
    order, added, problems, state = [], {}, [], {}

    def visit(jid, path):
        if state.get(jid) == "done":
            return
        if state.get(jid) == "open":
            problems.append("needs cycle: " + " → ".join(path[path.index(jid):] + [jid]) + " (order kept as written)")
            return
        state[jid] = "open"
        for d in deps(by_id[jid]):
            if d not in {c["id"] for c in chosen}:
                added.setdefault(d, []).append(jid)
            visit(d, path + [jid])
        state[jid] = "done"
        order.append(by_id[jid])
    for j in chosen:
        visit(j["id"], [])
    return order, added, problems


def parse_journey_refs(text):
    """A story's `**Journey:** J-01 steps 2-3; J-02 step 1` → {"J-01": [2, 3], "J-02": [1]} ([] = all steps)."""
    m = re.search(r"^\s*[-*]?\s*\*\*Journey:\*\*\s*(.+)$", text, re.M)
    if not m or m.group(1).strip().lower().startswith("none"):
        return {}
    refs = {}
    for part in re.split(r"[;,]\s*(?=J-)", m.group(1)):
        j = re.match(r"(J-\d+)\b(.*)", part.strip())
        if j:
            nums = []
            for a, b in re.findall(r"(\d+)(?:\s*[-–]\s*(\d+))?", j.group(2)):
                nums += list(range(int(a), int(b or a) + 1))
            refs.setdefault(j.group(1), []).extend(nums)
    return refs


def tour_shots(journeys, apps):
    """One 'after' screenshot per journey step, first viewport of the step's app."""
    by_app = {a["app"]: a for a in apps}
    out, problems = [], []
    for j in journeys:
        for s in j["steps"]:
            app_name, _, route = s["screen"].rpartition(":") if ":/" in s["screen"] else ("", "", s["screen"])
            app = by_app.get(app_name) or (apps[0] if len(apps) == 1 and not app_name else None)
            if not app or not route.startswith("/"):
                problems.append(f"tour {j['slug']} step {s['n']}: screen '{s['screen']}' — app or route not found")
                app = app or (apps[0] if apps else None)
            out.append({"story": "tour", "journey": j["id"], "slug": j["slug"], "step": s["n"], "do": s["do"],
                        "expect": s["expect"], "app": app["app"] if app else app_name, "route": route,
                        "viewport": (app["viewports"][0] if app else DEFAULT_VIEWPORTS[0]), "when": "after",
                        "file": f"tours/{j['slug']}/{s['n']:02d}.png"})
    return out, problems


def run_dirs(ev_dir, slug_):
    """A tour's filmings, relative to evidence/tours/, oldest first: the tour folder itself (layout before
    0.25, or a run with no run folder), then tours/<slug>/runs/<stamp>/ in name order. A run may film only
    some steps (`tour plan J-00 --steps 5-7`); the report takes each step from the newest run that has it."""
    base = os.path.join(ev_dir, "tours", slug_)
    out = [slug_] if os.path.isdir(base) else []
    rd = os.path.join(base, "runs")
    if os.path.isdir(rd):
        out += [f"{slug_}/runs/{d}" for d in sorted(os.listdir(rd)) if os.path.isdir(os.path.join(rd, d))]
    return out


def _run_video(ev_dir, rel):
    for ext in ("mp4", "webm"):
        if os.path.isfile(os.path.join(ev_dir, "tours", rel, "tour." + ext)):
            return f"{rel}/tour.{ext}"
    return ""


def tour_video(ev_dir, slug_):
    """The newest recorded video of a tour, relative to evidence/tours/ (mp4 preferred), or ''."""
    for rel in reversed(run_dirs(ev_dir, slug_)):
        v = _run_video(ev_dir, rel)
        if v:
            return v
    return ""


NOTE_FIELD = re.compile(r"(?i)^(ghi chú.*|note|notes|comment|remark)$")


def _read_steps(ev_dir, rel):
    """steps.json of one run → {n: record}. A record:
    {"n": 1, "t": 12.0, "t_end": 31.5, "ok": true, "skipped": "", "as": "Minh (System Admin)",
     "screen": "/access-requests", "inputs": [{"field": "Vai", "value": "Reception"}], "note": "", "made": "…"}
    t / t_end = seconds into the run's video; inputs = what was typed or chosen, field = the label on
    screen; a free note is never an input (an input called "Note" is moved to note);
    skipped = "seed" / "exists" when the data was already there and the step did nothing."""
    try:
        data = json.load(open(os.path.join(ev_dir, "tours", rel, "steps.json"), encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {}
    out = {}
    for x in data if isinstance(data, list) else []:
        try:
            n = int(x["n"])
        except (KeyError, ValueError, TypeError):
            continue
        ins, notes = [], [str(x.get("note") or "")]
        for i in x.get("inputs") or []:
            if not isinstance(i, dict):
                continue
            f, v = str(i.get("field", "")), str(i.get("value", ""))
            if NOTE_FIELD.match(f.strip()):
                notes.append(v)
                continue
            ins.append({"field": f, "value": "***" if SECRET_FIELD.search(f) and not SHOW_SECRETS else redact(v)})
        num = lambda k: float(x[k]) if isinstance(x.get(k), (int, float)) else None
        out[n] = {"t": num("t"), "t_end": num("t_end"), "ok": x.get("ok", True) is not False,
                  "skipped": str(x.get("skipped") or ""), "as": redact(str(x.get("as") or "")),
                  "screen": str(x.get("screen") or ""), "inputs": ins,
                  "note": redact(" · ".join(n_ for n_ in notes if n_)), "made": redact(str(x.get("made") or ""))}
    return out


def tour_steps(ev_dir, slug_):
    """Each step of a tour, taken from the newest run that reached it (see run_dirs, _read_steps), plus
    run (folder), img (screenshot), video (that run's video), clip (steps/NN.mp4 cut by `tour index`),
    voice (voice/NN.m4a|wav, the narration). n = 0 is the login. → {n: record}."""
    view = {}
    for rel in run_dirs(ev_dir, slug_):
        recs = _read_steps(ev_dir, rel)
        for name in os.listdir(os.path.join(ev_dir, "tours", rel)):
            m = re.match(r"^(\d{2})\.png$", name)
            if m and int(m.group(1)) not in recs:   # a screenshot with no record (older layout): reached
                recs[int(m.group(1))] = {"t": None, "t_end": None, "ok": True, "skipped": "", "as": "", "screen": "",
                                         "inputs": [], "note": "", "made": ""}
        vid = _run_video(ev_dir, rel)
        for n, r in recs.items():
            img = f"{rel}/{n:02d}.png"
            clip = next((f"{rel}/steps/{n:02d}.{e}" for e in ("mp4", "webm")
                         if os.path.isfile(os.path.join(ev_dir, "tours", rel, "steps", f"{n:02d}.{e}"))), "")
            view[n] = dict(r, run=rel, video=vid, clip=clip,
                           img=img if os.path.isfile(os.path.join(ev_dir, "tours", img)) else "")
    for n, r in view.items():
        r["voice"] = next((f"{slug_}/voice/{n:02d}.{e}" for e in ("m4a", "mp3", "wav")
                           if os.path.isfile(os.path.join(ev_dir, "tours", slug_, "voice", f"{n:02d}.{e}"))), "")
    return view


def tour_times(ev_dir, slug_):
    """{step n: seconds into its run's video} from steps.json."""
    return {n: s["t"] for n, s in tour_steps(ev_dir, slug_).items() if s["t"] is not None}


def failure_runs(ev_dir, slug_):
    """All run folders (relative to tours/) whose failure.json is still current: its step was not
    passed by a newer run (one entry per distinct failed step, newest first). → [rel, ...]."""
    view = tour_steps(ev_dir, slug_)
    seen_steps, out = set(), []
    for rel in reversed(run_dirs(ev_dir, slug_)):
        try:
            f = json.load(open(os.path.join(ev_dir, "tours", rel, "failure.json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        st = f.get("step")
        if st in seen_steps:
            continue
        cur = view.get(st) if isinstance(st, int) else None
        if cur is None or cur["run"] == rel or not cur["ok"]:
            seen_steps.add(st)
            out.append(rel)
    return out


def failure_run(ev_dir, slug_):
    """The newest run folder (relative to tours/) whose failure.json is still current. → rel or ''."""
    rels = failure_runs(ev_dir, slug_)
    return rels[0] if rels else ""


def scan_gaps(journeys, seed):
    """Before a tour: what the plan does not know yet about the data the journeys need.
    → list of plain-English lines (empty = the needs were scanned)."""
    gaps = []
    main = [j for j in journeys if j.get("kind") not in ("setup", "branch")]
    bare = [j for j in main if not j.get("needs")]
    if bare:
        gaps.append("no Needs table (what must exist first was never scanned): "
                    + ", ".join(f"{j['id']} {j['title']}" for j in bare)
                    + " — planning tab: bmad:journeys Update scans the code for the setup data, then plan again")
    if main and not seed and not any(j.get("kind") == "setup" for j in journeys):
        gaps.append("no setup journey and no seed command (evidence.seed): the tours run on whatever data the app has now")
    return gaps


def tour_status(ev_dir, j, stopped):
    """→ {state, reached, total, step}. state: passed | stopped | partial | blocked | not-run.
    stopped = {journey id: step} of the tours that stopped (failure.json).
    Steps marked `skipped` (seed/exists) are NOT counted as passed."""
    total = len(j["steps"])
    view = tour_steps(ev_dir, j["slug"])
    shots = [s["n"] for s in j["steps"] if s["n"] in view and view[s["n"]]["ok"] and not view[s["n"]].get("skipped")]
    skipped = [s["n"] for s in j["steps"] if s["n"] in view and view[s["n"]].get("skipped")]
    if j["id"] in stopped:
        st = stopped[j["id"]]
        return {"state": "stopped", "reached": len([n for n in shots if st is None or n < st]), "total": total, "step": st,
                "skipped": skipped}
    blockers = [a for a in j.get("after", []) if a in stopped]
    if blockers and not shots and not skipped:
        return {"state": "blocked", "reached": 0, "total": total, "step": None, "by": blockers}
    if shots and len(shots) == total:
        return {"state": "passed", "reached": total, "total": total, "step": None, "skipped": []}
    return {"state": "partial" if (shots or skipped) else "not-run", "reached": len(shots), "total": total, "step": None,
            "skipped": skipped, "missing": [s["n"] for s in j["steps"] if s["n"] not in shots]}


def video_lines(ev_dir, j):
    v = tour_video(ev_dir, j["slug"])
    if not v:
        return []
    return ["## Video", "", f"[▶ {v}]({v}) — the whole journey played on the app with the demo data, one caption",
            "per step. With steps and jump links: [index.html](index.html).", ""]


def add_video(path, ev_dir, j):
    """Add the Video section to a tour file that already exists (keeps the user's ticks)."""
    t = open(path, encoding="utf-8").read()
    lines = video_lines(ev_dir, j)
    if not lines or "## Video" in t:
        return False
    i = t.find("## Before you start")
    t = t[:i] + "\n".join(lines) + "\n" + t[i:] if i >= 0 else t.rstrip() + "\n\n" + "\n".join(lines) + "\n"
    open(path, "w", encoding="utf-8").write(t)
    return True


def tour_md(ev_dir, j, apps, seed):
    """evidence/tours/<slug>.md — the guided tour a person follows by hand (checkbox per step)."""
    rec = tour_steps(ev_dir, j["slug"])
    app_names = []
    for s in j["steps"]:
        a = s["screen"].rpartition(":")[0] if ":/" in s["screen"] else ""
        if a not in app_names:
            app_names.append(a)
    lines = [f"# Tour: {j['title']}", "",
             f"**Who:** {j['persona'] or '—'} · **Goal:** {j['goal'] or '—'}", ""] + (
             [f"**Branch of {j['parent']}:** redo its steps 1–{j['at'] - 1} with the values below, then at step "
              f"{j['at']}: {j['condition']}.", ""] if j.get("kind") == "branch" else []) + video_lines(ev_dir, j) + [
             "## Before you start", ""]
    for name in app_names:
        a = next((x for x in apps if x["app"] == name), apps[0] if len(apps) == 1 else None)
        if a:
            lines.append(f"- Start `{a['app'] or 'the app'}`: `{a['start'] or '?'}` (in `{a['dir']}`) → {a['url'] or 'URL ?'}")
    needs = j.get("needs") or []
    lines += [f"- Demo data: `{seed}`" if seed else "- Demo data: no seed command (`evidence.seed`) — create the records below by hand",
              f"- Log in as: {j['persona'] or '—'}"] + [
              f"  - {i['field']}: `{i['value']}`" for i in (rec.get(0) or {}).get("inputs", [])] + [
              f"- Data used: {j['data'] or '—'}", ""]
    if needs:
        lines += ["Must be true first (and what makes it):", ""] + [
            f"- [ ] {n['need']} — {n['by'] or '?'}" for n in needs] + [""]
    lines += ["## Steps", ""]
    for s in j["steps"]:
        r = rec.get(s["n"]) or {}
        img_rel = r.get("img") or (f"{j['slug']}/{s['n']:02d}.png"
                                   if os.path.isfile(os.path.join(ev_dir, "tours", j["slug"], f"{s['n']:02d}.png")) else "")
        lines += [f"### {s['n']}. {s['do']}", ""]
        if r.get("skipped"):
            lines.append(f"- _(Skipped: data already existed — {r['skipped']})_")
        if r.get("inputs"):
            lines += ["- Enter exactly:"] + [f"  - {i['field']}: `{i['value']}`" for i in r["inputs"]]
        if r.get("made"):
            lines.append(f"- Creates: {r['made']}")
        lines += [f"- [ ] I see: {s['expect']}", f"- Screen: `{s['screen']}`",
                  f"![step {s['n']}]({img_rel})" if img_rel else "- _(no screenshot)_", ""]
    if j["branches"]:
        lines += ["## Also try", ""] + [f"- [ ] **{b['name']}**: {b['text']}" for b in j["branches"]] + [""]
    lines += ["## Done when", "", f"- [ ] {j['done'] or '—'}", "",
              "## What surprised you", "",
              "Tell Claude in the dev tab: it records each note (`runner.py walkthrough note …`). A bug against",
              "a story's acceptance criteria gets a fix; a question about what the app should do goes back to",
              "planning.", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- tour failures → a report to fix from
SECRET = re.compile(r"(?i)(password|passwd|pin|otp|token|secret|authorization|cookie|api[_-]?key)(\"?\s*[:=]\s*)(\"[^\"]*\"|\S+)")
SECRET_FIELD = re.compile(r"(?i)password|passwd|mật khẩu|\bpin\b|\botp\b|token|secret|api[_ -]?key|cvv|card number|số thẻ")


# evidence.secrets: mask (default: redact passwords, tokens, cookies and keys in failure.md / HTML) |
# show (opt-in when you want local dev credentials printed verbatim in the git-ignored evidence folder).
SHOW_SECRETS = False


def redact(s):
    if SHOW_SECRETS:
        return s or ""
    return SECRET.sub(lambda m: m.group(1) + m.group(2) + "***", s or "")


def error_tokens(f):
    """Error codes worth searching for: UPPER_SNAKE codes and quoted `code`/`error` values in the
    failed responses, plus the console errors."""
    toks = []
    for h in f.get("http") or []:
        body = h.get("body") or ""
        toks += re.findall(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b", body)
        toks += re.findall(r'"(?:code|error|error_code|reason)"\s*:\s*"([^"]{3,60})"', body)
    for c in f.get("console") or []:
        toks += re.findall(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b", c)
    out = []
    for x in toks:
        if x not in out and x not in ("HTTP_ERROR", "UTF_8"):
            out.append(x)
    return out[:12]


def need_files(n):
    return [m.group(1) for m in re.finditer(r"([\w./@()\[\]-]+\.[A-Za-z0-9]+):\d+", n.get("source") or "")]


def match_needs(root, j, toks):
    """Needs whose cited source file contains one of the error codes: the guard that stopped the step."""
    hits = []
    for n in j.get("needs") or []:
        for f in need_files(n):
            try:
                text = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            found = [x for x in toks if x in text]
            if found:
                hits.append((n, f, found))
                break
    return hits


LOG_NOISE = r"context canceled|context deadline exceeded after client|client disconnected|broken pipe"


def request_ids(f):
    return [h["rid"] for h in f.get("http") or [] if h.get("rid")]


CONT = re.compile(r"^(\s+\S|goroutine \d|Traceback|  File \"|\tat |\s*at \S+ \(|Caused by|panic:)")


def server_log_lines(root, globs, f, limit=50, noise=None):
    """Lines of the app's own log about the failure. First the lines that carry a failed request's
    request id (X-Request-Id …) with the stack / continuation lines under them; only when none, the
    lines that name its error codes, request paths, or an error / panic / traceback. Lines matching
    `noise` (evidence.log_noise; default: cancelled requests left behind by a page change) are dropped.
    Only the last 4000 lines of each file are read. → (lines, how they were matched)."""
    import glob as _g
    noise_re = re.compile(noise or LOG_NOISE, re.I)
    rids = request_ids(f)
    keys = set(error_tokens(f))
    for h in f.get("http") or []:
        path = re.sub(r"^https?://[^/]+", "", h.get("url") or "").split("?")[0]
        if len(path) > 3:
            keys.add(path)
    by_id, other = [], []
    for pat in [g.strip() for g in (globs or "").split(",") if g.strip()]:
        for fn in sorted(_g.glob(os.path.join(root, pat)))[-3:]:
            try:
                lines = open(fn, encoding="utf-8", errors="ignore").read().splitlines()[-4000:]
            except OSError:
                continue
            rel = os.path.relpath(fn, root)
            follow_id = 0
            follow_other = 0
            for ln in lines:
                if rids and any(r in ln for r in rids):
                    by_id.append(f"{rel}: {redact(ln)[:400]}")
                    follow_id = 40
                    follow_other = 0
                    continue
                if follow_id and CONT.match(ln):
                    by_id.append(f"{rel}:   {redact(ln)[:400]}")
                    follow_id -= 1
                    continue
                follow_id = 0
                if follow_other and CONT.match(ln):
                    other.append(f"{rel}:   {redact(ln)[:300]}")
                    follow_other -= 1
                    continue
                follow_other = 0
                if noise_re.search(ln):
                    continue
                if any(k in ln for k in keys) or re.search(r"(?i)\b(panic|traceback|fatal|exception)\b", ln):
                    other.append(f"{rel}: {redact(ln)[:300]}")
                    follow_other = 40
    if by_id:
        return by_id[-limit:], "request id " + ", ".join(rids[:3])
    # Narrow fallback lines to ±5s around failure timestamp when both carry HH:MM:SS
    at_m = re.search(r"(\d{2}):(\d{2}):(\d{2})", str(f.get("at") or ""))
    if other and at_m:
        at_s = int(at_m.group(1)) * 3600 + int(at_m.group(2)) * 60 + int(at_m.group(3))
        near = []
        keep_cont = False
        for ln in other:
            tm = re.search(r"(\d{2}):(\d{2}):(\d{2})", ln)
            if tm:
                ls = int(tm.group(1)) * 3600 + int(tm.group(2)) * 60 + int(tm.group(3))
                keep_cont = abs(ls - at_s) <= 5
                if keep_cont:
                    near.append(ln)
            elif keep_cont:
                near.append(ln)
        if near:
            return near[-limit:], "near failure time (±5s), noise dropped"
    return other[-limit:], ("error codes / paths / panics, noise dropped" if other else "")


SRC_EXT = (".go", ".py", ".ts", ".tsx", ".js", ".jsx", ".vue", ".svelte", ".dart", ".java", ".kt", ".rb", ".php",
           ".cs", ".rs", ".ex", ".exs", ".scala", ".swift")


def _git_grep(root, needle, limit=4):
    try:
        r = subprocess.run(["git", "grep", "-n", "-I", "-F", "--", needle] + [f"*{e}" for e in SRC_EXT],
                           cwd=root, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for ln in r.stdout.splitlines():
        if re.search(r"(^|/)(node_modules|vendor|dist|build|\.dev-runner-evidence|testdata)/|_test\.|\.spec\.|\.test\.", ln):
            continue
        fn, _, rest = ln.partition(":")
        num, _, text = rest.partition(":")
        out.append(f"{fn}:{num}  {text.strip()[:140]}")
        if len(out) >= limit:
            break
    return out


def code_hits(root, f):
    """Where the failure probably lives in the code — read-only text search, an [Inference], not a proof:
    the route of each failed request (its longest fixed path part), the error codes / messages the
    response names, and the source files in the browser's stack traces. → [(what, [file:line  text])]."""
    out, seen = [], set()
    for h in (f.get("http") or [])[-6:]:
        path = re.sub(r"^https?://[^/]+", "", h.get("url") or "").split("?")[0]
        parts = [p for p in path.split("/") if p and not re.search(r"\d|^[0-9a-f-]{16,}$", p)]
        for k in range(len(parts), 0, -1):   # longest tail of fixed segments that appears in the code
            needle = "/" + "/".join(parts[-k:])
            if len(needle) < 6 or needle in seen:
                continue
            hits = _git_grep(root, needle)
            if hits:
                seen.add(needle)
                out.append((f"route `{needle}` ({h.get('method', '')} {h.get('status', '')})", hits))
                break
    for tok in error_tokens(f)[:4]:
        if tok not in seen:
            seen.add(tok)
            hits = _git_grep(root, tok)
            if hits:
                out.append((f"error `{tok}`", hits))
    for c in f.get("console") or []:
        for m in re.finditer(r"https?://[^/\s]+/(?:@fs/)?([\w./@-]+\.(?:ts|tsx|js|jsx|vue|svelte|dart)):(\d+)", c):
            src, line = m.group(1).split("?")[0], m.group(2)
            cand = [x for x in (src, "src/" + src) if os.path.isfile(os.path.join(root, x))]
            if not cand:
                try:
                    r = subprocess.run(["git", "ls-files", "*" + src.split("/")[-1]], cwd=root, capture_output=True,
                                       text=True, timeout=10)
                    cand = [x for x in r.stdout.splitlines() if x.endswith(src.split("/", 1)[-1])][:1]
                except (OSError, subprocess.SubprocessError):
                    cand = []
            key = (cand[0] if cand else src) + ":" + line
            if cand and key not in seen:
                seen.add(key)
                out.append(("browser stack", [key]))
    return out[:8]


def classify(f, hits):
    """→ (kind, next step). kind: needs | app-bug | cors | check | journey | tour-script."""
    http = f.get("http") or []
    cons = f.get("console") or []
    if f.get("arrange") == "failed":
        return "needs", (f"the branch's condition could not be made on the app: {f.get('condition') or '?'}. Planning tab: "
                         "bmad:journeys Update — say what makes it (a setup step, the seed, or another journey), then film again.")
    if hits:
        n = hits[0][0]
        return "needs", (f"a need is probably not met: \"{n['need']}\", made by {n['by'] or '?'}. Make it true "
                         "(film that setup journey first, or run the seed), then film this tour again.")
    if any(re.search(r"(?i)cors|access-control-allow", c) for c in cons):
        return "cors", ("the browser blocked a request (CORS): the server does not allow a header, method or origin the "
                        "screen sends. App bug: `/dev-runner:fix` with this report.")
    if any((h.get("status") or 0) >= 500 or h.get("status") == 0 for h in http) or \
            any(c.startswith("pageerror") for c in cons):
        return "app-bug", "an app error (5xx, network failure or uncaught page error): `/dev-runner:fix` with this report."
    if http:
        return "check", ("a request was refused (4xx) by a guard no Need names: either the journey misses a Need "
                         "(planning tab: bmad:journeys Update) or the app refuses wrongly (`/dev-runner:fix`).")
    if f.get("script_suspect"):
        return "tour-script", ("no request failed and the tour's own locator may be wrong: "
                               + (f.get("script_note") or "the element was not found") + ". Film again; the evidence agent "
                               "fixes its capture spec first. Not an app bug until a person sees the same on screen.")
    return "journey", ("no request failed: the screen does not show what the journey expects. The app changed "
                       "(planning tab: bmad:journeys Update) or the screen is broken (`/dev-runner:fix`).")


def fix_hint(ev_dir, rel):
    """fix.json written by the tour-triage agent next to failure.json, or None:
    {"route": "fix|setup|planning|script", "confidence": "high|medium|low", "cause": "…",
     "fix": ["…"], "where": ["file:line"], "test": "…", "command": "…", "question": "…"}."""
    try:
        h = json.load(open(os.path.join(ev_dir, "tours", rel, "fix.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return h if isinstance(h, dict) else None


def failure_md(root, ev_dir, j, server_log, noise=None, rel=None):
    """failure.md next to a current failure.json of a tour (see failure_runs), or None. The report a
    developer fixes from: kind, the failed requests with what was sent and answered and their request
    ids, browser errors with stacks, the server log lines of those request ids, where in the code
    ([Inference]), how to reproduce, and the fix hint when the triage agent wrote one."""
    rel = rel or failure_run(ev_dir, j["slug"])
    if not rel:
        return None
    fp = os.path.join(ev_dir, "tours", rel, "failure.json")
    try:
        f = json.load(open(fp, encoding="utf-8"))
    except (OSError, ValueError):
        return None
    toks = error_tokens(f)
    hits = match_needs(root, j, toks)
    kind, nxt = classify(f, hits)
    step = f.get("step")
    lines = [f"# Tour stopped: {j['id']} {j['title']}, step {step}", "",
             f"- **Kind:** {kind}", f"- **Next:** {nxt}",
             f"- **When:** {f.get('at', '?')} · **Page:** `{f.get('url', '?')}`" + (f" · **As:** {f['as']}" if f.get("as") else ""),
             f"- **Step:** {redact(f.get('do', ''))}",
             f"- **Expected:** {redact(f.get('expected', ''))}",
             f"- **Seen:** {redact(f.get('seen', ''))}"
             + (f" (timed out waiting for {redact(f.get('waiting_for', ''))})" if f.get("timeout") else ""), ""]
    hint = fix_hint(ev_dir, rel)
    if hint:
        lines += [f"## Fix hint ({hint.get('confidence', '?')} confidence · {hint.get('route', '?')})", "",
                  f"- **Cause:** {hint.get('cause', '')}"] + [f"- {x}" for x in hint.get("fix") or []] + (
                  [f"- **Where:** " + ", ".join(f"`{w}`" for w in hint.get("where") or [])] if hint.get("where") else []) + (
                  [f"- **Test that proves it:** {hint['test']}"] if hint.get("test") else []) + (
                  [f"- **Question for a person:** {hint['question']}"] if hint.get("question") else []) + (
                  [f"- **Run:** `{hint['command']}`"] if hint.get("command") else []) + [""]
    if f.get("screenshot"):
        lines += [f"![step {step}]({os.path.relpath(os.path.join(ev_dir, f['screenshot']), os.path.dirname(fp))})", ""]
    if hits:
        lines += ["## Needs the error points to", ""]
        for n, src, found in hits:
            lines.append(f"- {n['need']} — made by **{n['by'] or '?'}** (`{', '.join(found)}` is checked in `{src}`)")
        lines.append("")
    for h in (f.get("http") or [])[-8:]:
        lines += [f"## {h.get('method', '')} `{h.get('url', '')}` → {h.get('status', '')}"
                  + (f" · request id `{h['rid']}`" if h.get("rid") else ""), ""]
        if h.get("req"):
            lines += ["Sent:", "```", redact(str(h["req"]))[:2000], "```"]
        lines += ["Answered:", "```", redact(str(h.get("body", "")))[:4000] or "(empty)", "```", ""]
    if f.get("console"):
        lines += ["## Browser errors", "", "```"] + [redact(c)[:2000] for c in f["console"][-12:]] + ["```", ""]
    where = code_hits(root, f)
    if where:
        lines += ["## Where in the code [Inference: text search, not proven]", ""]
        for what, hs in where:
            lines.append(f"- {what}:")
            lines += [f"  - `{x}`" for x in hs]
        lines.append("")
    logs, how = server_log_lines(root, server_log, f, noise=noise)
    lines += [f"## Server log ({how or 'matching lines'})", ""] + (["```"] + logs + ["```"] if logs else [
        "_none: set `evidence.server_log` in config.yaml (a path or glob of the app's log file) to include it._"
        if not server_log else "_no line matched the failed requests' ids, codes or paths._"]) + [""]
    reqs = [h for h in f.get("http") or [] if (h.get("status") or 0) >= 400 and h.get("url")]
    lines += ["## Reproduce", "", f"1. As {f.get('as') or j.get('persona') or 'the persona'}, open `{f.get('url', '?')}` "
              f"with the data of the steps before (the tour's steps.json).", f"2. {redact(f.get('do', ''))}"]
    if reqs:
        h = reqs[-1]
        lines += ["3. Or the request alone (add the session cookie / token of that user):", "```",
                  f"curl -i -X {h.get('method', 'GET')} '{h['url']}'" + (" -H 'Content-Type: application/json' --data '"
                  + redact(str(h['req']))[:1500].replace("'", "'\\''") + "'" if h.get("req") else ""), "```"]
    lines.append("")
    if f.get("trace"):
        lines += [f"Trace: `npx playwright show-trace {os.path.join(os.path.relpath(ev_dir, root), f['trace'])}`", ""]
    out = os.path.join(os.path.dirname(fp), "failure.md")
    if kind in ("app-bug", "cors") and not (hint and hint.get("command")):
        lines += [f"Fix command: `/dev-runner:fix {j['id']} step {step} --report {os.path.relpath(out, root)}`", ""]
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    return {"file": out, "kind": kind, "step": step, "next": nxt, "run": rel, "hint": hint,
            "where": [f"{w}: {hs[0]}" for w, hs in where[:4]]}


def ticks(path):
    try:
        t = open(path, encoding="utf-8").read()
    except OSError:
        return 0, 0
    return len(re.findall(r"^\s*- \[[xX]\]", t, re.M)), len(re.findall(r"^\s*- \[[ xX]\]", t, re.M))


def tour_failure(ev_dir, slug_, rel=None):
    """A current failure.json of a stopped tour, secrets masked, cut to what a page shows; or None."""
    rel = rel or failure_run(ev_dir, slug_)
    if not rel:
        return None
    try:
        f = json.load(open(os.path.join(ev_dir, "tours", rel, "failure.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return {"step": f.get("step"), "do": redact(f.get("do", "")), "expected": redact(f.get("expected", "")),
            "seen": redact(f.get("seen", "")), "timeout": bool(f.get("timeout")), "as": redact(f.get("as", "")),
            "waiting_for": redact(f.get("waiting_for", "")), "at": f.get("at", ""), "url": f.get("url", ""),
            "run": rel,
            "http": [{"method": h.get("method", ""), "url": h.get("url", ""), "status": h.get("status", ""),
                      "rid": h.get("rid", ""), "req": redact(str(h.get("req") or ""))[:1500],
                      "body": redact(str(h.get("body", "")))[:1500]} for h in (f.get("http") or [])[-8:]],
            "console": [redact(c)[:1200] for c in (f.get("console") or [])[-8:]],
            "trace": f.get("trace", ""), "hint": fix_hint(ev_dir, rel)}


def tours_html(ev_dir, journeys, title="Tours", ctx=None):
    """evidence/tours/index.html — the full report of a tour run, opened from disk (no server, no CDN):
    - Summary: when, which code, how each app starts, the demo data command, the run order, every
      tour's result (passed / stopped at step N and why / blocked / not run), the setup data the
      journeys need and what makes it, warnings, how to run it again;
    - one page per tour: the stop (step, expected / seen, failed requests, the Need it points to, the
      next step), the video beside the steps (click a step to jump there), each step's screenshot,
      the exact values typed at each step and what it created, the Needs table.
    ctx (from runner.py): generated, commit, code, apps, seed, gaps, problems, results {slug: failure_md result},
    after {id: [ids]}."""
    ctx = ctx or {}
    root = ctx.get("root") or ""
    results = ctx.get("results") or {}
    def _res_list(slug_):
        r = results.get(slug_)
        return r if isinstance(r, list) else ([r] if r else [])
    stopped = {j["id"]: (_res_list(j["slug"])[0] or {}).get("step") for j in journeys if _res_list(j["slug"])}
    tours = []
    for j in journeys:
        rec = tour_steps(ev_dir, j["slug"])
        steps = []
        for s in j["steps"]:
            img = f"{j['slug']}/{s['n']:02d}.png"
            r = rec.get(s["n"]) or {}
            steps.append({"n": s["n"], "do": s["do"], "expect": s["expect"], "screen": s["screen"],
                          "t": r.get("t"), "inputs": r.get("inputs") or [], "made": r.get("made") or "",
                          "note": r.get("note") or "", "skipped": r.get("skipped") or "", "as": r.get("as") or "",
                          "video": r.get("video") or "", "run": r.get("run") or "",
                          "img": r.get("img") or (img if os.path.isfile(os.path.join(ev_dir, "tours", img)) else "")})
        jj = dict(j, after=(ctx.get("after") or {}).get(j["id"], []))
        st = tour_status(ev_dir, jj, stopped)
        fls = []
        for res in _res_list(j["slug"]):
            fl_i = tour_failure(ev_dir, j["slug"], rel=res.get("run"))
            if fl_i:
                trace_abs = os.path.join(ev_dir, fl_i["trace"]) if fl_i.get("trace") else ""
                trace_rel = os.path.relpath(trace_abs, root) if (trace_abs and root) else (
                    os.path.relpath(trace_abs, os.path.join(ev_dir, "tours")) if trace_abs else "")
                fl_i.update({"kind": res.get("kind", ""), "next": res.get("next", ""), "report": f"{fl_i['run']}/failure.md",
                             "where": res.get("where") or [], "trace": trace_rel})
                fls.append(fl_i)
        fl = fls[0] if fls else None
        tours.append({"id": j["id"], "slug": j["slug"], "title": j["title"], "kind": j.get("kind", "main"),
                      "parent": j.get("parent", ""), "condition": j.get("condition", ""), "at": j.get("at"),
                      "login": (rec.get(0) or {}).get("inputs", []),
                      "priority": j.get("priority", ""), "persona": j.get("persona", ""), "goal": j.get("goal", ""),
                      "start": j.get("start", ""), "data": j.get("data", ""), "done": j.get("done", ""),
                      "needs": [dict(n, source=(n.get("source") or "").strip("` ")) for n in j.get("needs") or []],
                      "branches": j.get("branches") or [], "after": jj["after"],
                      "video": tour_video(ev_dir, j["slug"]), "steps": steps, "md": f"{j['slug']}.md",
                      "status": st, "failure": fl, "failures": fls})
    report = {"title": title, "generated": ctx.get("generated", ""), "commit": ctx.get("commit", ""),
              "code": ctx.get("code", ""), "seed": ctx.get("seed", ""), "gaps": ctx.get("gaps") or [],
              "problems": ctx.get("problems") or [],
              "apps": [{"app": a.get("app") or ".", "start": a.get("start") or "", "url": a.get("url") or "",
                        "dir": a.get("dir") or "", "login": a.get("login") or a.get("auth_setup") or ""}
                       for a in ctx.get("apps") or []],
              "tours": tours}
    data = json.dumps(report, ensure_ascii=False).replace("</", "<\\/")
    return TOURS_HTML.replace("__TITLE__", html.escape(title)).replace("__DATA__", data)


TOURS_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>__TITLE__</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  :root { --line: #e2e8f0; --mute: #64748b; --ok: #15803d; --bad: #b91c1c; --warn: #a16207; --info: #2563eb; --bg: #f8fafc; --ink: #0f172a; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 14.5px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--ink); background: var(--bg); }
  header { position: sticky; top: 0; z-index: 5; padding: 12px 20px; background: #fff; border-bottom: 1px solid var(--line);
           display: flex; gap: 14px; align-items: center; flex-wrap: wrap; box-shadow: 0 1px 3px rgba(15,23,42,.04); }
  header h1 { font-size: 16px; font-weight: 700; margin: 0; letter-spacing: -.01em; }
  .top-links { margin-left: auto; display: flex; gap: 8px; }
  .top-links a { font-size: 13px; font-weight: 600; padding: 4px 12px; border-radius: 999px; border: 1px solid var(--line); text-decoration: none; color: var(--info); background: #eff6ff; }
  nav { display: flex; gap: 6px; flex-wrap: wrap; }
  nav button { font: inherit; font-size: 13px; padding: 4px 12px; border: 1px solid var(--line); background: #fff; border-radius: 999px; cursor: pointer; }
  nav button:hover { background: #f1f5f9; }
  nav button.on { border-color: var(--info); background: #eff6ff; color: var(--info); font-weight: 600; }
  .wrap { padding: 20px; max-width: 1440px; margin: 0 auto; }
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 16px; }
  .kpi { background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 12px 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }
  .kpi b { display: block; font-size: 24px; line-height: 1.2; } .kpi span { font-size: 12.5px; color: var(--mute); }
  .kpi.k-ok b { color: var(--ok); } .kpi.k-bad b { color: var(--bad); } .kpi.k-warn b { color: var(--warn); }
  .card { background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 16px 18px; margin-bottom: 16px; box-shadow: 0 1px 2px rgba(15,23,42,.04); }
  .card h2 { font-size: 15.5px; font-weight: 700; margin: 0 0 10px; }
  table { border-collapse: collapse; width: 100%; }
  th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid #f1f5f9; vertical-align: top; }
  th { color: var(--mute); font-weight: 600; font-size: 12.5px; text-transform: uppercase; letter-spacing: .02em; }
  code { background: #f1f5f9; padding: 2px 6px; border-radius: 5px; font-size: 13px; word-break: break-all; }
  .badge { display: inline-block; padding: 2px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; white-space: nowrap; }
  .passed { background: #dcfce7; color: var(--ok); } .stopped { background: #fee2e2; color: var(--bad); }
  .blocked, .partial { background: #fef3c7; color: var(--warn); } .not-run { background: #f1f5f9; color: var(--mute); }
  .warn { border-left: 4px solid var(--warn); } .bad { border-left: 4px solid var(--bad); }
  .grid { display: grid; grid-template-columns: minmax(0, 1.35fr) 440px; gap: 18px; align-items: start; }
  .grid > .card:first-child { position: sticky; top: 68px; }
  video { width: 100%; aspect-ratio: 16 / 9; border-radius: 10px; background: #0f172a; box-shadow: 0 4px 14px rgba(15,23,42,.10); }
  .meta { color: var(--mute); margin: 4px 0; font-size: 13.5px; }
  ol.steps { margin: 0; padding: 0; list-style: none; }
  ol.steps li { padding: 10px 12px; border-radius: 8px; cursor: pointer; border: 1px solid transparent; margin-bottom: 4px; }
  ol.steps li:hover { background: #f1f5f9; }
  ol.steps li.on { border-color: var(--info); background: #eff6ff; }
  ol.steps li.fail { border-left: 4px solid var(--bad); background: #fef2f2; }
  ol.steps li.skip { opacity: .6; }
  ol.steps b { display: block; } ol.steps .sub { color: var(--mute); font-size: 13px; display: block; margin-top: 2px; }
  .inputs { margin: 6px 0 0; font-size: 13px; } .inputs div { padding-left: 8px; }
  .shot { width: 100%; margin-top: 12px; border: 1px solid var(--line); border-radius: 8px; }
  .none { color: var(--mute); padding: 48px 20px; text-align: center; border: 1px dashed #cbd5e1; border-radius: 10px; }
  pre { white-space: pre-wrap; word-break: break-word; background: #0f172a; color: #e2e8f0; padding: 8px 10px; border-radius: 6px; font-size: 12.5px; max-height: 240px; overflow: auto; }
  a { color: var(--info); }
  @media (max-width: 960px) { .grid { grid-template-columns: 1fr; } .grid > .card:first-child { position: static; } }
</style>
</head>
<body>
<header><h1 id="h"></h1><nav id="nav"></nav><div class="top-links"><a href="guide.html">User Guide</a><a href="../../map.html">Project Map</a></div></header>
<div class="wrap" id="view"></div>
<script>
const R = __DATA__;
const LABEL = { passed: 'passed', stopped: 'stopped', partial: 'incomplete', blocked: 'blocked', 'not-run': 'not run' };
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) { if (k === 'class') e.className = v; else if (k.startsWith('on')) e[k] = v; else e.setAttribute(k, v); }
  for (const k of kids.flat(Infinity)) if (k != null && k !== '') e.append(k instanceof Node ? k : String(k));
  return e;
}
const code = t => el('code', {}, t);
function badge(st) {
  let t = LABEL[st.state] || st.state;
  if (st.state === 'stopped') t += ' at step ' + st.step;
  if (st.state === 'blocked') t += ' by ' + (st.by || []).join(', ');
  return el('span', { class: 'badge ' + st.state }, t);
}
function table(head, rows) {
  return el('table', {}, el('tr', {}, head.map(h => el('th', {}, h))), rows.map(r => el('tr', {}, r.map(c => el('td', {}, c)))));
}
function card(title, cls, ...kids) { return el('div', { class: 'card ' + (cls || '') }, title ? el('h2', {}, title) : '', ...kids); }
function go(k) { location.hash = k; }

function summary() {
  const v = []; const T = R.tours;
  const n = s => T.filter(t => t.status.state === s).length;
  const vids = T.filter(t => t.video).length;
  v.push(el('div', { class: 'kpis' },
    el('div', { class: 'kpi' }, el('b', {}, String(T.length)), el('span', {}, 'Journeys')),
    el('div', { class: 'kpi k-ok' }, el('b', {}, String(n('passed'))), el('span', {}, 'Passed')),
    el('div', { class: 'kpi k-bad' }, el('b', {}, String(n('stopped'))), el('span', {}, 'Stopped')),
    el('div', { class: 'kpi k-warn' }, el('b', {}, String(n('partial') + n('blocked'))), el('span', {}, 'Incomplete / Blocked')),
    el('div', { class: 'kpi' }, el('b', {}, String(vids)), el('span', {}, 'Videos'))));
  v.push(card('Result', '', el('p', {}, `${T.length} journey(s): `, el('b', {}, n('passed') + ' passed'), ', ',
      el('b', {}, n('stopped') + ' stopped'), ', ', n('blocked') + ' blocked, ', n('partial') + ' incomplete, ', n('not-run') + ' not run.'),
    el('p', { class: 'meta' }, [R.generated && 'Made ' + R.generated, R.commit && 'code at ' + R.commit, R.code && 'in ' + R.code].filter(Boolean).join(' · ')),
    table(['#', 'Journey', 'Kind', 'Result', 'Steps', 'Why it stopped / next', 'Video'], T.map((t, i) => [
      String(i + 1), el('a', { href: '#' + t.slug }, t.id + ' · ' + t.title), t.kind + (t.priority ? ' · ' + t.priority : ''),
      badge(t.status), t.status.reached + ' / ' + t.status.total,
      t.failure ? el('span', {}, el('b', {}, t.failure.kind || '?'), ': ', t.failure.seen || '', el('br'), el('span', { class: 'meta' }, t.failure.next || '')) : '',
      t.video ? el('a', { href: t.video }, 'video') : '—']))));
  if (R.gaps.length || R.problems.length)
    v.push(card('Check before trusting the result', 'warn', el('ul', {}, R.gaps.concat(R.problems).map(g => el('li', {}, g)))));
  v.push(card('Before you run (setup)', '',
    el('p', {}, 'Run in this order. Each step must work before the next one; a setup journey makes the data the later journeys need.'),
    el('ol', {},
      R.apps.map(a => el('li', {}, 'Start ', code(a.app), ': ', code(a.start || '?'), a.dir ? [' in ', code(a.dir)] : '', ' → ', a.url || 'URL ?',
        a.login ? [' · login state ', code(a.login)] : '')),
      el('li', {}, R.seed ? ['Load the demo data: ', code(R.seed), ' (writes to the app\\'s local data)'] : 'No seed command (evidence.seed): create the setup data by hand, through the setup journeys below.'),
      T.map(t => el('li', {}, el('a', { href: '#' + t.slug }, t.id + ' · ' + t.title), t.kind === 'setup' ? ' (setup)' : '',
        t.after.length ? ' — after ' + t.after.join(', ') : '', t.persona ? ' — as ' + t.persona : '')))));
  const needs = [];
  T.forEach(t => t.needs.forEach(nd => {
    const f = needs.find(x => x.need === nd.need && x.by === nd.by);
    if (f) f.for.push(t.id); else needs.push({ need: nd.need, kind: nd.kind, by: nd.by, for: [t.id], source: nd.source });
  }));
  if (needs.length) v.push(card('Setup data the journeys need', '',
    table(['Must be true first', 'Kind', 'Made by', 'Needed by', 'Source'], needs.map(x => [x.need, x.kind, x.by || '— (nothing makes it)', x.for.join(', '), x.source]))));
  v.push(card('Run it again', '',
    el('ul', {}, el('li', {}, 'All tours, with video: in a dev tab, ', code('/dev-runner:tour')),
      el('li', {}, 'One journey and what it needs first: ', code('/dev-runner:tour J-01'), ' (', code('--only'), ' for just that one)'),
      el('li', {}, 'Sub-flows (branches) after their main flow: ', code('/dev-runner:tour J-01 --branches'), ', or one branch: ', code('/dev-runner:tour J-01a'), ' (', code('--only'), ': without replaying J-01 first)'),
      el('li', {}, 'By hand: start the apps, load the demo data, then open each journey here and type the values listed under each step, in order.'),
      el('li', {}, 'Stopped tours: ', code('runner.py tour failures'), ' lists each report and the next step.'))));
  return v;
}

function tour(t) {
  const v = [];
  const st = t.status, fls = (t.failures && t.failures.length) ? t.failures : (t.failure ? [t.failure] : []), f = fls[0] || null;
  const par = t.parent ? R.tours.find(x => x.id === t.parent) : null;
  v.push(card(t.id + ' · ' + t.title, '', el('p', {}, badge(st), ' ', st.reached + ' / ' + st.total + ' steps', ' · ', el('a', { href: t.md }, 'checklist')),
    el('p', { class: 'meta' }, [t.persona && 'Who: ' + t.persona, t.goal && 'Goal: ' + t.goal, t.start && 'Start: ' + t.start].filter(Boolean).join(' · ')),
    t.parent ? el('p', {}, el('b', {}, 'Branch of '), par ? el('a', { href: '#' + par.slug }, t.parent) : t.parent,
      ': its steps 1–' + (t.at - 1) + ' first, then at step ' + t.at + ': ' + t.condition) : '',
    t.login.length ? el('p', {}, el('b', {}, 'Log in: '), t.login.map((x, i) => [i ? ' · ' : '', x.field + ' ', code(x.value)])) : '',
    t.data ? el('p', {}, el('b', {}, 'Data: '), t.data) : '',
    t.done ? el('p', {}, el('b', {}, 'Done when: '), t.done) : ''));
  fls.forEach(fx => v.push(card('Stopped at step ' + fx.step + (fx.kind ? ' (' + fx.kind + ')' : ''), 'bad',
    table(['', ''], [['Step', fx.do || ''], ['Expected', fx.expected || ''],
      ['Seen', (fx.seen || '') + (fx.timeout ? ' — timed out waiting for ' + (fx.waiting_for || '?') : '')],
      ['Page', fx.url ? code(fx.url) : ''], ['When', fx.at || ''], ['Next', fx.next || '']]),
    fx.hint ? [el('h2', {}, 'Fix hint (' + (fx.hint.confidence || '?') + ' confidence · ' + (fx.hint.route || '?') + ')'),
      el('p', {}, el('b', {}, 'Cause: '), fx.hint.cause || ''), el('ul', {}, (fx.hint.fix || []).map(x => el('li', {}, x))),
      fx.hint.test ? el('p', {}, el('b', {}, 'Test: '), fx.hint.test) : '',
      (fx.hint.where || []).length ? el('p', {}, 'Where: ', fx.hint.where.map(w => [code(w), ' '])) : '',
      fx.hint.question ? el('p', {}, el('b', {}, 'Question for a person: '), fx.hint.question) : '',
      fx.hint.command ? el('p', {}, code(fx.hint.command)) : ''] : '',
    fx.http.length ? [el('h2', {}, 'Failed requests'), table(['Request', 'Status', 'Request id', 'Sent', 'Answered'], fx.http.map(h => [el('span', {}, h.method + ' ', code(h.url)), String(h.status), h.rid ? code(h.rid) : '', h.req ? el('pre', {}, h.req) : '', el('pre', {}, h.body)]))] : '',
    (fx.where || []).length ? [el('h2', {}, 'Where in the code (text search, not proven)'), el('ul', {}, fx.where.map(w => el('li', {}, code(w))))] : '',
    fx.console.length ? [el('h2', {}, 'Console errors'), el('pre', {}, fx.console.join('\\n'))] : '',
    el('p', {}, el('a', { href: fx.report }, 'Full report (failure.md)'), fx.trace ? [' · trace: ', code('npx playwright show-trace ' + fx.trace)] : ''))));
  if (st.state === 'blocked') v.push(card('Not run', 'warn', el('p', {}, 'It needs ' + st.by.join(', ') + ' first, and that tour stopped.')));
  if (t.needs.length) v.push(card('Must be true first', '', table(['Need', 'Kind', 'Made by', 'Source'], t.needs.map(n => [n.need, n.kind, n.by || '—', n.source]))));
  const left = el('div', { class: 'card' }), right = el('div', { class: 'card' });
  let video = null, curVideo = t.video || '';
  if (t.video) { video = el('video', { src: t.video, controls: '' }); left.append(video); }
  else left.append(el('div', { class: 'none' }, 'No video for this tour. Use the steps and screenshots.'));
  const shot = el('img', { class: 'shot', alt: '' }); shot.hidden = true; left.append(shot);
  right.append(el('h2', {}, 'Steps, with the exact values entered'));
  const ol = el('ol', { class: 'steps' }); right.append(ol);
  const failedSteps = new Set(fls.map(x => x.step));
  const lis = t.steps.map((s, i) => {
    const failed = failedSteps.has(s.n), skipped = f && !failed && s.n > f.step && !s.img;
    const li = el('li', { class: (failed ? 'fail' : '') + (skipped ? ' skip' : '') },
      el('b', {}, (failed ? '✗ ' : s.skipped ? '⊘ ' : s.img ? '✓ ' : '') + s.n + '. ' + s.do),
      s.inputs.length ? el('div', { class: 'inputs' }, 'Enter:', s.inputs.map(x => el('div', {}, x.field + ': ', code(x.value)))) : '',
      s.made ? el('span', { class: 'sub' }, 'Creates: ' + s.made) : '',
      s.skipped ? el('span', { class: 'sub' }, 'Did nothing: the data was already there (' + s.skipped + ')') : '',
      s.note ? el('span', { class: 'sub' }, 'Note: ' + s.note) : '',
      el('span', { class: 'sub' }, 'Sees: ' + s.expect + ' · ' + s.screen));
    li.onclick = () => {
      pick(i);
      if (video && s.t != null) {
        if (s.video && curVideo !== s.video) {
          curVideo = s.video;
          video.src = s.video;
          video.addEventListener('loadedmetadata', () => { video.currentTime = s.t; video.play(); }, { once: true });
          video.load();
        } else {
          video.currentTime = s.t; video.play();
        }
      }
    };
    ol.append(li); return li;
  });
  function pick(i) { lis.forEach((li, k) => li.classList.toggle('on', k === i)); const s = t.steps[i]; shot.hidden = !s.img; if (s.img) shot.src = s.img; }
  if (video) video.ontimeupdate = () => {
    let cur = -1;
    t.steps.forEach((s, i) => { if (s.t != null && (!s.video || s.video === curVideo) && video.currentTime >= s.t) cur = i; });
    if (cur >= 0 && !lis[cur].classList.contains('on')) pick(cur);
  };
  if (t.steps.length) pick(f ? Math.max(0, t.steps.findIndex(s => s.n === f.step)) : 0);
  v.push(el('div', { class: 'grid' }, left, right));
  if (t.branches.length) v.push(card('Branches (sub-flows)', '', el('ul', {}, t.branches.map(b => {
    const bt = R.tours.find(x => x.id === b.id);
    return el('li', {}, bt ? [el('a', { href: '#' + bt.slug }, b.id), ' ', badge(bt.status), ' '] : [b.id, ' (not filmed) '], el('b', {}, b.name + ': '), b.text);
  })), el('p', { class: 'meta' }, 'Film them once this journey passes: ', code('/dev-runner:tour ' + t.id + ' --branches'), '; one alone: ', code('/dev-runner:tour ' + (t.branches[0] || {}).id + ' --only'))));
  return v;
}

function render() {
  const k = decodeURIComponent(location.hash.slice(1));
  const t = R.tours.find(x => x.slug === k);
  document.getElementById('h').textContent = R.title;
  const nav = document.getElementById('nav'); nav.innerHTML = '';
  nav.append(el('button', { class: t ? '' : 'on', onclick: () => go('') }, 'Summary'));
  R.tours.forEach(x => nav.append(el('button', { class: x === t ? 'on' : '', onclick: () => go(x.slug), title: x.title },
    (x.status.state === 'passed' ? '✓ ' : x.status.state === 'stopped' ? '✗ ' : '') + x.id)));
  const view = document.getElementById('view'); view.innerHTML = '';
  view.append(...(t ? tour(t) : summary()));
  window.scrollTo(0, 0);
}
window.onhashchange = render; render();
</script>
</body>
</html>
"""
