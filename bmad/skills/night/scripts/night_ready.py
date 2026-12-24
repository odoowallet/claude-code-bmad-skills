#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — night ready-for-dev gate (pre-approval).

  night_ready.py <story-file> --audit <audit-report> [--dry-run]

The ONLY way a story becomes `ready-for-dev` while a night charter is open. The user set
the criteria at Sleep, in the charter (`preapprove`, `preapprove_epics`,
`preapprove_ai_cqs`); the charter is write-protected all night, so nothing here can widen
them. Every check must pass:

  1. the charter is open and pre-approves `ready-for-dev`, and the story's epic is listed
  2. the story is `backlog` (or `draft`) and its Risk is readable and not critical (label
     `critical` or score 12+; a missing or unreadable Risk line holds it too): critical
     stories always wait for the user, who approves the plan before dev starts
  3. Story, Acceptance Criteria (numbered), Dev Notes, Testing and Owned File/Module Scope
     are filled (no {{placeholder}} left, at least one owned path)
  4. no Open CQ: none unchecked under ## Clarifications (CQ), none Open in cq-log.md among
     the CQ ids the story names, and none Open in cq-log.md that affects this story (Overview
     "Affected stories" or the block's Where → Stories: blank, all, global, the story id,
     a range 2.1–2.4, <epic>.x / E<epic>, or a value it cannot read). The log is
     paths.cq_log from config.yaml, else <output>/cq-log.md
  5. CQs the AI decided: preapprove_ai_cqs `audited` → each has `Audit: PASS` citing a report
     under audit/ whose row for that CQ says PASS; `none` → any AI-decided CQ holds the story
  6. --audit: a readiness-auditor Stories / Artifact report inside <output>/audit/ with `**Verdict:** PASS`
     (CONCERNS / FAIL hold it), the story's own report audit/ready-<id>-<HHMM>.md that names
     the story file, written AFTER the story's last change. At night the floor lets only the
     readiness-auditor subagent write under audit/
  7. story_size_check.py passes (no SPLIT) and trace_check.py --partial has no errors

Pass → the same in sprint-status.yaml first (when it lists the story; if that update fails
the story is held and unchanged), then `**Status:** ready-for-dev` in the story, and one line
in <output>/night/ready-log.md. Fail → nothing changes; the
reasons go to ready-log.md as HELD and are printed.
Exit 0 made ready · 1 held · 3 not pre-approved / no open charter · 2 usage.

Planning only: reads planning files, edits one status line (two with sprint-status.yaml),
appends one log line.
"""
import argparse
import datetime as dt
import importlib.util
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SECTIONS = ["Story", "Acceptance Criteria", "Dev Notes", "Testing", "Owned File/Module Scope"]


def read(p):
    try:
        with open(p, encoding="utf-8-sig", errors="replace") as f:
            return f.read().replace("\r\n", "\n")
    except OSError:
        return ""


def find_output():
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    cfg = os.path.join(root, "bmad-output", "config.yaml")
    if not os.path.isfile(cfg):
        for name in sorted(os.listdir(root)):
            c = os.path.join(root, name, "config.yaml")
            if os.path.isfile(c) and re.search(r"^bmad_version:", read(c), re.M):
                cfg = c
                break
    out = os.path.dirname(cfg)
    m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\n]+)", read(cfg), re.M)
    if m and "{{" not in m.group(1):
        out = os.path.join(root, m.group(1).strip().rstrip("/"))
    return root, out


def cfg_val(cfg_text, section, key):
    m = re.search(r"^" + section + r":\s*\n((?:[ \t]+.*\n?|\s*\n)*)", cfg_text, re.M)
    k = re.search(r"^[ \t]+" + key + r":\s*['\"]?([^'\"#\n]*)", m.group(1), re.M) if m else None
    return k.group(1).strip() if k else ""


def cq_log_path(root, out):
    """(path, problem): paths.cq_log from config.yaml first (as bmad:cq writes it), else <out>/cq-log.md."""
    v = cfg_val(read(os.path.join(out, "config.yaml")), "paths", "cq_log")
    if v and "{{" not in v:
        p = v if os.path.isabs(v) else os.path.join(root, v)
        return (p, "") if os.path.isfile(p) else (p, "paths.cq_log names %s, which does not exist" % v)
    return os.path.join(out, "cq-log.md"), ""


def stories_dir(root, out):
    v = cfg_val(read(os.path.join(out, "config.yaml")), "paths", "stories_folder")
    if v and "{{" not in v:
        p = v if os.path.isabs(v) else os.path.join(root, v)
        if os.path.isdir(p):
            return p
    return os.path.join(out, "stories")


def fm(text, key):
    m = re.search(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return ""
    k = re.search(r"^\s*" + re.escape(key) + r":\s*\"?([^\"\n#]*)\"?", m.group(1), re.M)
    return k.group(1).strip() if k else ""


def charter_state(out):
    """(charter_text, reason_if_not_open)"""
    nd = os.path.join(out, "night")
    ptr = os.path.join(nd, ".active")
    if not os.path.isfile(ptr):
        return "", "no night charter is open (this gate works only at night; by day use bmad:epics-and-stories)"
    ch = read(os.path.join(nd, read(ptr).strip()))
    if not ch:
        return "", "the charter pointer names a missing charter"
    nonce = fm(ch, "wake_nonce")
    if nonce and nonce in read(os.path.join(nd, ".human-wake")):
        return "", "the user is awake: the night is over, make stories ready the normal way"
    ends = fm(ch, "ends_epoch")
    grace = int(fm(ch, "grace_seconds") or 7200)
    if not ends.isdigit() or time.time() >= int(ends) + grace:
        return "", "the night's clock has run out"
    if fm(ch, "status") != "open":
        return "", "the charter is not open"
    return ch, ""


def section(text, name):
    m = re.search(r"^##\s+" + re.escape(name) + r"\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if not m:
        return None
    return re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip()


def load_cq_parser():
    spec = importlib.util.spec_from_file_location(
        "decision_report", os.path.join(PLUGIN, "skills", "cq", "scripts", "decision-report.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bash_exe():
    """Windows: Git Bash, never WSL's System32\\bash.exe (CreateProcess searches System32 first)."""
    if os.name != "nt":
        return "bash"
    import shutil
    pf = [os.environ.get(k) for k in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
    cands = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"), shutil.which("bash")]
    cands += [os.path.join(b, "Git", "bin", "bash.exe") for b in pf if b]
    for c in cands:
        if c and os.path.isfile(c) and "\\system32\\" not in c.lower().replace("/", "\\"):
            return c
    return "bash"


def affects(spec, story_id, epic):
    """Does an "Affected stories" / "Stories" value cover this story? Blank / all → yes."""
    v = re.sub(r"<!--.*?-->|`", "", spec or "").strip().lower()
    if v in ("", "-", "—", "all", "global", "*", "tbd", "?") or v.startswith("all ") or "global" in v:
        return True
    if v in ("none", "n/a"):
        return False
    me = [int(x) for x in story_id.split(".")]
    # ranges: 2.1–2.4, 2.1-2.4, 2.1 to 2.4, 2.1-4
    for a, b, c, d in re.findall(r"(\d+)\.(\d+)\s*(?:[-–—]|to|đến)\s*(?:(\d+)\.)?(\d+)", v):
        lo, hi = (int(a), int(b)), (int(c) if c else int(a), int(d))
        if lo <= tuple(me) <= hi:
            return True
    toks = re.findall(r"epic\s*\d+|e\d+|\d+\.(?:\d+|x|\*)", v)
    if not toks:
        return True   # a value the parser cannot read (e.g. "the login stories"): hold, to be safe
    for t in toks:
        t = t.replace(" ", "")
        if t in (story_id, epic + ".x", epic + ".*", "e" + epic, "epic" + epic):
            return True
    return False


def open_cqs_for(cq_text, cqs, story_id, epic):
    """Open CQs in cq-log.md that affect this story (Overview rows + blocks' Where → Stories)."""
    found = {}
    for line in cq_text.split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("| CQ-") else []
        if len(cells) >= 4 and cells[2].lower().startswith("open") and affects(cells[3], story_id, epic):
            found[cells[0]] = "Affected stories: %s" % (cells[3] or "blank")
    for c in cqs:
        f = c["fields"]
        if (f.get("Status", "").split() or [""])[0].lower() != "open" or c["id"] in found:
            continue
        stories, ep = f.get("Stories", "").strip(), re.match(r"E(\d+)\b", f.get("Epic", "").strip())
        hit = affects(stories, story_id, epic) if stories else (ep.group(1) == epic if ep else True)
        if hit:
            found[c["id"]] = "Where: %s / %s" % (f.get("Epic", "") or "no epic", stories or "no stories")
    return found


def under(p, base):
    """p inside base, real paths; case-folded where the file system ignores case (macOS, Windows)."""
    p, base = os.path.realpath(p), os.path.realpath(base)
    if sys.platform in ("darwin", "win32", "cygwin") or os.name == "nt":
        p, base = p.lower(), base.lower()
    return p.startswith(base + os.sep)


def choice_key(text):
    """The option id a Choice starts with ("B — …", "(2) …", "option C …"); else its words."""
    t = (text or "").strip()
    m = re.match(r"^\(?([A-Z]|\d+)\)?\s*(?:[—–:.)\-]|$)", t) or re.search(r"\boption\s+([A-Z]|\d+)\b", t, re.I)
    return m.group(1).upper() if m else re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()[:30]


def mod_decided(cq):
    return load_cq_parser().decided_on(cq)


def decision_audit_problem(cq_id, audit_field, out, decided="", choice=""):
    """The Audit field is written by the session; check the auditor's own report it cites."""
    m = re.search(r"((?:[\w./-]*/)?audit/[\w./-]+\.md)", audit_field)
    if not m:
        return "its Audit field cites no report under audit/"
    rel = m.group(1)
    rel = rel[rel.index("audit/"):]
    p = os.path.realpath(os.path.join(out, rel))
    if not under(p, os.path.join(out, "audit")) or not os.path.isfile(p):
        return "the audit report it cites (%s) does not exist under audit/" % rel
    row = re.search(r"^\|\s*" + re.escape(cq_id) + r"\s*\|\s*([^|\n]*?)\s*\|\s*(PASS|CONCERNS|FAIL)\b", read(p), re.M)
    if not row:
        return "the audit report %s has no row for it (CQ · Choice · Verdict · …)" % rel
    if row.group(2) != "PASS":
        return "the audit report %s says %s, not PASS" % (rel, row.group(2))
    if choice_key(row.group(1)) != choice_key(choice):
        return "the audit report %s audited choice %s, the CQ now says %s: audit it again" % (
            rel, row.group(1) or "?", choice_key(choice) or "nothing")
    made = dt.datetime.fromtimestamp(os.path.getmtime(p)).strftime("%Y-%m-%d")
    if decided and made < decided:
        return "the audit report %s (%s) is older than the CQ's last decision (%s): audit it again" % (rel, made, decided)
    return ""


def run_py(script, *args):
    r = subprocess.run([sys.executable, "-I", script] + list(args), capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def checks(story_path, audit_path, root, out, ch):
    held = []
    text = read(story_path)
    name = os.path.basename(story_path)
    sid = re.match(r"^(\d+)\.(\d+)", name)
    if not text or not sid or not name.endswith(".story.md"):
        return ["not a story file ({epic}.{story}.{slug}.story.md)"], None
    epic = sid.group(1)
    story_id = sid.group(1) + "." + sid.group(2)

    # 1 pre-approval in the charter
    pre = fm(ch, "preapprove")
    if "ready-for-dev" not in pre:
        return ["the charter does not pre-approve ready-for-dev (preapprove: %s)" % (pre or "none")], story_id
    epics = fm(ch, "preapprove_epics") or "none"
    if epics != "all" and epic not in [e.strip().lstrip("Ee") for e in epics.split(",")]:
        held.append("epic %s is not in the pre-approved epics (%s)" % (epic, epics))

    # 2 status and risk
    st = re.search(r"^\*\*Status:\*\*\s*`?([a-z-]+)", text, re.M)
    status = st.group(1) if st else ""
    if status not in ("backlog", "draft"):
        held.append("status is %s, not backlog" % (status or "missing"))
    rl = re.search(r"^\*\*Risk:\*\*(.*)$", text, re.M)
    head = re.split(r"\s[—–]\s|\s-\s", rl.group(1))[0] if rl else ""
    score = re.search(r"\b(\d{1,2})\b", head)
    label = re.search(r"\b(standard|elevated|critical)\b", head, re.I)
    if not rl:
        held.append("no **Risk:** line: the risk must be scored before a story is made ready")
    elif "{{" in head or not (score or label):
        held.append("the Risk line cannot be read (%s): score it first" % head.strip()[:40])
    elif (label and label.group(1).lower() == "critical") or (score and int(score.group(1)) >= 12):
        held.append("Risk is critical: the user approves the plan of a critical story")

    # 3 sections
    for s in SECTIONS:
        body = section(text, s)
        if not body:
            held.append("section '%s' is missing or empty" % s)
        elif "{{" in body:
            held.append("section '%s' still has a {{placeholder}}" % s)
    ac = section(text, "Acceptance Criteria") or ""
    if not re.search(r"^\s*1\.\s+\S", ac, re.M):
        held.append("Acceptance Criteria are not numbered")
    owned = section(text, "Owned File/Module Scope") or ""
    if not re.search(r"^\s*-\s+`[^`{]+`", owned, re.M):
        held.append("Owned File/Module Scope lists no path")

    # 4 + 5 CQs
    clar = section(text, "Clarifications (CQ)") or ""
    for line in clar.split("\n"):
        if re.match(r"^\s*-\s+\[ \]", line):
            held.append("Open CQ in the story: %s" % line.strip()[6:80])
    ids = sorted(set(re.findall(r"\bCQ-\d+\b", text)))
    cq_path, cq_problem = cq_log_path(root, out)
    if cq_problem:
        held.append(cq_problem + ": the CQs cannot be checked")
    cq_text = read(cq_path)
    parsed = load_cq_parser().parse(cq_text) if cq_text else []
    for i, why in sorted(open_cqs_for(cq_text, parsed, story_id, epic).items()):
        if i not in ids:
            held.append("%s is Open in cq-log.md and affects this story (%s)" % (i, why))
    if ids:
        cqs = {c["id"]: c for c in parsed}
        ai_rule = fm(ch, "preapprove_ai_cqs") or "audited"
        for i in ids:
            c = cqs.get(i)
            if not c:
                held.append("%s is named in the story but not in cq-log.md" % i)
                continue
            f = c["fields"]
            s = (f.get("Status", "").split() or [""])[0].lower()
            if s not in ("provisional", "confirmed"):
                held.append("%s is %s" % (i, s or "without a status"))
                continue
            if "ai" in re.findall(r"[a-z]+", f.get("Decided by", "").lower()):
                if ai_rule == "none":
                    held.append("%s was decided by the AI and the charter allows no AI-decided CQs" % i)
                elif not f.get("Audit", "").upper().startswith("PASS"):
                    held.append("%s was decided by the AI and its audit is not PASS (%s)" % (i, f.get("Audit") or "not audited"))
                else:
                    why = decision_audit_problem(i, f.get("Audit", ""), out, mod_decided(c), f.get("Choice", ""))
                    if why:
                        held.append("%s: %s" % (i, why))

    # 6 audit report
    if not audit_path:
        held.append("no --audit report (readiness-auditor, opus) given")
    else:
        ap = os.path.realpath(audit_path)
        atext = read(ap)
        if not under(ap, os.path.join(out, "audit")):
            held.append("the audit report must be under %s/audit/" % os.path.relpath(out, root))
        elif not atext:
            held.append("audit report not found: %s" % audit_path)
        else:
            if not re.search(r"^#\s*Readiness Audit\s*[—–-]\s*(Stories|Artifact)\b|^##\s*Domain:\s*(Stories|Artifact)\b",
                             atext, re.M | re.I):
                held.append("the audit report is not a Stories / Artifact audit (readiness-auditor, domain stories)")
            v = re.search(r"\*\*Verdict:\*\*\s*(PASS|CONCERNS|FAIL)", atext)
            if not v or v.group(1) != "PASS":
                held.append("audit verdict is %s, not PASS" % (v.group(1) if v else "missing"))
            if not re.match(r"^ready-" + re.escape(story_id) + r"(?![\d])[\w.-]*\.md$", os.path.basename(ap)):
                held.append("the audit report must be this story's own audit, audit/ready-%s-<HHMM>.md "
                            "(a shared report can mention the story without auditing it)" % story_id)
            if name not in atext:
                held.append("the audit report does not name this story file (%s)" % name)
            if os.path.getmtime(ap) < os.path.getmtime(story_path):
                held.append("the story changed after the audit: audit it again")

    # 7 size + trace
    rc, msg = run_py(os.path.join(PLUGIN, "scripts", "story_size_check.py"), story_path)
    if rc == 1:
        held.append("story_size_check: too big for one dev session, split it")
    rc, msg = run_py(os.path.join(PLUGIN, "scripts", "trace_check.py"), "--output", out, "--partial")
    if rc != 0:
        held.append("trace_check --partial reports %s" % ("errors" if rc == 1 else "no requirements document"))
    return held, story_id


def log(out, line):
    p = os.path.join(out, "night", "ready-log.md")
    new = not os.path.isfile(p)
    with open(p, "a", encoding="utf-8") as f:
        if new:
            f.write("# Ready-for-dev under the user's pre-approval\n\n")
        f.write(line + "\n")


def flip(story_path, out, story_id):
    """sprint-status.yaml, then the story; any failure puts both back. Returns "" or why."""
    ss = os.path.join(out, "sprint-status.yaml")
    story_before = read(story_path)
    ss_before = read(ss) if os.path.isfile(ss) else None
    new = re.sub(r"^(\*\*Status:\*\*\s*)`?(backlog|draft)`?", r"\1ready-for-dev", story_before, count=1, flags=re.M)
    if new == story_before:
        return "the story's Status line could not be changed"

    def restore():
        for path, text in ((ss, ss_before), (story_path, story_before)):
            if text is not None:
                try:
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(text)
                except OSError:
                    pass

    try:
        if ss_before is not None and re.search(r"^\s*-?\s*id:\s*['\"]?" + re.escape(story_id) +
                                             r"(?:\.[A-Za-z0-9_-]+)?['\"]?\s*(#.*)?$", ss_before, re.M):
            r = subprocess.run([bash_exe(), os.path.join(PLUGIN, "scripts", "update-status.sh"), "story",
                                "--id", story_id, "--status", "ready-for-dev", "--output", out],
                               capture_output=True, text=True)
            msg = (r.stdout + r.stderr).strip()
            if r.returncode != 0 or "WARNING" in msg or "ERROR" in msg:
                restore()
                return "sprint-status.yaml update failed (%s)" % (msg.splitlines() or ["exit %d" % r.returncode])[-1][:120]
        with open(story_path, "w", encoding="utf-8") as f:
            f.write(new)
    except OSError as e:
        restore()
        return "could not write (%s); nothing was changed" % e
    return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("story")
    ap.add_argument("--audit")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    root, out = find_output()
    ch, why = charter_state(out)
    if not ch:
        print("NOT PRE-APPROVED: " + why)
        return 3
    story = a.story if os.path.isabs(a.story) else os.path.join(root, a.story)
    sdir = stories_dir(root, out)
    if os.path.islink(story) or not under(story, sdir):
        print("HELD %s:\n  - the story must be a file inside %s/ (not a link)" % (a.story, os.path.relpath(sdir, root)))
        return 1
    m = re.match(r"^(\d+\.\d+)\.", os.path.basename(story))
    twins = [f for b, _, fs in os.walk(sdir) for f in fs
             if m and f.endswith(".story.md") and re.match(re.escape(m.group(1)) + r"\.", f)]
    if len(twins) > 1:
        print("HELD %s:\n  - %d story files share id %s (%s): only one may exist" % (a.story, len(twins), m.group(1), ", ".join(sorted(twins))))
        return 1
    held, sid = checks(story, a.audit and (a.audit if os.path.isabs(a.audit) else os.path.join(root, a.audit)), root, out, ch)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rel = os.path.relpath(story, root)
    if held and held[0].startswith("the charter does not pre-approve"):
        print("NOT PRE-APPROVED: " + held[0])
        return 3
    if held:
        print("HELD %s:\n" % rel + "\n".join("  - " + h for h in held))
        if not a.dry_run:
            log(out, "- %s · HELD · `%s` · %s" % (stamp, rel, "; ".join(held)))
        return 1
    if a.dry_run:
        print("WOULD MAKE READY %s (all pre-approval checks pass)" % rel)
        return 0
    err = flip(story, out, sid)
    if err:
        print("HELD %s:\n  - %s" % (rel, err))
        log(out, "- %s · HELD · `%s` · %s" % (stamp, rel, err))
        return 1
    log(out, "- %s · READY · `%s` · audit `%s` · all pre-approval checks passed" % (stamp, rel, os.path.relpath(a.audit if os.path.isabs(a.audit) else os.path.join(root, a.audit), root)))
    print("READY-FOR-DEV %s (pre-approved by the user in the charter; logged in night/ready-log.md)" % rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
