#!/usr/bin/env python3
"""dev-runner — Stop hook: warn when a dev-run session's context gets large.

Reads the hook JSON on stdin (transcript_path). Counts the text kept since the last
compaction in that transcript (messages, tool calls and results; ~3.5 characters per
token) and, in a session that drives a dev run (it called runner.py), prints ONE
systemMessage when the estimate crosses dev_runner.context_warn (default 150000 tokens of
messages), then again only every further 50000. The run state is in files, so a new tab +
/dev-runner:continue loses nothing, but only once nothing is in flight. With nothing in flight it hands the run over itself (a Stop `block` that makes the session print the stop card and tell the user to open a new tab; dev_runner.auto_handoff: false keeps it a plain message). Silent otherwise. Reads files only.
"""
import json
import os
import re
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


def cfg_val(section, key):
    import glob
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        if "output_folder" not in t:
            continue
        inside = False
        for line in t.splitlines():
            if re.match(r"^[^\s#]", line):
                inside = line.split(":", 1)[0].strip() == section
                continue
            m = re.match(r"^\s+" + re.escape(key) + r":\s*(.*)$", line)
            if inside and m:
                return re.sub(r"\s+#.*$", "", m.group(1)).strip().strip("\"'")
    return ""


def size(path):
    chars, runner = 0, False
    for line in open(path, encoding="utf-8", errors="replace"):
        if '"isCompactSummary":true' in line or '"subtype":"compact_boundary"' in line:
            chars, runner = 0, False
        if '"isSidechain":true' in line:
            continue
        try:
            r = json.loads(line)
        except ValueError:
            continue
        c = (r.get("message") or {}).get("content")
        if isinstance(c, str):
            chars += len(c)
            continue
        for b in c or []:
            t = b.get("type")
            if t == "text":
                chars += len(b.get("text", ""))
            elif t == "tool_use":
                s = json.dumps(b.get("input"), ensure_ascii=False)
                chars += len(s)
                runner = runner or "runner.py" in s
            elif t == "tool_result":
                chars += len(json.dumps(b.get("content"), ensure_ascii=False))
    return chars // 3.5, runner


def in_flight():
    """True while a story / fix / sync of the run is in flight (agents are working)."""
    import glob
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        if "output_folder" not in t:
            continue
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        rel = m.group(1).rstrip("/") if m and "{{" not in m.group(1) else "bmad-output"
        try:
            st = json.load(open(os.path.join(ROOT, rel, ".local", "dev-run", "state.json"), encoding="utf-8"))
        except (OSError, ValueError):
            return False
        run = ("running", "review", "fixing", "resolving")
        return (any(x.get("status") in run for x in (st.get("stories") or {}).values())
                or any(f.get("status") in ("fixing", "resolving") for f in (st.get("fixes") or {}).values())
                or (st.get("sync") or {}).get("status") in ("conflict", "resolving"))
    return False


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    tp = data.get("transcript_path") or ""
    if not tp or not os.path.isfile(tp):
        return 0
    try:
        limit = int(cfg_val("dev_runner", "context_warn") or 150000)
    except ValueError:
        limit = 150000
    if limit <= 0:
        return 0
    tokens, runner = size(tp)
    if not runner or tokens < limit:
        return 0
    mark = os.path.join(os.path.expanduser("~"), ".claude", "dev-runner", "context-warned.json")
    try:
        seen = json.load(open(mark, encoding="utf-8"))
    except (OSError, ValueError):
        seen = {}
    sid = data.get("session_id", tp)
    step = int((tokens - limit) // 50000)
    if seen.get(sid, -1) >= step:
        return 0
    seen[sid] = step
    try:
        os.makedirs(os.path.dirname(mark), exist_ok=True)
        json.dump(dict(list(seen.items())[-50:]), open(mark, "w", encoding="utf-8"))
    except OSError:
        pass
    k = int(tokens / 1000)
    if (cfg_val("dev_runner", "auto_handoff") or "true").lower() != "false" and not data.get("stop_hook_active") \
            and not in_flight():
        # nothing is running, so this is a safe point: hand the run over now instead of only suggesting it
        print(json.dumps({"decision": "block", "reason": (
            f"dev-runner: this session's conversation is about {k}k tokens and nothing is in flight. Hand the run over now, "
            "in this reply: run `runner.py next-step` and show its card unchanged, then tell the user in ONE short line "
            "(in languages.communication) to open a new tab, choose Auto and type /dev-runner:continue; the run state is in "
            "files, so nothing is lost. Do not start new work and do not spawn agents in this tab.")},
            ensure_ascii=False))
        return 0
    lang = cfg_val("languages", "communication").lower()
    if lang.startswith(("vietnam", "tiếng việt", "vi")):
        msg = (f"dev-runner: context của phiên này đã khoảng {k}k token (phần hội thoại). Khi xong lượt đang chạy, "
               "đợi tới khi thẻ dừng hiện ra hoặc không còn agent chạy, rồi mới mở tab mới và gõ /dev-runner:continue. "
               "Đừng mở tab mới khi agent còn đang chạy: agent thuộc về tab này, tab mới hiện 0 agents và không thấy chúng. "
               "Trạng thái nằm trong file nên không mất gì.")
    else:
        msg = (f"dev-runner: this session's conversation is about {k}k tokens. When the current step ends, open a new "
               "tab and type /dev-runner:continue, but only once the stop card shows or no agent is running: agents belong to this tab "
               "and a new tab shows 0 agents and cannot see them. The run state is in files, so nothing is lost.")
    print(json.dumps({"systemMessage": msg}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
