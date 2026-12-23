#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — what is running right now? (read-only)

The orchestrator is the Claude tab itself: it spawns subagents (story-author, readiness-auditor,
dev-runner's developer / reviewer …). In the VS Code extension a background agent is nearly
invisible, so this reads Claude Code's own session logs for this project and lists:
  - the Claude tabs (sessions) of this project active in the last --minutes;
  - per tab, its subagents: task, type, model, background or not, started, last action,
    and whether it is still running, finished, or went quiet;
  - the dev-runner run state, when there is one.
It reads ~/.claude/projects/<project>/ only and never writes. That folder is Claude Code's
internal format: when it cannot be read, it says so and exits 0.

Usage:
  activity.py [--minutes 120] [--json]
  activity.py --stop-line        Stop hook: reads the hook JSON on stdin; prints a systemMessage
                                 when this tab still has background agents running, else nothing
"""
import datetime
import glob
import json
import os
import re
import sys
import time

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
PROJECTS = os.path.join(os.path.expanduser("~"), ".claude", "projects")
RUNNING_S = 180      # a log written in the last 3 minutes is running
QUIET_S = 20 * 60    # unfinished but silent for 20 minutes: went quiet


def key(path):
    return re.sub(r"[^A-Za-z0-9]", "-", path)


def project_dirs():
    k = key(ROOT)
    out = []
    for d in glob.glob(os.path.join(PROJECTS, "*")):
        b = os.path.basename(d)
        if b == k or b.startswith(k + "--claude-worktrees-") or b.startswith(k + "--worktrees-"):
            out.append(d)
    return out


def lines(path, tail=None):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            ls = f.read().splitlines()
    except OSError:
        return []
    ls = ls[-tail:] if tail else ls
    out = []
    for l in ls:
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def hm(ts):
    return datetime.datetime.fromtimestamp(ts).strftime("%H:%M")


def iso_ts(s):
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def describe(tool):
    i = tool.get("input") or {}
    target = i.get("file_path") or i.get("path") or i.get("pattern") or i.get("command") or i.get("description") or ""
    if i.get("file_path") or i.get("path"):
        target = os.path.basename(str(target).rstrip("/")) or target
    target = re.sub(r"\s+", " ", str(target))[:60]
    return f"{tool.get('name', '?')} {target}".strip()


def agent_info(meta_path, now):
    try:
        meta = json.load(open(meta_path, encoding="utf-8"))
    except (OSError, ValueError):
        meta = {}
    log = meta_path.replace(".meta.json", ".jsonl")
    recs = lines(log)
    mtime = os.path.getmtime(log) if os.path.isfile(log) else os.path.getmtime(meta_path)
    started = next((iso_ts(r.get("timestamp")) for r in recs if r.get("timestamp")), None) or mtime
    last_tool, final = "", False
    for r in reversed(recs):
        m = r.get("message") or {}
        c = m.get("content")
        if not isinstance(c, list):
            continue
        uses = [b for b in c if b.get("type") == "tool_use"]
        if uses and not last_tool:
            last_tool = describe(uses[-1])
        if m.get("role") == "assistant" and not final and r is recs[-1] and not uses and any(b.get("type") == "text" for b in c):
            final = True
        if last_tool:
            break
    age = now - mtime
    state = "finished" if final else ("running" if age < RUNNING_S else ("quiet" if age > QUIET_S else "waiting"))
    return {"id": os.path.basename(log).replace(".jsonl", ""), "task": meta.get("description", ""),
            "type": meta.get("agentType", ""), "model": (meta.get("model") or "").replace("claude-", ""),
            "background": meta.get("requestShape") == "background", "started": started, "last_write": mtime,
            "last_action": last_tool, "state": state}


def last_ask(recs):
    """The user's latest typed message in a tab (skips tool results and injected skill / system text)."""
    for r in reversed(recs):
        m = r.get("message") or {}
        if m.get("role") != "user" or r.get("isMeta"):
            continue
        c = m.get("content")
        if isinstance(c, list):
            if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                continue
            c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
        text = re.sub(r"<([a-z-]+)[^>]*>[\s\S]*?</\1>", "", c or "").strip()
        if not text or text.startswith(("Base directory for this skill", "Caveat:", "[Request interrupted", "This session is being continued")):
            continue
        return re.sub(r"\s+", " ", text)[:80]
    return ""


def sessions(minutes):
    now = time.time()
    out = []
    for d in project_dirs():
        for log in glob.glob(os.path.join(d, "*.jsonl")):
            sid = os.path.basename(log)[:-6]
            mtime = os.path.getmtime(log)
            agents = [agent_info(m, now) for m in glob.glob(os.path.join(d, sid, "subagents", "*.meta.json"))]
            live = [a for a in agents if a["state"] in ("running", "waiting")]
            if now - mtime > minutes * 60 and not live:
                continue
            recent = [a for a in agents if now - a["last_write"] < minutes * 60 or a in live]
            out.append({"session": sid, "folder": os.path.basename(d), "last_write": mtime,
                        "busy": now - mtime < RUNNING_S, "topic": last_ask(lines(log, 400)),
                        "agents": sorted(recent, key=lambda a: a["started"])})
    return sorted(out, key=lambda s: -s["last_write"])


def dev_run():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        if not m or "{{" in m.group(1):
            continue
        p = os.path.join(ROOT, m.group(1), ".local", "dev-run", "state.json")
        try:
            st = json.load(open(p, encoding="utf-8"))
        except (OSError, ValueError):
            return None
        ss = list(st.get("stories", {}).values())
        cnt = {}
        for s in ss:
            cnt[s.get("status")] = cnt.get(s.get("status"), 0) + 1
        return {"integration": st.get("integration"), "updated": st.get("updated"), "counts": cnt,
                "running": [s.get("short") for s in ss if s.get("status") in ("running", "review", "fixing", "resolving")]}
    return None


def talk_vi():
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^\s+communication:\s*['\"]?([^'\"#\n]+)", t, re.M)
        if m:
            return bool(re.search(r"(?i)\bvi\b|viet", m.group(1)))
    return False


STATE_VI = {"running": "đang chạy", "waiting": "đang chờ", "quiet": "im lặng lâu, có thể đã dừng", "finished": "xong"}


def stop_line():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    sid = data.get("session_id", "")
    if not sid:
        return 0
    now = time.time()
    agents = []
    for d in project_dirs():
        agents += [agent_info(m, now) for m in glob.glob(os.path.join(d, sid, "subagents", "*.meta.json"))]
    live = [a for a in agents if a["background"] and a["state"] in ("running", "waiting")]
    if not live:
        return 0
    vi = talk_vi()
    parts = []
    for a in live[:3]:
        last = f", {'thao tác cuối' if vi else 'last'} {hm(a['last_write'])} {a['last_action']}" if a["last_action"] else ""
        parts.append(f"{a['task'] or a['type']} ({'từ' if vi else 'since'} {hm(a['started'])}{last})")
    more = f" +{len(live) - 3}" if len(live) > 3 else ""
    if vi:
        msg = (f"⏳ {len(live)} agent đang chạy nền: " + "; ".join(parts) + more
               + ". Tab này sẽ nhận kết quả khi xong; xem chi tiết: /bmad:status (gõ được ở tab khác).")
    else:
        msg = (f"⏳ {len(live)} background agent(s) still running: " + "; ".join(parts) + more
               + ". Results come back to this tab; details: /bmad:status (works from another tab).")
    print(json.dumps({"systemMessage": msg[:600]}, ensure_ascii=False))
    return 0


def main():
    if "--stop-line" in sys.argv:
        try:
            return stop_line()
        except Exception:  # noqa: BLE001 — a Stop hook must never break the session
            return 0
    minutes = int(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else 120
    if not os.path.isdir(PROJECTS) or not project_dirs():
        print("no Claude session logs found for this project (or the log format changed) — nothing to show")
        return 0
    ss = sessions(minutes)
    dr = dev_run()
    if "--json" in sys.argv:
        print(json.dumps({"sessions": ss, "dev_run": dr}, ensure_ascii=False, indent=2, default=str))
        return 0
    now = time.time()
    print(f"Claude tabs in this project active in the last {minutes} min: {len(ss)}  (now {hm(now)})")
    for s in ss:
        live = [a for a in s["agents"] if a["state"] in ("running", "waiting")]
        print(f"\n● tab {s['session'][:8]} · {'busy' if s['busy'] else 'idle'} · last write {hm(s['last_write'])}"
              + (f" · worktree {s['folder'][len(key(ROOT)):].lstrip('-')}" if s["folder"] != key(ROOT) else "")
              + (f"\n  last ask: {s['topic']}" if s["topic"] else ""))
        if not s["agents"]:
            print("  no subagents in this window")
        for a in s["agents"]:
            mins = int((a["last_write"] - a["started"]) / 60)
            print(f"  - [{a['state']}] {a['task'] or '(no description)'} · {a['type']} · {a['model'] or '?'}"
                  f"{' · background' if a['background'] else ''} · {hm(a['started'])}–{hm(a['last_write'])} ({mins} min)"
                  + (f"\n      last action: {a['last_action']}" if a["last_action"] else ""))
        if live:
            print(f"  → {len(live)} still working")
    if dr:
        c = dr["counts"]
        print(f"\ndev-runner run on {dr['integration']} (updated {dr['updated']}): {c.get('merged', 0)} merged · "
              f"running {', '.join(dr['running']) or '—'} · {c.get('queued', 0)} queued · {c.get('parked', 0)} parked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
