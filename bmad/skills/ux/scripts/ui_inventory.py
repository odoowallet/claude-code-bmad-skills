#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — UI inventory for bmad:ux Adopt (read-only).

Reads an existing frontend and lists what the UI is ACTUALLY made of, so new UX work
inherits it instead of inventing a new look.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" ui_inventory.py [--app DIR …] [--json FILE]
      --app   frontend folder(s); default: every folder (root or one level down) whose
              package.json uses react / next / vue / nuxt / svelte / angular
      --json  also write the raw inventory to FILE (must be inside the output folder)

Per app it reports, each fact with its source (file:line or counts):
  stack        framework, Tailwind (v3 config or v4 @theme), CSS Modules, UI libraries
  tokens       CSS custom properties and Tailwind v4 @theme values (color, font, radius,
               spacing, shadow, other)
  usage        most-used Tailwind utilities per family (bg, text colour, text size, border,
               rounded, spacing, font, shadow) = the de-facto palette and scale
  drift        hard-coded colours (hex / rgb / arbitrary [#..] classes) and how many distinct
  components   files under components/ with props and how often each is used
  patterns     tables, forms, modals / dialogs, drawers, pagination, tabs, toasts,
               empty / loading / error states — with example files
  routes       Next app / pages router (or src/routes, src/pages for other stacks)
  screenshots  existing images (Playwright shots, test-results) to look at
It reads files only: no build, no install, no browser.
"""
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
SKIP = {"node_modules", ".next", ".nuxt", ".svelte-kit", "dist", "build", "out", "coverage", ".git",
        ".turbo", ".vercel", ".cache", "storybook-static", ".pixi", ".venv", "vendor"}
NON_UI = {"e2e", "e2e-prod", "tests", "test", "__tests__", "__mocks__", "scripts", "cypress", "playwright",
          "fixtures", "mocks", "stories", ".storybook"}
SHOT_DIRS = ("e2e-shots", "screenshots", "test-results", "playwright-report", "__screenshots__", "snapshots")
CODE_EXT = (".tsx", ".jsx", ".ts", ".js", ".vue", ".svelte", ".html", ".astro")
STYLE_EXT = (".css", ".scss", ".sass", ".less", ".pcss")
FRAMEWORKS = ["next", "react", "nuxt", "vue", "@sveltejs/kit", "svelte", "@angular/core", "astro", "solid-js"]
UI_LIBS = ["@mui/material", "antd", "@chakra-ui/react", "@mantine/core", "@radix-ui/react-dialog", "@headlessui/react",
           "react-bootstrap", "bootstrap", "vuetify", "element-plus", "primevue", "primereact", "@shadcn/ui",
           "lucide-react", "@heroicons/react", "react-icons", "framer-motion", "@tanstack/react-table",
           "react-hook-form", "zod", "recharts", "chart.js", "daisyui", "flowbite"]


def cfg_out():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        if m and "{{" not in m.group(1):
            return os.path.join(ROOT, m.group(1).rstrip("/"))
    return os.path.join(ROOT, "bmad-output")


def read(p, limit=800_000):
    try:
        if os.path.getsize(p) > limit:
            return ""
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def rel(p):
    return os.path.relpath(p, ROOT)


def walk(top, exts):
    for d, dirs, files in os.walk(top):
        dirs[:] = [x for x in dirs if x not in SKIP and x not in SHOT_DIRS and not x.startswith(".")]
        for f in files:
            if f.endswith(exts) and not f.endswith((".d.ts", ".min.js", ".min.css", ".map")):
                yield os.path.join(d, f)


def detect_apps():
    apps = []
    for pj in [os.path.join(ROOT, "package.json")] + sorted(glob.glob(os.path.join(ROOT, "*", "package.json"))):
        t = read(pj)
        if t and re.search(r'"(react|next|vue|nuxt|svelte|@sveltejs/kit|@angular/core|astro|solid-js)"\s*:', t):
            apps.append(os.path.dirname(pj))
    return apps


def deps(app):
    try:
        d = json.load(open(os.path.join(app, "package.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for k in ("dependencies", "devDependencies"):
        out.update(d.get(k) or {})
    return out


def token_family(name, value):
    n = name.lower()
    v = value.lower()
    if re.search(r"colou?r|bg|background|foreground|border|ring|accent|primary|secondary|muted|destructive|success|warning|danger|info|surface|brand", n) \
            or re.match(r"^(#|rgb|hsl|oklch|lab\(|color\()", v):
        return "color"
    if re.search(r"font|text|leading|tracking|line-height", n):
        return "font"
    if "radius" in n or "rounded" in n:
        return "radius"
    if re.search(r"shadow|elevation", n):
        return "shadow"
    if re.search(r"space|spacing|gap|size|width|height|breakpoint|container", n):
        return "spacing"
    return "other"


CLASS_ATTR = re.compile(r"""(?:className|class)\s*=\s*(?:\{\s*)?(?:`([^`]*)`|"([^"]*)"|'([^']*)')""")
CLS_FN = re.compile(r"""(?:clsx|cn|cva|classNames|twMerge)\(([^)]*)\)""")
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
RGB = re.compile(r"\b(?:rgba?|hsla?)\([^)]*\)")
FAMILIES = [
    ("bg colour", re.compile(r"^bg-(?!clip|opacity|cover|contain|center|fixed|no-repeat|gradient)([a-z]+(?:-\d{2,3})?|\[.+\])(?:/\d+)?$")),
    ("text colour", re.compile(r"^text-((?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|white|black|primary|secondary|muted|accent|destructive|foreground|background)[a-z0-9-]*|\[#.+\])(?:/\d+)?$")),
    ("text size", re.compile(r"^text-(xs|sm|base|lg|xl|[2-9]xl|\[\d.+\])$")),
    ("border", re.compile(r"^border(-[a-z]+-\d{2,3}|-\[.+\]|-[a-z]+)?$")),
    ("rounded", re.compile(r"^rounded(-[a-z]{1,4})?(-(none|sm|md|lg|xl|2xl|3xl|full|\[.+\]))?$")),
    ("spacing", re.compile(r"^-?(p|px|py|pt|pb|pl|pr|m|mx|my|mt|mb|ml|mr|gap|gap-x|gap-y|space-x|space-y)-(\d+(\.5)?|px|\[.+\])$")),
    ("font", re.compile(r"^font-(thin|light|normal|medium|semibold|bold|extrabold|black|sans|serif|mono)$")),
    ("shadow", re.compile(r"^shadow(-[a-z0-9]+)?$")),
]
PATTERNS = {
    "table": re.compile(r"<table\b|<Table\b|DataTable|useReactTable"),
    "form": re.compile(r"<form\b|<Form\b|useForm\("),
    "modal / dialog": re.compile(r"<dialog\b|<Modal\b|<Dialog\b|role=\"dialog\""),
    "drawer / sheet": re.compile(r"<Drawer\b|<Sheet\b"),
    "pagination": re.compile(r"Pagination|PageNumbers|page=\{|usePagination"),
    "tabs": re.compile(r"<Tabs?\b|role=\"tab\""),
    "toast / notice": re.compile(r"toast\(|<Toast|<Alert\b|role=\"alert\""),
    "empty state": re.compile(r"Empty[A-Z]\w*|<Empty\b|no (results|data|items)", re.I),
    "loading state": re.compile(r"Skeleton|Spinner|isLoading|loading\.tsx|aria-busy"),
    "error state": re.compile(r"ErrorState|error\.tsx|<ErrorBoundary|isError"),
    "combobox / select": re.compile(r"Combobox|<select\b|<Select\b"),
}


def scan_app(app):
    d = deps(app)
    res = {"app": rel(app) or ".", "stack": {}, "tokens": [], "usage": {}, "drift": {}, "components": [],
           "patterns": {}, "routes": [], "screenshots": []}
    fw = [f"{k} {d[k]}" for k in FRAMEWORKS if k in d]
    tw = d.get("tailwindcss", "")
    styles = list(walk(app, STYLE_EXT))
    modules = [s for s in styles if ".module." in s]
    res["stack"] = {
        "framework": fw,
        "tailwind": (f"tailwindcss {tw}" + (" (v4: theme in CSS @theme)" if re.match(r"\^?~?4", tw) else
                                            " (v3: tailwind.config)" if tw else "")) if tw else "none",
        "tailwind_config": [rel(p) for p in glob.glob(os.path.join(app, "tailwind.config.*"))],
        "css_files": len(styles),
        "css_modules": len(modules),
        "ui_libraries": [f"{k} {d[k]}" for k in UI_LIBS if k in d],
    }
    # tokens: CSS custom properties (+ @theme blocks for Tailwind v4)
    for s in styles:
        t = read(s)
        theme_spans = [(m.start(), m.end()) for m in re.finditer(r"@theme[^{]*\{[^}]*\}", t, re.S)]
        for m in re.finditer(r"(--[\w-]+)\s*:\s*([^;}{]+);", t):
            line = t.count("\n", 0, m.start()) + 1
            in_theme = any(a <= m.start() <= b for a, b in theme_spans)
            res["tokens"].append({"name": m.group(1), "value": m.group(2).strip()[:80], "family": token_family(m.group(1), m.group(2)),
                                  "source": f"{rel(s)}:{line}", "theme": in_theme})
    # tailwind config tokens (v3), roughly
    for c in res["stack"]["tailwind_config"]:
        t = read(os.path.join(ROOT, c))
        for m in re.finditer(r"['\"]?([\w-]+)['\"]?\s*:\s*['\"](#[0-9a-fA-F]{3,8}|rgb[^'\"]+|hsl[^'\"]+)['\"]", t):
            res["tokens"].append({"name": m.group(1), "value": m.group(2), "family": "color",
                                  "source": f"{c}:{t.count(chr(10), 0, m.start()) + 1}", "theme": "config"})
    # usage, drift, patterns, components
    fam = {name: Counter() for name, _ in FAMILIES}
    hexes, arb, files_with_hex = Counter(), 0, Counter()
    pat_files = defaultdict(list)
    code = [f for f in walk(app, CODE_EXT)
            if not (set(os.path.relpath(f, app).split(os.sep)[:-1]) & NON_UI)
            and not re.search(r"\.(test|spec|stories|e2e)\.[a-z]+$", f)]
    texts = {}
    for f in code:
        t = read(f)
        texts[f] = t
        chunks = [a or b or c for a, b, c in CLASS_ATTR.findall(t)] + CLS_FN.findall(t)
        for ch in chunks:
            for tok in re.split(r"[\s'\",`{}]+", ch):
                tok = tok.split(":")[-1]
                if not tok:
                    continue
                if "[#" in tok:
                    arb += 1
                for name, rx in FAMILIES:
                    if rx.match(tok):
                        fam[name][tok] += 1
                        break
        for k, rx in PATTERNS.items():
            if rx.search(t) and len(pat_files[k]) < 400:
                pat_files[k].append(rel(f))
    for s in styles:
        t = read(s)
        body = re.sub(r"(--[\w-]+)\s*:[^;]+;", "", t)  # definitions are tokens, not drift
        for h in HEX.findall(body) + RGB.findall(body):
            hexes[h.lower()] += 1
            files_with_hex[rel(s)] += 1
    for f, t in texts.items():
        for h in re.findall(r"\[(#[0-9a-fA-F]{3,8})\]", t):
            hexes[h.lower()] += 1
            files_with_hex[rel(f)] += 1
    res["usage"] = {k: v.most_common(12) for k, v in fam.items() if v}
    res["drift"] = {"distinct_hard_coded_colours": len(hexes), "top": hexes.most_common(15),
                    "arbitrary_colour_classes": arb, "files": files_with_hex.most_common(10)}
    res["patterns"] = {k: {"files": len(v), "examples": v[:4]} for k, v in pat_files.items() if v}
    comp_files = [f for f in code if re.search(r"(^|/)components?/", rel(f)) and f.endswith((".tsx", ".jsx", ".vue", ".svelte"))
                  and not re.search(r"\.(test|spec|stories)\.", f)]
    all_text = "\n".join(texts.values())
    for f in comp_files:
        name = os.path.splitext(os.path.basename(f))[0]
        if name.lower() in ("index", "types", "utils"):
            name = os.path.basename(os.path.dirname(f))
        if not re.match(r"^[A-Z]", name):
            continue
        uses = len(re.findall(r"<" + re.escape(name) + r"[\s/>.]", all_text))
        t = texts.get(f, "")
        props = []
        m = re.search(r"(?:interface|type)\s+" + re.escape(name) + r"Props\s*=?\s*\{([^}]*)\}", t, re.S) \
            or re.search(r"(?:interface|type)\s+\w*Props\s*=?\s*\{([^}]*)\}", t, re.S)
        if m:
            props = re.findall(r"(?:^|[;,{\n])\s*(?:readonly\s+)?(\w+)\??\s*:", m.group(1))
        else:
            m = re.search(r"function\s+" + re.escape(name) + r"\s*\(\s*\{([^}]*)\}", t) or \
                re.search(r"const\s+" + re.escape(name) + r"\s*=\s*\(\s*\{([^}]*)\}", t)
            if m:
                props = [p.split("=")[0].split(":")[0].strip() for p in m.group(1).split(",") if p.strip()]
        res["components"].append({"name": name, "file": rel(f), "uses": uses, "props": props[:12]})
    res["components"].sort(key=lambda c: -c["uses"])
    # routes
    for base in ("src/app", "app"):
        top = os.path.join(app, base)
        for p in glob.glob(os.path.join(top, "**", "page.*"), recursive=True):
            if "node_modules" in p:
                continue
            r = os.path.relpath(os.path.dirname(p), top).replace(os.sep, "/")
            r = "/" + "/".join(x for x in r.split("/") if x != "." and not (x.startswith("(") and x.endswith(")")))
            res["routes"].append(r.replace("//", "/") or "/")
    for base in ("src/pages", "pages", "src/routes"):
        top = os.path.join(app, base)
        if os.path.isdir(top) and not res["routes"]:
            for p in walk(top, (".tsx", ".jsx", ".vue", ".svelte", ".astro")):
                r = "/" + os.path.relpath(p, top).rsplit(".", 1)[0].replace(os.sep, "/")
                res["routes"].append(re.sub(r"/(index|\+page)$", "", r) or "/")
    res["routes"] = sorted(set(res["routes"]))
    # screenshots
    shots = []
    for sd in SHOT_DIRS:
        for p in glob.glob(os.path.join(app, sd, "**", "*.png"), recursive=True) + glob.glob(os.path.join(app, sd, "**", "*.jpg"), recursive=True):
            try:
                shots.append((os.path.getmtime(p), rel(p)))
            except OSError:
                pass
    res["screenshots_total"] = len(shots)
    res["screenshots"] = [p for _, p in sorted(shots, reverse=True)[:30]]
    return res


def show(r):
    print(f"\n## App `{r['app']}`")
    s = r["stack"]
    print(f"- Framework: {', '.join(s['framework']) or '?'}")
    print(f"- Tailwind: {s['tailwind']}" + (f" — config {', '.join(s['tailwind_config'])}" if s["tailwind_config"] else ""))
    print(f"- Styles: {s['css_files']} CSS file(s), {s['css_modules']} CSS Module(s)")
    print(f"- UI libraries: {', '.join(s['ui_libraries']) or 'none (own components)'}")
    print("\n### Tokens (CSS custom properties / theme)")
    byfam = defaultdict(list)
    for t in r["tokens"]:
        byfam[t["family"]].append(t)
    if not r["tokens"]:
        print("- none defined — the palette lives in utility classes / hard-coded values (see usage and drift)")
    for f in ("color", "font", "radius", "spacing", "shadow", "other"):
        if byfam[f]:
            print(f"- **{f}** ({len(byfam[f])}): " + "; ".join(f"`{t['name']}: {t['value']}` ({t['source']}{', tailwind.config' if t['theme'] == 'config' else ', @theme' if t['theme'] else ''})" for t in byfam[f][:14]))
    print("\n### De-facto scale (most-used utilities)")
    for k, v in r["usage"].items():
        print(f"- **{k}:** " + ", ".join(f"`{a}`×{b}" for a, b in v))
    d = r["drift"]
    print("\n### Drift (observations only — no cleanup is planned from this)")
    print(f"- {d['distinct_hard_coded_colours']} distinct hard-coded colour value(s); {d['arbitrary_colour_classes']} arbitrary colour class(es)")
    if d["top"]:
        print("- most used: " + ", ".join(f"`{a}`×{b}" for a, b in d["top"]))
    if d["files"]:
        print("- in: " + ", ".join(f"{a} ({b})" for a, b in d["files"]))
    print(f"\n### Components ({len(r['components'])}) — most used first")
    for c in r["components"][:40]:
        print(f"- `<{c['name']}>` {c['file']} — used {c['uses']}×" + (f" — props: {', '.join(c['props'])}" if c["props"] else ""))
    print("\n### Patterns found")
    for k, v in r["patterns"].items():
        print(f"- **{k}:** {v['files']} file(s), e.g. {', '.join(v['examples'])}")
    print(f"\n### Routes ({len(r['routes'])})")
    print(", ".join(f"`{x}`" for x in r["routes"][:120]) or "none found")
    print(f"\n### Screenshots ({r['screenshots_total']}, newest 30) — look at these for layout and density")
    for p in r["screenshots"]:
        print(f"- {p}")


def main():
    a = sys.argv[1:]
    if "-h" in a or "--help" in a:
        print(__doc__)
        return 0
    apps = []
    i = 0
    while i < len(a):
        if a[i] == "--app" and i + 1 < len(a):
            apps.append(os.path.realpath(os.path.join(ROOT, a[i + 1])))
            i += 2
            continue
        i += 1
    apps = apps or detect_apps()
    if not apps:
        print("ui-inventory: no frontend found (package.json with react / next / vue / svelte / angular); use --app DIR")
        return 2
    results = [scan_app(x) for x in apps]
    print(f"# UI inventory (read-only) — {len(results)} app(s)")
    for r in results:
        show(r)
    if "--json" in a and a.index("--json") + 1 < len(a):
        p = a[a.index("--json") + 1]
        p = p if os.path.isabs(p) else os.path.join(ROOT, p)
        out = cfg_out()
        if not os.path.realpath(p).startswith(os.path.realpath(out) + os.sep):
            print(f"--json must be inside {rel(out)}/", file=sys.stderr)
            return 2
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump(results, open(p, "w", encoding="utf-8"), indent=2)
        print(f"\nwrote {rel(p)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
