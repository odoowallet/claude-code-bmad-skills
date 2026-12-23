#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — bmad:consolidate checker (read-only, advisory).

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" consolidate_check.py scan [--json FILE]
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" consolidate_check.py compare BASELINE.json AFTER.json [--plan PLAN.md]

scan     Reads migration and test files and lists consolidation candidates with an
         evidence grade (B = read from the files, C = heuristic). Nothing is executed,
         imported, migrated or modified.
           M1 column added then dropped later      M2 table created then dropped later
           M3 table changed in many migrations     M4 data migration (keep or move out)
           M5 migration count above threshold      M6 same column altered repeatedly
           T1 skipped / disabled test              T2 duplicate test name in one file
           T3 test imports a local module that no longer exists
           T4 identical test bodies (Python)       T5 test with no assertion (Python)
compare  Compares the before/after reports the DEV TOOL produced (schema in
         REFERENCE.md §6). Exit 0 = PASS, 2 = FAIL, 1 = bad input. It never runs tests.

PLANNING ONLY. This script reads files; it does not run, build, migrate or test anything.
"""
import ast
import glob
import hashlib
import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", ".pixi", ".tox", "__pycache__",
             "site-packages", "dist", "build", ".next", ".nuxt", "vendor", "coverage",
             ".mypy_cache", ".pytest_cache", "target", ".idea", ".vscode", ".claude"}
MAX_BYTES = 1_000_000


# ---------------------------------------------------------------- config helpers
def config_text():
    for cfg in [os.path.join(ROOT, "bmad-output", "config.yaml")] + glob.glob(os.path.join(ROOT, "*", "config.yaml")):
        if os.path.isfile(cfg):
            try:
                with open(cfg, encoding="utf-8", errors="replace") as f:
                    t = f.read()
                if "output_folder" in t:
                    return t
            except OSError:
                pass
    return ""


CFG = config_text()


def cfg_scalar(key, default):
    m = re.search(r"^\s+" + key + r":\s*['\"]?([^'\"#\n]*?)['\"]?\s*(#.*)?$", CFG, re.M)
    return m.group(1).strip() if m and m.group(1).strip() else default


def cfg_list(key):
    m = re.search(r"^\s+" + key + r":\s*\[([^\]]*)\]", CFG, re.M)
    if not m:
        return []
    return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip().strip("'\"")]


def out_folder():
    m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", CFG, re.M)
    if m and "{{" not in m.group(1):
        return os.path.join(ROOT, m.group(1))
    return os.path.join(ROOT, "bmad-output")


OUT = out_folder()


def walk(top):
    for d, dirs, files in os.walk(top):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not os.path.realpath(os.path.join(d, x)) == os.path.realpath(OUT)]
        for f in files:
            yield os.path.join(d, f)


def read(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


def rel(p):
    return os.path.relpath(p, ROOT)


# ---------------------------------------------------------------- migrations
MIG_DIR_RE = re.compile(r"(^|/)(migrations|migrate|migration|alembic/versions|versions|database/migrations|supabase/migrations)(/|$)")
MIG_EXT = (".py", ".rb", ".sql", ".js", ".ts", ".php", ".cs", ".go", ".kt", ".java", ".exs")


def is_migration(path):
    r = rel(path).replace(os.sep, "/")
    if not r.endswith(MIG_EXT) or os.path.basename(r) in ("__init__.py", "env.py", "script.py.mako"):
        return False
    if os.path.basename(r).startswith(("test_", "conftest")):
        return False
    return bool(MIG_DIR_RE.search(os.path.dirname(r)))


def migration_files():
    dirs = cfg_list("migration_dirs")
    tops = [os.path.join(ROOT, d) for d in dirs] if dirs else [ROOT]
    files = []
    for t in tops:
        if os.path.isfile(t):
            files.append(t)
            continue
        for p in walk(t):
            if dirs or is_migration(p):
                if p.endswith(MIG_EXT):
                    files.append(p)
    return sorted(set(files), key=lambda p: rel(p))


Q = r"['\"`:]?"
NAME = r"([A-Za-z_][\w.]*)"
OPS = [
    # (op, table group, column group, regex)
    ("create_table", 1, None, re.compile(r"create\s+table\s+(?:if\s+not\s+exists\s+)?[`\"\[]?" + NAME, re.I)),
    ("drop_table", 1, None, re.compile(r"drop\s+table\s+(?:if\s+exists\s+)?[`\"\[]?" + NAME, re.I)),
    ("add_column", 1, 2, re.compile(r"alter\s+table\s+(?:only\s+)?[`\"\[]?" + NAME + r"[`\"\]]?\s+add\s+(?:column\s+)?(?:if\s+not\s+exists\s+)?[`\"\[]?" + NAME, re.I)),
    ("drop_column", 1, 2, re.compile(r"alter\s+table\s+(?:only\s+)?[`\"\[]?" + NAME + r"[`\"\]]?\s+drop\s+(?:column\s+)?(?:if\s+exists\s+)?[`\"\[]?" + NAME, re.I)),
    ("alter_column", 1, 2, re.compile(r"alter\s+table\s+(?:only\s+)?[`\"\[]?" + NAME + r"[`\"\]]?\s+alter\s+(?:column\s+)?[`\"\[]?" + NAME, re.I)),
    # Django
    ("create_table", 1, None, re.compile(r"migrations\.CreateModel\(\s*name\s*=\s*['\"](\w+)")),
    ("drop_table", 1, None, re.compile(r"migrations\.DeleteModel\(\s*name\s*=\s*['\"](\w+)")),
    ("add_column", 1, 2, re.compile(r"migrations\.AddField\(\s*model_name\s*=\s*['\"](\w+)['\"]\s*,\s*name\s*=\s*['\"](\w+)")),
    ("drop_column", 1, 2, re.compile(r"migrations\.RemoveField\(\s*model_name\s*=\s*['\"](\w+)['\"]\s*,\s*name\s*=\s*['\"](\w+)")),
    ("alter_column", 1, 2, re.compile(r"migrations\.(?:AlterField|RenameField)\(\s*model_name\s*=\s*['\"](\w+)['\"]\s*,\s*(?:old_)?name\s*=\s*['\"](\w+)")),
    # Rails
    ("create_table", 1, None, re.compile(r"\bcreate_table\s*\(?\s*:(\w+)")),
    ("drop_table", 1, None, re.compile(r"\bdrop_table\s*\(?\s*:(\w+)")),
    ("add_column", 1, 2, re.compile(r"\badd_column\s*\(?\s*:(\w+)\s*,\s*:(\w+)")),
    ("drop_column", 1, 2, re.compile(r"\bremove_column\s*\(?\s*:(\w+)\s*,\s*:(\w+)")),
    ("alter_column", 1, 2, re.compile(r"\b(?:change_column|rename_column)\s*\(?\s*:(\w+)\s*,\s*:(\w+)")),
    # Alembic
    ("create_table", 1, None, re.compile(r"op\.create_table\(\s*['\"](\w+)")),
    ("drop_table", 1, None, re.compile(r"op\.drop_table\(\s*['\"](\w+)")),
    ("add_column", 1, 2, re.compile(r"op\.add_column\(\s*['\"](\w+)['\"]\s*,\s*sa\.Column\(\s*['\"](\w+)")),
    ("drop_column", 1, 2, re.compile(r"op\.drop_column\(\s*['\"](\w+)['\"]\s*,\s*['\"](\w+)")),
    ("alter_column", 1, 2, re.compile(r"op\.alter_column\(\s*['\"](\w+)['\"]\s*,\s*['\"](\w+)")),
    # Laravel / Knex (table level only)
    ("create_table", 1, None, re.compile(r"(?:Schema::create|\.createTable)\(\s*['\"](\w+)")),
    ("drop_table", 1, None, re.compile(r"(?:Schema::drop(?:IfExists)?|\.dropTable(?:IfExists)?)\(\s*['\"](\w+)")),
    ("alter_table", 1, None, re.compile(r"(?:Schema::table|\.alterTable|\.table)\(\s*['\"](\w+)")),
]
DATA_RE = re.compile(r"migrations\.RunPython|migrations\.RunSQL|op\.execute\(|\bexecute\s*\(?\s*['\"<]|"
                     r"^\s*(insert\s+into|update\s+\w+\s+set|delete\s+from)\b|\bDB::(?:table|statement)\(|\.insert\(|knex\.raw\(", re.I | re.M)


def norm(name):
    return name.split(".")[-1].strip("`\"[]").lower()


NOT_COLUMN = {"constraint", "index", "primary", "foreign", "unique", "check", "key", "default",
              "not", "null", "column", "if", "exists", "only", "set", "type", "exclude", "partition"}


def is_down(path):
    """Down / rollback files (golang-migrate, dbmate-style pairs) reverse an up migration."""
    b = os.path.basename(path).lower()
    return bool(re.search(r"(^|[._-])down\.(sql|js|ts|go)$", b) or ".down." in b or b.startswith("down."))


def forward_only(text):
    """Drop the rollback half of a migration so a downgrade is not read as a later change."""
    m = re.search(r"^\s*def\s+downgrade\b", text, re.M)          # Alembic
    if m:
        return text[:m.start()]
    if re.search(r"^\s*def\s+up\b", text, re.M):                  # Rails up/down
        m = re.search(r"^\s*def\s+down\b", text, re.M)
        if m:
            return text[:m.start()]
    m = re.search(r"^\s*(?:public\s+function\s+down|exports\.down|export\s+async\s+function\s+down|async\s+down\s*\()", text, re.M)
    if m:                                                          # Laravel / Knex / TypeORM
        return text[:m.start()]
    m = re.search(r"^--\s*\+migrate\s+Down|^--\s*migrate:down", text, re.M | re.I)
    if m:                                                          # sql-migrate / dbmate single file
        return text[:m.start()]
    return text


def scan_migrations(findings, threshold, alter_n):
    all_files = migration_files()
    files = [f for f in all_files if not is_down(f)]
    ops = []  # (index, file, op, table, column)
    data = []
    for i, f in enumerate(files):
        t = read(f)
        if t is None:
            continue
        t = forward_only(t)
        for op, tg, cg, rx in OPS:
            for m in rx.finditer(t):
                col = norm(m.group(cg)) if cg else None
                if col in NOT_COLUMN:
                    continue
                ops.append((i, f, op, norm(m.group(tg)), col))
        if DATA_RE.search(t):
            data.append(f)
    added, created = {}, {}
    table_files = defaultdict(set)
    col_alters = defaultdict(set)
    for i, f, op, tb, col in ops:
        table_files[tb].add(f)
        if op == "add_column":
            added[(tb, col)] = f
        elif op == "drop_column" and (tb, col) in added and added[(tb, col)] != f:
            findings.append(("M1", "B", f"column {tb}.{col} added in {rel(added[(tb, col)])} and dropped in {rel(f)} — both cancel out in a squash", [rel(added[(tb, col)]), rel(f)]))
        elif op == "create_table":
            created[tb] = f
        elif op == "drop_table" and tb in created and created[tb] != f:
            findings.append(("M2", "B", f"table {tb} created in {rel(created[tb])} and dropped in {rel(f)}", [rel(created[tb]), rel(f)]))
        elif op == "alter_column":
            col_alters[(tb, col)].add(f)
    for tb, fs in sorted(table_files.items()):
        if len(fs) >= alter_n:
            findings.append(("M3", "B", f"table {tb} is changed in {len(fs)} migrations — squash candidate", sorted(rel(x) for x in fs)))
    for (tb, col), fs in sorted(col_alters.items()):
        if len(fs) >= 3:
            findings.append(("M6", "B", f"column {tb}.{col} altered in {len(fs)} migrations", sorted(rel(x) for x in fs)))
    for f in data:
        findings.append(("M4", "C", f"{rel(f)} looks like a data migration — keep it, or move it to a one-off script, never drop it silently", [rel(f)]))
    if len(files) > threshold:
        downs = len(all_files) - len(files)
        findings.append(("M5", "B", f"{len(files)} forward migrations{f' (+{downs} down files)' if downs else ''} (threshold {threshold}) — baseline squash candidate up to the release every environment has applied", []))
    return all_files


# ---------------------------------------------------------------- tests
TEST_NAME_RE = re.compile(r"(^|/)(tests?|__tests__|spec|specs|e2e|cypress|playwright)(/|$)|(^|/)test_[^/]+\.py$|_test\.(py|go|rb)$|\.(test|spec)\.[cm]?[jt]sx?$|_spec\.rb$|Tests?\.(cs|java|kt)$")
SKIP_RE = re.compile(r"@pytest\.mark\.(skip|xfail)\b|@unittest\.skip\b|\bpytest\.skip\(|\b(it|test|describe|context)\.(skip|todo)\s*\(|\bx(it|describe|test)\s*\(|\bt\.[Ss]kip(Now|f)?\(|@Disabled\b|@Ignore\b|\[Ignore\]|\bSkip\s*=\s*\"")
RB_SKIP_RE = re.compile(r"^\s*(skip|pending)\b(\s*['\"(]|\s*$)|^\s*x(it|describe|context|specify)\b")
# first argument is an expression, not a reason string: Playwright test.skip(cond, "why"), pytest.skip(...) under a guard
COND_ARG_RE = re.compile(r"(?<!mark)\.skip\(\s*(?!reason\s*=|msg\s*=)[^'\"`)\s]")
JS_NAME_RE = re.compile(r"\b(?:it|test)\s*\(\s*(['\"`])(.+?)\1")
PY_IMPORT_RE = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", re.M)
JS_IMPORT_RE = re.compile(r"(?:from\s+|require\(\s*|import\(\s*)['\"](\.{1,2}/[^'\"]+)['\"]")
JS_EXT = ("", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".json", "/index.js", "/index.ts", "/index.tsx", "/index.jsx")


def is_test(path):
    r = rel(path).replace(os.sep, "/")
    return bool(TEST_NAME_RE.search(r)) and r.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".rb", ".go", ".cs", ".java", ".kt", ".php"))


def test_files():
    dirs = cfg_list("test_dirs")
    tops = [os.path.join(ROOT, d) for d in dirs] if dirs else [ROOT]
    out = []
    for t in tops:
        for p in walk(t):
            if is_test(p) and not is_migration(p):
                out.append(p)
    return sorted(set(out), key=rel)


def local_top_packages():
    tops = set()
    for base in (ROOT, os.path.join(ROOT, "src")):
        try:
            for n in os.listdir(base):
                p = os.path.join(base, n)
                if n not in SKIP_DIRS and (os.path.isfile(os.path.join(p, "__init__.py")) or (os.path.isdir(p) and glob.glob(os.path.join(p, "*.py")))):
                    tops.add(n)
                elif n.endswith(".py"):
                    tops.add(n[:-3])
        except OSError:
            pass
    return tops


def py_module_exists(mod, test_path):
    parts = mod.split(".")
    bases = [ROOT, os.path.join(ROOT, "src"), os.path.dirname(test_path)]
    for b in bases:
        p = os.path.join(b, *parts)
        if os.path.isfile(p + ".py") or os.path.isdir(p) or glob.glob(p + ".*.so") or os.path.isfile(p + ".pyi"):
            return True
    return False


def has_assert(fn):
    for n in ast.walk(fn):
        if isinstance(n, ast.Assert):
            return True
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            if name.startswith(("assert", "expect", "raises", "fail", "verify", "check")) or name in ("warns", "approx"):
                return True
        if isinstance(n, ast.With):
            for it in n.items:
                c = it.context_expr
                if isinstance(c, ast.Call):
                    f = c.func
                    name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
                    if name in ("raises", "warns", "assertRaises", "assertRaisesRegex", "assertLogs", "deprecated_call"):
                        return True
    return False


COND_SKIPS = [0]


def scan_tests(findings):
    files = test_files()
    tops = local_top_packages()
    bodies = defaultdict(list)
    cond_skips = COND_SKIPS
    for f in files:
        t = read(f)
        if t is None:
            continue
        r = rel(f)
        lines = t.splitlines()
        for ln, line in enumerate(lines, 1):
            if SKIP_RE.search(line) or (f.endswith(".rb") and RB_SKIP_RE.search(line)):
                k = ln - 2
                while k >= 0 and not lines[k].strip():
                    k -= 1
                prev = lines[k] if k >= 0 else ""
                # a skip guarded by a condition (missing env var, short mode, platform, missing
                # tool) is a deliberate environment guard, not a disabled test: count it only
                if (re.search(r"\bif\b|\bunless\b|skipif|skipIf|skipUnless|\?\s*\w*\.skip|\.skip\(\s*$", line) or COND_ARG_RE.search(line)
                        or re.search(r"\b(if|unless|catch|except|rescue)\b.*[{:]\s*$|\bif\b.*\)\s*$|^\s*(}\s*)?(catch|except|rescue|else)\b", prev)):
                    cond_skips[0] += 1
                    continue
                if re.search(r"\bt\.[Ss]kip|\bpytest\.skip\(|\btest\.skip\(\s*['\"`]", line) and not line.lstrip().startswith("@"):
                    # runtime skip call: may sit inside a guard the line-level check missed
                    findings.append(("T1", "C", f"{r}:{ln} runtime skip — check whether it is an environment guard or a disabled test", [f"{r}:{ln}"]))
                    continue
                findings.append(("T1", "B", f"{r}:{ln} skipped or disabled test — fix, delete with a reason, or keep with an owner and a re-enable trigger", [f"{r}:{ln}"]))
        if f.endswith(".py"):
            try:
                tree = ast.parse(t)
            except SyntaxError:
                continue
            seen = defaultdict(list)
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    scope = node.name
                    members = node.body
                elif isinstance(node, ast.Module):
                    scope = "<module>"
                    members = node.body
                else:
                    continue
                for fn in members:
                    if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name.startswith("test"):
                        seen[(scope, fn.name)].append(fn.lineno)
                        body = "".join(ast.dump(s) for s in fn.body)
                        if len(fn.body) >= 3:
                            bodies[hashlib.sha1(body.encode()).hexdigest()].append(f"{r}::{scope + '::' if scope != '<module>' else ''}{fn.name}")
                        if not has_assert(fn):
                            findings.append(("T5", "C", f"{r}:{fn.lineno} {fn.name} has no assertion — it can only fail by crashing", [f"{r}:{fn.lineno}"]))
            for (scope, name), lines in seen.items():
                if len(lines) > 1:
                    findings.append(("T2", "B", f"{r}: {name} defined {len(lines)} times (lines {', '.join(map(str, lines))}) — only the last one runs", [f"{r}:{x}" for x in lines]))
            for m in PY_IMPORT_RE.finditer(t):
                mod = m.group(1) or m.group(2)
                if mod and not mod.startswith(".") and mod.split(".")[0] in tops and not py_module_exists(mod, f):
                    findings.append(("T3", "B", f"{r} imports {mod}, which no longer exists in the repo — the test targets removed code", [r]))
        else:
            names = defaultdict(int)
            for m in JS_NAME_RE.finditer(t):
                names[m.group(2)] += 1
            for n, c in names.items():
                if c > 1 and len(n.strip("\\ ")) >= 3:
                    findings.append(("T2", "C", f"{r}: test name '{n}' appears {c} times — duplicate or copy-paste (check the describe blocks)", [r]))
            for m in JS_IMPORT_RE.finditer(t):
                target = os.path.normpath(os.path.join(os.path.dirname(f), m.group(1)))
                if not any(os.path.exists(target + e) for e in JS_EXT):
                    findings.append(("T3", "B", f"{r} imports {m.group(1)}, which no longer exists — the test targets removed code", [r]))
    for h, ids in bodies.items():
        if len(ids) > 1:
            findings.append(("T4", "B", f"identical test bodies: {', '.join(ids)} — keep one, or parametrize", ids))
    return files


# ---------------------------------------------------------------- scan
def cmd_scan(args):
    real = None
    if "--json" in args:
        i = args.index("--json")
        if i + 1 >= len(args):
            print("--json needs a file path", file=sys.stderr)
            return 1
        path = os.path.join(ROOT, args[i + 1]) if not os.path.isabs(args[i + 1]) else args[i + 1]
        real = os.path.realpath(path)
        if not real.startswith(os.path.realpath(OUT) + os.sep):
            print(f"--json must point inside the output folder ({rel(OUT)}/)", file=sys.stderr)
            return 1
    try:
        threshold = int(cfg_scalar("migration_threshold", "50"))
        alter_n = int(cfg_scalar("table_change_threshold", "4"))
    except ValueError:
        threshold, alter_n = 50, 4
    findings = []
    migs = scan_migrations(findings, threshold, alter_n)
    tests = scan_tests(findings)
    order = {k: i for i, k in enumerate(["M1", "M2", "M6", "M3", "M5", "M4", "T2", "T3", "T4", "T1", "T5"])}
    findings.sort(key=lambda x: (order.get(x[0], 99), x[2]))
    print(f"consolidate scan — {len(migs)} migration file(s), {len(tests)} test file(s) (read-only)")
    counts = defaultdict(int)
    for k, *_ in findings:
        counts[k] += 1
    if counts:
        print("summary: " + ", ".join(f"{k}={counts[k]}" for k in sorted(counts, key=lambda k: order.get(k, 99))))
    if COND_SKIPS[0]:
        print(f"note: {COND_SKIPS[0]} conditional skip(s) (env var, short mode, platform guards) not listed — they are deliberate guards")
    for k, grade, msg, _ in findings:
        print(f"  [{k}][{grade}] {msg}")
    if not findings:
        print("  no candidates found")
    if real:
        os.makedirs(os.path.dirname(real), exist_ok=True)
        with open(real, "w", encoding="utf-8") as fh:
            json.dump({"schemaVersion": 1, "root": ROOT, "migrations": [rel(x) for x in migs],
                       "tests": [rel(x) for x in tests],
                       "findings": [{"kind": k, "grade": g, "message": m, "paths": p} for k, g, m, p in findings]},
                      fh, indent=2)
        print(f"wrote {rel(real)}")
    return 0


# ---------------------------------------------------------------- compare
def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        print(f"cannot read {path}: {e}", file=sys.stderr)
        return None
    if not isinstance(d, dict) or "tests" not in d:
        print(f"{path}: not a consolidation report (REFERENCE.md §6)", file=sys.stderr)
        return None
    return d


def approved_removals(plan_path):
    """Test ids (or path prefixes) listed in the plan's Approved removals table, plus replacements."""
    removed, replaced = set(), {}
    if not plan_path:
        return removed, replaced
    t = read(plan_path) or ""
    sec = re.search(r"^#+[^\n]*Approved removals[^\n]*\n(.*?)(?=^#+\s|\Z)", t, re.M | re.S)
    if not sec:
        return removed, replaced
    for line in sec.group(1).splitlines():
        if not line.lstrip().startswith("|") or re.match(r"^\s*\|[\s:|-]+\|\s*$", line):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0].lower() in ("test", "test id") or "{{" in cells[0] or not cells[0]:
            continue
        removed.add(cells[0])
        if len(cells) >= 4 and cells[3] and cells[3] not in ("-", "—", "none"):
            replaced[cells[0]] = cells[3]
    return removed, replaced


def is_approved(tid, removed):
    return any(tid == r or tid.startswith(r.rstrip("*")) and r.endswith("*") or tid.startswith(r + "::") for r in removed)


def cmd_compare(args):
    if len(args) < 2:
        print(__doc__)
        return 1
    base, after = load(args[0]), load(args[1])
    if base is None or after is None:
        return 1
    plan = None
    if "--plan" in args:
        i = args.index("--plan")
        plan = args[i + 1] if i + 1 < len(args) else None
    removed, replaced = approved_removals(plan)
    fails, warns = [], []

    # schema
    bs, as_ = base.get("schema") or {}, after.get("schema") or {}
    if bs.get("sha256") and as_.get("sha256"):
        if bs["sha256"] != as_["sha256"]:
            fails.append(f"schema differs: baseline {bs['sha256'][:12]} ≠ after {as_['sha256'][:12]} (diff {bs.get('dumpFile', '?')} vs {as_.get('dumpFile', '?')})")
    else:
        warns.append("schema hash missing in one report — schema equality not proven")
    ap = after.get("upgradeFromCurrent")
    if ap is not None and ap.get("result") not in ("no-op", "ok", "noop"):
        fails.append(f"upgrade from the current production head did not end as a no-op ({ap.get('result')})")
    elif ap is None and (base.get("kind") == "baseline" and after.get("migrationsChanged")):
        warns.append("migrations changed but after.upgradeFromCurrent is missing — upgrade path on a production copy not proven")

    bt = {t["id"]: t.get("status") for t in base.get("tests", []) if "id" in t}
    at = {t["id"]: t.get("status") for t in after.get("tests", []) if "id" in t}
    pre_broken = sorted(k for k, v in bt.items() if v not in ("passed", "pass", "ok"))
    for tid, st in sorted(bt.items()):
        if st not in ("passed", "pass", "ok"):
            continue
        a = at.get(tid)
        if a is None:
            if is_approved(tid, removed):
                continue
            fails.append(f"{tid}: passed at baseline, missing after, not in Approved removals")
        elif a not in ("passed", "pass", "ok"):
            fails.append(f"{tid}: passed at baseline, {a} after")
    for tid, st in sorted(at.items()):
        if tid not in bt and st not in ("passed", "pass", "ok"):
            fails.append(f"{tid}: new test, {st}")
    for r, rep in replaced.items():
        for x in re.split(r"[,\s]+", rep):
            if x and x not in at and not any(k.startswith(x) for k in at):
                fails.append(f"replacement {x} for {r} not found in the after report")

    # AC coverage
    def cov(d):
        m = {}
        for c in d.get("acCoverage", []) or []:
            m[(str(c.get("story")), str(c.get("ac")))] = set(c.get("tests") or [])
        return m
    bc, ac = cov(base), cov(after)
    if not bc:
        warns.append("baseline has no acCoverage — AC protection not checked")
    for key, tests in sorted(bc.items()):
        if not tests:
            continue
        live = {t for t in ac.get(key, set()) if at.get(t) in ("passed", "pass", "ok")}
        if not live:
            fails.append(f"story {key[0]} AC {key[1]}: protected at baseline ({len(tests)} test(s)), no passing test after")

    print(f"consolidate compare — baseline {len(bt)} test(s), after {len(at)} test(s), approved removals {len(removed)}")
    if pre_broken:
        print(f"pre-existing (not caused by consolidation): {len(pre_broken)} test(s) not passing at baseline")
    for w in warns:
        print(f"  WARN {w}")
    for f in fails:
        print(f"  FAIL {f}")
    print("verdict: " + ("FAIL" if fails else "PASS"))
    return 2 if fails else 0


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if a[0] == "scan":
        return cmd_scan(a[1:])
    if a[0] == "compare":
        return cmd_compare(a[1:])
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
