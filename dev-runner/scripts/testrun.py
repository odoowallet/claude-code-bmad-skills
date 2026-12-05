"""Long test runs (`runner.py test full|e2e`): one at a time on the machine, never the same one twice.

Everything shared between projects and tabs lives in ~/.claude/dev-runner/tests/
($DEV_RUNNER_HOME/tests): slot locks, one lock and one result per (repo, commit, command),
and one job file per waiting or running call. The locks are flock()s, so a dead runner frees
its own; a command that outlived its runner still counts as a running one.
"""
import fcntl
import glob
import hashlib
import json
import os
import re
import signal
import subprocess
import time

HOME = os.path.join(os.environ.get("DEV_RUNNER_HOME")
                    or os.path.join(os.path.expanduser("~"), ".claude", "dev-runner"), "tests")
POLL = float(os.environ.get("DEV_RUNNER_TEST_POLL") or 5)
FAIL_LINE = re.compile(r"^(--- FAIL|FAIL\b|panic:|✘|✗|FAILED\b|ERROR\b|\s*\d+\) )|\bundefined:|build failed|setup failed")


def path(*parts):
    p = os.path.join(HOME, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    return p


def git(cwd, *args):
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def clean_head(cwd):
    """HEAD when no tracked file is modified, else ''. Only then is a result reusable. Untracked
    files are ignored: test runs leave coverage files, reports and caches behind."""
    return (git(cwd, "rev-parse", "HEAD") or "") if git(cwd, "status", "--porcelain", "--untracked-files=no") == "" else ""


def try_lock(file):
    f = open(file, "a")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def alive(pid, group=False):
    if not pid:
        return False
    try:
        (os.killpg if group else os.kill)(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def jobs():
    """Live jobs: state running | waiting | orphan (its runner died, its command did not)."""
    out = []
    for file in glob.glob(os.path.join(HOME, "jobs", "*.json")):
        try:
            j = json.load(open(file, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not alive(j.get("pid")):
            if not alive(j.get("pgid"), group=True):
                try:
                    os.remove(file)
                except OSError:
                    pass
                continue
            j["state"] = "orphan"
        out.append(j)
    return sorted(out, key=lambda v: v.get("since", 0))


def put_job(job):
    file = path("jobs", f"{job['pid']}.json")
    json.dump(job, open(file + ".tmp", "w", encoding="utf-8"), ensure_ascii=False)
    os.replace(file + ".tmp", file)


def drop_job():
    try:
        os.remove(path("jobs", f"{os.getpid()}.json"))
    except OSError:
        pass


def minutes(since):
    return int((time.time() - since) // 60)


def describe(j):
    quiet = ""
    if j["state"] == "running":
        try:
            idle = minutes(os.path.getmtime(j["log"]))
            quiet = f" · no output for {idle} min" if idle >= 10 else ""
        except OSError:
            pass
    return (f"{j['state']:8} {minutes(j['since']):4} min · {j['label']} · {j['cwd']}{quiet}\n"
            f"         log {j['log']}" + (f" · process group {j['pgid']}" if j["state"] == "orphan" else ""))


def fail_lines(log, limit=15):
    try:
        found = [l.rstrip()[:200] for l in open(log, encoding="utf-8", errors="replace") if FAIL_LINE.search(l)]
    except OSError:
        return []
    return found[:limit] + ([f"… {len(found) - limit} more in the log"] if len(found) > limit else [])


def take_slot(slots, job, say):
    told = None
    while True:
        orphans = sum(1 for j in jobs() if j["state"] == "orphan")
        for n in range(max(0, slots - orphans)):
            lock = try_lock(path(f"slot-{n}.lock"))
            if lock:
                return lock
        busy = [j for j in jobs() if j["state"] != "waiting" and j["pid"] != job["pid"]]
        names = ", ".join(j["label"] for j in busy) or "another run"
        if names != told:
            say(f"waiting for a test slot ({slots} on this machine): " + "\n".join(["busy:"] + [describe(j) for j in busy]))
            told = names
        time.sleep(POLL)


def execute(command, cwd, log, job, timeout_min, stall_min, say):
    """Run in its own process group; returns the exit code (124 on timeout). Kills only that group."""
    with open(log, "w", encoding="utf-8") as out:
        proc = subprocess.Popen(["bash", "-o", "pipefail", "-c", command], cwd=cwd, stdout=out,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)

    def stop():
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
            except OSError:
                return
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass

    def on_signal(num, _frame):
        stop()
        drop_job()
        raise SystemExit(128 + num)

    old = {s: signal.signal(s, on_signal) for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)}
    job.update(state="running", since=time.time(), pgid=proc.pid)
    put_job(job)
    warned = False
    try:
        while True:
            try:
                return proc.wait(timeout=POLL)
            except subprocess.TimeoutExpired:
                pass
            if time.time() - job["since"] > timeout_min * 60:
                say(f"TIMEOUT after {timeout_min:g} min: stopping this run's own processes")
                stop()
                return 124
            quiet = time.time() - os.path.getmtime(log) > stall_min * 60
            if quiet and not warned:
                say(f"! no output for {stall_min:g} min: it may be stuck (still running) · log {log}")
            warned = quiet
    finally:
        for s, h in old.items():
            signal.signal(s, h)


def run(command, cwd, kind, label, log, slots=1, timeout_min=360, stall_min=20, force=False, say=print):
    """0 pass (run or reused), 1 fail, 124 timeout."""
    log, cwd = os.path.abspath(log), os.path.abspath(cwd)
    repo = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir") or os.path.realpath(cwd)
    head = clean_head(cwd)
    key = hashlib.sha1("\0".join([os.path.realpath(repo), head or "dirty:" + os.path.realpath(cwd), command])
                       .encode()).hexdigest()[:16]
    result = path("results", key + ".json")
    job = {"pid": os.getpid(), "pgid": 0, "state": "waiting", "since": time.time(), "kind": kind,
           "label": label, "cwd": cwd, "log": log}
    put_job(job)
    waited_since = time.time()
    try:
        told = False
        while True:
            same = try_lock(path("results", key + ".lock"))
            if same:
                break
            if not told:
                say("the same run (same commit, same command) is already going: waiting for its result")
                told = True
            time.sleep(POLL)
        with same:
            if head and not force and os.path.isfile(result):
                r = json.load(open(result, encoding="utf-8"))
                joined = told and r.get("finished", 0) >= waited_since   # the run we waited for
                if r["rc"] == 0 or joined:
                    word = "PASS" if r["rc"] == 0 else "TIMEOUT" if r["rc"] == 124 else f"FAIL (exit {r['rc']})"
                    say(f"{word} (reused, not run again): {label} on {head[:9]} at {r['at']} · log {r['log']}")
                    if r["rc"]:
                        for line in fail_lines(r["log"]):
                            say("  " + line)
                    return r["rc"] if r["rc"] in (0, 124) else 1
            with take_slot(slots, job, say):
                os.makedirs(os.path.dirname(log), exist_ok=True)
                say(f"running: {label} · {command}\nin {cwd}\nlog {log}")
                rc = execute(command, cwd, log, job, timeout_min, stall_min, say)
                took = minutes(job["since"])
                # every outcome is kept: a pass is reused later, any outcome by the runs that waited for it
                if head and clean_head(cwd) == head:
                    json.dump({"rc": rc, "at": time.strftime("%Y-%m-%d %H:%M"), "finished": time.time(),
                               "log": log, "minutes": took}, open(result, "w", encoding="utf-8"))
        say(f"{'PASS' if rc == 0 else 'TIMEOUT' if rc == 124 else f'FAIL (exit {rc})'}: {label} · {took} min · log {log}")
        if rc != 0:
            for line in fail_lines(log):
                say("  " + line)
        return rc if rc in (0, 124) else 1
    finally:
        drop_job()
