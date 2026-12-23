#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — temporary ticket keys (bmad:report).

Stories can run wave after wave before a real Jira key exists. Each story carries
`**Ticket:** TMP-<story>` (or a real key, or `none`), <output>/jira-map.md maps temp → real,
and nothing temporary reaches main.

Usage (from the project root, or with CLAUDE_PROJECT_DIR set):
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" tickets.py status
      every story and epic: ticket in the story, temp key, real key; unresolved temp keys
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" tickets.py csv [--epic N] [--out FILE]
      Jira CSV import file for stories / epics that have no real key yet
      (Summary, Issue Type, Description, Epic Link, Labels, Temp key). FILE must be inside
      the output folder (default <output>/reports/jira-import-<date>.csv)
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" tickets.py resolve
      write real keys from jira-map.md into each story's **Ticket:** line (planning files only)
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" tickets.py scan [--base main] [--text "<PR title/body or command>"]
      temp keys left in commits / added lines of BASE..HEAD, or in the given text
Exit 0 = clean / done, 1 = something unresolved or found, 2 = usage error.
Reads files and git (read-only); csv and resolve write only inside the output folder.
"""
import csv
import datetime
import glob
import os
import re
import subprocess
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def cfg_text():
    # set by the publish guard when the config lives in the main checkout of a git worktree
    env = os.environ.get("BMAD_CONFIG")
    for c in ([env] if env else []) + [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
            if "output_folder" in t or re.search(r"^bmad_version:", t, re.M):
                return t
        except OSError:
            pass
    return ""


CFG = cfg_text()


def section_val(section, key):
    inside = False
    for line in CFG.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.startswith(section + ":")
            continue
        if inside:
            m = re.match(r"^\s+" + re.escape(key) + r":\s*['\"]?([^'\"#\n]*?)['\"]?\s*(#.*)?$", line)
            if m:
                return m.group(1).strip()
    return ""


m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", CFG, re.M)
OUT = m.group(1).rstrip("/") if m and "{{" not in m.group(1) else "bmad-output"
_ENV_CFG = os.environ.get("BMAD_CONFIG")
# config from the main checkout (worktree): jira-map.md lives beside it, not under ROOT
OUT_DIR = os.path.dirname(_ENV_CFG) if _ENV_CFG and os.path.isfile(_ENV_CFG) else os.path.join(ROOT, OUT)
PREFIX = section_val("tickets", "temp_prefix") or "TMP"
TMP_RE = re.compile(r"\b" + re.escape(PREFIX) + r"-\d+(?:\.\d+[a-z]?)?\b")
MAP = os.path.join(OUT_DIR, "jira-map.md")


def read(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def stories():
    for d in (os.path.join(OUT_DIR, "stories"), os.path.join(OUT_DIR, "implementation", "stories"), OUT_DIR):
        fs = glob.glob(os.path.join(d, "*.story.md"))
        if fs:
            return sorted(fs, key=lambda x: [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", os.path.basename(x))])
    return []


def field(t, name):
    m = re.search(r"^\*\*" + name + r":\*\*\s*([^\n<]*)", t, re.M | re.I)
    return m.group(1).strip() if m else ""


def sid_of(p):
    return ".".join(os.path.basename(p).split(".")[:2])


def load_map():
    rows = {}
    for line in read(MAP).splitlines():
        c = [x.strip().strip("`") for x in line.strip().strip("|").split("|")]
        if len(c) >= 3 and re.match(r"^(\d+(\.\d+[a-z]?)?|Epic\s+\d+)$", c[0], re.I):
            rows[c[0].lower()] = {"temp": c[1], "real": c[2] if c[2] not in ("-", "—") else "", "note": c[3] if len(c) > 3 else ""}
    return rows


def git(*a):
    r = subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def cmd_status():
    mp = load_map()
    open_ = []
    print(f"tickets — temp prefix {PREFIX}-, map {os.path.relpath(MAP, ROOT)}{'' if os.path.isfile(MAP) else ' (missing)'}")
    print("| Story | Status | Ticket in story | Real key (map) |")
    print("|---|---|---|---|")
    for p in stories():
        t = read(p)
        sid = sid_of(p)
        st = (field(t, "Status").split() or ["?"])[0]
        tk = field(t, "Ticket") or "(no Ticket line)"
        real = mp.get(sid.lower(), {}).get("real", "")
        if st.lower() in ("split", "cancelled", "dropped"):
            continue
        if TMP_RE.search(tk) and not real:
            open_.append(sid)
        print(f"| {sid} | {st} | {tk} | {real or '-'} |")
    for k, v in sorted(mp.items()):
        if k.startswith("epic") and not v["real"]:
            open_.append(k)
    print(f"unresolved temporary keys: {len(open_)}" + (f" ({', '.join(open_)})" if open_ else ""))
    return 1 if open_ else 0


def cmd_csv(a):
    epic = a[a.index("--epic") + 1] if "--epic" in a and a.index("--epic") + 1 < len(a) else None
    out = a[a.index("--out") + 1] if "--out" in a and a.index("--out") + 1 < len(a) else \
        os.path.join(OUT_DIR, "reports", f"jira-import-{datetime.date.today().isoformat()}.csv")
    out = out if os.path.isabs(out) else os.path.join(ROOT, out)
    if not os.path.realpath(out).startswith(os.path.realpath(OUT_DIR) + os.sep):
        print(f"--out must be inside {OUT}/", file=sys.stderr)
        return 2
    mp = load_map()
    label = section_val("tickets", "import_label") or "planned"
    rows = []
    epics_seen = set()
    for p in stories():
        sid = sid_of(p)
        if epic and not sid.startswith(epic + "."):
            continue
        t = read(p)
        st = (field(t, "Status").split() or [""])[0].lower()
        if st in ("split", "cancelled", "dropped") or mp.get(sid.lower(), {}).get("real"):
            continue
        tk = field(t, "Ticket")
        if tk and not TMP_RE.search(tk) and not re.search(r"\bnone\b", tk, re.I):
            continue  # already has a real key in the story
        title = re.search(r"^#\s+(.*)$", t, re.M)
        title = re.sub(r"^\d+\.\d+[a-z]?:\s*", "", title.group(1).strip()) if title else sid
        ac = re.search(r"^##\s+Acceptance Criteria[^\n]*\n(.*?)(?=^##\s|\Z)", t, re.M | re.S)
        ac = re.sub(r"<!--.*?-->", "", ac.group(1), flags=re.S).strip() if ac else ""
        ep = sid.split(".")[0]
        epics_seen.add(ep)
        em = mp.get(f"epic {ep}", {})
        rows.append([title, "Story", ("Acceptance criteria:\n" + ac)[:30000], em.get("real") or "", label,
                     (TMP_RE.search(tk).group(0) if tk and TMP_RE.search(tk) else f"{PREFIX}-{sid}")])
    for ep in sorted(epics_seen):
        em = mp.get(f"epic {ep}", {})
        if not em.get("real"):
            rows.insert(0, [f"Epic {ep}", "Epic", "", "", label, em.get("temp") or f"{PREFIX}-{ep}"])
    if not rows:
        print("nothing to import — every story / epic has a real key")
        return 0
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Summary", "Issue Type", "Description", "Epic Link", "Labels", "Temp key"])
        w.writerows(rows)
    print(f"wrote {os.path.relpath(out, ROOT)} — {len(rows)} issue(s). Import it in Jira (System → External System "
          "Import → CSV), then put each real key into jira-map.md and run `tickets.py resolve`.")
    return 0


def cmd_resolve():
    mp = load_map()
    changed = 0
    for p in stories():
        sid = sid_of(p)
        real = mp.get(sid.lower(), {}).get("real")
        if not real:
            continue
        t = read(p)
        cur = field(t, "Ticket")
        if cur.split()[:1] == [real]:
            continue
        if re.search(r"^\*\*Ticket:\*\*", t, re.M):
            t = re.sub(r"^\*\*Ticket:\*\*[^\n]*", f"**Ticket:** {real}", t, count=1, flags=re.M)
        else:
            t = re.sub(r"^(\*\*Status:\*\*[^\n]*\n)", r"\1" + f"**Ticket:** {real}\n", t, count=1, flags=re.M)
        open(p, "w", encoding="utf-8").write(t)
        changed += 1
        print(f"  {sid}: {cur or '(none)'} → {real}")
    print(f"resolve: {changed} stor{'y' if changed == 1 else 'ies'} updated")
    return cmd_status()


def cmd_scan(a):
    hits = []
    if "--text" in a and a.index("--text") + 1 < len(a):
        for k in sorted(set(TMP_RE.findall(a[a.index("--text") + 1]))):
            hits.append(f"PR / command text: {k}")
    else:
        base = a[a.index("--base") + 1] if "--base" in a and a.index("--base") + 1 < len(a) else "main"
        for ln in git("log", "--format=%h %s%n%b", f"{base}..HEAD").splitlines():
            for k in TMP_RE.findall(ln):
                hits.append(f"commit message: {k} — {ln.strip()[:90]}")
        cur = None
        for ln in git("diff", "-U0", f"{base}...HEAD").splitlines():
            if ln.startswith("+++ "):
                cur = ln[6:] if ln.startswith("+++ b/") else ln[4:]
                continue
            if ln.startswith("+") and not ln.startswith("+++") and cur and not cur.startswith(OUT + "/"):
                for k in TMP_RE.findall(ln):
                    hits.append(f"{cur}: {k} — {ln[1:].strip()[:90]}")
    if hits:
        print(f"tickets scan: {len(hits)} temporary key(s) left — replace them with real keys (jira-map.md) "
              "or plain words before merging to main:")
        for h in hits[:40]:
            print("  - " + h)
        return 1
    print("tickets scan: clean")
    return 0


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd = {"status": lambda: cmd_status(), "csv": lambda: cmd_csv(a[1:]), "resolve": lambda: cmd_resolve(),
           "scan": lambda: cmd_scan(a[1:])}.get(a[0])
    if not cmd:
        print(__doc__)
        return 2
    return cmd()


if __name__ == "__main__":
    sys.exit(main())
