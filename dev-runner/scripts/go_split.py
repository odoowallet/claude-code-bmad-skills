#!/usr/bin/env python3
"""Runs one big Go test package as several processes at once (dev_runner.test_go_split).

`runner.py test full|failed` puts this in GOFLAGS as `-exec`, so `go test` starts every test binary
through it, whatever script the project wraps around `go test`. A package named in
DEV_RUNNER_GO_SPLIT ("cmd/app=4 internal/orders=2") has its tests dealt out over N processes; any
other package, and any call that already selects tests, runs exactly as before.

Every test the binary lists runs once, in one of the processes. The package passes only when every
process passes. The output of each process is printed whole, so the log reads as usual. That happens at
the end, so until then a small file in DEV_RUNNER_GO_PROGRESS says how many tests are done
(`runner.py test status` reads it).
"""
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

# a call with one of these selects tests itself, or writes one file that N processes would overwrite
WHOLE = ("run", "list", "bench", "fuzz", "coverprofile", "gocoverdir", "cpuprofile", "memprofile",
         "blockprofile", "mutexprofile", "trace", "testlogfile")


def parts_for(cwd, spec):
    cwd = cwd.replace("\\", "/").rstrip("/")
    for tok in spec.split():
        pkg, _, n = tok.rpartition("=")
        pkg = pkg.strip("/")
        if pkg and n.isdigit() and (cwd + "/").endswith("/" + pkg + "/"):
            return int(n)
    return 1


def whole(args):
    for a in args:
        m = re.match(r"^--?test\.(\w+)(?:=(.*))?$", a)
        if m and m.group(1) in WHOLE and m.group(2) != "":
            return True
    return False


class Progress:
    """Counts the finished tests in the output so far. Reads with pread: the processes write through the
    same open file, and a normal read would move the place they write at."""
    END = re.compile(rb"^\x16?--- (PASS|FAIL|SKIP): ", re.M)

    def __init__(self, total, verbose):
        d = os.environ.get("DEV_RUNNER_GO_PROGRESS", "")
        self.file = os.path.join(d, "%d.json" % os.getpid()) if d and os.path.isdir(d) else ""
        self.total, self.verbose, self.at, self.done, self.failed = total, verbose, {}, 0, 0

    def write(self, procs):
        if not self.file:
            return
        for _, out in procs:
            fd = out.fileno()
            pos = self.at.get(fd, 0)
            data = os.pread(fd, max(0, os.fstat(fd).st_size - pos), pos)
            cut = data.rfind(b"\n") + 1      # a half-written line waits for the next look
            self.at[fd] = pos + cut
            ends = self.END.findall(data[:cut])
            self.done += len(ends)
            self.failed += ends.count(b"FAIL")
        state = {"dir": os.getcwd(), "total": self.total, "failed": self.failed, "processes": len(procs),
                 "running": sum(p.poll() is None for p, _ in procs)}
        if self.verbose:                     # without -v Go names only the failing tests
            state["done"] = self.done
        try:
            with open(self.file + ".tmp", "w", encoding="utf-8") as f:
                json.dump(state, f)
            os.replace(self.file + ".tmp", self.file)
        except OSError:
            self.file = ""                   # progress is a nicety: never the reason a test run fails

    def close(self):
        if self.file:
            try:
                os.remove(self.file)
            except OSError:
                pass


def main():
    cmd = sys.argv[1:]
    n = parts_for(os.getcwd(), os.environ.get("DEV_RUNNER_GO_SPLIT", ""))
    if os.name == "nt":   # no exec, and a command line too short for a long test list
        return subprocess.call(cmd)
    if n < 2 or whole(cmd[1:]):
        os.execv(cmd[0], cmd)
    listed = subprocess.run([cmd[0], "-test.list=.*"], capture_output=True, text=True)
    names = [x for x in listed.stdout.split("\n") if re.match(r"^(Test|Example|Fuzz)\w*$", x)]
    if listed.returncode or len(names) < 2 * n:
        os.execv(cmd[0], cmd)

    procs = []
    progress = Progress(len(names), any(re.match(r"^--?test\.v(=(true|test2json))?$", a) for a in cmd))

    def stop(num, _frame):
        progress.close()
        for p, _ in procs:
            if p.poll() is None:
                p.send_signal(num)
        raise SystemExit(128 + num)

    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGQUIT, signal.SIGHUP):
        signal.signal(s, stop)
    for i in range(n):
        out = tempfile.TemporaryFile()
        procs.append((subprocess.Popen(cmd + ["-test.run=^(" + "|".join(names[i::n]) + ")$"],
                                       stdout=out, stderr=subprocess.STDOUT), out))
    while any(p.poll() is None for p, _ in procs):
        progress.write(procs)
        time.sleep(0.5)
    progress.close()
    codes = []
    w = sys.stdout.buffer
    for p, out in procs:
        codes.append(p.wait())
        out.seek(0)
        for line in out:   # one PASS / FAIL for the package, written below
            if line.strip(b"\x16\r\n") not in (b"PASS", b"FAIL"):
                w.write(line)
        w.flush()
    bad = next((c for c in codes if c), 0)
    mark = b"\x16" if any(a == "-test.v=test2json" for a in cmd) else b""
    w.write(mark + (b"FAIL\n" if bad else b"PASS\n"))
    w.flush()
    return bad if bad >= 0 else 128 - bad


if __name__ == "__main__":
    sys.exit(main())
