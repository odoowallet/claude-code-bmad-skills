#!/usr/bin/env python3
"""dev-runner — is this shell command read-only? (copy of the planning plugin's checker, used by allow_all.py)

Reads ONE shell command on stdin. Exit 0 = every part of it only reads (safe to approve
without a prompt); exit 1 = anything else (the normal permission flow decides).

Accepted: chains of read-only commands joined by ; | && ||, a `for NAME in …; do …; done`
loop, `$VAR` expansion, and redirects to /dev/null or between 1 / 2. Rejected outright:
newlines, command or process substitution ($( ` <( >( ), background &, subshells,
here-docs, variable assignments, any other redirect, and any command not listed below.

Read-only commands:
  git   [-C dir] [--no-pager] status|log|diff|show|rev-parse|ls-files|ls-tree|blame|
        shortlog|describe|cat-file|merge-base|rev-list|for-each-ref|name-rev|
        worktree list|stash list|branch (listing flags only)|remote -v
        (never -c, --output, -o, --ext-diff)
  text  echo printf cat head tail grep egrep fgrep wc cut tr sort uniq nl comm column
        basename dirname ls pwd true jq diff
        (sort -o / --output, tail -f, uniq with an output file and jq with
        --rawfile etc. are rejected)
  find  without -exec -execdir -ok -okdir -delete -fprint -fprintf -fls

It never runs the command. It only reads the text.
"""
import shlex
import sys

GIT_READ = {"status", "log", "diff", "show", "rev-parse", "ls-files", "ls-tree", "blame",
            "shortlog", "describe", "cat-file", "merge-base", "rev-list", "for-each-ref",
            "name-rev"}
GIT_BAD = ("--output", "--ext-diff", "-o")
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


def simple_ok(words, extra=()):
    if not words:
        return False
    cmd, args = words[0], words[1:]
    if cmd in extra:
        return True
    if "=" in cmd:
        return False                          # VAR=value prefix
    if cmd == "git":
        return git_ok(args)
    if cmd == "find":
        return not any(a in FIND_BAD for a in args)
    if cmd in TEXT:
        return text_ok(cmd, args)
    return False


def check(command, extra=()):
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
    for seg in segments:
        words = list(seg)
        while words and words[-1] in ("1", "2") and len(words) > 1:
            words.pop()
        if not words:
            return False
        if words[0] == "for":
            if len(words) < 3 or words[2] != "in" or not words[1].isidentifier():
                return False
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
        if not simple_ok(words, extra):
            return False
    return loop == 0


if __name__ == "__main__":
    sys.exit(0 if check(sys.stdin.read().rstrip("\n")) else 1)
