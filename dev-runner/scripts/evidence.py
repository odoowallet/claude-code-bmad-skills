#!/usr/bin/env python3
"""dev-runner — UI evidence helpers (imported by runner.py; reads files only, runs nothing).

detect_apps(root)        find each front-end app and how to run it: start command, URL / port,
                         login state, viewports, test tool — from playwright / cypress / vite
                         config, package.json scripts, pixi tasks, .env PORT and .auth files
parse_ui(text)           the story's `UI affected` line → [{app, route, states, ref}]
shots(...)               the screenshot list for a batch: story × screen × state × viewport ×
                         before / after (+ the reference screen once)
index_md(...)            evidence/index.md from the PNGs that exist
"""
import glob
import json
import os
import re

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

        def field(name):
            m = re.search(r"^\s*-\s*\*\*" + name + r":\*\*\s*(.+)$", body, re.M)
            return re.sub(r"<!--.*?-->", "", m.group(1)).strip() if m else ""
        steps = [{"n": int(r.group(1)), "do": r.group(2).strip(), "expect": r.group(3).strip(),
                  "screen": r.group(4).strip().strip("`")}
                 for r in re.finditer(r"^\|\s*(\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|", body, re.M)]
        out.append({"id": jid, "title": title, "slug": slug(field("Slug") or title), "persona": field("Persona"),
                    "goal": field("Goal"), "priority": (field("Priority") or "important").split()[0].lower(),
                    "start": field("Start"), "data": field("Data"), "done": field("Done when"), "steps": steps,
                    "branches": [{"id": b[0], "name": b[1].strip(), "text": b[2].strip()}
                                 for b in re.findall(r"\*\*(J-\d+[a-z])\s*·\s*([^:*]+):\*\*\s*(.+)", body)]})
    return out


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


def tour_md(ev_dir, j, apps, seed):
    """evidence/tours/<slug>.md — the guided tour a person follows by hand (checkbox per step)."""
    app_names = []
    for s in j["steps"]:
        a = s["screen"].rpartition(":")[0] if ":/" in s["screen"] else ""
        if a not in app_names:
            app_names.append(a)
    lines = [f"# Tour: {j['title']}", "",
             f"**Who:** {j['persona'] or '—'} · **Goal:** {j['goal'] or '—'}", "",
             "## Before you start", ""]
    for name in app_names:
        a = next((x for x in apps if x["app"] == name), apps[0] if len(apps) == 1 else None)
        if a:
            lines.append(f"- Start `{a['app'] or 'the app'}`: `{a['start'] or '?'}` (in `{a['dir']}`) → {a['url'] or 'URL ?'}")
    lines += [f"- Demo data: `{seed}`" if seed else "- Demo data: no seed command (`evidence.seed`) — create the records below by hand",
              f"- Log in as: {j['persona'] or '—'}", f"- Data used: {j['data'] or '—'}", "", "## Steps", ""]
    for s in j["steps"]:
        img = f"tours/{j['slug']}/{s['n']:02d}.png"
        lines += [f"### {s['n']}. {s['do']}", "", f"- [ ] I see: {s['expect']}", f"- Screen: `{s['screen']}`",
                  f"![step {s['n']}]({j['slug']}/{s['n']:02d}.png)" if os.path.isfile(os.path.join(ev_dir, img)) else "- _(no screenshot)_", ""]
    if j["branches"]:
        lines += ["## Also try", ""] + [f"- [ ] **{b['name']}**: {b['text']}" for b in j["branches"]] + [""]
    lines += ["## Done when", "", f"- [ ] {j['done'] or '—'}", "",
              "## What surprised you", "",
              "Tell Claude in the dev tab: it records each note (`runner.py walkthrough note …`). A bug against",
              "a story's acceptance criteria gets a fix; a question about what the app should do goes back to",
              "planning.", ""]
    return "\n".join(lines)


def ticks(path):
    try:
        t = open(path, encoding="utf-8").read()
    except OSError:
        return 0, 0
    return len(re.findall(r"^\s*- \[[xX]\]", t, re.M)), len(re.findall(r"^\s*- \[[ xX]\]", t, re.M))
