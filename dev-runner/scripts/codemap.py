#!/usr/bin/env python3
"""dev-runner — a small map of the code around a bug or a change, made with git only (no model).

runner.py puts it in the fixer's and the reviewer's brief, so they open the right lines first instead
of searching for them. Capped on purpose: a map that lists everything costs what it should save.

  seeds(repo, rev, texts)   names of functions / types a bug report, triage or test name points at
  changed(repo, a, b)       names of functions / types a diff touches, and the files it changes
  lines(repo, rev, names)   "- Name: defined a.go:12 · used b.go:40 · tests c_test.go:9"
"""
import re
import subprocess

NAMES, PER, LOOK_UP = 12, 6, 40       # names in a map, places per name, names searched for
COMMON, TWINS = 40, 3                 # a name in more files, or defined in more places, says nothing: left out
WORD = r"[A-Za-z_]\w{3,}"
MOD = (r"(?:(?:export|default|public|private|protected|internal|static|final|abstract|async|override|virtual|"
       r"sealed|data|open|suspend|pub(?:\([^)]*\))?)\s+)*")
DEF = re.compile(r"^\s*" + MOD + r"(?:func|function\*?|def|class|interface|type|struct|enum|trait|fn|fun|mixin)\s+"
                 r"(?:\([^)]*\)\s*)?(" + WORD + r")")
CONST = re.compile(r"^(?:export\s+)?(?:const|let|var|final)\s+(" + WORD + r")\s*[:=]")       # top level only
METHOD = re.compile(r"^\s*" + MOD + r"(?:[\w<>\[\],.?]+\s+)+(" + WORD + r")\s*\([^;=]*\)\s*(?:async\s*)?\{")
NOT = {"else", "return", "switch", "while", "catch", "await", "throw", "case"}
TEST = re.compile(r"(^|/)(tests?|specs?|e2e|__tests__|integration_test)/|[._-](test|spec)\.|(^|/)test_", re.I)
SKIP = re.compile(r"(^|/)(node_modules|vendor|dist|build)/|\.(md|mdx|rst|txt|json|ya?ml|toml|arb|po|lock|sum|svg|map|snap)$|"
                  r"\.min\.js$|\.(g|gen|freezed|pb|generated)\.\w+$")       # documents, data, generated code
COMMENT = re.compile(r"\s*(//|#(?!\[)|/?\*|--|<!--)")
PATH = re.compile(r"(?<![\w/])((?:[\w.@-]+/)*[\w.@-]+\.[A-Za-z]\w{0,7})(?::(\d+))?")


def git(repo, *args):
    try:
        r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout if r.returncode == 0 else ""


def name_of(line):
    for rx in (DEF, CONST, METHOD):
        m = rx.match(line)
        if m and m.group(1) not in NOT and not (rx is METHOD and line.split()[0] in NOT):
            return m.group(1)
    return ""


def add(out, names):
    for n in names:
        if n and n not in out:
            out.append(n)
    return out


def seeds(repo, rev, texts):
    """First the function around every `file:line`, then the code names written in the text."""
    text = "\n".join(t for t in texts if t)
    out = []
    for path, line in PATH.findall(text):
        if not line:
            continue
        body = git(repo, "show", f"{rev}:{path}").splitlines()
        for ln in reversed(body[:int(line)]):
            if name_of(ln):
                add(out, [name_of(ln)])
                break
    plain = PATH.sub(" ", text)
    add(out, re.findall(r"\b(" + WORD + r")\(", plain))
    add(out, [w for w in re.findall(r"\b" + WORD + r"\b", plain) if re.search(r"[a-z][A-Z]|\w_\w", w)])
    return out[:LOOK_UP]


def changed(repo, a, b):
    names, files = [], git(repo, "diff", "--name-only", f"{a}...{b}").splitlines()
    code = [f for f in files if not SKIP.search(f) and not TEST.search(f)]
    if not code:
        return [], files
    for ln in git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", f"{a}...{b}", "--", *code[:200]).splitlines():
        if ln.startswith("@@"):
            add(names, [name_of(ln.split("@@", 2)[-1].lstrip())])
        elif ln[:1] in "+-" and ln[:3] not in ("+++", "---"):
            add(names, [name_of(ln[1:])])
    return names, files


def lines(repo, rev, names, without=(), skip_dir=""):
    """One line per name that is defined in the code. `without`: files the reader already has (the diff)."""
    names = names[:LOOK_UP]
    if not names:
        return []
    hits = {n: {"def": [], "use": [], "test": []} for n in names}
    any_of = "|".join(names)            # \w only, nothing to escape
    rx = re.compile(r"\b(" + any_of + r")\b")
    where = [rev, "--", "."] + ([f":(exclude){skip_dir}"] if skip_dir else [])
    # one -P call: many -e patterns take 20 seconds on a large repository, this under one
    rows = (git(repo, "grep", "-n", "-I", "-P", "-e", rf"\b({any_of})\b", *where)
            or git(repo, "grep", "-n", "-I", "-w", "-E", "-e", f"({any_of})", *where))      # a git without PCRE
    for row in rows.splitlines():
        m = re.match(r"(.+?):(\d+):(.*)$", row[len(rev) + 1:])
        if not m or len(m.group(3)) > 400 or SKIP.search(m.group(1)) or COMMENT.match(m.group(3)):
            continue
        path, text = m.group(1), m.group(3)
        for n in set(rx.findall(text)):
            kind = "def" if name_of(text) == n else "test" if TEST.search(path) else "use"
            hits[n][kind].append((path, m.group(2)))
    out = []
    for n in names:
        h = hits[n]
        if not h["def"] or len(h["def"]) > TWINS or len({p for p, _ in h["use"]}) > COMMON:
            continue                    # a word of the report, a library name, or a name too common to help
        part = ["defined " + ", ".join(f"{p}:{x}" for p, x in h["def"])]
        for kind, label in (("use", "used"), ("test", "tests")):
            first = {}
            for p, x in h[kind]:
                if p not in without:
                    first.setdefault(p, x)
            if first:
                more = len(first) - PER
                part.append(f"{label} " + ", ".join(f"{p}:{x}" for p, x in list(first.items())[:PER])
                            + (f" and {more} more files" if more > 0 else ""))
        if len(part) > 1 or not without:
            out.append(f"- {n}: " + " · ".join(part))
    return out[:NAMES]
