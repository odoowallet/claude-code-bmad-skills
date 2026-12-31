"""Long test runs (`runner.py test full|e2e`): one at a time on the machine, never the same one twice.

Everything shared between projects and tabs lives in ~/.claude/dev-runner/tests/
($DEV_RUNNER_HOME/tests): slot locks, one lock and one result per (repo, commit, command),
and one job file per waiting or running call. The locks are flock()s (msvcrt locks on Windows),
so a dead runner frees its own; a command that outlived its runner still counts as a running one.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import time

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None
    import msvcrt

WIN = os.name == "nt"


def bash_exe():
    """The bash to run commands with. On Windows: Git Bash, never WSL's System32\\bash.exe, which
    CreateProcess would find first (it searches System32 before PATH)."""
    if not WIN:
        return "bash"
    pf = [os.environ.get(k) for k in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
    local = os.environ.get("LOCALAPPDATA")
    cands = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"), shutil.which("bash")]
    cands += [os.path.join(b, "Git", "bin", "bash.exe") for b in pf if b]
    cands += [os.path.join(local, "Programs", "Git", "bin", "bash.exe")] if local else []
    for c in cands:
        if c and os.path.isfile(c) and "\\system32\\" not in c.lower().replace("/", "\\"):
            return c
    return "bash"


def lock_file(f, block=True):
    """Exclusive lock on an open file; OSError when not blocking and it is held."""
    if fcntl:
        fcntl.flock(f, fcntl.LOCK_EX | (0 if block else fcntl.LOCK_NB))
        return
    f.seek(0)
    while True:
        try:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError:
            if not block:
                raise
            time.sleep(0.2)


def win_alive(pid):
    """Windows: os.kill(pid, 0) would TERMINATE the process, so ask the kernel instead."""
    import ctypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    h = k.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ctypes.get_last_error() == 5  # access denied: it exists
    code = ctypes.c_ulong()
    ok = k.GetExitCodeProcess(h, ctypes.byref(code))
    k.CloseHandle(h)
    return bool(ok) and code.value == 259  # STILL_ACTIVE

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
        lock_file(f, block=False)
        return f
    except OSError:
        f.close()
        return None


def alive(pid, group=False):
    if not pid:
        return False
    if WIN:
        return win_alive(pid)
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


UNITS = [  # one line per finished unit: (what, pattern with the word and the name)
    ("packages", re.compile(r"^(ok|FAIL|\?)[ \t]+([\w.~-]+(?:/[\w.~-]+)*)[ \t]+(?:[\d.]+s|\(cached\)|\[)", re.M)),
    ("test files", re.compile(r"^\s*(PASS|FAIL)\s+(\S+\.(?:[jt]sx?|mjs|cjs))\b", re.M)),
]


def finished_units(log):
    """(what, {name: passed}) for the units a log says are finished; Go packages first."""
    try:
        text = open(log, encoding="utf-8", errors="replace").read()
    except OSError:
        return "", {}
    for what, rx in UNITS:
        out = {}
        for word, name in rx.findall(text):
            out[name] = out.get(name, True) and word != "FAIL"
        if out:
            return what, out
    return "", {}


def split_state(log):
    """The big Go packages running as several processes (go_split.py) right now."""
    out = []
    for f in glob.glob(glob.escape(log + ".progress") + "/*.json"):
        try:
            out.append(json.load(open(f, encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return out


def progress(j):
    """How far a running job is, in one line, from its log; '' when the log does not say."""
    log = j.get("log") or ""
    what, units = finished_units(log)
    targets = j.get("targets") or []
    parts, inside = [], {}
    for s in split_state(log):
        folder = s.get("dir", "").replace("\\", "/")
        name = next((t for t in targets if (folder + "/").endswith("/" + t.split("/", 1)[-1] + "/")),
                    "/".join(folder.split("/")[-2:]))
        inside[name] = (f"{s['done']}/{s['total']} tests" if "done" in s else
                        f"{s['total']} tests, {s['running']} of {s['processes']} processes running") \
            + (f", {s['failed']} failed" if s.get("failed") else "")
    if targets and (what == "packages" or not units):
        done = [t for t in targets if t in units]
        parts.append(f"{len(done)}/{len(targets)} packages or files done")
    elif units:
        # the whole suite: nobody lists it up front, so the longest of the last logs is the measure
        older = [f for f in glob.glob(os.path.join(os.path.dirname(log), f"{j.get('kind', '')}-*.log"))
                 if os.path.abspath(f) != os.path.abspath(log)]
        older = sorted(older, key=os.path.getmtime)[-3:]
        before = max([len(u) for w, u in map(finished_units, older) if w == what] or [0])
        parts.append(f"{len(units)}" + (f" of about {before}" if before > len(units) else "") + f" {what} done")
    if parts:
        bad = [n for n, ok in units.items() if not ok]
        parts.append(f"{len(bad)} failed" + (": " + ", ".join(bad[:5]) + (" …" if len(bad) > 5 else "") if bad else ""))
    if targets and parts:
        left = [t for t in targets if t not in units]
        if left:
            parts.append("left: " + ", ".join(t + (f" ({inside.pop(t)})" if t in inside else "") for t in left[:6])
                         + (f" (+{len(left) - 6} more)" if len(left) > 6 else ""))
    parts += [f"in {n}: {t}" for n, t in inside.items()]
    return " · ".join(parts)


def describe(j):
    quiet = ""
    far = progress(j) if j["state"] in ("running", "orphan") else ""
    if j["state"] == "running":
        try:
            idle = minutes(os.path.getmtime(j["log"]))
            quiet = f" · no output for {idle} min" if idle >= 10 else ""
        except OSError:
            pass
    return (f"{j['state']:8} {minutes(j['since']):4} min · {j['label']} · {j['cwd']}{quiet}\n"
            + (f"         progress: {far}\n" if far else "")
            + f"         log {j['log']}" + (f" · process group {j['pgid']}" if j["state"] == "orphan" else ""))


def fail_lines(log, limit=15):
    try:
        found = [l.rstrip()[:200] for l in open(log, encoding="utf-8", errors="replace") if FAIL_LINE.search(l)]
    except OSError:
        return []
    return found[:limit] + ([f"… {len(found) - limit} more in the log"] if len(found) > limit else [])


def go_time_limits(log):
    """[(package, limit)] that Go's own time limit stopped (`-timeout`, 10m when nobody sets it). The tests
    after that point never ran, and the test named in the panic only happened to be running. Packages
    print side by side in some logs, so a package is matched by how long it took, not by the next line."""
    try:
        text = open(log, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    limits = {}
    for m in re.finditer(r"^panic: test timed out after (\S+)", text, re.M):
        sec = sum(float(v) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[u]
                  for v, u in re.findall(r"([\d.]+)(ms|h|m|s)", m.group(1)))
        limits[sec] = re.sub(r"(?<=[hm])0[ms]", "", m.group(1))
    out = {}
    for m in re.finditer(r"^FAIL\s+(\S+)\s+([\d.]+)s\s*$", text, re.M):
        hit = [sec for sec in limits if float(m.group(2)) >= sec]
        if hit:
            out[m.group(1)] = limits[max(hit)]
    return sorted(out.items())


def take_slot(slots, job, say, prepare=None):
    """(lock, lane, info). The lane is the slot number, so two runs at once never share one.
    prepare(lane, others) gives this run's isolated environment for that lane, or (None, why)
    when it would share a database or a port with a run that is going: then it waits."""
    told = None
    while True:
        orphans = sum(1 for j in jobs() if j["state"] == "orphan")
        why = ""
        for n in range(max(0, slots - orphans)):
            lock = try_lock(path(f"slot-{n}.lock"))
            if not lock:
                continue
            if not prepare:
                return lock, n, {}
            with open(path("lanes.lock"), "a") as guard:   # one lane check at a time on the machine
                lock_file(guard)
                others = [j for j in jobs() if j["state"] != "waiting" and j["pid"] != job["pid"]]
                info, why = prepare(n, others)
                if info is not None:
                    job.update(state="starting", lane=n, isolated=info.get("isolated") or [])
                    put_job(job)
                    return lock, n, info
            lock.close()
        busy = [j for j in jobs() if j["state"] != "waiting" and j["pid"] != job["pid"]]
        names = ", ".join(j["label"] for j in busy) + why or "another run"
        if names != told:
            say(f"waiting for a test slot ({slots} on this machine): " + "\n".join(
                (["not with: " + why] if why else []) + ["busy:"] + [describe(j) for j in busy]))
            told = names
        time.sleep(POLL)


def execute(command, cwd, log, job, timeout_min, stall_min, say, env=None):
    """Run in its own process group; returns the exit code (124 on timeout). Kills only that group."""
    with open(log, "w", encoding="utf-8") as out:
        if env:
            out.write(f"# test lane {job.get('lane', 0)}: " + " ".join(f"{k}={v}" for k, v in env.items()) + "\n")
            out.flush()
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if WIN else {"start_new_session": True}
        proc = subprocess.Popen([bash_exe(), "-o", "pipefail", "-c", command], cwd=cwd, stdout=out,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                env={**os.environ, **env} if env else None, **group)

    def stop():
        if WIN:  # the whole tree of this run, nothing else
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            return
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

    sigs = [getattr(signal, n) for n in ("SIGTERM", "SIGINT", "SIGHUP") if hasattr(signal, n)]  # no SIGHUP on Windows
    old = {s: signal.signal(s, on_signal) for s in sigs}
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


def run(command, cwd, kind, label, log, slots=1, timeout_min=360, stall_min=20, force=False, say=print,
        prepare=None, key_extra="", meta=None, env=None, targets=None):
    """0 pass (run or reused), 1 fail, 124 timeout. prepare: see take_slot; meta (a dict) gets the
    lane and the isolated values the run used. env: extra variables for the command.
    targets: the packages / files the command runs, when known (for the progress line)."""
    log, cwd = os.path.abspath(log), os.path.abspath(cwd)
    meta = {} if meta is None else meta
    repo = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir") or os.path.realpath(cwd)
    head = clean_head(cwd)
    key = hashlib.sha1("\0".join([os.path.realpath(repo), head or "dirty:" + os.path.realpath(cwd), command, key_extra])
                       .encode()).hexdigest()[:16]
    result = path("results", key + ".json")
    job = {"pid": os.getpid(), "pgid": 0, "state": "waiting", "since": time.time(), "kind": kind,
           "label": label, "cwd": cwd, "log": log, "targets": list(targets or [])}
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
            lock, lane, info = take_slot(slots, job, say, prepare)
            with lock:
                os.makedirs(os.path.dirname(log), exist_ok=True)
                meta.update(lane=lane, isolated=info.get("isolated") or [])
                for w in info.get("warn") or []:
                    say("! " + w)
                say(f"running: {label} · {command}\nin {cwd}\nlog {log}"
                    + (f"\nlane {lane}: " + " ".join(info["isolated"]) if info.get("isolated") else ""))
                far = log + ".progress"
                if (env or {}).get("DEV_RUNNER_GO_SPLIT"):
                    os.makedirs(far, exist_ok=True)
                    env = {**env, "DEV_RUNNER_GO_PROGRESS": far}
                rc = execute(command, cwd, log, job, timeout_min, stall_min, say,
                             env={**(env or {}), **(info.get("env") or {})} or None)
                shutil.rmtree(far, ignore_errors=True)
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
