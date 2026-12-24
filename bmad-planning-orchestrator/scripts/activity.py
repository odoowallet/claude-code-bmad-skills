#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — what is running right now? (read-only)

The orchestrator is the Claude tab itself: it spawns subagents (story-author, readiness-auditor,
dev-runner's developer / reviewer …). In the VS Code extension a background agent is nearly
invisible, so this reads Claude Code's own session logs for this project and lists:
  - the Claude tabs (sessions) of this project active in the last --minutes;
  - per tab, its subagents: task, type, model, background or not, started, last action,
    and whether it is still running, finished, or went quiet;
  - the dev-runner run state, when there is one: stories merged / total in %, per wave, the
    pace (≈ time left), and the stories that look stuck (running, but no live agent on them,
    or the tab driving the run gone quiet);
  - the night run, when a bmad:night charter is open: queue items finished / total in %,
    the item in progress and for how long, the share of the night used, and whether it looks
    stuck (nothing written for 30+ minutes, or the night's time over but not closed).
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
STALL_S = 10 * 60    # a story "running" with no live agent and no run update for 10 minutes
NIGHT_IDLE_S = 30 * 60   # an open night with nothing written for 30 minutes
LONG_ITEM_S = 90 * 60    # one night item in progress for 90 minutes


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
    prompt = ""
    for r in recs[:3]:
        c = (r.get("message") or {}).get("content")
        prompt = c if isinstance(c, str) else " ".join(b.get("text", "") for b in c or [] if isinstance(b, dict))
        if prompt:
            break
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
            "last_action": last_tool, "state": state, "prompt": prompt[:400]}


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


def out_dirs():
    """The BMAD output folders of this project (config.yaml output_folder)."""
    seen = []
    for c in [os.path.join(ROOT, "bmad-output", "config.yaml")] + sorted(glob.glob(os.path.join(ROOT, "*", "config.yaml"))):
        try:
            t = open(c, encoding="utf-8").read()
        except OSError:
            continue
        m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", t, re.M)
        if m and "{{" not in m.group(1):
            o = os.path.join(ROOT, m.group(1))
            if o not in seen:
                seen.append(o)
    return seen


def local_ts(s):
    """runner.py writes local "YYYY-MM-DD HH:MM"; also accepts ISO."""
    try:
        return datetime.datetime.strptime(str(s)[:16], "%Y-%m-%d %H:%M").timestamp()
    except ValueError:
        return iso_ts(str(s))


def ago(sec):
    m = int(sec // 60)
    return f"{m} min" if m < 90 else f"{m // 60}h{m % 60:02d}"


def dev_run():
    for out in out_dirs():
        sd = os.path.join(out, ".local", "dev-run")
        try:
            st = json.load(open(os.path.join(sd, "state.json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ss = list(st.get("stories", {}).values())
        cnt, waves = {}, {}
        for x in ss:
            cnt[x.get("status")] = cnt.get(x.get("status"), 0) + 1
            w = waves.setdefault(x.get("wave") or 0, [0, 0])
            w[1] += 1
            w[0] += x.get("status") == "merged"
        total, merged = len(ss), cnt.get("merged", 0)
        started, updated = local_ts(st.get("started", "")), local_ts(st.get("updated", ""))
        eta = None
        if started and merged and merged < total:
            eta = (time.time() - started) / merged * (total - merged)   # count-based pace
        lease = None
        try:
            le = json.load(open(os.path.join(sd, "lease.json"), encoding="utf-8"))
            lease = {"session": str(le["session"])[:8], "idle_s": max(0, time.time() - float(le["beat"]))}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return {"integration": st.get("integration"), "updated": st.get("updated"), "updated_ts": updated,
                "counts": cnt, "total": total, "merged": merged,
                "pct": round(100 * merged / total) if total else None,
                "waves": [(w, v[0], v[1]) for w, v in sorted(waves.items())], "eta_s": eta, "lease": lease,
                "running": [x.get("short") for x in ss if x.get("status") in ("running", "review", "fixing", "resolving")]}
    return None


def dev_stalls(dr, agents, now):
    """Stories dev-runner calls running that no live agent works on, and a quiet driving tab."""
    out = []
    for short in dr["running"]:
        pat = re.compile(r"(?<![\d.])" + re.escape(short or "?") + r"(?![\d])")
        mine = [a for a in agents if "dev-runner" in (a["type"] or "") and pat.search(a["task"] + " " + a["prompt"])]
        if any(a["state"] in ("running", "waiting") for a in mine):
            continue
        quiet = [a for a in mine if a["state"] == "quiet"]
        if quiet:
            out.append(f"{short}: its agent has been silent since {hm(quiet[-1]['last_write'])} (quiet 20+ min)")
        elif not dr["updated_ts"] or now - dr["updated_ts"] > STALL_S:
            out.append(f"{short}: marked running, but no agent is working on it"
                       + (f" (last run update {ago(now - dr['updated_ts'])} ago)" if dr["updated_ts"] else ""))
    le = dr.get("lease")
    live_dev = any("dev-runner" in (a["type"] or "") and a["state"] in ("running", "waiting") for a in agents)
    if dr["running"] and le and le["idle_s"] > QUIET_S and not live_dev:
        out.append(f"the tab driving the run ({le['session']}) has been idle {ago(le['idle_s'])}")
    return out


def fm(text, k):
    m = re.search(r"^---\n(.*?)\n---", text, re.S)
    v = re.search(r"^\s*" + re.escape(k) + r":\s*\"?([^\"\n#]*)\"?", m.group(1), re.M) if m else None
    return v.group(1).strip() if v else ""


TERMINAL = ("done", "forked", "proposed", "parked", "tripwired")


def night_run(now):
    for out in out_dirs():
        nd = os.path.join(out, "night")
        try:
            name = open(os.path.join(nd, ".active"), encoding="utf-8").read().strip()
            ch = open(os.path.join(nd, name), encoding="utf-8").read()
        except OSError:
            continue
        if fm(ch, "status") != "open":
            continue
        opened, ends = float(fm(ch, "opened_epoch") or 0), float(fm(ch, "ends_epoch") or 0)
        grace = float(fm(ch, "grace_seconds") or 7200)
        q = re.search(r"^## Queue.*?\n(.*?)(?=^## |\Z)", ch, re.M | re.S)
        items = re.findall(r"^(\d+)\. \[[ x]\] (.+)$", q.group(1) if q else "", re.M)
        done, started = set(), {}
        try:
            prog = open(os.path.join(nd, "progress.md"), encoding="utf-8").read().splitlines()
        except OSError:
            prog = []
        for line in prog:
            m = re.match(r"^\s*-?\s*(\d{1,2}):(\d{2})\s*·\s*([a-z]+)[^·]*·\s*(.+?)(?:\s*·.*)?$", line)
            if not m:
                continue
            num = re.match(r"#?(\d+)\b", m.group(4))
            n = num.group(1) if num else next((i for i, t in items if t.lower()[:30] in m.group(4).lower()
                                                or m.group(4).lower()[:30] in t.lower()), "")
            if not n:
                continue
            if m.group(3) in TERMINAL:
                done.add(n)
                started.pop(n, None)
            elif m.group(3) == "started":
                t = datetime.datetime.fromtimestamp(now).replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0)
                ts = t.timestamp() - (86400 if t.timestamp() > now + 60 else 0)
                started[n] = ts
        # last sign of life: the output folder or any session log of this project
        last = os.path.getmtime(os.path.join(nd, name))
        for base, dirs, files in os.walk(out):
            dirs[:] = [d for d in dirs if d not in (".local", ".git", "node_modules")]
            for f in files:
                try:
                    last = max(last, os.path.getmtime(os.path.join(base, f)))
                except OSError:
                    pass
        for d in project_dirs():
            for f in glob.glob(os.path.join(d, "*.jsonl")) + glob.glob(os.path.join(d, "*", "subagents", "*.jsonl")):
                try:
                    last = max(last, os.path.getmtime(f))
                except OSError:
                    pass
        warn = []
        if ends and now > ends + grace:
            warn.append("the night's time is over but the charter is still open: send any message in that tab to wake it")
        elif now - last > NIGHT_IDLE_S:
            warn.append(f"possibly stuck: nothing written for {ago(now - last)} (the tab may be closed, the machine "
                        "asleep, a dialog waiting, or the quota out)")
        for n, ts in started.items():
            if now - ts > LONG_ITEM_S:
                warn.append(f"item #{n} has been in progress for {ago(now - ts)}")
        total = len(items)
        return {"charter": name, "total": total, "done": len(done & {i for i, _ in items}),
                "pct": round(100 * len(done & {i for i, _ in items}) / total) if total else None,
                "in_progress": [(n, now - ts) for n, ts in sorted(started.items())],
                "time_pct": round(100 * min(1, max(0, (now - opened) / (ends - opened)))) if ends > opened else None,
                "ends": ends, "last_ts": last, "initiative": fm(ch, "initiative"), "warn": warn}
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
    no_logs = not os.path.isdir(PROJECTS) or not project_dirs()
    ss = [] if no_logs else sessions(minutes)
    now = time.time()
    agents = [a for s in ss for a in s["agents"]]
    dr = dev_run()
    if dr:
        dr["stalls"] = dev_stalls(dr, agents, now)
    nr = night_run(now)
    if "--json" in sys.argv:
        print(json.dumps({"sessions": ss, "dev_run": dr, "night_run": nr}, ensure_ascii=False, indent=2, default=str))
        return 0
    if no_logs:
        print("no Claude session logs found for this project (or the log format changed): tabs and agents unknown")
    else:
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
        failed = c.get("failed", 0) + c.get("test-failed", 0)
        print(f"\ndev-runner run on {dr['integration']} (updated {dr['updated']}): "
              f"{dr['merged']}/{dr['total']} stories merged ({dr['pct'] if dr['pct'] is not None else '—'}%) · "
              f"running {', '.join(dr['running']) or '—'} · {c.get('queued', 0)} queued · {c.get('parked', 0)} parked"
              + (f" · {failed} failed" if failed else "")
              + (f" · ≈ {ago(dr['eta_s'])} left at the current pace" if dr["eta_s"] else ""))
        if len(dr["waves"]) > 1 or (dr["waves"] and dr["waves"][0][0]):
            print("  waves: " + " · ".join(f"wave {w} {m}/{t}" for w, m, t in dr["waves"]))
        for w in dr["stalls"]:
            print(f"  ⚠ looks stuck — {w}")
        if dr["stalls"]:
            print("  → open a new tab and run /dev-runner:continue (it picks the run up where it stopped)")
    if nr:
        ip = ", ".join(f"#{n} ({ago(t)})" for n, t in nr["in_progress"])
        print(f"\nnight run ({nr['charter']}): "
              + (f"queue {nr['done']}/{nr['total']} finished ({nr['pct']}%)" if nr["total"] else "no queue (initiative only)")
              + (f" · in progress {ip}" if ip else "")
              + (f" · night {nr['time_pct']}% used, wakes {hm(nr['ends'])}" if nr["time_pct"] is not None else "")
              + f" · last activity {ago(now - nr['last_ts'])} ago")
        if nr["total"] and nr["done"] >= nr["total"]:
            print(f"  queue finished; initiative: {nr['initiative'] or 'queue-only'}")
        for w in nr["warn"]:
            print(f"  ⚠ {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
