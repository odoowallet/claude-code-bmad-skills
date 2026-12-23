#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — system setup map + flow catalog check (read-only).

Reads <output>/system-setup.md and <output>/flow-catalog.md (either may be missing) and reports:
  system-setup.md, table under "## Setup items"
    | ID | Layer | What must be set | Required | Default | Made by | After | Affects flows | Source |
  - ids S-NN unique; layer L0–L6; a maker in the grammar (screen: app:/route · seed · env: NAME ·
    cli: … · migration · outside: … · runtime · CQ-NNN; "screen: … · runtime", "· seed (…)" and
    "· J-00 step N" may follow a screen maker);
  - every "After" id exists and the order has no cycle; prints the whole setup order;
  - a source on every row ([Source: path:line], a document, [Inference] or [Broken: …]);
  - secrets: no value next to a secret-looking name in Setup items or Settings (Default / Values
    must be empty or "secret, set by <who>"), no credential inside a URL anywhere in the file;
  - a screen item a flow needs (Needs setup) is a real step of a setup journey once journeys.md
    exists ("J-00 step N": the journey and its step N exist); a pure runtime item is never in J-00;
  - [Broken: …] markers are counted and need a "## Code findings" section.
  flow-catalog.md, table under "## Flows"
    | ID | Flow | Module | Actor | Starts at | Ends when | Priority | Needs setup | Spec | Code alias | BP | Journey | Source |
    (Spec is optional)
  - ids F-NN unique, names unique, priority critical / important / nice, at least one critical;
  - names read like the business (no camelCase, snake_case, paths, Controller / Handler);
  - each Needs setup id says why: "S-02 (guard: path:line)" or "S-02 [Inference]";
  - Needs setup / Affects flows ids exist; BP-NNN files and J-NN journeys exist when named;
  - share of [Inference] names (over 30 % → confirm the names with the user before journeys).
Exit 0 = PASS, 1 = FAIL, 2 = CONCERNS. Cells may be written in backticks.

Usage:
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/setup-map/scripts/setup_check.py" [output-folder] [--json]
"""
import glob
import importlib.util
import json
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
_spec = importlib.util.spec_from_file_location("bmad_setup_mask", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "scripts", "mask.py"))
MASK = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(MASK)

LAYERS = {f"L{i}" for i in range(7)}
ACCOUNT_NAME = re.compile(r"\b(accounts?|admin\w*|password|login|superuser|root|tài khoản|mật khẩu|quản trị)\b", re.I)
ACCOUNT_ROW = re.compile(r"\b(admin\w*|users?|login|superuser|root|user account|tài khoản người dùng|người dùng|quản trị)\b", re.I)
MAKER = re.compile(r"^(screen:\s*\S+|seeds?\b|env:\s*\S+|cli:\s*\S|migrations?\b|outside:\s*\S|runtime\b|CQ-\d+)", re.I)
EMPTY = {"", "-", "—", "–", "none", "n/a"}

def rel(p):
    try:
        return os.path.relpath(p, ROOT)
    except ValueError:  # another drive on Windows
        return p


def out_dir(arg):
    if arg:
        return arg if os.path.isabs(arg) else os.path.join(ROOT, arg)
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        if not c.endswith(os.path.join("bmad-output", "config.yaml")) and not re.search(r"^bmad_version:", t, re.M):
            continue  # another tool's config.yaml (same rule as setup-discover.sh)
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        if m and "{{" not in m.group(1):
            p = re.sub(r"^\{project-root\}/?", "", m.group(1))
            return p if os.path.isabs(p) else os.path.join(ROOT, p)
    return os.path.join(ROOT, "bmad-output")


def read(path):
    try:
        return open(path, encoding="utf-8").read()
    except OSError:
        return None


def clean(cell):
    return re.sub(r"\s+", " ", cell.replace("`", "")).strip()


def table(text, heading):
    """Rows of the first markdown table under '## <heading>' → list of dicts keyed by lower-case header."""
    m = re.search(r"^##\s+" + re.escape(heading) + r"\b[^\n]*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M | re.I)
    if not m:
        return None
    body = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S)
    lines = [ln.strip() for ln in body.splitlines() if ln.strip().startswith("|")]
    if len(lines) < 2:
        return []
    head = [c.strip().lower() for c in lines[0].strip("|").split("|")]
    rows = []
    for ln in lines[1:]:
        cells = [clean(c) for c in ln.strip("|").split("|")]
        if all(set(c) <= set("-: ") for c in cells):
            continue
        cells += [""] * (len(head) - len(cells))
        rows.append(dict(zip(head, cells)))
    return rows


def ids(cell, prefix):
    return re.findall(prefix + r"-\d+", cell or "")


REPEAT_HEAD = re.compile(r"^\s*[-*]?\s*\*\*(?:Repeat step|Lặp lại bước)\s+\d+[^*]*\*\*:?.*$", re.M | re.I)


def strip_repeats(body):
    cut = []
    for m in REPEAT_HEAD.finditer(body):
        seen_tbl, used = False, 0
        for ln in body[m.end():].splitlines(keepends=True):
            if not ln.strip():
                if seen_tbl:
                    break
                used += len(ln)
                continue
            if not ln.lstrip().startswith("|"):
                break
            seen_tbl = True
            used += len(ln)
        cut.append((m.start(), m.end() + used))
    for a, b in reversed(cut):
        body = body[:a] + body[b:]
    return body


def journey_steps(text):
    """journeys.md → {J-NN: {step numbers}} (excluding Repeat step data tables)."""
    out = {}
    parts = re.split(r"^##\s+(J-\d+)\b[^\n]*$", text or "", flags=re.M)
    for i in range(1, len(parts) - 1, 2):
        body = re.split(r"^##\s", parts[i + 1], maxsplit=1, flags=re.M)[0]   # ends at any ## heading
        out[parts[i]] = {int(n) for n in re.findall(r"^\|\s*(\d+)\s*\|", strip_repeats(body), re.M)}
    return out


def topo(items):
    """Order S-ids by their After lists; returns (order, cycle_members)."""
    deps = {i["id"]: [d for d in ids(i.get("after"), "S") if d != i["id"]] for i in items}
    rank = {i["id"]: (int(i["layer"][1:]) if i["layer"] in LAYERS else 9, int(i["id"][2:])) for i in items}
    order, done, left = [], set(), set(deps)
    while left:
        ready = sorted((s for s in left if all(d in done or d not in deps for d in deps[s])), key=lambda s: rank[s])
        if not ready:
            return order, sorted(left)
        order.append(ready[0])
        done.add(ready[0])
        left.discard(ready[0])
    return order, []


def account_default_leaks(cell, what=""):
    """True when the Default of an account row holds what looks like a password.
    'admin@x.com / Admin@123', 'admin / admin', 'root / 123456' leak; 'password: secret, set by ops',
    'email: admin@x.com', 'sales_staff', 'ROLE_STAFF', 'db/seeds/admin.ts', 'Asia/Ho_Chi_Minh' do not."""
    v = clean(cell)
    if v.lower() in EMPTY or MASK.is_secret_ok(v):
        return False
    v = re.sub(r"(?i)\b(password|mật khẩu|pw|pass)\s*:\s*secret\s*,\s*(set by|do)\s+[^,;/]+", " ", v)
    parts = [x.strip("`\"'()[]{},;. ") for x in re.split(r"\s+/\s+|[,;]|\s+", v)]
    halves = [x.strip("`\"' ") for x in re.split(r"\s+/\s+", v)]
    logins = [n for n, x in enumerate(halves) if MASK.EMAIL.match(x) or x.lower() in MASK.ADMIN_NAMES]
    # judged only when the cell holds a login or the row is about an account / password:
    # 'php artisan db:seed', '0001_initial', a URL, 'Max users per branch | 1000' are not accounts
    if not logins and not ACCOUNT_NAME.search(what or ""):
        return False
    parts = [x for x in parts if x and not x.endswith(":") and not MASK.EMAIL.match(x)
             and not MASK.DOC_REF.search(x) and not MASK.is_code_ref(x) and not MASK.is_key_value(x)
             and "://" not in x and not x.startswith("-") and not re.search(r"\w:\w", x)
             and not re.fullmatch(r"\d+_\w+", x)]
    for x in parts:
        if MASK.value_level(x, what or "password") == "fail":
            return True
    # 'admin / admin', 'root / root': a login followed by a common password
    return bool(logins) and any(n > logins[0] and h.lower() in MASK.COMMON_PW for n, h in enumerate(halves))


def secret_level(value, name=""):
    """'fail' when a cell next to a secret-looking name holds what looks like the secret itself,
    'concern' when it holds something else that is not clearly harmless, None when fine.
    A bare number is harmless only when the name is a setting about the secret (…_MIN_LENGTH)."""
    v = clean(value)
    if v.lower() in EMPTY:
        return None
    return MASK.value_level(v, name)


def main(argv):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    args = [a for a in argv if not a.startswith("--")]
    out = out_dir(args[0] if args else None)
    fail, concern, notes = [], [], []
    setup_txt = read(os.path.join(out, "system-setup.md"))
    cat_txt = read(os.path.join(out, "flow-catalog.md"))
    journeys_txt = read(os.path.join(out, "journeys.md"))
    if setup_txt is None and cat_txt is None:
        print(f"no system-setup.md and no flow-catalog.md in {rel(out)}: run bmad:setup-map")
        return 1

    # ---- flow catalog ------------------------------------------------------------------------
    flows = []
    if cat_txt is not None:
        rows = table(cat_txt, "Flows")
        if rows is None:
            fail.append("flow-catalog.md: no '## Flows' table")
            rows = []
        for r in rows:
            m = re.search(r"F-\d+", r.get("id", ""))
            if not m:
                fail.append(f"flow-catalog.md: row without an F-NN id: {r.get('flow', '?')}")
                continue
            flows.append({**r, "id": m.group(0)})
    flow_ids = {f["id"] for f in flows}

    # ---- setup items -------------------------------------------------------------------------
    items = []
    if setup_txt is not None:
        rows = table(setup_txt, "Setup items")
        if rows is None:
            fail.append("system-setup.md: no '## Setup items' table")
            rows = []
        for r in rows:
            m = re.search(r"S-\d+", r.get("id", ""))
            if not m:
                fail.append(f"system-setup.md: row without an S-NN id: {r.get('what must be set', '?')}")
                continue
            lm = re.search(r"\bL([0-6])\b", r.get("layer", ""))
            items.append({**r, "id": m.group(0), "layer": "L" + lm.group(1) if lm else ""})
    item_ids = [i["id"] for i in items]
    for d in sorted({x for x in item_ids if item_ids.count(x) > 1}):
        fail.append(f"system-setup.md: {d} used twice")
    by_id = {i["id"]: i for i in items}
    steps = journey_steps(journeys_txt) if journeys_txt is not None else {}
    # only flows that a journey was written for put items into J-00
    needed = {s for f in flows if ids(f.get("journey"), "J") for s in ids(f.get("needs setup"), "S")}

    for i in items:
        sid, what = i["id"], i.get("what must be set", "")
        label = f"{sid} {what}"
        if i["layer"] not in LAYERS:
            fail.append(f"{label}: layer must be L0–L6")
        maker = i.get("made by", "")
        ml = maker.lower()
        if ml in EMPTY:
            (fail if i.get("required", "").lower().startswith("yes") else concern).append(f"{label}: no maker (Made by)")
        elif not MAKER.match(maker):
            concern.append(f"{label}: maker '{maker}' is not screen: / seed / env: / cli: / migration / outside: / runtime / CQ-NNN")
        src = i.get("source", "")
        if src.lower() in EMPTY:
            concern.append(f"{label}: no source ([Source: path:line], [Inference] or [Broken: …])")
        for d in ids(i.get("after"), "S"):
            if d not in by_id:
                fail.append(f"{label}: After names {d}, which does not exist")
        for f in ids(i.get("affects flows"), "F"):
            if flows and f not in flow_ids:
                concern.append(f"{label}: Affects {f}, not in flow-catalog.md")
        lvl = secret_level(i.get("default", ""), what) if MASK.is_secret_name(what) else None
        if lvl:
            (fail if lvl == "fail" else concern).append(
                f"{label}: the Default next to a secret-looking name may be the secret: if it is, write "
                "exactly 'secret, set by <who>' (never ask for it); if it is a setting about the secret, ignore this")
        # an account row (first admin, users) names no secret word but its Default can hold one
        if not lvl and (i["layer"] in ("L1", "L4") or ACCOUNT_ROW.search(what)):
            if account_default_leaks(i.get("default", ""), what):
                fail.append(f"{label}: the Default of an account row holds what looks like a password: keep the "
                            "login name only and write 'password: secret, set by <who>'")
        linked = re.search(r"(J-\d+)\s+step\s+(\d+)", maker)
        if ml.startswith("runtime"):
            if linked:
                concern.append(f"{label}: 'runtime' has no screen, so it cannot be {linked.group(0)}; write 'screen: <route> · runtime'")
            notes.append(f"{label}: stored only in the database: "
                         + ("never ask for its value (secret)" if MASK.is_secret_name(what) else "the user gives its value, else a CQ"))
        if re.match(r"CQ-\d+", maker, re.I):
            notes.append(f"{label}: open question {maker.split()[0]}")
        if journeys_txt is not None and ml.startswith("screen:") and sid in needed and not MASK.is_secret_name(what):
            if not linked:
                concern.append(f"{label}: a flow needs it and it is made on a screen, but Made by has no 'J-00 step N'")
            elif linked.group(1) not in steps:
                concern.append(f"{label}: {linked.group(1)} is not in journeys.md")
            elif int(linked.group(2)) not in steps[linked.group(1)]:
                concern.append(f"{label}: {linked.group(1)} has no step {linked.group(2)}")

    if setup_txt is not None:
        for r in table(setup_txt, "Settings that change a flow") or []:
            name = r.get("setting", "")
            if not MASK.is_secret_name(name):
                continue
            lv = [secret_level(r.get(c, ""), name) for c in ("values", "default")]
            if "fail" in lv or "concern" in lv:
                (fail if "fail" in lv else concern).append(
                    f"Settings '{name}': Values / Default next to a secret-looking name: if it is the secret, write "
                    "'secret, set by <who>'; if it is a setting about the secret (length, strength…), ignore this")
    for fname, txt in (("system-setup.md", setup_txt), ("flow-catalog.md", cat_txt)):
        for n, line in enumerate((txt or "").splitlines(), 1):
            lvl, names = MASK.doc_level(line)
            if lvl == "fail":
                fail.append(f"{fname}:{n}: holds what looks like a real secret ({', '.join(names)}): remove it, "
                            "write 'secret, set by <who>' or the env name instead")
            elif lvl == "concern":
                concern.append(f"{fname}:{n}: a value next to {', '.join(names)} may be a secret: check it "
                               "(a setting about the secret, like a length, is fine)")
    for fname, txt in (("system-setup.md", setup_txt), ("flow-catalog.md", cat_txt)):
        status = re.search(r"^\*\*Status:\*\*([^\n]*)", re.sub(r"<!--.*?-->", "", txt or "", flags=re.S), re.M)
        has_broken = bool(re.search(r"\[Broken:", re.sub(r"<!--.*?-->", "", txt or "", flags=re.S)))
        if txt is not None and has_broken and not (status and re.search(r"\(partial\)", status.group(1))):
            concern.append(f"{fname}: has [Broken: …] but its Status line does not say '(partial)'")

    order, cycle = topo(items) if items else ([], [])
    if cycle:
        fail.append("system-setup.md: the After column has a cycle among " + ", ".join(cycle))

    # ---- flows -------------------------------------------------------------------------------
    names, inferred = {}, 0
    for f in flows:
        name = f.get("flow", "")
        key = re.sub(r"\s+", " ", name.lower()).strip()
        if key in names:
            fail.append(f"flow-catalog.md: '{name}' is used by {names[key]} and {f['id']}")
        names[key] = f["id"]
        if re.search(r"([a-z][A-Z]|\b[A-Za-z]+_[A-Za-z]+\b|\(\)|^\s*/|app:/|Controller\b|Handler\b|\.(php|py|ts|js|rb|java)\b)", name):
            concern.append(f"{f['id']} '{name}': reads like code; name it with the words people see (verb + business object)")
        pr = f.get("priority", "").lower()
        if pr not in {"critical", "important", "nice"}:
            concern.append(f"{f['id']} '{name}': priority must be critical / important / nice")
        for part in re.split(r"[,;]", f.get("needs setup", "")):
            for s in ids(part, "S"):
                if items and s not in by_id:
                    concern.append(f"{f['id']} '{name}': Needs setup {s}, not in system-setup.md")
                if "(" not in part and "[" not in part:
                    concern.append(f"{f['id']} '{name}': Needs setup {s} says no why: '{s} (guard: path:line)' or '{s} [Inference]'")
        for bp in re.findall(r"BP-\d+", f.get("bp", "")):
            if not glob.glob(os.path.join(out, "business-processes", bp + "-*.md")):
                concern.append(f"{f['id']} '{name}': {bp} has no file under business-processes/")
        for j in ids(f.get("journey"), "J"):
            if journeys_txt is None or j not in steps:
                concern.append(f"{f['id']} '{name}': {j} is not in journeys.md")
        if "[inference]" in (f.get("source", "") + name).lower():
            inferred += 1
        if "[broken" in f.get("source", "").lower():
            notes.append(f"{f['id']} '{name}': partial — the trace stopped ([Broken: …]); Update re-scans it")
    if flows and not any(f.get("priority", "").lower() == "critical" for f in flows):
        concern.append("flow-catalog.md: no flow is critical (the main flow the product exists for)")
    if flows and inferred / len(flows) > 0.3:
        notes.append(f"{inferred}/{len(flows)} flow names are [Inference]: confirm them with the user before journeys")

    broken = sum(len(re.findall(r"\[Broken:", re.sub(r"<!--.*?-->", "", t or "", flags=re.S)))
                 for t in (setup_txt, cat_txt))
    if broken:
        notes.append(f"{broken} [Broken: …] marker(s): code that could not be traced or looks wrong")
        if not any(re.search(r"^##\s+Code findings", t or "", re.M) for t in (setup_txt, cat_txt)):
            concern.append("[Broken: …] markers but no '## Code findings' section: list what looks wrong there")

    result = {"items": len(items), "flows": len(flows), "order": order, "broken": broken,
              "fail": fail, "concerns": concern, "notes": notes}
    if "--json" in argv:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"setup map: {len(items)} item(s) · flow catalog: {len(flows)} flow(s) · in {rel(out)}")
        if order:
            print("setup order (paste under '## Setup order'):")
            for n, s in enumerate(order, 1):
                print(f"  {n}. {s} · {by_id[s]['layer']} · {by_id[s].get('what must be set', '')}")
        for lbl, lst in (("FAIL", fail), ("CONCERN", concern), ("note", notes)):
            for x in lst:
                print(f"  {lbl}: {x}")
        print("verdict: " + ("FAIL" if fail else "CONCERNS" if concern else "PASS"))
    return 1 if fail else 2 if concern else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
