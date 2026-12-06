#!/usr/bin/env python3
"""dev-runner — tab guard: warn when a second tab drives a run another tab is already driving.

Agents belong to the tab that started them, and a new tab shows "0 agents", so it cannot see
a run that is in flight elsewhere. Two tabs on one run would merge and test over each other.
The run keeps a small lease file next to its state:

    <output>/.local/dev-run/lease.json   {"session": "...", "since": epoch, "beat": epoch}

  pre  (PreToolUse, every tool)  the tab that holds the lease refreshes `beat` (throttled).
       Any other tab that is about to RUN a state-changing runner.py command (init, start,
       set, merge, approve, …) while the lease is live and work is in flight gets ONE
       permission question that names the other tab and how long ago it was active.
  post (PostToolUse, Bash)       a state-changing runner.py command that actually ran takes
       the lease for this tab. A denied question therefore never moves it.

Live = beat within dev_runner.tab_guard_minutes (default 15) AND (a story / fix / sync is in
flight, or the beat is under 2 minutes old). A tab that stopped at the stop card with nothing
in flight never blocks a new tab. dev_runner.tab_guard: off turns it off.
Reads the hook JSON on stdin; writes only lease.json. Never blocks: the worst outcome is a question.
"""
import glob
import json
import os
import re
import sys
import time

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
RUNNING = ("running", "review", "fixing", "resolving")
DRIVING = ("init", "start", "set", "merge", "approve", "resolve", "fix", "merge-fix", "fix-set",
           "sync", "publish", "land", "finish-set", "pr-set", "pr-config", "walkthrough", "tested")
CALL = re.compile(r"runner\.py[\"']?\s+(" + "|".join(DRIVING) + r")\b")


def cfg_text():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        if "output_folder" in t:
            return t
    return ""


def cfg(text, section, key, default=""):
    inside = False
    for line in text.splitlines():
        if re.match(r"^[^\s#]", line):
            inside = line.split(":", 1)[0].strip() == section
            continue
        m = re.match(r"^\s+" + re.escape(key) + r":\s*(.*)$", line)
        if inside and m:
            v = re.sub(r"(^|\s+)#.*$", "", m.group(1)).strip().strip("\"'")
            return v if v and "{{" not in v else default
    return default


def state_dir(text):
    m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", text, re.M)
    rel = m.group(1).rstrip("/") if m and "{{" not in m.group(1) else "bmad-output"
    return os.path.join(ROOT, rel, ".local", "dev-run")


def read_json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def in_flight(sd):
    st = read_json(os.path.join(sd, "state.json"))
    if any(s.get("status") in RUNNING for s in (st.get("stories") or {}).values()):
        return True
    if any(f.get("status") in ("fixing", "resolving") for f in (st.get("fixes") or {}).values()):
        return True
    return (st.get("sync") or {}).get("status") in ("conflict", "resolving")


def ago(sec, vi=False):
    m = int(sec // 60)
    if m < 1:
        return "chưa tới 1 phút" if vi else "under a minute"
    return f"{m} phút" if vi else f"{m} min"


def is_vi(text):
    return cfg(text, "languages", "communication").lower().startswith(("vietnam", "tiếng việt", "vi"))


def write(path, lease):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        json.dump(lease, open(tmp, "w", encoding="utf-8"))
        os.replace(tmp, path)
    except OSError:
        pass


def main(mode):
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    text = cfg_text()
    sid = data.get("session_id") or ""
    if not text or not sid or cfg(text, "dev_runner", "tab_guard", "ask").lower() == "off":
        return 0
    sd = state_dir(text)
    if not os.path.isfile(os.path.join(sd, "state.json")) and mode == "pre":
        return 0
    path = os.path.join(sd, "lease.json")
    lease = read_json(path)
    t = time.time()
    try:
        ttl = float(cfg(text, "dev_runner", "tab_guard_minutes", "15")) * 60
    except ValueError:
        ttl = 900.0
    mine = lease.get("session") == sid
    cmd = (data.get("tool_input") or {}).get("command", "") if data.get("tool_name") in ("Bash", "PowerShell") else ""
    drives = bool(CALL.search(cmd))

    if mode == "post":
        if drives and (not mine or not lease):
            write(path, {"session": sid, "since": t, "beat": t})
        elif drives and mine:
            lease["beat"] = t
            write(path, lease)
        return 0

    # pre
    if mine:
        if t - float(lease.get("beat", 0)) > 30:
            lease["beat"] = t
            write(path, lease)
        return 0
    if not drives or not lease:
        return 0
    idle = t - float(lease.get("beat", 0))
    if idle > ttl or not (idle < 120 or in_flight(sd)):
        return 0
    other = str(lease.get("session", ""))[:8]
    if is_vi(text):
        why = (f"dev-runner: run này đang được tab khác điều khiển (phiên {other}, hoạt động lần cuối: {ago(idle, True)} trước). "
               "Agent thuộc về tab đó, tab này không thấy chúng. Chạy ở đây có thể đè lên việc merge và test đang chạy. "
               "Nếu tab kia đã dừng hoặc đã đóng thì chọn Allow để tab này tiếp quản. Nếu không, chọn Deny rồi dùng "
               "/dev-runner:status để xem tiến độ.")
    else:
        why = (f"dev-runner: another tab is driving this run (session {other}, active {ago(idle)} ago). Its agents "
               "belong to that tab and this one cannot see them; running here can collide with merges and tests in "
               "flight. If that tab has stopped or is closed, choose Allow and this tab takes over. Otherwise "
               "choose Deny and use /dev-runner:status to watch the run.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "ask",
                                             "permissionDecisionReason": why}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "pre"))
