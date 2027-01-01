"""A folder or a file full of bug reports, as one list: read it, check what the triage agents say about
each bug, say what may be fixed now and what the rest needs.

Pure functions on files: runner.py (`bug-list …`, `fix --bugs`) does git, briefs and the run state.
Nothing here decides what a bug means; an opus agent reads the code for that.
"""
import hashlib
import json
import os
import re
import unicodedata

TEXT = (".md", ".markdown", ".txt")
OTHER = (".csv", ".tsv", ".xlsx", ".xls", ".docx", ".doc", ".pdf", ".html", ".htm", ".json", ".eml")
ROUTES = ("fix", "story", "ask", "done", "setup", "skip")
LEVELS = ("critical", "high", "medium", "low", "")
BATCH = 12        # reports per triage agent: more and the last ones are only skimmed

_ID = r"(?:[A-Za-z][A-Za-z0-9]{0,9}[/-])?[A-Z]{1,8}-?\d{1,6}"
HEAD_ID = re.compile(r"^\[?(" + _ID + r")\]?(?=$|[\s:.)·|–—-])")
HEAD_NO = re.compile(r"^(?:bug|lỗi|issue|defect)\s*#?\s*(\d{1,4})\b|^#?(\d{1,4})[.):]\s", re.I)
HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
LEVEL = re.compile(r"(?:priority|severity|ưu tiên|mức độ|độ nghiêm trọng)\s*\**\s*[:|=]\s*\**\s*"
                   r"(critical|blocker|highest|high|major|medium|normal|low|minor|trivial|"
                   r"nghiêm trọng|cao|trung bình|thấp|[PS][0-4])(?!\w)", re.I)
BOLD_LEVEL = re.compile(r"^\s*(?:\*\*|\[)(critical|blocker|highest|high|major|medium|normal|low|minor|trivial|nghiêm trọng|cao|"
                        r"trung bình|thấp|[PS][0-4])(?:\*\*|\])", re.I | re.M)
LEVEL_OF = {"critical": "critical", "blocker": "critical", "highest": "critical", "nghiêm trọng": "critical",
            "p0": "critical", "s0": "critical", "p1": "high", "s1": "high", "high": "high", "major": "high", "cao": "high",
            "p2": "medium", "s2": "medium", "medium": "medium", "normal": "medium", "trung bình": "medium"}
LOOKS_LIKE = re.compile(r"\b(bug|expected|actual|steps?|reproduc\w*|severity|priority)\b|lỗi|kết quả|tái hiện|mong đợi|ưu tiên", re.I)
IMAGE = re.compile(r"!\[\[([^\]|]+?)(?:\|[^\]]*)?\]\]|!\[[^\]]*\]\(\s*<?([^)>\s]+)>?[^)]*\)")


def _read(p):
    with open(p, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def _plain(s):
    return re.sub(r"\W+", " ", unicodedata.normalize("NFC", s).lower()).strip()


def natural(s):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", s)]


def _headings(text):
    out, fence = [], False
    for n, ln in enumerate(text.splitlines()):
        if ln.lstrip().startswith(("```", "~~~")):
            fence = not fence
        m = None if fence else HEADING.match(ln)
        if m:
            out.append((n, len(m.group(1)), m.group(2)))
    return out


def _split_title(head):
    """('L1/F02', 'the title') from a heading; id '' when it has none."""
    m = HEAD_ID.match(head)
    if m:
        return m.group(1), head[m.end():].strip(" \t:.)·|–—-") or head
    m = HEAD_NO.match(head)
    if m:
        return "BUG-" + (m.group(1) or m.group(2)), head[m.end():].strip(" \t:.)·|–—-") or head
    return "", head


def sections(text):
    """[(id, title, text)]: a file with two or more numbered bug headings of one level is a list,
    anything else is one report."""
    heads = _headings(text)
    lines = text.splitlines()
    for level in (1, 2, 3, 4):
        named = [(n, h) for n, lv, h in heads if lv == level and _split_title(h)[0]]
        if len(named) < 2:
            continue
        ends = [n for n, lv, _h in heads if lv <= level] + [len(lines)]
        return [(*_split_title(h), "\n".join(lines[n:min(e for e in ends if e > n)]).strip() + "\n") for n, h in named]
    bid, title = _split_title(heads[0][2]) if heads else ("", next((x.strip() for x in lines if x.strip()), ""))
    return [(bid, title, text)]


def level_of(text):
    m = LEVEL.search(text) or BOLD_LEVEL.search("\n".join(text.splitlines()[:8]))
    return LEVEL_OF.get(m.group(1).lower(), "low") if m else ""


def _folder_names(rels):
    """Short names of the folders that tell reports with the same id apart: 'L1-admin/bugs' → 'L1'."""
    parts = [os.path.dirname(r).split(os.sep) for r in rels]
    depth = next((i for i in range(max(map(len, parts))) if len({tuple(p[:i + 1]) for p in parts}) == len(set(map(tuple, parts)))), 0)
    full = {r: "-".join(x for x in p[:depth + 1] if x) for r, p in zip(rels, parts)}
    token = {f: (re.match(r"[A-Za-z]+\d+(?=[-_ ]|$)", f) or [f])[0] for f in full.values()}
    return full if len(set(token.values())) < len(token) else {r: token[f] for r, f in full.items()}


def read(path):
    """(bugs, notes). A bug: id, title, severity, text, file (the single report, '' for a section of a
    list), sources, images, missing (images named but not found), hash."""
    path = os.path.realpath(os.path.expanduser(path))
    if not os.path.exists(path):
        raise SystemExit(f"not found: {path}")
    root = path if os.path.isdir(path) else os.path.dirname(path)
    files, pics, other = [], {}, []
    for base, dirs, names in os.walk(root):
        dirs[:] = sorted((d for d in dirs if not d.startswith(".") and d != "node_modules"), key=natural)
        for n in sorted((n for n in names if not n.startswith(".")), key=natural):
            p = os.path.join(base, n)
            if re.search(r"\.(png|jpe?g|webp|gif|heic|mp4|mov|webm)$", n, re.I):
                pics.setdefault(n.lower(), []).append(p)
            elif n.lower().endswith(TEXT):
                files.append(p)
            elif n.lower().endswith(OTHER):
                other.append(p)
    if os.path.isfile(path):
        files, other = ([path], []) if path.lower().endswith(TEXT) else ([], [path])
    raw, notes = [], []
    for p in files:
        rel = os.path.relpath(p, root)
        found = sections(_read(p))
        if len(found) == 1 and not found[0][0] and not LOOKS_LIKE.search(found[0][2]):
            notes.append(f"not a bug report, skipped: {rel}")
            continue
        for bid, title, text in found:
            one = len(found) == 1
            raw.append({"id": bid or os.path.splitext(os.path.basename(p))[0], "title": title[:200], "text": text, "one": one,
                        "file": p if one else "", "rel": rel, "sources": [rel]})
    for p in other:
        notes.append(f"cannot be read, save it as .md first: {os.path.relpath(p, root)}")
    # one file per bug AND a summary file with all of them: the same bug twice
    listed = {}
    for b in raw:
        if not b["one"]:
            listed.setdefault(_plain(b["title"]), []).append(b)
    singles = {}
    for b in raw:
        if b["one"]:
            singles.setdefault(_plain(b["title"]), []).append(b)
    gone = set()
    for t, ls in listed.items():
        if t and len(ls) == 1 and len(singles.get(t, [])) == 1:
            s = singles[t][0]
            s.update(id=ls[0]["id"], sources=s["sources"] + ls[0]["sources"])
            gone.add(id(ls[0]))
    bugs = [b for b in raw if id(b) not in gone]
    if gone:
        notes.append(f"{len(gone)} bug(s) are in a summary file and in a file of their own: counted once")
    same = {}
    for b in bugs:
        same.setdefault(b["id"].lower(), []).append(b)
    for group in same.values():
        if len(group) > 1:
            names = _folder_names([b["rel"] for b in group])
            for b in group:
                b["id"] = (names[b["rel"]] + "/" if names[b["rel"]] else "") + re.sub(r"^BUG-", "", b["id"])
    seen = {}
    for b in bugs:
        k = b["id"].lower()
        seen[k] = seen.get(k, 0) + 1
        if seen[k] > 1:
            b["id"] += f"-{seen[k]}"
    for b in bugs:
        b["images"], b["missing"] = [], []
        for m in IMAGE.finditer(b["text"]):
            name = (m.group(1) or m.group(2)).strip()
            if re.match(r"\w+://", name):
                continue
            near = [os.path.join(os.path.dirname(os.path.join(root, r)), name) for r in b["sources"]]
            hit = next((x for x in near if os.path.isfile(x)), None) or (pics.get(os.path.basename(name).lower()) or [None])[0]
            out = b["images"] if hit else b["missing"]
            if (hit or name) not in out:
                out.append(hit or name)
        b["severity"] = level_of(b["text"])
        b["hash"] = hashlib.sha1(b["text"].encode()).hexdigest()[:12]
        del b["one"], b["rel"]
    return bugs, notes


# ---------------------------------------------------------------- the list kept between commands
def merge(old, bugs):
    """The new reading of the folder over the saved list: a bug whose report did not change keeps its
    triage, its answer and its fix. A merged fix stays merged even when the report was edited."""
    out = {}
    for b in bugs:
        p = (old or {}).get(b["id"]) or {}
        keep = p if p.get("hash") == b["hash"] or p.get("state") in ("fixing", "merged") else {}
        out[b["id"]] = {**{k: v for k, v in b.items() if k != "text"},
                        **{k: keep[k] for k in ("triage", "chosen", "state", "sha", "fix", "note", "answered") if k in keep}}
    return out


def problem(t, ids):
    """Why a triage result cannot be used, '' when it can."""
    if not isinstance(t, dict) or t.get("route") not in ROUTES:
        return "route must be one of " + ", ".join(ROUTES)
    if t.get("same_as"):
        return "" if t["same_as"] in ids else f"same_as names an unknown bug: {t['same_as']}"
    if not str(t.get("cause") or "").strip():
        return "no cause"
    if t["route"] == "fix" and not (isinstance(t.get("where"), list) and t["where"] and t.get("test")):
        return "route fix needs `where` and `test`"
    if t["route"] == "done" and not t.get("proof"):
        return "route done needs `proof`"
    if t["route"] == "ask" and not (t.get("question") and (t.get("recommend") or {}).get("route") in ("fix", "story", "skip")
                                    and (t.get("recommend") or {}).get("answer")):
        return "route ask needs `question` and `recommend` {route, answer}"
    if t["route"] == "ask" and t["recommend"]["route"] == "fix" and not (t.get("where") and t.get("test")):
        return "a recommended fix needs `where` and `test`"
    return ""


def take(bl, folder):
    """Put the agents' triage-*.json into the list; returns {id: why it was refused}."""
    bad = {}
    for n in sorted(os.listdir(folder) if os.path.isdir(folder) else [], key=natural):
        if not re.match(r"triage-\d+-\d+\.json$", n):
            continue
        try:
            rows = json.loads(_read(os.path.join(folder, n)))
            rows = rows.get("bugs") if isinstance(rows, dict) else rows
            assert isinstance(rows, list)
        except (ValueError, AssertionError):
            bad[n] = "not a JSON list"
            continue
        for t in rows:
            b = bl["bugs"].get(str(t.get("id"))) if isinstance(t, dict) else None
            if not b or b.get("triage"):
                continue
            if t.get("hash") != b["hash"]:
                continue            # written for an older text of this report
            if t.get("same_as") == t.get("id"):
                t.pop("same_as")
            why = problem(t, bl["bugs"])
            if why:
                bad[b["id"]] = why
            else:
                b["triage"] = t
                bad.pop(b["id"], None)
    return bad


def root(bl, bid):
    """The bug that stands for this one (`same_as`, followed; a circle ends at its first id)."""
    path = []
    while bid not in path:
        path.append(bid)
        nxt = (bl["bugs"][bid].get("triage") or {}).get("same_as")
        if not nxt or nxt not in bl["bugs"]:
            return bid
        bid = nxt
    return min(path[path.index(bid):], key=natural)


def family(bl, bid):
    return sorted((x for x in bl["bugs"] if root(bl, x) == bid), key=natural)


def route(bl, bid):
    """What happens with a bug now: new, a route, or the state of its fix."""
    b = bl["bugs"][root(bl, bid)]
    if b.get("state"):
        return b["state"]
    return (b.get("triage") or {}).get("route") or "new"


def severity(bl, bid):
    return min((bl["bugs"][x].get("severity") or "" for x in family(bl, bid)), key=LEVELS.index)


def heads(bl, *routes):
    """Bugs that stand for themselves, in these routes, worst first."""
    return sorted((x for x in bl["bugs"] if root(bl, x) == x and route(bl, x) in routes),
                  key=lambda x: (LEVELS.index(severity(bl, x)), natural(x)))


def files_of(bl, bid):
    return sorted({re.sub(r"(?::\d+(?:[-:]\d+)*)?(?:\s*\(new\))?\s*$", "", str(w)).strip()
                   for x in family(bl, bid) for w in (bl["bugs"][x].get("triage") or {}).get("where") or []})


def overlap(a, b):
    a, b = ([p.rstrip("/*") for p in x if p] for x in (a, b))
    return any(x == y or x.startswith(y + "/") or y.startswith(x + "/") for x in a for y in b)


def startable(bl, free, busy=()):
    """(ids to fix now, ids that wait for a file another fix or story is changing)."""
    taken = list(busy) + [f for x in heads(bl, "fixing") for f in files_of(bl, x)]
    go, wait = [], []
    for x in heads(bl, "fix"):
        if not bl["bugs"][x].get("chosen"):
            continue
        mine = files_of(bl, x)
        if overlap(mine, taken):
            wait.append(x)
        elif len(go) < free:
            go.append(x)
            taken += mine
    return go, wait


TITLES = (("fix", "To fix"), ("fixing", "Being fixed"), ("merged", "Fixed"), ("parked", "Parked: needs you"),
          ("ask", "Needs your answer"), ("story", "Not a bug: a missing feature or a changed rule, needs planning"),
          ("setup", "Data or settings, no code"), ("done", "Already right in the current code"),
          ("skip", "Left out"), ("new", "Not looked at yet"))


def table(bl):
    """The whole list as Markdown, one row per bug."""
    cell = lambda s: re.sub(r"\s+", " ", str(s or "")).replace("|", "\\|")
    out = [f"# Bug list: {bl['name']}", "", f"Source: `{bl['source']}` · {len(bl['bugs'])} bugs"
           + (f" · fixes go to `{bl['into']}`" if bl.get("into") else ""), ""]
    for key, title in TITLES:
        rows = sorted((x for x in bl["bugs"] if route(bl, x) == key), key=lambda x: (LEVELS.index(severity(bl, root(bl, x))), natural(x)))
        if not rows:
            continue
        out += [f"## {title} ({len(rows)})", "", "| Bug | Severity | Title | What we found | Where / result |", "|---|---|---|---|---|"]
        for x in rows:
            b, r = bl["bugs"][x], root(bl, x)
            t = b.get("triage") or {}
            what = f"same as {r}" + (f": {t['cause']}" if t.get("cause") else "") if r != x else t.get("cause", "")
            if r == x and key == "ask":
                what += f" **Question:** {t.get('question')} **Recommended:** {t['recommend']['answer']}"
            if b.get("answered"):
                what += f" **Answer:** {b['answered']}"
            h = bl["bugs"][r]
            where = (f"commit {h.get('sha')}" if key == "merged" else h.get("note") if key == "parked"
                     else t.get("proof") if key == "done" else ", ".join(t.get("where") or [])[:200])
            out.append(f"| {cell(x)} | {b.get('severity') or '?'} | {cell(b['title'])} | {cell(what)} | {cell(where)} |")
        out.append("")
    return "\n".join(out)
