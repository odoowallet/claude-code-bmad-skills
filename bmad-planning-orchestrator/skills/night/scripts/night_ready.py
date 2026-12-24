#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — night ready-for-dev gate (pre-approval).

  night_ready.py <story-file> --audit <audit-report> [--dry-run]

The ONLY way a story becomes `ready-for-dev` while a night charter is open. The user set
the criteria at Sleep, in the charter (`preapprove`, `preapprove_epics`,
`preapprove_ai_cqs`); the charter is write-protected all night, so nothing here can widen
them. Every check must pass:

  1. the charter is open and pre-approves `ready-for-dev`, and the story's epic is listed
  2. the story is `backlog` (or `draft`) and its Risk is not `critical` (critical stories
     always wait for the user: they approve the plan before dev starts)
  3. Story, Acceptance Criteria (numbered), Dev Notes, Testing and Owned File/Module Scope
     are filled (no {{placeholder}} left, at least one owned path)
  4. no Open CQ: none unchecked under ## Clarifications (CQ), none Open in cq-log.md among
     the CQ ids the story names
  5. CQs the AI decided: preapprove_ai_cqs `audited` → each has `Audit: PASS`;
     `none` → any AI-decided CQ holds the story
  6. --audit: a readiness-auditor report inside <output>/audit/ with `**Verdict:** PASS`
     (CONCERNS / FAIL hold it), that names this story file, written AFTER the story's last
     change
  7. story_size_check.py passes (no SPLIT) and trace_check.py --partial has no errors

Pass → `**Status:** ready-for-dev` in the story, the same in sprint-status.yaml (when it
lists the story), and one line in <output>/night/ready-log.md. Fail → nothing changes; the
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
    risk = re.search(r"^\*\*Risk:\*\*.*\(([a-z]+)\)", text, re.M)
    if risk and risk.group(1) == "critical":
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
    if ids:
        mod = load_cq_parser()
        cqs = {c["id"]: c for c in mod.parse(read(os.path.join(out, "cq-log.md")))}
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

    # 6 audit report
    if not audit_path:
        held.append("no --audit report (readiness-auditor, opus) given")
    else:
        ap = os.path.abspath(audit_path)
        atext = read(ap)
        if not ap.startswith(os.path.abspath(os.path.join(out, "audit")) + os.sep):
            held.append("the audit report must be under %s/audit/" % os.path.relpath(out, root))
        elif not atext:
            held.append("audit report not found: %s" % audit_path)
        else:
            v = re.search(r"\*\*Verdict:\*\*\s*(PASS|CONCERNS|FAIL)", atext)
            if not v or v.group(1) != "PASS":
                held.append("audit verdict is %s, not PASS" % (v.group(1) if v else "missing"))
            if name not in atext and ("story " + story_id) not in atext.lower() and story_id + ":" not in atext:
                held.append("the audit report does not name this story (%s)" % name)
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
    text = read(story_path)
    text = re.sub(r"^(\*\*Status:\*\*\s*)`?(backlog|draft)`?", r"\1ready-for-dev", text, count=1, flags=re.M)
    with open(story_path, "w", encoding="utf-8") as f:
        f.write(text)
    ss = os.path.join(out, "sprint-status.yaml")
    if os.path.isfile(ss) and re.search(r"id:\s*['\"]?" + re.escape(story_id) + r"\b", read(ss)):
        subprocess.run(["sh", os.path.join(PLUGIN, "scripts", "update-status.sh"), "story", "--id", story_id,
                        "--status", "ready-for-dev", "--output", out], capture_output=True)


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
    flip(story, out, sid)
    log(out, "- %s · READY · `%s` · audit `%s` · all pre-approval checks passed" % (stamp, rel, os.path.relpath(a.audit if os.path.isabs(a.audit) else os.path.join(root, a.audit), root)))
    print("READY-FOR-DEV %s (pre-approved by the user in the charter; logged in night/ready-log.md)" % rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
