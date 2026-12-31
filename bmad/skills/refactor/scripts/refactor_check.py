#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — bmad:refactor checker (read-only, advisory).

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" refactor_check.py scan [--json FILE] [--plan PLAN.md] [--paths a,b] [--no-git]
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" refactor_check.py diff BEFORE.json AFTER.json [--plan PLAN.md]
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" refactor_check.py compare BASELINE.json AFTER.json [--plan PLAN.md]

scan     Reads the source files (and `git log`, read-only) and lists refactor candidates with
         an evidence grade (B = read from the files or git, C = heuristic):
           R1 large file                    R2 long function / method
           R3 god file (many definitions, or high fan-in AND fan-out)
           R4 import cycle (file, module or Odoo addon level)
           R5 duplicated block              R6 layer-rule violation (rules from the plan)
           R7 hotspot: much churn on a big or complex file
           R8 change coupling across modules (files that always change together)
           R9 misplaced file (its imports and importers live in another module)
           R11 Odoo addon imports another addon it does not depend on
         It also records per module: files, lines, fan-in, fan-out, instability, and the
         public names of every file (the surface `diff` protects), plus a Mermaid module graph.
diff     Compares two scans (before / after the refactor batch): targeted findings resolved,
         no new cycle or layer violation, no public name lost unless the plan's Move map or
         Approved API changes covers it, no import of a shim the plan removes.
         Exit 0 = PASS, 2 = FAIL, 1 = bad input.
compare  Compares the behavior reports the DEV TOOL wrote (schema in REFERENCE.md §7):
         every baseline-passing test still passes (ids renamed through the Move map), every
         characterization output and interface hash is unchanged unless approved.
         Exit 0 = PASS, 2 = FAIL, 1 = bad input. It never runs tests.

PLANNING ONLY. This script reads files; it does not run, build, import, test or edit anything.
"""
import ast
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", ".pixi", ".tox", "__pycache__",
             "site-packages", "dist", "build", ".next", ".nuxt", "vendor", "coverage", "out",
             ".mypy_cache", ".pytest_cache", ".ruff_cache", "target", ".idea", ".vscode", ".claude",
             ".gradle", "bower_components", ".svelte-kit", ".turbo", ".cache", "static/lib"}
MAX_BYTES = 800_000
LANG = {".py": "python", ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js", ".ts": "ts",
        ".tsx": "ts", ".vue": "js", ".svelte": "js", ".go": "go", ".java": "java", ".kt": "kotlin",
        ".cs": "csharp", ".php": "php", ".rb": "ruby", ".rs": "rust", ".swift": "swift",
        ".scala": "scala", ".dart": "dart", ".c": "c", ".cc": "cpp", ".cpp": "cpp", ".h": "c",
        ".hpp": "cpp"}
BRACE_LANGS = {"js", "ts", "go", "java", "kotlin", "csharp", "php", "rust", "swift", "scala", "dart", "c", "cpp"}
JS_EXT = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte"]


# ---------------------------------------------------------------- config
def read(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return ""
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def config_text():
    import glob
    for cfg in [os.path.join(ROOT, "bmad-output", "config.yaml")] + glob.glob(os.path.join(ROOT, "*", "config.yaml")):
        if os.path.isfile(cfg):
            t = read(cfg)
            if "output_folder" in t:
                return t
    return ""


CFG = config_text()


def block(name):
    m = re.search(r"^" + name + r":[^\n]*\n((?:[ \t]+[^\n]*\n|[ \t]*\n)*)", CFG + "\n", re.M)
    return m.group(1) if m else ""


def bval(blk, key, default):
    m = re.search(r"^[ \t]+" + key + r":[ \t]*['\"]?([^'\"#\n]*?)['\"]?[ \t]*(#.*)?$", blk, re.M)
    return m.group(1).strip() if m and m.group(1).strip() else default


def blist(blk, key):
    m = re.search(r"^[ \t]+" + key + r":[ \t]*\[([^\]]*)\]", blk, re.M)
    if not m:
        return []
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip().strip("'\"")]


RCFG = block("refactor")
BCFG = block("brownfield")


def num(key, default):
    try:
        return int(bval(RCFG, key, str(default)))
    except ValueError:
        return default


def out_folder():
    m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", CFG, re.M)
    if m and "{{" not in m.group(1):
        return os.path.join(ROOT, m.group(1))
    return os.path.join(ROOT, "bmad-output")


OUT = out_folder()


def rel(p):
    return os.path.relpath(p, ROOT).replace(os.sep, "/")


def glob_hit(path, globs):
    for g in globs:
        g = g.strip()
        if not g:
            continue
        if fnmatch.fnmatch(path, g):
            return True
        base = g.rstrip("*").rstrip("/")
        if base and (path == base or path.startswith(base + "/")) and (g.endswith("**") or not any(c in g for c in "*?[")):
            return True
    return False


# ---------------------------------------------------------------- file discovery
TEST_RE = re.compile(r"(^|/)(tests?|__tests__|spec|specs|e2e|testing|smoke|playwright|cypress|__mocks__|mocks|"
                     r"fixtures|testdata|integration_test|test_driver)/|(^|/)test_[^/]*\.py$|_test\.[a-z]+$|"
                     r"\.(test|spec|stories)\.[a-z]+$|_spec\.rb$|Tests?\.(java|kt|cs)$")
DATA_RE = re.compile(r"(i18n|l10n|locale|translations?|messages|strings|constants|fixtures?|seed|mock)", re.I)
MANIFESTS = ("package.json", "go.mod", "pubspec.yaml", "pyproject.toml", "setup.py", "Cargo.toml", "pom.xml",
             "build.gradle", "build.gradle.kts", "composer.json", "Gemfile", "__manifest__.py")


class AppRoots:
    """Folders (up to 4 deep, not the repo root) that hold their own manifest: each app of a monorepo."""

    def __init__(self, files):
        self.roots = {}
        seen = set()
        for f in files:
            parts = f.split("/")[:-1]
            for k in range(1, min(len(parts), 4) + 1):
                d = "/".join(parts[:k])
                if d in seen:
                    continue
                seen.add(d)
                for m in MANIFESTS:
                    if os.path.isfile(os.path.join(ROOT, d, m)):
                        self.roots[d] = m
                        break

    def of(self, path):
        parts = path.split("/")[:-1]
        for k in range(min(len(parts), 4), 0, -1):
            d = "/".join(parts[:k])
            if d in self.roots:
                return d
        return ""
GEN_RE = re.compile(r"(^|/)(migrations|alembic/versions|db/migrate)/|\.min\.(js|css)$|_pb2(_grpc)?\.py$|"
                    r"\.generated\.|\.g\.dart$|\.pb\.go$|(^|/)generated/|\.d\.ts$")
GEN_MARK = re.compile(r"(auto-?generated|do not edit|generated by|@generated)", re.I)


def is_test(path):
    return bool(TEST_RE.search(path))


def discover(paths_override):
    paths = paths_override or blist(RCFG, "paths")
    exclude = blist(RCFG, "exclude")
    legacy_globs, legacy_skipped = [], 0
    protect = (bval(BCFG, "enabled", "false").lower() == "true"
               and bval(BCFG, "legacy_docs_mode", "protect") != "adopt"
               and bval(RCFG, "legacy", "false").lower() != "true")
    if protect:
        legacy_globs = blist(BCFG, "legacy_code")
    new_globs = blist(BCFG, "new_code")
    tops = [os.path.join(ROOT, p) for p in paths] if paths else [ROOT]
    out_real = os.path.realpath(OUT)
    files = []
    for top in tops:
        if os.path.isfile(top):
            cands = [top]
        else:
            cands = []
            for d, dirs, fs in os.walk(top):
                dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")
                                 and os.path.realpath(os.path.join(d, x)) != out_real
                                 and rel(os.path.join(d, x)) not in SKIP_DIRS)
                cands += [os.path.join(d, f) for f in sorted(fs)]
        for p in cands:
            ext = os.path.splitext(p)[1].lower()
            if ext not in LANG and not p.endswith("__manifest__.py"):
                continue
            r = rel(p)
            if GEN_RE.search(r) or glob_hit(r, exclude):
                continue
            if legacy_globs and glob_hit(r, legacy_globs) and not glob_hit(r, new_globs):
                legacy_skipped += 1
                continue
            files.append(r)
    return sorted(set(files)), legacy_skipped, bool(legacy_globs)


# ---------------------------------------------------------------- per-file facts
def code_lines(text, lang):
    n = 0
    in_block = False
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if lang == "python":
            if s.startswith("#"):
                continue
        else:
            if in_block:
                if "*/" in s:
                    in_block = False
                continue
            if s.startswith("/*"):
                in_block = "*/" not in s
                continue
            if s.startswith("//") or (lang in ("ruby",) and s.startswith("#")):
                continue
        n += 1
    return n


def python_facts(text):
    """defs, long functions, public names, imports (module, names, level, lazy)."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    defs, funcs, public, imports = 0, [], set(), []
    explicit_all = None

    def end(n):
        return getattr(n, "end_lineno", n.lineno)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defs += 1
            if not node.name.startswith("_"):
                public.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    if t.id == "__all__" and isinstance(node.value, (ast.List, ast.Tuple)):
                        explicit_all = {e.value for e in node.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)}
                    elif not t.id.startswith("_"):
                        public.add(t.id)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcs.append((node.name, node.lineno, end(node) - node.lineno + 1))
    # imports, skipping `if TYPE_CHECKING:` blocks; function-local imports are lazy
    type_only = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            t = node.test
            name = t.id if isinstance(t, ast.Name) else t.attr if isinstance(t, ast.Attribute) else ""
            if name == "TYPE_CHECKING":
                for sub in node.body:
                    for x in ast.walk(sub):
                        type_only.add(id(x))
    lazy = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for x in ast.walk(node):
                if x is not node:
                    lazy.add(id(x))
    for node in ast.walk(tree):
        if id(node) in type_only:
            continue
        if isinstance(node, ast.Import):
            for a in node.names:
                imports.append((a.name, [], 0, id(node) in lazy))
        elif isinstance(node, ast.ImportFrom):
            imports.append((node.module or "", [a.name for a in node.names], node.level or 0, id(node) in lazy))
    # a shim (only imports, docstring, __all__) exposes what it imports; `import *` is a re-export
    shim_like = all(isinstance(n, (ast.Import, ast.ImportFrom)) or
                    (isinstance(n, ast.Expr) and isinstance(getattr(n, "value", None), ast.Constant)) or
                    (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("__all__", "__doc__") for t in n.targets))
                    for n in tree.body)
    star = []
    for n in tree.body:
        if isinstance(n, ast.ImportFrom):
            for a in n.names:
                if a.name == "*":
                    star.append((n.module or "", n.level or 0))
                elif shim_like and not (a.asname or a.name).startswith("_"):
                    public.add(a.asname or a.name)
    if explicit_all is not None:
        public = explicit_all
    return defs, funcs, sorted(public), imports, star


JS_IMPORT = re.compile(r"""(?:import\s+(?:type\s+)?(?:[\w*{}\s,$]+\s+from\s+)?|export\s+(?:type\s+)?[\w*{}\s,$]*\s+from\s+|"""
                       r"""require\s*\(\s*|import\s*\(\s*)['"]([^'"]+)['"]""")
JS_TYPE_IMPORT = re.compile(r"""^\s*(import|export)\s+type\s""")
JS_EXPORT = re.compile(r"""^\s*export\s+(?:default\s+)?(?:declare\s+)?(?:async\s+)?(?:abstract\s+)?"""
                       r"""(?:function\*?|class|const|let|var|interface|type|enum)\s+([A-Za-z_$][\w$]*)""", re.M)
JS_EXPORT_LIST = re.compile(r"""^\s*export\s*\{([^}]*)\}""", re.M)
FUNC_HEAD = {
    "js": re.compile(r"""^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\*?\s*([\w$]+)|(?:const|let|var)\s+([\w$]+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|[\w$]+)\s*=>|(?:static\s+|private\s+|public\s+|protected\s+|async\s+|get\s+|set\s+)*([\w$]+)\s*\([^)]*\)\s*(?::\s*[^{]+)?\{)"""),
    "go": re.compile(r"""^func\s+(?:\([^)]*\)\s*)?([\w]+)"""),
    "java": re.compile(r"""^\s*(?:public|private|protected|static|final|synchronized|abstract|override|suspend|internal|open|\s)*[\w<>\[\],.? ]+\s+([\w]+)\s*\([^;]*\)\s*(?:throws [\w., ]+)?\{?\s*$"""),
    "kotlin": re.compile(r"""^\s*(?:\w+\s+)*fun\s+(?:<[^>]+>\s*)?(?:[\w.]+\.)?([\w]+)\s*\("""),
    "php": re.compile(r"""^\s*(?:public|private|protected|static|final|abstract|\s)*function\s+&?([\w]+)"""),
    "rust": re.compile(r"""^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?fn\s+([\w]+)"""),
    "swift": re.compile(r"""^\s*(?:\w+\s+)*func\s+([\w]+)"""),
    "dart": re.compile(r"""^\s*(?:[\w<>?,\s]+\s+)?([\w]+)\s*\([^;]*\)\s*(?:async\s*)?\{\s*$"""),
}
FUNC_HEAD["ts"] = FUNC_HEAD["js"]
FUNC_HEAD["csharp"] = FUNC_HEAD["java"]
FUNC_HEAD["scala"] = re.compile(r"""^\s*(?:\w+\s+)*def\s+([\w]+)""")
FUNC_HEAD["c"] = FUNC_HEAD["cpp"] = re.compile(r"""^[\w][\w\s\*&:<>,]*\s\**&?([\w:~]+)\s*\([^;]*\)\s*\{?\s*$""")
NOT_FUNC = {"if", "for", "while", "switch", "catch", "return", "else", "do", "try", "with", "function", "new", "typeof", "sizeof"}


def brace_funcs(text, lang):
    """Rough long-function finder for brace languages: header regex + brace matching (grade C)."""
    rx = FUNC_HEAD.get(lang)
    if not rx:
        return []
    lines = text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        m = rx.match(lines[i])
        name = next((g for g in (m.groups() if m else ()) if g), None)
        if not name or name in NOT_FUNC:
            i += 1
            continue
        depth, opened, j = 0, False, i
        while j < len(lines) and j < i + 3000:
            s = re.sub(r"""(['"`])(?:\\.|(?!\1).)*\1|//.*$""", "", lines[j])
            depth += s.count("{") - s.count("}")
            if s.count("{"):
                opened = True
            if opened and depth <= 0:
                break
            if not opened and j > i + 2:
                break
            j += 1
        if opened:
            out.append((name, i + 1, j - i + 1))
            i = j + 1 if lang in ("go", "c", "cpp", "rust") else i + 1
        else:
            i += 1
    return out


GO_IMPORT_BLOCK = re.compile(r"^import\s*\((.*?)^\)", re.M | re.S)
GO_IMPORT_ONE = re.compile(r"^import\s+(?:[\w.]+\s+)?\"([^\"]+)\"", re.M)
GO_PUBLIC = re.compile(r"^(?:func\s+(?:\(\s*\w*\s*\*?(\w+)[^)]*\)\s*)?([A-Z]\w*)|type\s+([A-Z]\w*)|(?:var|const)\s+([A-Z]\w*))", re.M)
DART_IMPORT = re.compile(r"""^\s*(import|export|part)\s+['"]([^'"]+)['"]""", re.M)
DART_PUBLIC = re.compile(r"""^(?:abstract\s+|sealed\s+|base\s+|final\s+|interface\s+)*(?:class|enum|mixin|extension|typedef)\s+([A-Za-z]\w*)""", re.M)


def go_facts(text):
    imps = GO_IMPORT_ONE.findall(text)
    for b in GO_IMPORT_BLOCK.findall(text):
        imps += re.findall(r"\"([^\"]+)\"", b)
    public = set()
    for recv, fn, typ, var in GO_PUBLIC.findall(text):
        if fn:
            public.add(f"{recv}.{fn}" if recv else fn)
        elif typ or var:
            public.add(typ or var)
    defs = len(re.findall(r"^(?:func|type)\s", text, re.M))
    return defs, sorted(public), imps


def dart_facts(text):
    imps, reexp = [], []
    for kind, spec in DART_IMPORT.findall(text):
        imps.append(spec)
        if kind == "export":
            reexp.append(spec)
    public = {n for n in DART_PUBLIC.findall(text) if not n.startswith("_")}
    defs = len(DART_PUBLIC.findall(text))
    return defs, sorted(public), imps, reexp


JS_STAR = re.compile(r"""^\s*export\s*\*\s*(?:as\s+[\w$]+\s*)?from\s*['"]([^'"]+)['"]""", re.M)


def js_facts(text):
    imports = []
    for line in text.splitlines():
        if JS_TYPE_IMPORT.match(line):
            continue
        for m in JS_IMPORT.finditer(line):
            imports.append(m.group(1))
    public = set(JS_EXPORT.findall(text))
    for m in JS_EXPORT_LIST.finditer(text):
        for part in m.group(1).split(","):
            part = part.strip()
            if part:
                public.add(part.split(" as ")[-1].strip())
    if re.search(r"^\s*export\s+default\b", text, re.M):
        public.add("default")
    defs = len(re.findall(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|class)\s", text, re.M)) + \
        len(re.findall(r"^(?:export\s+)?(?:const|let|var)\s+[\w$]+\s*=\s*(?:async\s*)?(?:\([^)]*\)|[\w$]+)\s*=>", text, re.M))
    return defs, sorted(public), imports


# ---------------------------------------------------------------- module naming and import resolution
CONTAINERS = {"src", "lib", "app", "apps", "packages", "addons", "modules", "services", "internal", "pkg",
              "cmd", "libs", "components", "skills", "features", "domains", "plugins", "projects", "main", "java",
              "kotlin", "scala"}


class ModuleNamer:
    """A file's module = the folder just below the first point where the tree branches.

    Single-child folders and container names (src, packages, addons, …) are walked through;
    a module holding more than 40% of the source files is split one level deeper.
    refactor.module_depth > 0 overrides all of it (first N folders)."""

    def __init__(self, files, depth, apps=None):
        self.depth = depth
        self.apps = apps
        self.children = defaultdict(set)
        self.own = Counter()
        for f in files:
            parts = f.split("/")
            for k in range(len(parts) - 1):
                self.children["/".join(parts[:k])].add(parts[k])
            self.own["/".join(parts[:-1])] += 1
        self.total = max(len(files), 1)
        self.cache = {}
        if depth <= 0:
            counts = Counter(self._base(f) for f in files)
            self.split = {m for m, n in counts.items() if n > 0.4 * self.total and len(self.children[m]) >= 2 and m != "(root)"
                          and not (self.apps and self.apps.roots.get(m) == "__manifest__.py")}

    def _base(self, path):
        parts = path.split("/")[:-1]
        k = 0
        if self.apps:
            app = self.apps.of(path)
            if app and self.apps.roots[app] == "__manifest__.py":
                return app                       # an Odoo addon is the module
            k = len(app.split("/")) if app else 0
        while k < len(parts):
            here = "/".join(parts[:k])
            kids = self.children[here]
            if len(kids) >= 2 and parts[k] not in CONTAINERS:
                break
            if len(kids) >= 2 and parts[k] in CONTAINERS and k + 1 < len(parts):
                k += 1
                continue
            if len(kids) >= 2:
                break
            k += 1
        k = min(k + 1, len(parts))
        return "/".join(parts[:k]) or "(root)"

    def __call__(self, path):
        if path in self.cache:
            return self.cache[path]
        parts = path.split("/")[:-1]
        if self.depth > 0:
            m = "/".join(parts[:self.depth]) or "(root)"
        else:
            m = self._base(path)
            if m in self.split:
                n = len(m.split("/"))
                m = "/".join(parts[:n + 1]) if len(parts) > n else m
        self.cache[path] = m
        return m


class Resolver:
    def __init__(self, files, apps=None):
        self.files = set(files)
        self.apps = apps
        self.go_pkg = defaultdict(list)          # dir -> non-test .go files
        for f in files:
            if f.endswith(".go") and not f.endswith("_test.go"):
                self.go_pkg[f.rsplit("/", 1)[0] if "/" in f else ""].append(f)
        self.go_mods, self.dart_pkgs = [], {}
        for d, m in (apps.roots.items() if apps else []):
            if m == "go.mod":
                mm = re.search(r"^module\s+(\S+)", read(os.path.join(ROOT, d, "go.mod")), re.M)
                if mm:
                    self.go_mods.append((mm.group(1), d))
            elif m == "pubspec.yaml":
                mm = re.search(r"^name:\s*([\w]+)", read(os.path.join(ROOT, d, "pubspec.yaml")), re.M)
                if mm:
                    self.dart_pkgs[mm.group(1)] = d
        for m, cand in (("go.mod", ""), ("pubspec.yaml", "")):
            t = read(os.path.join(ROOT, m))
            if m == "go.mod" and t:
                mm = re.search(r"^module\s+(\S+)", t, re.M)
                if mm:
                    self.go_mods.append((mm.group(1), ""))
            if m == "pubspec.yaml" and t:
                mm = re.search(r"^name:\s*([\w]+)", t, re.M)
                if mm:
                    self.dart_pkgs.setdefault(mm.group(1), "")
        self.go_mods.sort(key=lambda x: -len(x[0]))
        self.py_suffix = defaultdict(list)
        for f in files:
            if not f.endswith(".py"):
                continue
            dotted = f[:-3].split("/")
            if dotted[-1] == "__init__":
                dotted = dotted[:-1]
            for k in range(len(dotted)):
                self.py_suffix[".".join(dotted[k:])].append(f)
        self.alias_by_dir = {"": self._ts_aliases("")}
        for d in (apps.roots if apps else {}):
            self.alias_by_dir[d] = self._ts_aliases(d)

    def aliases_for(self, importer):
        if self.apps:
            app = self.apps.of(importer)
            if self.alias_by_dir.get(app):
                return self.alias_by_dir[app]
        return self.alias_by_dir[""]

    @staticmethod
    def _ts_aliases(d):
        out = []
        for cfg in ("tsconfig.json", "jsconfig.json", "tsconfig.base.json"):
            t = read(os.path.join(ROOT, d, cfg))
            if not t:
                continue
            t = re.sub(r"//[^\n]*|/\*.*?\*/", "", t, flags=re.S)
            t = re.sub(r",\s*([}\]])", r"\1", t)
            try:
                co = json.loads(t).get("compilerOptions", {})
            except ValueError:
                continue
            base = os.path.join(d, co.get("baseUrl", "."))
            for k, vs in (co.get("paths") or {}).items():
                for v in vs[:1]:
                    tgt = os.path.normpath(os.path.join(base, v.rstrip("*"))).replace(os.sep, "/")
                    out.append((k.rstrip("*"), "" if tgt == "." else tgt.lstrip("./") + ("/" if v.endswith("/*") else "")))
        if not out and os.path.isdir(os.path.join(ROOT, d, "src")):
            src = (d + "/src/") if d else "src/"
            out = [("@/", src), ("~/", src)]
        return out

    def go(self, importer, spec):
        for mod, d in self.go_mods:
            if spec == mod or spec.startswith(mod + "/"):
                sub = spec[len(mod):].lstrip("/")
                pkg = "/".join(x for x in (d, sub) if x)
                return [f for f in self.go_pkg.get(pkg, []) if f != importer]
        return []

    def dart(self, importer, spec):
        if spec.startswith("dart:"):
            return None
        if spec.startswith("package:"):
            name, _, rest = spec[8:].partition("/")
            if name not in self.dart_pkgs:
                return None
            d = self.dart_pkgs[name]
            c = "/".join(x for x in (d, "lib", rest) if x)
        else:
            c = os.path.normpath(os.path.join(os.path.dirname(importer), spec)).replace(os.sep, "/")
        return c if c in self.files and c != importer else None

    @staticmethod
    def _closest(cands, importer):
        if len(cands) == 1:
            return cands[0]
        def score(c):
            common = os.path.commonprefix([c.split("/"), importer.split("/")])
            return (len(common), -len(c))
        best = sorted(cands, key=score, reverse=True)
        if len(best) > 1 and score(best[0]) == score(best[1]):
            return None
        return best[0]

    def py(self, importer, module, names, level):
        if level:
            base = importer.split("/")[:-1]
            if level > 1:
                base = base[:len(base) - (level - 1)] if level - 1 <= len(base) else []
            stem = "/".join(base + (module.split(".") if module else []))

            def file_of(t):
                return next((c for c in (t + ".py", t + "/__init__.py") if c in self.files), None)
            outs = []
            for n in names or [None]:
                hit = file_of(stem + "/" + n) if n and n != "*" else None
                hit = hit or file_of(stem)
                if hit:
                    outs.append(hit)
            return [o for o in dict.fromkeys(outs) if o != importer]
        mod = re.sub(r"^odoo\.addons\.", "", module)
        outs = []
        for n in names or [None]:
            full = mod + "." + n if n and n != "*" else mod
            hit = None
            parts = full.split(".")
            for k in range(len(parts), 0, -1):
                key = ".".join(parts[:k])
                if key in self.py_suffix:
                    hit = self._closest(self.py_suffix[key], importer)
                    if hit or k < len(parts):
                        break
            if hit and hit != importer:
                outs.append(hit)
        return list(dict.fromkeys(outs))

    def js(self, importer, spec):
        if spec.startswith("."):
            base = os.path.normpath(os.path.join(os.path.dirname(importer), spec)).replace(os.sep, "/")
        else:
            base = None
            for pre, target in self.aliases_for(importer):
                if pre and spec.startswith(pre):
                    base = (target.rstrip("/") + "/" + spec[len(pre):]).lstrip("/")
                    break
            if base is None:
                return None
        cands = [base] + [base + e for e in JS_EXT] + [base + "/index" + e for e in JS_EXT]
        if base.endswith(".js"):
            cands += [base[:-3] + e for e in (".ts", ".tsx")]
        for c in cands:
            if c in self.files and c != importer:
                return c
        return None


# ---------------------------------------------------------------- graph helpers
def sccs(nodes, edges):
    """Strongly connected components of size > 1 (iterative Tarjan: no recursion limit on big repos)."""
    index, low, on, stack, res = {}, {}, set(), [], []
    counter = 0
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(sorted(edges.get(root, ()))))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            pushed = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on.add(w)
                    work.append((w, iter(sorted(edges.get(w, ())))))
                    pushed = True
                    break
                if w in on:
                    low[v] = min(low[v], index[w])
            if pushed:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == v:
                        break
                if len(comp) > 1:
                    res.append(sorted(comp))
    return res


def cycle_path(comp, edges):
    """One concrete cycle inside an SCC, for the report."""
    cs = set(comp)
    start = comp[0]
    prev, frontier = {start: None}, [start]
    while frontier:
        nxt = []
        for v in frontier:
            for w in sorted(edges.get(v, ())):
                if w == start:
                    path = [v]
                    while prev[path[-1]] is not None:
                        path.append(prev[path[-1]])
                    return list(reversed(path)) + [start]
                if w in cs and w not in prev:
                    prev[w] = v
                    nxt.append(w)
        frontier = nxt
    return comp + [comp[0]]


# ---------------------------------------------------------------- duplicates
TRIVIAL = re.compile(r"^[\s{}()\[\];,]*$|^(import|from|export|#include|using|package|require|part)\b|"
                     r"^(pass|break|continue|end|else:?|\}\s*else\s*\{|return;?)$|"
                     r"^[\w.]*\s*\"[^\"]+\"$|"           # a line of a Go import block
                     r"^\}?\s*from\s+['\"]|^[\w$]+,?$")    # the tail of a multi-line import / an identifier list


def dup_blocks(texts, window):
    index = defaultdict(list)
    norm_lines = {}
    for f, text in texts.items():
        rows = []
        for no, line in enumerate(text.splitlines(), 1):
            s = re.sub(r"\s+", " ", line.strip())
            if not s or s.startswith(("#", "//", "*", "/*")) or TRIVIAL.match(s):
                continue
            rows.append((no, s))
        norm_lines[f] = rows
        for k in range(len(rows) - window + 1):
            h = hashlib.sha1("\n".join(r[1] for r in rows[k:k + window]).encode()).hexdigest()[:16]
            index[h].append((f, k))
    pairs = defaultdict(set)   # (fileA, fileB) -> set of (kA, kB) window starts
    for h, occ in index.items():
        if len(occ) < 2 or len(occ) > 12:
            continue
        for a in range(len(occ)):
            for b in range(a + 1, len(occ)):
                (fa, ka), (fb, kb) = occ[a], occ[b]
                if fa == fb and abs(ka - kb) < window:
                    continue
                key = (fa, fb) if (fa, ka) <= (fb, kb) else (fb, fa)
                pairs[key].add((ka, kb) if key == (fa, fb) else (kb, ka))
    found = []
    for (fa, fb), starts in pairs.items():
        diag = defaultdict(list)
        for ka, kb in starts:
            diag[ka - kb].append(ka)
        for d, kas in diag.items():
            kas.sort()
            run_start = prev = kas[0]
            for ka in kas[1:] + [None]:
                if ka is not None and ka == prev + 1:
                    prev = ka
                    continue
                n = prev - run_start + window
                ra, rb = norm_lines[fa], norm_lines[fb]
                a0, a1 = ra[run_start][0], ra[prev + window - 1][0]
                b0, b1 = rb[run_start - d][0], rb[prev - d + window - 1][0]
                found.append({"a": f"{fa}:{a0}-{a1}", "b": f"{fb}:{b0}-{b1}", "lines": n})
                if ka is not None:
                    run_start = prev = ka
    # one finding per duplicated block: copies whose ranges overlap are the same block
    locs, parent = [], []

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def loc_id(s_):
        f, rng = s_.rsplit(":", 1)
        lo, hi = map(int, rng.split("-"))
        for k, (g, l2, h2) in enumerate(locs):
            if g == f and min(hi, h2) - max(lo, l2) >= 0.5 * min(hi - lo, h2 - l2):
                locs[k] = (g, min(lo, l2), max(hi, h2))
                return k
        locs.append((f, lo, hi))
        parent.append(len(parent))
        return len(locs) - 1
    size = {}
    for d in found:
        ia, ib = loc_id(d["a"]), loc_id(d["b"])
        ra, rb = find(ia), find(ib)
        if ra != rb:
            parent[rb] = ra
        size[ia] = max(size.get(ia, 0), d["lines"])
        size[ib] = max(size.get(ib, 0), d["lines"])
    groups = defaultdict(list)
    for k in range(len(locs)):
        groups[find(k)].append(k)
    clusters = []
    for ks in groups.values():
        spans = sorted((locs[k][0], locs[k][1], locs[k][2]) for k in ks)
        merged = []
        for f, lo, hi in spans:               # overlapping copies in one file are one place
            if merged and merged[-1][0] == f and lo <= merged[-1][2]:
                merged[-1][2] = max(merged[-1][2], hi)
            else:
                merged.append([f, lo, hi])
        if len(merged) < 2:
            continue
        where = [f"{f}:{lo}-{hi}" for f, lo, hi in merged]
        clusters.append({"locations": where, "lines": max(size.get(k, 0) for k in ks)})
    clusters.sort(key=lambda x: (-x["lines"] * len(x["locations"])))
    return clusters


# ---------------------------------------------------------------- git (read-only)
def git_history(months, files_set):
    try:
        out = subprocess.run(["git", "log", "--relative", f"--since={months} months ago", "--no-merges",
                              "--name-only", "--pretty=format:@@%H"], cwd=ROOT, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    commits, cur = [], None
    for line in out.stdout.splitlines():
        if line.startswith("@@"):
            cur = []
            commits.append(cur)
        elif line.strip() and cur is not None and line.strip() in files_set:
            cur.append(line.strip())
    return commits


# ---------------------------------------------------------------- plan parsing
def md_table(text, heading_rx):
    """Rows (dict by lower-cased header) of the first table under a heading matching heading_rx."""
    m = re.search(r"^#{1,4}[^\n]*" + heading_rx + r"[^\n]*\n", text, re.M | re.I)
    if not m:
        return []
    rest = text[m.end():]
    nxt = re.search(r"^#{1,4}\s", rest, re.M)
    sect = rest[:nxt.start()] if nxt else rest
    rows = [l for l in sect.splitlines() if l.strip().startswith("|")]
    if len(rows) < 2:
        return []
    cells = lambda l: [c.strip() for c in l.strip().strip("|").split("|")]
    head = [re.sub(r"[`*]", "", h).lower() for h in cells(rows[0])]
    out = []
    for l in rows[2:]:
        c = cells(l)
        if any("{{" in x for x in c) or all(x in ("", "-") for x in c):
            continue
        out.append({head[i]: c[i] if i < len(c) else "" for i in range(len(head))})
    return out


def strip_md(s):
    return re.sub(r"[`*]", "", s or "").strip()


def plan_text(path):
    if path:
        return read(path)
    p = os.path.join(OUT, "refactor", "refactor-plan.md")
    return read(p)


def layer_rules(plan):
    rules = []
    for r in md_table(plan, r"Layer rules"):
        name = strip_md(r.get("layer", ""))
        paths = [strip_md(x) for x in re.split(r"[,\s]+", strip_md(r.get("paths", ""))) if strip_md(x)]
        may = [strip_md(x) for x in re.split(r"[,\s]+", strip_md(r.get("may import", ""))) if strip_md(x)]
        if name and paths:
            rules.append({"layer": name, "paths": paths, "may": may})
    return rules


def move_map(plan):
    out = []
    for r in md_table(plan, r"Move map"):
        a, b = strip_md(r.get("from", "")), strip_md(r.get("to", ""))
        if a and b and a != "-":
            out.append((a, b, strip_md(r.get("shim", "")).lower()))
    return out


def approved(plan, heading):
    rows = md_table(plan, heading)
    keys = set()
    for r in rows:
        for k in ("interface / name", "name", "interface", "test", "id"):
            if r.get(k):
                keys.add(strip_md(r[k]))
                break
    return keys


# ---------------------------------------------------------------- scan
def scan(args):
    paths = [p for p in (args.get("--paths") or "").split(",") if p]
    files, legacy_skipped, protect = discover(paths)
    if not files:
        print("refactor scan: no source files found (check refactor.paths / exclude).")
        return {"schemaVersion": 1, "files": {}, "findings": [], "summary": {"files": 0}}
    depth = num("module_depth", 0)
    t_file, t_func, t_defs = num("file_lines", 500), num("function_lines", 80), num("top_level_defs", 30)
    t_fan, t_dup = num("fan", 10), num("dup_lines", 8)
    plan = plan_text(args.get("--plan"))
    apps = AppRoots(files)
    res = Resolver(files, apps)
    module_of = ModuleNamer([f for f in files if not f.endswith("__manifest__.py")], depth, apps)
    facts, texts, edges, lazy_edges = {}, {}, defaultdict(set), set()
    manifests = {}
    for f in files:
        text = read(os.path.join(ROOT, f))
        if not text:
            continue
        head = "\n".join(text.splitlines()[:5])
        if GEN_MARK.search(head):
            continue
        if f.endswith("__manifest__.py"):
            try:
                man = ast.literal_eval(text.strip())
                if isinstance(man, dict):
                    manifests[f.split("/")[-2] if "/" in f else "(root)"] = {
                        "path": f, "depends": [d for d in man.get("depends", []) if isinstance(d, str)]}
            except (ValueError, SyntaxError):
                pass
            continue
        lang = LANG[os.path.splitext(f)[1].lower()]
        info = {"lang": lang, "loc": code_lines(text, lang), "module": module_of(f),
                "test": is_test(f), "defs": 0, "public": [], "longFunctions": []}
        if lang == "python":
            pf = python_facts(text)
            if pf:
                defs, funcs, public, imps, star = pf
                info["reexports"] = sorted({t for m, lvl in star for t in res.py(f, m, [], lvl)})
                info["defs"], info["public"] = defs, public
                info["longFunctions"] = [{"name": n, "line": l, "lines": s, "grade": "B"} for n, l, s in funcs if s > t_func]
                for module, names, level, lazy in imps:
                    for tgt in res.py(f, module, names, level):
                        edges[f].add(tgt)
                        if lazy:
                            lazy_edges.add((f, tgt))
                info["odooImports"] = sorted({m.split(".")[2] for m, _, lvl, _ in imps
                                              if not lvl and m.startswith("odoo.addons.") and len(m.split(".")) > 2})
        elif lang in ("js", "ts"):
            defs, public, imps = js_facts(text)
            info["defs"], info["public"] = defs, public
            info["reexports"] = sorted({t for t in (res.js(f, s_) for s_ in JS_STAR.findall(text)) if t})
            for spec in imps:
                tgt = res.js(f, spec)
                if tgt:
                    edges[f].add(tgt)
            info["longFunctions"] = [{"name": n, "line": l, "lines": s, "grade": "C"} for n, l, s in brace_funcs(text, lang) if s > t_func]
        elif lang == "go":
            defs, public, imps = go_facts(text)
            info["defs"], info["public"] = defs, public
            for spec in imps:
                for tgt in res.go(f, spec):
                    edges[f].add(tgt)
            info["longFunctions"] = [{"name": n, "line": l, "lines": s, "grade": "C"} for n, l, s in brace_funcs(text, lang) if s > t_func]
        elif lang == "dart":
            defs, public, imps, reexp = dart_facts(text)
            info["defs"], info["public"] = defs, public
            for spec in imps:
                tgt = res.dart(f, spec)
                if tgt:
                    edges[f].add(tgt)
            info["reexports"] = sorted({t for t in (res.dart(f, x) for x in reexp) if t})
            info["longFunctions"] = [{"name": n, "line": l, "lines": s, "grade": "C"} for n, l, s in brace_funcs(text, lang) if s > t_func]
        elif lang in BRACE_LANGS:
            info["longFunctions"] = [{"name": n, "line": l, "lines": s, "grade": "C"} for n, l, s in brace_funcs(text, lang) if s > t_func]
            info["defs"] = len(info["longFunctions"])
        facts[f] = info
        if not info["test"]:
            texts[f] = text
    # an import of a file left out (generated, empty, too big) is not an edge
    edges = defaultdict(set, {a: {b for b in bs if b in facts} for a, bs in edges.items() if a in facts})
    fan_in = Counter()
    for a, ts in edges.items():
        for b in ts:
            fan_in[b] += 1
    for f, info in facts.items():
        info["fanOut"] = len(edges.get(f, ()))
        info["fanIn"] = fan_in.get(f, 0)

    findings = []

    def add(kind, grade, paths_, detail, action, **extra):
        findings.append(dict(kind=kind, grade=grade, paths=paths_, detail=detail, action=action, **extra))

    src = {f: i for f, i in facts.items() if not i["test"]}
    for f, i in sorted(src.items()):
        if i["loc"] > t_file:
            data_file = bool(DATA_RE.search(f.rsplit("/", 1)[-1]))
            add("R1", "C" if data_file else "B", [f], f"{i['loc']} code lines (> {t_file})" +
                (" — looks like a data / translation file: often fine large, split by area only if it collides" if data_file else ""),
                "split by responsibility" if not data_file else "keep, or split per feature", loc=i["loc"])
        for fn in i["longFunctions"][:5]:
            add("R2", fn["grade"], [f"{f}:{fn['line']}"], f"{fn['name']}: {fn['lines']} lines (> {t_func})",
                "extract functions", lines=fn["lines"])
        god = []
        if i["defs"] > t_defs and i["loc"] > 0.6 * t_file:
            god.append(f"{i['defs']} top-level definitions (> {t_defs})")
        if i["fanIn"] >= t_fan and i["fanOut"] >= t_fan and i["lang"] != "go":   # Go edges are per package
            god.append(f"fan-in {i['fanIn']} and fan-out {i['fanOut']} (≥ {t_fan})")
        if god:
            add("R3", "C", [f], "; ".join(god), "split into cohesive modules; callers move behind a shim")

    # R4 cycles: files, then modules
    hard = {a: {b for b in bs if (a, b) not in lazy_edges} for a, bs in edges.items()}
    for comp in sccs(sorted(facts), hard):
        path = cycle_path(comp, hard)
        add("R4", "B", comp[:12], f"file cycle of {len(comp)}: " + " → ".join(path[:8]) + (" → …" if len(path) > 8 else ""),
            "break with dependency inversion, or move the shared part down", level="file", size=len(comp))
    medges = defaultdict(Counter)
    for a, bs in edges.items():
        for b in bs:
            ma, mb = facts[a]["module"], facts[b]["module"]
            if ma != mb and not facts[a]["test"]:
                medges[ma][mb] += 1
    mod_names = sorted({i["module"] for i in facts.values()})
    mhard = {m: set(c) for m, c in medges.items()}
    for comp in sccs(mod_names, mhard):
        path = cycle_path(comp, mhard)
        hops = list(zip(path, path[1:]))
        weak = min(hops, key=lambda h: medges[h[0]][h[1]])
        shown = " → ".join(f"{a} ({medges[a][b]})" for a, b in hops[:8]) + f" → {path[-1]}"
        add("R4", "B", comp[:12], f"module cycle of {len(comp)}: {shown}; weakest edge {weak[0]} → {weak[1]} "
            f"({medges[weak[0]][weak[1]]} file link(s))",
            f"cut the weakest edge first ({weak[0]} → {weak[1]}): move that code down or invert it",
            level="module", size=len(comp), weakest=list(weak), weakestImports=medges[weak[0]][weak[1]])
    if manifests:
        aedges = {a: set(d for d in m["depends"] if d in manifests) for a, m in manifests.items()}
        for comp in sccs(sorted(manifests), aedges):
            add("R4", "B", [manifests[a]["path"] for a in comp], "Odoo addon depends cycle: " + " → ".join(cycle_path(comp, aedges)),
                "merge the addons or move the shared part to a base addon", level="addon", size=len(comp))
        closure = {}

        def deps(a, seen=None):
            if a in closure:
                return closure[a]
            seen = seen or set()
            acc = set()
            for d in manifests.get(a, {}).get("depends", []):
                if d not in seen:
                    seen.add(d)
                    acc |= {d} | deps(d, seen)
            closure[a] = acc
            return acc
        for f, i in facts.items():
            parts = f.split("/")
            addon = next((parts[k] for k in range(len(parts) - 1, -1, -1)
                          if parts[k] in manifests and "/".join(parts[:k + 1] + ["__manifest__.py"]) == manifests[parts[k]]["path"]), None)
            if not addon:
                continue
            for other in i.get("odooImports", []):
                if other != addon and other not in deps(addon) and other in manifests:
                    add("R11", "B", [f], f"imports odoo.addons.{other} but addon '{addon}' does not depend on it",
                        "add the dependency or move the shared code to a base addon")

    # R5 duplicates
    dups = dup_blocks(texts, t_dup)
    for d in dups[:60]:
        add("R5", "B", d["locations"], f"{d['lines']} identical lines in {len(d['locations'])} places (normalized)",
            "extract a shared helper, or keep with reason", lines=d["lines"], copies=len(d["locations"]))

    # R6 layer rules (from the plan)
    rules = layer_rules(plan)
    if rules:
        def layer(f):
            for r in rules:
                if glob_hit(f, r["paths"]):
                    return r
            return None
        viol = defaultdict(list)
        for a, bs in edges.items():
            la = layer(a)
            if not la or facts[a]["test"]:
                continue
            for b in bs:
                lb = layer(b)
                if lb and lb is not la and "*" not in la["may"] and lb["layer"] not in la["may"]:
                    viol[(la["layer"], lb["layer"])].append(f"{a} → {b}")
        for (la, lb), items in sorted(viol.items()):
            add("R6", "B", items[:10], f"layer '{la}' imports '{lb}' ({len(items)} import(s)), not in its May import",
                "invert the dependency (interface in the lower layer) or move the code", count=len(items))

    # R7 / R8 git history
    history = None if args.get("--no-git") else git_history(num("churn_months", 6), set(facts))
    if history is not None:
        churn = Counter()
        co = Counter()
        for c in history:
            for f in c:
                churn[f] += 1
            if 1 < len(c) <= 30:
                cs = sorted(set(c))
                for x in range(len(cs)):
                    for y in range(x + 1, len(cs)):
                        co[(cs[x], cs[y])] += 1
        for f, i in facts.items():
            i["churn"] = churn.get(f, 0)
        flagged = {p.split(":")[0] for fd in findings if fd["kind"] in ("R1", "R2", "R3") for p in fd["paths"]}
        ranked = sorted((f for f in src if churn.get(f)), key=lambda f: -(churn[f] * max(src[f]["loc"], 1)))
        for f in ranked[:10]:
            if f in flagged and churn[f] >= 3:
                data_file = bool(DATA_RE.search(f.rsplit("/", 1)[-1]))
                add("R7", "B", [f], f"{churn[f]} commits in {num('churn_months', 6)} months on a {src[f]['loc']}-line file "
                    + ("that every change touches (shared data / registry file)" if data_file else "that is also large or complex"),
                    "split per feature so stories stop colliding on it" if data_file
                    else "refactor here first: the change cost is paid most often", churn=churn[f])
        t_co = num("cochange_min", 5)
        for (a, b), n in co.most_common(200):
            if n < t_co:
                break
            if any(DATA_RE.search(x.rsplit("/", 1)[-1]) for x in (a, b)):
                continue                      # a shared data file changes with everything: R7, not coupling
            if a in src and b in src and src[a]["module"] != src[b]["module"] and n >= 0.5 * min(churn[a], churn[b]):
                if b in edges.get(a, ()) or a in edges.get(b, ()):
                    note = "they import each other's code"
                else:
                    note = "no direct import: hidden coupling"
                add("R8", "C", [a, b], f"changed together in {n} commits across modules ({note})",
                    "move them into one module, or make the shared contract explicit", commits=n)

    # R9 misplaced: most local links of a file go to one other module
    rev = defaultdict(set)
    for a, bs in edges.items():
        for b in bs:
            rev[b].add(a)
    for f, i in sorted(src.items()):
        if i["lang"] == "go":
            continue
        links = [facts[x]["module"] for x in edges.get(f, set()) | rev.get(f, set()) if not facts[x]["test"]]
        if len(links) < 4:
            continue
        mc, n = Counter(links).most_common(1)[0]
        own = links.count(i["module"])
        users_there = sum(1 for x in rev.get(f, ()) if facts[x]["module"] == mc and not facts[x]["test"])
        deps_there = sum(1 for x in edges.get(f, ()) if facts[x]["module"] == mc)
        # misplaced = it reaches into that module AND only that module uses it (a shared library is not)
        if mc != i["module"] and n >= 0.7 * len(links) and own <= 1 and users_there >= 2 and deps_there >= 1:
            add("R9", "C", [f], f"{n}/{len(links)} of its imports and importers are in '{mc}' (own module '{i['module']}': {own})",
                f"move to {mc} (shim at the old path)", target=mc)

    # module table + mermaid
    mods = defaultdict(lambda: {"files": 0, "loc": 0, "fanIn": 0, "fanOut": 0})
    for f, i in src.items():
        mods[i["module"]]["files"] += 1
        mods[i["module"]]["loc"] += i["loc"]
    for ma, c in medges.items():
        mods[ma]["fanOut"] = len(c)
        for mb in c:
            mods[mb]["fanIn"] += 1
    for m, v in mods.items():
        tot = v["fanIn"] + v["fanOut"]
        v["instability"] = round(v["fanOut"] / tot, 2) if tot else 0.0
    top = sorted(mods, key=lambda m: -mods[m]["loc"])[:25]
    mid = {m: f"m{k}" for k, m in enumerate(top)}
    cyc = {m for fd in findings if fd["kind"] == "R4" and fd.get("level") == "module" for m in fd["paths"]}
    lines = ["graph LR"] + [f'  {mid[m]}["{m} ({mods[m]["files"]} files, {mods[m]["loc"]} loc)"]' for m in top]
    for ma in top:
        for mb, n in sorted(medges.get(ma, {}).items()):
            if mb in mid:
                arrow = "-. cycle .->" if ma in cyc and mb in cyc else "-->"
                lines.append(f"  {mid[ma]} {arrow}|{n}| {mid[mb]}" if arrow == "-->" else f"  {mid[ma]} {arrow} {mid[mb]}")

    findings.sort(key=lambda d: ({"R4": 0, "R6": 1, "R11": 1, "R7": 2, "R3": 3, "R1": 4, "R9": 5, "R8": 6, "R5": 7, "R2": 8}.get(d["kind"], 9)))
    for k, d in enumerate(findings, 1):
        d["candidate"] = f"C-{k:03d}"
    tested = set()
    for t, ti in facts.items():
        if ti["test"]:
            tested.add(ti["module"])
            tested |= {facts[x]["module"] for x in edges.get(t, ())}
            d = t.rsplit("/", 1)[0] if "/" in t else ""
            tested |= {facts[x]["module"] for x in res.go_pkg.get(d, [])}       # Go: same-package tests
    summary = {
        "files": len(facts), "sourceFiles": len(src), "testFiles": len(facts) - len(src),
        "loc": sum(i["loc"] for i in src.values()), "modules": len(mods), "importEdges": sum(len({(x.rsplit("/", 1)[0] + "/") if x.endswith(".go") else x for x in v}) for v in edges.values()),
        "byKind": dict(Counter(d["kind"] for d in findings)), "layerRules": len(rules), "git": history is not None,
        "legacySkipped": legacy_skipped, "brownfieldProtect": protect,
        "langs": dict(Counter(i["lang"] for i in facts.values())),
        "noTestModules": sorted(set(mods) - tested),
    }
    data = {"schemaVersion": 1, "root": ".", "thresholds": {"file_lines": t_file, "function_lines": t_func,
            "top_level_defs": t_defs, "fan": t_fan, "dup_lines": t_dup}, "summary": summary,
            "modules": {m: mods[m] for m in sorted(mods)}, "moduleEdges": {a: dict(c) for a, c in medges.items()},
            "files": facts, "edges": {a: sorted({(x.rsplit("/", 1)[0] + "/") if x.endswith(".go") else x for x in b})
                                          for a, b in edges.items() if b},
            "findings": findings, "mermaid": "\n".join(lines)}
    print(f"refactor scan: {len(src)} source files, {summary['loc']} code lines, {len(mods)} modules, "
          f"{summary['importEdges']} import edges" + ("" if history is not None else " (no git history)"))
    if protect:
        print(f"  brownfield protect: {legacy_skipped} legacy file(s) left out (refactor.legacy: false)")
    if not rules:
        print("  no Layer rules table in the plan yet: R6 not checked")
    for k, n in sorted(summary["byKind"].items()):
        print(f"  {k}: {n}")
    for d in findings[:40]:
        print(f"  [{d['candidate']}] {d['kind']} ({d['grade']}) {', '.join(d['paths'][:3])}" + (" …" if len(d["paths"]) > 3 else "") + f" — {d['detail']}")
    if len(findings) > 40:
        print(f"  … {len(findings) - 40} more in the JSON")
    if summary["noTestModules"]:
        print(f"  modules without tests (safety net first): {', '.join(summary['noTestModules'][:15])}"
              + (f" … +{len(summary['noTestModules']) - 15}" if len(summary["noTestModules"]) > 15 else ""))
    if apps.roots:
        print(f"  apps: {', '.join(f'{d} ({m})' for d, m in sorted(apps.roots.items())[:12])}")
    if args.get("--json"):
        os.makedirs(os.path.dirname(os.path.abspath(args["--json"])) or ".", exist_ok=True)
        with open(args["--json"], "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        print(f"  wrote {args['--json']}")
    return data


# ---------------------------------------------------------------- diff (structure)
def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        print(f"cannot read {path}: {e}")
        sys.exit(1)


def apply_moves(path, moves):
    for a, b, _ in moves:
        if path == a:
            return b
        if path.startswith(a.rstrip("/") + "/"):
            return b.rstrip("/") + "/" + path[len(a.rstrip("/")) + 1:]
    return path


def diff(before_p, after_p, plan_p):
    before, after = load(before_p), load(after_p)
    plan = plan_text(plan_p)
    moves = move_map(plan)
    api_ok = approved(plan, r"Approved API changes")
    fail, warn, ok = [], [], []

    # 1. public surface
    afiles = after.get("files", {})

    def visible(f, seen=None):
        """Public names of f plus what it re-exports (`import *`, `export * from`)."""
        seen = seen or set()
        if f in seen or f not in afiles:
            return set()
        seen.add(f)
        names = set(afiles[f].get("public", []))
        for t in afiles[f].get("reexports", []):
            names |= visible(t, seen)
        return names
    after_names = defaultdict(set)
    for f in afiles:
        for n in visible(f):
            after_names[n].add(f)
    for f, i in before.get("files", {}).items():
        if i.get("test"):
            continue
        cur = afiles.get(f)
        cur_names = visible(f) if cur else set()
        for n in i.get("public", []):
            if n in cur_names:
                continue
            key = f"{f}:{n}"
            if key in api_ok or n in api_ok or f in api_ok:
                ok.append(f"public {key} changed (Approved API changes)")
                continue
            dest = apply_moves(f, moves)
            shim_removed = any(a == f and s in ("remove", "removed", "no", "none") for a, _, s in moves)
            if dest != f and (n in visible(dest) or after_names.get(n)):
                if cur and not shim_removed:
                    warn.append(f"public {key} left the old path; the Move map keeps a shim there — the shim does not re-export it")
                else:
                    ok.append(f"public {key} moved to {dest}")
            elif after_names.get(n):
                warn.append(f"public {key} now only in {', '.join(sorted(after_names[n])[:3])} — not in the Move map")
            else:
                fail.append(f"public {key} is gone — not in the Move map or Approved API changes")

    # 2. shims the plan removes must have no importer left
    edges_after = after.get("edges", {})
    importers = defaultdict(list)
    for a, bs in edges_after.items():
        for b in bs:
            importers[b].append(a)
    for a, b, s in moves:
        if s in ("remove", "removed") and (a in afiles or any(f.startswith(a.rstrip("/") + "/") for f in afiles)):
            fail.append(f"{a}: the plan removes this shim but it still exists")
        users = importers.get(a, []) + importers.get(a.rstrip("/") + "/", [])
        if s in ("keep", "kept", "shim", "yes", "") and users:
            warn.append(f"{a}: shim still imported by {len(users)} file(s) ({', '.join(sorted(users)[:3])}) — callers not migrated yet")

    # 3. findings: new cycles / layer violations fail; targeted ones should be gone
    def sig(d):
        return (d["kind"], tuple(sorted(apply_moves(p.split(":")[0], moves) for p in d.get("paths", []))))
    bsig = {sig(d) for d in before.get("findings", [])}
    asig = {sig(d): d for d in after.get("findings", [])}
    for s, d in asig.items():
        if s not in bsig:
            msg = f"new {d['kind']}: {', '.join(d['paths'][:3])} — {d['detail']}"
            (fail if d["kind"] in ("R4", "R6", "R11") else warn).append(msg)
    targeted = [r for r in md_table(plan, r"Findings") if strip_md(r.get("action", "")).lower() not in ("", "keep", "-")
                and strip_md(r.get("story", "")) not in ("", "-")]
    for r in targeted:
        kind = strip_md(r.get("kind", ""))
        paths = [apply_moves(strip_md(p).split(":")[0], moves) for p in re.split(r",\s*|<br>", r.get("paths", "")) if strip_md(p)]
        still = [d for s, d in asig.items() if s[0] == kind and paths and set(paths) & set(s[1])]
        rid = strip_md(r.get("rf", "")) or "?"
        if still:
            warn.append(f"{rid} ({kind}) still reported: {still[0]['detail']}")
        else:
            ok.append(f"{rid} ({kind}) resolved")
    bs, as_ = before.get("summary", {}), after.get("summary", {})
    print(f"refactor diff: before {bs.get('sourceFiles')} files / {bs.get('loc')} loc / {sum(bs.get('byKind', {}).values())} findings"
          f" → after {as_.get('sourceFiles')} files / {as_.get('loc')} loc / {sum(as_.get('byKind', {}).values())} findings")
    for k in sorted(set(bs.get("byKind", {})) | set(as_.get("byKind", {}))):
        print(f"  {k}: {bs.get('byKind', {}).get(k, 0)} → {as_.get('byKind', {}).get(k, 0)}")
    for m in ok[:40]:
        print(f"  ok    {m}")
    for m in warn[:40]:
        print(f"  WARN  {m}")
    for m in fail[:60]:
        print(f"  FAIL  {m}")
    print("VERDICT: " + ("FAIL" if fail else "PASS") + f" ({len(fail)} fail, {len(warn)} warn)")
    return 2 if fail else 0


# ---------------------------------------------------------------- compare (behavior, dev tool reports)
def compare(base_p, after_p, plan_p):
    base, after = load(base_p), load(after_p)
    for r, k in ((base, "baseline"), (after, "after")):
        if r.get("kind") != k:
            print(f"warning: expected kind '{k}', got '{r.get('kind')}'")
    plan = plan_text(plan_p)
    moves = move_map(plan)
    removals = approved(plan, r"Approved removals")
    api_ok = approved(plan, r"Approved API changes")
    fail, pre = [], []

    def tid(t):                    # a test file that moved keeps its tests under the new path
        i = t.get("id", "")
        path, sep, rest = i.partition("::")
        return apply_moves(path, moves) + sep + rest if sep else apply_moves(i, moves)
    after_tests = {t.get("id", ""): t for t in after.get("tests", [])}
    for t in base.get("tests", []):
        if t.get("status") != "passed":
            if t.get("status") == "failed":
                pre.append(t.get("id", ""))
            continue
        i, j = t.get("id", ""), tid(t)
        a = after_tests.get(i) or after_tests.get(j)
        if a and a.get("status") == "passed":
            continue
        if i in removals or j in removals:
            continue
        fail.append(f"test {i}: passed at baseline, {'missing' if not a else a.get('status')} after")
    for key in ("characterization", "interfaces"):
        amap = {x.get("id"): x for x in after.get(key, [])}
        for x in base.get(key, []):
            y = amap.get(x.get("id"))
            if x.get("id") in api_ok:
                continue
            if not y:
                fail.append(f"{key} {x.get('id')}: missing after")
            elif y.get("sha256") != x.get("sha256"):
                fail.append(f"{key} {x.get('id')}: output changed ({x.get('sha256', '')[:10]} → {y.get('sha256', '')[:10]})")
    print(f"refactor compare: {len(base.get('tests', []))} baseline tests, {len(after.get('tests', []))} after, "
          f"{len(base.get('characterization', []))} characterization outputs, {len(base.get('interfaces', []))} interfaces")
    if pre:
        print(f"  pre-existing failures at baseline (not blamed): {len(pre)}")
        for p in pre[:20]:
            print(f"    {p}")
    for m in fail[:80]:
        print(f"  FAIL  {m}")
    print("VERDICT: " + ("FAIL" if fail else "PASS"))
    return 2 if fail else 0


# ---------------------------------------------------------------- main
def parse(argv):
    pos, opts = [], {}
    k = 0
    while k < len(argv):
        a = argv[k]
        if a in ("--json", "--plan", "--paths") and k + 1 < len(argv):
            opts[a] = argv[k + 1]
            k += 2
            continue
        if a.startswith("--"):
            opts[a] = True
        else:
            pos.append(a)
        k += 1
    return pos, opts


def main():
    pos, opts = parse(sys.argv[1:])
    if not pos or pos[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if pos[0] == "scan":
        scan(opts)
        return 0
    if pos[0] == "diff" and len(pos) == 3:
        return diff(pos[1], pos[2], opts.get("--plan"))
    if pos[0] == "compare" and len(pos) == 3:
        return compare(pos[1], pos[2], opts.get("--plan"))
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
