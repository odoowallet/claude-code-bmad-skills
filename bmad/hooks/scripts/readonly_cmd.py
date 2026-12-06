#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — is this shell command read-only? (used by auto-allow.sh;
the dev-runner plugin bundles the same file)

Reads ONE shell command on stdin. Exit 0 = every part of it only reads (safe to approve
without a prompt); exit 1 = anything else (the normal permission flow decides).

Accepted: chains of read-only commands joined by ; | && ||, a `for NAME in …; do …; done`
loop, `cd DIR`, `NAME=value` assignments, `$VAR` expansion, and redirects to /dev/null or
between 1 / 2. Variables set in the command (assignments and loop words) are substituted
before each part is checked, so `B=--output=x; git diff $B` is rejected like the plain form. Rejected outright:
newlines, command or process substitution ($( ` <( >( ), background &, subshells,
here-docs, an assignment in front of a command (`X=1 git …`), any other redirect, and any
command not listed below.

Read-only commands:
  git   [-C dir] [--no-pager] status|log|diff|show|rev-parse|ls-files|ls-tree|blame|
        shortlog|describe|cat-file|merge-base|rev-list|for-each-ref|name-rev|grep|
        worktree list|stash list|branch (listing flags only)|remote -v
        (never -c, --output, -o, --ext-diff, grep -O / --open-files-in-pager)
  text  echo printf cat head tail grep egrep fgrep wc cut tr sort uniq nl comm column
        basename dirname ls pwd true jq diff
        (sort -o / --output, tail -f, uniq with an output file and jq with
        --rawfile etc. are rejected)
  sed   printing only: -n with N / N,M / $ / /re/ followed by p (no -i, no w / e / r)
  cd    to any directory
  bash|sh|zsh -c '<script>'  when the script itself passes this check (nested up to 3)
  find  without -exec -execdir -ok -okdir -delete -fprint -fprintf -fls

It never runs the command. It only reads the text.
"""
import itertools
import re
import shlex
import sys

GIT_READ = {"status", "log", "diff", "show", "rev-parse", "ls-files", "ls-tree", "blame",
            "shortlog", "describe", "cat-file", "merge-base", "rev-list", "for-each-ref",
            "name-rev", "grep"}
GIT_BAD = ("--output", "--ext-diff", "-o", "-O", "--open-files-in-pager")
TEXT = {"echo", "printf", "cat", "head", "tail", "grep", "egrep", "fgrep", "wc", "cut", "tr",
        "sort", "uniq", "nl", "comm", "column", "basename", "dirname", "ls", "pwd", "true",
        "jq", "diff"}
FIND_BAD = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-fprint", "-fprint0",
            "-fprintf", "-fls"}
SEPARATORS = {";", "|", "&&", "||"}
BRANCH_LIST = {"--show-current", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv",
               "--no-color", "--color=never"}


def git_ok(args):
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] == "-C" and i + 1 < len(args):
            i += 2
        elif args[i] == "--no-pager":
            i += 1
        else:
            return False                      # -c, --git-dir, --exec-path, ...
    if i >= len(args):
        return False
    sub, rest = args[i], args[i + 1:]
    if any(a == b or a.startswith(b + "=") for a in rest for b in GIT_BAD):
        return False
    if sub in GIT_READ:
        return True
    if sub == "branch":
        return all(a in BRANCH_LIST for a in rest)
    if sub in ("worktree", "stash"):
        return rest[:1] == ["list"]
    if sub == "remote":
        return rest in (["-v"], ["--verbose"], [])
    return False


SED_PRINT = re.compile(r"^(\d+|\$|/[^/]*/)?(,(\d+|\$|/[^/]*/))?p$")


def sed_ok(args):
    script, quiet = None, False
    for a in args:
        if a in ("-n", "--quiet", "--silent"):
            quiet = True
        elif a in ("-E", "-r", "--regexp-extended"):
            continue
        elif a.startswith("-"):
            return False                      # -i, -e, -f, --in-place, ...
        elif script is None:
            script = a
    return quiet and script is not None and bool(SED_PRINT.match(script))


def text_ok(cmd, args):
    if cmd == "sort":
        return not any(a == "-o" or a.startswith("-o") or a.startswith("--output") for a in args)
    if cmd == "tail":
        return not any(a in ("-f", "-F", "--follow") or a.startswith("--follow") for a in args)
    if cmd == "uniq":
        return len([a for a in args if not a.startswith("-")]) <= 1
    if cmd == "jq":
        return not any(a in ("--rawfile", "--slurpfile", "-f", "--from-file") for a in args)
    return True


def simple_ok(words, extra=(), depth=0):
    if not words:
        return False
    cmd, args = words[0], words[1:]
    if cmd in extra:
        return True
    if cmd in ("bash", "sh", "zsh") and len(args) == 2 and args[0] in ("-c", "-lc", "-ec"):
        return depth < 3 and check(args[1], extra, depth + 1)
    if "=" in cmd:
        return False                          # VAR=value prefix
    if cmd == "git":
        return git_ok(args)
    if cmd == "find":
        return not any(a in FIND_BAD for a in args)
    if cmd == "sed":
        return sed_ok(args)
    if cmd == "cd":
        return len(args) <= 1
    if cmd in TEXT:
        return text_ok(cmd, args)
    return False


VAR = re.compile(r"\$(?:\{([A-Za-z_]\w*)\}|([A-Za-z_]\w*))")


def expand(word, env):
    """Every value `word` can take with the variables set inside the command; unknown
    variables (from the user's environment) stay as written."""
    names = [m.group(1) or m.group(2) for m in VAR.finditer(word)]
    known = [n for n in dict.fromkeys(names) if n in env]
    if not known:
        return [word]
    out = []
    for vals in itertools.product(*[env[n] for n in known]):
        w = word
        for n, v in zip(known, vals):
            w = re.sub(r"\$(\{" + n + r"\}|" + n + r"\b)", lambda _m, v=v: v, w)
        out.append(w)
    return out


def check(command, extra=(), depth=0):
    if not command.strip() or "\n" in command or "\r" in command:
        return False
    for bad in ("$(", "`", "<(", ">(", "<<"):
        if bad in command:
            return False
    lex = shlex.shlex(command, posix=True, punctuation_chars=";&|<>()")
    lex.whitespace_split = True
    try:
        tokens = list(lex)
    except ValueError:                        # unbalanced quotes
        return False

    # split into segments, validating redirects on the way
    segments, cur, i = [], [], 0
    while i < len(tokens):
        t = tokens[i]
        if t in SEPARATORS:
            segments.append(cur)
            cur = []
        elif t in (">", ">>", "&>"):
            if i + 1 >= len(tokens) or tokens[i + 1] != "/dev/null":
                return False
            i += 1
        elif t == ">&":
            if i + 1 >= len(tokens) or tokens[i + 1] not in ("1", "2"):
                return False
            i += 1
        elif t and set(t) <= set(";&|<>()"):
            return False                      # & ( ) < and anything unexpected
        else:
            cur.append(t)
        i += 1
    segments.append(cur)

    # a stray fd number left by "2>/dev/null" sits at the end of the previous words: drop it
    loop = 0
    env = {}                                  # NAME -> possible values set inside this command
    for seg in segments:
        words = list(seg)
        if len(words) == 1 and re.match(r"^[A-Za-z_]\w*=", words[0]):
            name, val = words[0].split("=", 1)
            env[name] = expand(val, env)      # a lone assignment: remember it, nothing runs
            continue
        while words and words[-1] in ("1", "2") and len(words) > 1:
            words.pop()
        if not words:
            return False
        if words[0] == "for":
            if len(words) < 3 or words[2] != "in" or not words[1].isidentifier():
                return False
            env[words[1]] = [w for v in words[3:] for w in expand(v, env)] or [""]
            loop += 1
            continue
        if words[0] == "do":
            if loop <= 0:
                return False
            words = words[1:]
        if words == ["done"]:
            loop -= 1
            if loop < 0:
                return False
            continue
        for combo in itertools.islice(itertools.product(*[expand(w, env) for w in words]), 64):
            if not simple_ok(list(combo), extra, depth):
                return False
    return loop == 0


if __name__ == "__main__":
    sys.exit(0 if check(sys.stdin.read().rstrip("\n")) else 1)
