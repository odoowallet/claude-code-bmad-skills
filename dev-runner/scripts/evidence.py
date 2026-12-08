#!/usr/bin/env python3
"""dev-runner — UI evidence helpers (imported by runner.py; reads files only, runs nothing).

detect_apps(root)        find each front-end app and how to run it: start command, URL / port,
                         login state, viewports, test tool — from playwright / cypress / vite
                         config, package.json scripts, pixi tasks, .env PORT and .auth files
parse_ui(text)           the story's `UI affected` line → [{app, route, states, ref}]
shots(...)               the screenshot list for a batch: story × screen × state × viewport ×
                         before / after (+ the reference screen once)
index_md(...)            evidence/index.md from the PNGs that exist
tour_md / tours_html     evidence/tours/<slug>.md (checklist per step) and tours/index.html (each
                         tour's video with a clickable step list, when a video was recorded)
"""
import glob
import html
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
        needs = []
        nm = re.search(r"\*\*Needs:?\*\*:?\s*\n(.*?)(?=^\s*\|\s*#\s*\||^##\s|^\s*-\s*\*\*|\Z)", body, re.S | re.M)
        for r in re.finditer(r"^\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|", nm.group(1) if nm else "", re.M):
            c = [x.strip() for x in r.groups()]
            if c[0].lower() != "need" and not set(c[0]) <= set("-: "):
                needs.append({"need": c[0], "kind": c[1].lower(), "by": c[2], "source": c[3]})
        out.append({"id": jid, "title": title, "slug": slug(field("Slug") or title), "persona": field("Persona"),
                    "kind": (field("Kind") or "main").split()[0].lower(), "needs": needs,
                    "goal": field("Goal"), "priority": (field("Priority") or "important").split()[0].lower(),
                    "start": field("Start"), "data": field("Data"), "done": field("Done when"), "steps": steps,
                    "branches": [{"id": b[0], "name": b[1].strip(), "text": b[2].strip()}
                                 for b in re.findall(r"\*\*(J-\d+[a-z])\s*·\s*([^:*]+):\*\*\s*(.+)", body)]})
    return out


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


def tour_video(ev_dir, slug_):
    """The recorded video of a tour, relative to evidence/tours/ (mp4 preferred), or ''."""
    for ext in ("mp4", "webm"):
        if os.path.isfile(os.path.join(ev_dir, "tours", slug_, "tour." + ext)):
            return f"{slug_}/tour.{ext}"
    return ""


def tour_times(ev_dir, slug_):
    """tours/<slug>/steps.json written by the tour test: [{"n": 1, "t": 0.0}, …] (seconds into the video)."""
    try:
        data = json.load(open(os.path.join(ev_dir, "tours", slug_, "steps.json"), encoding="utf-8"))
        return {int(x["n"]): float(x["t"]) for x in data if "n" in x and "t" in x}
    except (OSError, ValueError, TypeError, KeyError):
        return {}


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
    app_names = []
    for s in j["steps"]:
        a = s["screen"].rpartition(":")[0] if ":/" in s["screen"] else ""
        if a not in app_names:
            app_names.append(a)
    lines = [f"# Tour: {j['title']}", "",
             f"**Who:** {j['persona'] or '—'} · **Goal:** {j['goal'] or '—'}", ""] + video_lines(ev_dir, j) + [
             "## Before you start", ""]
    for name in app_names:
        a = next((x for x in apps if x["app"] == name), apps[0] if len(apps) == 1 else None)
        if a:
            lines.append(f"- Start `{a['app'] or 'the app'}`: `{a['start'] or '?'}` (in `{a['dir']}`) → {a['url'] or 'URL ?'}")
    needs = j.get("needs") or []
    lines += [f"- Demo data: `{seed}`" if seed else "- Demo data: no seed command (`evidence.seed`) — create the records below by hand",
              f"- Log in as: {j['persona'] or '—'}", f"- Data used: {j['data'] or '—'}", ""]
    if needs:
        lines += ["Must be true first (and what makes it):", ""] + [
            f"- [ ] {n['need']} — {n['by'] or '?'}" for n in needs] + [""]
    lines += ["## Steps", ""]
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


# ---------------------------------------------------------------- tour failures → a report to fix from
SECRET = re.compile(r"(?i)(password|passwd|pin|otp|token|secret|authorization|cookie|api[_-]?key)(\"?\s*[:=]\s*)(\"[^\"]*\"|\S+)")


def redact(s):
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


def server_log_lines(root, globs, f, limit=50):
    """Lines of the app's own log that mention the failure: its error codes, the failed request
    paths, or an error / panic / traceback. Only the last 4000 lines of each file are read."""
    import glob as _g
    keys = set(error_tokens(f))
    for h in f.get("http") or []:
        path = re.sub(r"^https?://[^/]+", "", h.get("url") or "").split("?")[0]
        if len(path) > 3:
            keys.add(path)
    out = []
    for pat in [g.strip() for g in (globs or "").split(",") if g.strip()]:
        for fn in sorted(_g.glob(os.path.join(root, pat)))[-3:]:
            try:
                lines = open(fn, encoding="utf-8", errors="ignore").read().splitlines()[-4000:]
            except OSError:
                continue
            for ln in lines:
                if any(k in ln for k in keys) or re.search(r"(?i)\b(panic|traceback|fatal|error)\b", ln):
                    out.append(f"{os.path.relpath(fn, root)}: {redact(ln)[:300]}")
    return out[-limit:]


def classify(f, hits):
    """→ (kind, next step). kind: needs | app-bug | check | journey."""
    http = f.get("http") or []
    if hits:
        n = hits[0][0]
        return "needs", (f"a need is probably not met: \"{n['need']}\", made by {n['by'] or '?'}. Make it true "
                         "(film that setup journey first, or run the seed), then film this tour again.")
    if any((h.get("status") or 0) >= 500 or h.get("status") == 0 for h in http) or \
            any(c.startswith("pageerror") for c in f.get("console") or []):
        return "app-bug", "an app error (5xx, network failure or uncaught page error): `/dev-runner:fix` with this report."
    if http:
        return "check", ("a request was refused (4xx) by a guard no Need names: either the journey misses a Need "
                         "(planning tab: bmad:journeys Update) or the app refuses wrongly (`/dev-runner:fix`).")
    return "journey", ("no request failed: the screen does not show what the journey expects. The app changed "
                       "(planning tab: bmad:journeys Update) or the screen is broken (`/dev-runner:fix`).")


def failure_md(root, ev_dir, j, server_log):
    """evidence/tours/<slug>/failure.md from failure.json (written by the evidence agent), or None."""
    fp = os.path.join(ev_dir, "tours", j["slug"], "failure.json")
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
             f"- **When:** {f.get('at', '?')} · **Page:** `{f.get('url', '?')}`",
             f"- **Step:** {redact(f.get('do', ''))}",
             f"- **Expected:** {redact(f.get('expected', ''))}",
             f"- **Seen:** {redact(f.get('seen', ''))}"
             + (f" (timed out waiting for {redact(f.get('waiting_for', ''))})" if f.get("timeout") else ""), ""]
    if f.get("screenshot"):
        lines += [f"![step {step}]({os.path.relpath(os.path.join(ev_dir, f['screenshot']), os.path.dirname(fp))})", ""]
    if hits:
        lines += ["## Needs the error points to", ""]
        for n, src, found in hits:
            lines.append(f"- {n['need']} — made by **{n['by'] or '?'}** (`{', '.join(found)}` is checked in `{src}`)")
        lines.append("")
    if f.get("http"):
        lines += ["## Failed requests", "", "| Method | URL | Status | Body (start) |", "|---|---|---|---|"]
        for h in f["http"][-20:]:
            body = redact(h.get("body", "")).replace("|", "\\|").replace("\n", " ")[:200]
            lines.append(f"| {h.get('method', '')} | `{h.get('url', '')}` | {h.get('status', '')} | {body} |")
        lines.append("")
    if f.get("console"):
        lines += ["## Console errors", "", "```"] + [redact(c)[:300] for c in f["console"][-20:]] + ["```", ""]
    logs = server_log_lines(root, server_log, f)
    lines += ["## Server log (matching lines)", ""] + (["```"] + logs + ["```"] if logs else [
        "_none: set `evidence.server_log` in config.yaml (a path or glob of the app's log file) to include it._"]) + [""]
    if f.get("trace"):
        lines += [f"Trace: `npx playwright show-trace {os.path.join(os.path.relpath(ev_dir, root), f['trace'])}`", ""]
    out = os.path.join(os.path.dirname(fp), "failure.md")
    open(out, "w", encoding="utf-8").write("\n".join(lines))
    return {"file": out, "kind": kind, "step": step, "next": nxt}


def ticks(path):
    try:
        t = open(path, encoding="utf-8").read()
    except OSError:
        return 0, 0
    return len(re.findall(r"^\s*- \[[xX]\]", t, re.M)), len(re.findall(r"^\s*- \[[ xX]\]", t, re.M))


def tours_html(ev_dir, journeys, title="Tours"):
    """evidence/tours/index.html: per tour its video (if any) with the steps beside it; click a step to
    jump the video there; the step's screenshot shows under it. Opens from disk, no server, no CDN."""
    tours = []
    for j in journeys:
        times = tour_times(ev_dir, j["slug"])
        steps = []
        for s in j["steps"]:
            img = f"{j['slug']}/{s['n']:02d}.png"
            steps.append({"n": s["n"], "do": s["do"], "expect": s["expect"], "screen": s["screen"],
                          "t": times.get(s["n"]), "img": img if os.path.isfile(os.path.join(ev_dir, "tours", img)) else ""})
        tours.append({"slug": j["slug"], "title": j["title"], "persona": j.get("persona", ""), "goal": j.get("goal", ""),
                      "data": j.get("data", ""), "video": tour_video(ev_dir, j["slug"]), "steps": steps,
                      "md": f"{j['slug']}.md"})
    data = json.dumps(tours, ensure_ascii=False).replace("</", "<\\/")
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>%(title)s</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body { margin: 0; font: 14px/1.5 system-ui, sans-serif; color: #1d2733; background: #f6f7f9; }
  header { padding: 10px 16px; background: #fff; border-bottom: 1px solid #d8dde3; display: flex; gap: 12px; align-items: center; }
  header h1 { font-size: 16px; margin: 0; }
  select { font: inherit; padding: 3px 8px; }
  main { display: grid; grid-template-columns: minmax(0, 1fr) 380px; gap: 16px; padding: 16px; }
  .card { background: #fff; border: 1px solid #d8dde3; border-radius: 8px; padding: 12px 14px; }
  video { width: 100%%; border-radius: 6px; background: #000; }
  .meta { color: #5b6672; margin: 8px 0 0; }
  ol { margin: 0; padding: 0; list-style: none; }
  li { padding: 8px 10px; border-radius: 6px; cursor: pointer; border: 1px solid transparent; }
  li:hover { background: #f0f3f6; }
  li.on { border-color: #2f6fde; background: #eef4ff; }
  li b { display: block; }
  li span { color: #5b6672; font-size: 13px; }
  .shot { width: 100%%; margin-top: 12px; border: 1px solid #d8dde3; border-radius: 6px; }
  .none { color: #5b6672; padding: 40px; text-align: center; border: 1px dashed #c4cbd3; border-radius: 6px; }
</style>
</head>
<body>
<header><h1>%(title)s</h1><select id="pick"></select><a id="md">checklist</a></header>
<main>
  <section class="card"><div id="player"></div><p class="meta" id="meta"></p><img id="shot" class="shot" alt="" hidden></section>
  <aside class="card"><ol id="steps"></ol></aside>
</main>
<script>
const TOURS = %(data)s;
const pick = document.getElementById('pick');
TOURS.forEach((t, i) => { const o = document.createElement('option'); o.value = i; o.textContent = t.title; pick.appendChild(o); });
let video = null;
function el(tag, text) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; return e; }
function select(t, i) {
  const s = t.steps[i];
  document.querySelectorAll('#steps li').forEach((li, k) => li.classList.toggle('on', k === i));
  const shot = document.getElementById('shot');
  shot.hidden = !s.img; if (s.img) shot.src = s.img;
}
function show(k) {
  const t = TOURS[k];
  const p = document.getElementById('player'); p.innerHTML = '';
  if (t.video) { video = el('video'); video.src = t.video; video.controls = true; p.appendChild(video); }
  else { video = null; p.appendChild(el('div', 'No video recorded for this tour. Use the steps and screenshots.')).className = 'none'; }
  document.getElementById('meta').textContent = [t.persona && 'Who: ' + t.persona, t.goal && 'Goal: ' + t.goal, t.data && 'Data: ' + t.data].filter(Boolean).join(' · ');
  document.getElementById('md').href = t.md;
  const ol = document.getElementById('steps'); ol.innerHTML = '';
  t.steps.forEach((s, i) => {
    const li = el('li'); li.appendChild(el('b', s.n + '. ' + s.do)); li.appendChild(el('span', 'Sees: ' + s.expect + ' · ' + s.screen));
    li.onclick = () => { select(t, i); if (video && s.t != null) { video.currentTime = s.t; video.play(); } };
    ol.appendChild(li);
  });
  if (video) video.ontimeupdate = () => {
    let cur = -1; t.steps.forEach((s, i) => { if (s.t != null && video.currentTime >= s.t) cur = i; });
    if (cur >= 0 && !document.querySelectorAll('#steps li')[cur].classList.contains('on')) select(t, cur);
  };
  if (t.steps.length) select(t, 0);
  location.hash = t.slug;
}
pick.onchange = () => show(+pick.value);
const start = Math.max(0, TOURS.findIndex(t => t.slug === location.hash.slice(1)));
pick.value = start; if (TOURS.length) show(start);
</script>
</body>
</html>
""" % {"title": html.escape(title), "data": data}
