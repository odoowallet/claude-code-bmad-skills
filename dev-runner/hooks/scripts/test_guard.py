#!/usr/bin/env python3
"""dev-runner — shell guard during a dev run (PreToolUse on Bash / PowerShell, main tab AND agents).

Active only in a project that has a dev run (<output>/.local/dev-run/state.json). Three rules:

1. A background command (`run_in_background`) needs a `description`. Without one the task list
   shows the raw command ("cd /Users/…") and nobody can tell what has been running for an hour.
2. The whole test suite is not run by hand. It goes through `runner.py test full`, which reuses a
   pass on the same commit, runs one long run at a time on the machine, names the task and keeps
   the log. A hand-typed full run (or a "baseline" full run on the base branch to compare) costs
   tens of minutes each time. Caught: the configured dev_runner.test_full command, and the usual
   whole-suite forms with no package / file / filter (`go test ./...`, bare `pytest`, `cargo
   test`, `flutter test`, `mvn test`, `gradle test`, `npm test`, `dotnet test`).
   Named packages / files (`go test ./internal/orders/...`, `pytest tests/test_x.py`) pass.

3. An agent does not poll: a bare `sleep` of 30 seconds or more (not inside an until / while / for loop) is
   denied. Every look at a running command sends the agent's whole conversation again; its end wakes it.

Commands run by runner.py itself never reach this hook. dev_runner.test_guard: off turns it off.
Reads the hook JSON on stdin; writes nothing. Denies with a reason the model can act on.
"""
import glob
import json
import os
import re
import shlex
import sys

ROOT = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())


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


def has_run(text):
    m = re.search(r"^\s*output_folder:\s*['\"]?([^'\"#\s]+)", text, re.M)
    rel = m.group(1).rstrip("/") if m and "{{" not in m.group(1) else "bmad-output"
    return os.path.isfile(os.path.join(ROOT, rel, ".local", "dev-run", "state.json"))


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def segments(cmd):
    """Split a shell line into simple commands (on && || ; | and newlines)."""
    return [s.strip() for s in re.split(r"&&|\|\||;|\||\n", cmd) if s.strip()]


def words(seg):
    try:
        w = shlex.split(seg)
    except ValueError:
        w = seg.split()
    while w and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w[0]):   # FOO=1 go test …
        w = w[1:]
    # wrappers: pixi run, npx, uv run, poetry run, bundle exec, env, time, nice, timeout N
    changed = True
    while changed and w:
        changed = False
        for pre in (["pixi", "run"], ["uv", "run"], ["poetry", "run"], ["bundle", "exec"], ["npx"],
                    ["env"], ["time"], ["nice"], ["command"], ["exec"]):
            if w[:len(pre)] == pre:
                w = w[len(pre):]
                changed = True
        if w and w[0] == "timeout" and len(w) > 1:
            w = w[2:] if not w[1].startswith("-") else w[1:]
            changed = True
    if w:
        w[0] = os.path.basename(w[0])
    return w


def args_only(w, start):
    """Positional args (not flags, not flag values we know take one)."""
    out, skip = [], False
    takes_value = {"-p", "-timeout", "-run", "-count", "-tags", "-parallel", "-k", "-m", "-n",
                   "--timeout", "-c", "--config", "-o", "--maxfail", "--reporter", "--project",
                   "-coverprofile", "-covermode", "-coverpkg"}
    for a in w[start:]:
        if skip:
            skip = False
            continue
        if a.startswith("-"):
            if a in takes_value:
                skip = True
            continue
        out.append(a)
    return out


def whole_suite(w):
    if not w:
        return False
    t = w[0]
    if t == "go" and len(w) > 1 and w[1] == "test":
        pk = args_only(w, 2)
        return "-run" not in w and (not pk or pk == ["./..."] or pk == ["..."])
    if t in ("pytest", "py.test") or (t.startswith("python") and w[1:3] == ["-m", "pytest"]):
        start = 1 if t in ("pytest", "py.test") else 3
        return "-k" not in w and not args_only(w, start)
    if t == "cargo" and w[1:2] == ["test"]:
        return not args_only(w, 2)
    if t == "flutter" and w[1:2] == ["test"]:
        return not args_only(w, 2)
    if t == "dotnet" and w[1:2] == ["test"]:
        return "--filter" not in w
    if t in ("mvn", "mvnw", "./mvnw") and "test" in w:
        return not any(a.startswith("-Dtest=") for a in w)
    if t in ("gradle", "gradlew", "./gradlew") and any(a == "test" or a.endswith(":test") for a in w):
        return "--tests" not in w
    if t in ("npm", "pnpm", "yarn", "bun") and (w[1:2] == ["test"] or w[1:3] == ["run", "test"]):
        rest = w[2:] if w[1:2] == ["test"] else w[3:]
        return not [a for a in rest if a != "--" and not a.startswith("-")]
    return False


def polls(cmd):
    """A long bare sleep: `sleep 120; tail log`. A loop that waits for a server is one call and passes."""
    if re.search(r"\b(until|while|for)\b", cmd):
        return False
    unit = {"": 1, "s": 1, "m": 60, "h": 3600}
    for s in segments(cmd):
        m = re.match(r"sleep\s+(\d+(?:\.\d+)?)([smh]?)$", s)
        if m and float(m.group(1)) * unit[m.group(2)] >= 30:
            return True
    return False


def deny(reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))
    return 0


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if data.get("tool_name") not in ("Bash", "PowerShell"):
        return 0
    text = cfg_text()
    if not text or cfg(text, "dev_runner", "test_guard", "on").lower() == "off" or not has_run(text):
        return 0
    ti = data.get("tool_input") or {}
    cmd = ti.get("command") or ""
    if "runner.py" in cmd:
        return 0
    if ti.get("run_in_background") and not norm(ti.get("description")):
        return deny("dev-runner: a background command needs a `description` that says what it runs and for "
                    "what (e.g. \"Smoke re-run, task 12, on the epic head\"), so the task list shows its name "
                    "instead of raw shell text. Add it and run the command again. Long test runs go through "
                    "`runner.py test …`, which names them itself.")
    if data.get("agent_id") and polls(cmd):
        return deny("dev-runner: do not sleep and look again; every look sends your whole conversation again. Run the "
                    "command in the foreground with a long `timeout`, or with `run_in_background` and a "
                    "`description`, then end your turn: its end wakes you. Waiting for a server to start: one "
                    "`until <check>; do sleep 2; done` call.")
    full = norm(cfg(text, "dev_runner", "test_full"))
    hit = False
    for s in segments(cmd):
        s = norm(s)
        if full and (s == full or s.endswith(" " + full) or (" " + s).find(" " + full + " ") >= 0):
            rest = s[s.index(full) + len(full):].split()
            hit = hit or all(a.startswith("-") for a in rest)   # flags only = still the whole suite
        hit = hit or whole_suite(words(s))
    if hit:
        PR = os.environ.get("CLAUDE_PLUGIN_ROOT") or "${CLAUDE_PLUGIN_ROOT}"
        return deny("dev-runner: this runs the WHOLE test suite by hand. During a dev run the full suite goes "
                    f"through `bash \"{PR}/scripts/py.sh\" \"{PR}/scripts/runner.py\" test full` "
                    "(the orchestrating tab runs it; it reuses a pass on the same commit, runs one long run at a "
                    "time and keeps the log). Agents and PR gates run only the packages / files the change "
                    "touches (`go test ./internal/<pkg>/...`, a spec file) or `runner.py test failed`. Never run "
                    "the full suite on the base branch to compare: re-run only the failing packages there. A "
                    "project rule that really needs another full run on the same commit: ask the user, and with "
                    "their OK run `runner.py test full --force`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
