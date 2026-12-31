#!/usr/bin/env python3
"""BMAD Planning & Orchestrator — which model does which role on THIS host and account.

The plan names two roles by their Claude Code model: implement (sonnet) and review (opus). Copilot
and Antigravity have other lists, and the list depends on the account's plan. This script says
what to use there, checks it, and remembers the choice for this machine.

Usage: bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/host_models.py" <command> [--host H]

  show                   the saved choice and the models this account had at the last check
  check                  read the live list from the host (the one behind /model; no model is called, free),
                         recommend per role and save. A choice the user made with `set` stays while it is listed
  set --implement M --review M    save a choice of the user ("" or default = back to the recommendation)

No model version is written here: FAMILIES names the lines to prefer and the newest listed one wins.
Saved per machine, not per project (a plan belongs to a person): ~/.claude/dev-runner/host-models.json.
dev-runner reads it. Never edits host settings or project files. Hosts: claude | copilot | antigravity.
Exit codes: 0 ok, 1 could not check, 2 bad usage.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Model lines per role, best first; {v} = any version, the newest listed wins. A line nobody lists is skipped.
FAMILIES = {
    "copilot": {
        "implement": ["claude-sonnet-{v}", "gpt-{v}-sol", "gpt-{v}-terra", "gemini-{v}-hydrogen"],
        "review": ["claude-opus-{v}", "gemini-{v}-carbon", "gpt-{v}-sol", "claude-sonnet-{v}"],
    },
    # subagents take a tier, or (agy 1.6.2+, conversation on a Gemini model) a Gemini id of the picker
    "antigravity": {
        "implement": ["gemini-{v}-hydrogen-high", "flash"],
        "review": ["gemini-{v}-carbon-high", "gemini-{v}-neon-high", "pro"],
    },
}
TIERS = ("inherit", "flash", "pro", "flash_lite")
ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")


def host():
    h = os.environ.get("BMAD_HOST")
    try:
        h = h or open(os.path.join(PLUGIN, "host.txt"), encoding="utf-8").read().strip()
    except OSError:
        pass
    return h if h in FAMILIES else "claude"


def store():
    return os.path.join(os.environ.get("DEV_RUNNER_HOME") or os.path.expanduser("~/.claude/dev-runner"), "host-models.json")


def saved():
    try:
        d = json.load(open(store(), encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save(h, entry):
    d = saved()
    d[h] = dict(entry, checked=datetime.date.today().isoformat())
    os.makedirs(os.path.dirname(store()), exist_ok=True)
    tmp = store() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
    os.replace(tmp, store())


def gh_login():
    """The active gh account: Copilot CLI falls back to it when it has no login of its own."""
    try:
        r = subprocess.run([shutil.which("gh") or "gh", "auth", "status"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return ""
    m = re.search(r"account (\S+)[^\n]*\n\s*- Active account: true", r.stdout + r.stderr)
    return m.group(1) if m else ""


def rank(h, role, have):
    """Listed models of the preferred lines, best first."""
    out = []
    for fam in FAMILIES[h][role]:
        if fam in TIERS:
            out.append(fam)
            continue
        rx = re.compile("^" + re.escape(fam).replace(re.escape("{v}"), r"(\d+(?:[.-]\d+)*)") + "$")
        hits = [(tuple(int(n) for n in re.findall(r"\d+", m.group(1))), x) for x in have for m in [rx.match(x)] if m]
        out += [x for _, x in sorted(hits, reverse=True)]
    return out


def show(h):
    if h == "claude":
        print("Claude Code: implement = sonnet, review = opus (delivery.* in config.yaml). Nothing to map.")
        return 0
    s = saved().get(h)
    print("Host: %s" % h)
    if not s:
        print("  saved: nothing yet. Run `check` (free).")
    elif s.get("auto_only"):
        print("  saved %s: this account can only use Auto. Pass no model to any agent; reviews run on what Auto picks." % s["checked"])
        who = gh_login()
        print("  Tell the user: does your plan let you pick models? Then Copilot CLI is probably on another GitHub account. "
              "Without its own login it uses the active gh account%s. Type /login in `copilot`, choose the account "
              "that has the plan, then run `check` again." % (" (now: %s)" % who if who else ""))
    else:
        have = s.get("available") or {}
        print("  saved %s: implement %s · review %s%s" % (
            s.get("checked"), s.get("implement") or "host default", s.get("review") or "host default",
            " (the user chose: %s)" % ", ".join(s["chosen"]) if s.get("chosen") else ""))
        if have:
            for role in FAMILIES[h]:
                print("  %-9s recommended, best first: %s" % (role, ", ".join(rank(h, role, have)[:4]) or "none of the known lines"))
            print("  all models of this account: %s" % ", ".join(m + (" (%s)" % c if c else "") for m, c in have.items()))
    if h == "copilot":
        print("  Pass a model on the agent call only when it is saved here. Never write `model:` into an agent file: "
              "on an Auto-only account every such agent fails. VS Code has its own login: its model picker is the truth there.")
    else:
        print("  Conversation: a Gemini model for planning and orchestrating. On a Claude model, named "
              "Gemini ids are refused: use inherit for reviews there, so they are not weaker than the conversation.")
    return 0


def copilot_models():
    """{model: cost} from Copilot CLI over ACP; {} = only Auto. Raises RuntimeError when it cannot be told."""
    exe = shutil.which("copilot")
    if not exe:
        raise RuntimeError("no `copilot` command here (VS Code only): read the names in the Chat model picker and use `set`")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) if sys.version_info >= (3, 10) else tempfile.TemporaryDirectory() as d:
        try:
            p = subprocess.Popen([exe, "--acp"], cwd=d, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
        except OSError as e:
            raise RuntimeError(type(e).__name__)
        timer = threading.Timer(45, p.kill)
        timer.start()

        def call(n, method, params):
            p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": n, "method": method, "params": params}) + "\n")
            p.stdin.flush()
            for line in p.stdout:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                if isinstance(m, dict) and m.get("id") == n and "method" not in m:
                    if "result" not in m:
                        raise RuntimeError(str((m.get("error") or {}).get("message") or "error")[:160])
                    return m["result"] or {}
            raise RuntimeError("copilot --acp gave no answer")

        try:
            call(1, "initialize", {"protocolVersion": 1, "clientCapabilities": {}})
            res = call(2, "session/new", {"cwd": d, "mcpServers": []})
            if not res.get("sessionId"):
                raise RuntimeError("copilot --acp opened no session")
            try:
                call(3, "session/close", {"sessionId": res["sessionId"]})
            except (RuntimeError, OSError):
                pass
        except OSError as e:
            raise RuntimeError("copilot --acp stopped (%s)" % type(e).__name__)
        finally:
            timer.cancel()
            p.kill()
            p.wait()
            p.stdin.close()
            p.stdout.close()
    out = {}
    for m in (res.get("models") or {}).get("availableModels") or []:
        meta = m.get("_meta") or {}
        if m.get("modelId") not in (None, "auto") and meta.get("copilotEnablement", "enabled") == "enabled":
            out[m["modelId"]] = str(meta.get("copilotPriceCategory") or "").replace("_", " ")
    return out


def agy_models():
    agy = shutil.which("agy")
    if not agy:
        raise RuntimeError("no `agy` command here: look at the model picker and use `set`")
    try:
        r = subprocess.run([agy, "models"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        raise RuntimeError("agy models: %s" % type(e).__name__)
    have = {x.split()[0]: "" for x in r.stdout.splitlines() if x.startswith("gemini-")}
    if not have:
        raise RuntimeError("agy models gave no list: %s" % (r.stderr or r.stdout).strip()[:160])
    return have


def check(h):
    if h == "claude":
        return show(h)
    try:
        have = copilot_models() if h == "copilot" else agy_models()
    except RuntimeError as e:
        print("could not check (nothing changed): %s" % e)
        return 1
    if not have:
        save(h, {"auto_only": True})
        return show(h)
    old = saved().get(h, {})
    entry = {"available": have, "chosen": []}
    for role in FAMILIES[h]:
        mine = old.get(role)
        if role in (old.get("chosen") or []) and (mine in have or (h == "antigravity" and mine in TIERS)):
            entry[role] = mine
            entry["chosen"].append(role)
            continue
        if role in (old.get("chosen") or []):
            print("%s: %s is no longer listed, back to the recommendation" % (role, mine))
        entry[role] = next(iter(rank(h, role, have)), "")
    save(h, entry)
    return show(h)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("show", "check", "set"))
    ap.add_argument("--host", choices=("claude",) + tuple(FAMILIES))
    ap.add_argument("--implement")
    ap.add_argument("--review")
    a = ap.parse_args()
    h = a.host or host()
    if a.command != "set":
        return show(h) if a.command == "show" else check(h)
    if h == "claude" or (a.implement is None and a.review is None):
        print("set: needs --implement and / or --review, on copilot or antigravity", file=sys.stderr)
        return 2
    entry = dict(saved().get(h, {}))
    entry.pop("auto_only", None)
    have = entry.get("available") or {}
    chosen = set(entry.get("chosen") or [])
    for role in ("implement", "review"):
        v = getattr(a, role)
        if v is None:
            continue
        if v in ("", "default"):
            entry[role] = next(iter(rank(h, role, have)), "")
            chosen.discard(role)
            continue
        tier = h == "antigravity" and v in TIERS
        if not ID.match(v) or (h == "antigravity" and not tier and not v.startswith("gemini-")) or (have and not tier and v not in have):
            print("set: %r is not a model this account can use for agents here. Run `check` and pick from its list%s" % (
                v, " or: " + ", ".join(TIERS) if h == "antigravity" else ""), file=sys.stderr)
            return 2
        entry[role] = v
        chosen.add(role)
    entry["chosen"] = sorted(chosen)
    save(h, entry)
    return show(h)


if __name__ == "__main__":
    sys.exit(main())
