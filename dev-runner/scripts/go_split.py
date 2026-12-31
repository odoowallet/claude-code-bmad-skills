#!/usr/bin/env python3
"""Runs one big Go test package as several processes at once (dev_runner.test_go_split).

`runner.py test full|failed` puts this in GOFLAGS as `-exec`, so `go test` starts every test binary
through it, whatever script the project wraps around `go test`. A package named in
DEV_RUNNER_GO_SPLIT ("cmd/app=4 internal/orders=2") has its tests dealt out over N processes; any
other package, and any call that already selects tests, runs exactly as before.

Every test the binary lists runs once, in one of the processes. The package passes only when every
process passes. The output of each process is printed whole, so the log reads as usual.
"""
import os
import re
import signal
import subprocess
import sys
import tempfile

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

    def stop(num, _frame):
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
