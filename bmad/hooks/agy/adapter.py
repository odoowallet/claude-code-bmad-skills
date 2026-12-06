#!/usr/bin/env python3
"""Antigravity -> Claude Code hook adapter.

antigravity/build.py copies this file into every Antigravity build of a plugin as
hooks/agy/adapter.py, next to config.json (the plugin's original Claude Code hooks plus
the skill-name map). Antigravity calls it once per event:

    bash ./hooks/agy/run.sh <AntigravityEvent>      (cwd = plugin root, JSON on stdin)

It translates the Antigravity payload into the Claude Code hook payload, runs the plugin's
own hook scripts unchanged (same env vars they get in Claude Code: CLAUDE_PLUGIN_ROOT,
CLAUDE_PROJECT_DIR; cwd = the project), and translates their answers back:

    Antigravity        Claude Code hooks run      answer
    SessionStart       SessionStart               injectSteps systemMessage (context)
    PreInvocation      UserPromptSubmit (once     injectSteps systemMessage (context)
                       per new user prompt)
    PreToolUse         PreToolUse                 deny > ask > auto_approve > allow
    PostToolUse        PostToolUse                {}
    Stop               Stop                       decision continue (a "block") / stop

Claude "allow" becomes "auto_approve" (skips the default prompt, still honours the user's
own deny / ask rules); "no opinion" stays "allow" (delegate to the next hook / default
policy). Exit 2 becomes "deny". Any adapter error fails open the same way Antigravity
treats a crashing hook: no opinion. Stdlib only.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # <plugin>/hooks/agy/adapter.py

TOOL_TO_CLAUDE = {
    "run_command": "Bash",
    "edit_file": "Edit",
    "write_file": "Write",
    "read_file": "Read",
    "search_web": "WebSearch",
}
RANK = {"allow": 0, "auto_approve": 1, "ask": 2, "deny": 3}
CLAUDE_DECISION = {"allow": "auto_approve", "approve": "auto_approve",
                   "ask": "ask", "deny": "deny", "block": "deny"}
ROOT_EXPR = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT:-[^}]*\}")


def load_conf():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


CONF = load_conf()
NAME_RE = re.compile(r"(?<![\w-])(" + "|".join(re.escape(p) for p in CONF.get("prefixes", [])) +
                     r"):([a-z][a-z0-9-]*)") if CONF.get("prefixes") else None


def rename(text):
    """bmad:prd -> bmad-prd in hook output, so the model sees the Antigravity names."""
    if not text or NAME_RE is None:
        return text
    names = CONF.get("names", {})
    return NAME_RE.sub(lambda m: names.get(m.group(0), m.group(0)), text)


def project_dir(data):
    d = data.get("cwd") or ""
    if not d:
        ws = data.get("workspacePaths") or []
        d = ws[0] if ws else ""
    return d if d and os.path.isdir(d) else os.getcwd()


def tool_input(name, args):
    a = args or {}
    if name == "run_command":
        cmd = ROOT_EXPR.sub("${CLAUDE_PLUGIN_ROOT}", a.get("CommandLine", "") or "")
        return {"command": cmd, "description": a.get("toolSummary", "")}
    if name == "write_file":
        return {"file_path": a.get("Path", ""), "content": a.get("Content", "")}
    if name == "edit_file":
        return {"file_path": a.get("Path", ""), "old_string": a.get("Target", ""),
                "new_string": a.get("Replacement", "")}
    if name == "read_file":
        return {"file_path": a.get("Path", "")}
    if name == "search_web":
        return {"query": a.get("query", "")}
    return dict(a)


def matches(matcher, tool):
    if tool is None or not matcher or matcher == "*":
        return True
    try:
        return re.fullmatch(matcher, tool) is not None
    except re.error:
        return False


def bash_exe():
    """Windows: Git Bash, never WSL's System32\\bash.exe (CreateProcess searches System32 first)."""
    if os.name != "nt":
        return "bash"
    import shutil
    pf = [os.environ.get(k) for k in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)")]
    cands = [os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"), shutil.which("bash")]
    cands += [os.path.join(b, "Git", "bin", "bash.exe") for b in pf if b]
    for c in cands:
        if c and os.path.isfile(c) and "\\system32\\" not in c.lower().replace("/", "\\"):
            return c
    return "bash"


def run_hooks(event, payload, proj, tool=None):
    env = dict(os.environ)
    env.update({"CLAUDE_PLUGIN_ROOT": ROOT, "CLAUDE_PROJECT_DIR": proj,
                "BMAD_HOST": "antigravity", "CLAUDE_CODE_ENTRYPOINT": "antigravity"})
    results = []
    for group in CONF.get("hooks", {}).get(event, []):
        if not matches(group.get("matcher"), tool):
            continue
        for h in group.get("hooks", []):
            cmd = h.get("command")
            if not cmd:
                continue
            try:
                p = subprocess.run([bash_exe(), "-c", cmd], input=json.dumps(payload), cwd=proj, env=env,
                                   capture_output=True, text=True, timeout=float(h.get("timeout", 60)))
                results.append((p.returncode, p.stdout or "", p.stderr or ""))
            except (subprocess.TimeoutExpired, OSError):
                continue
    return results


def parse(out):
    out = out.strip()
    if out.startswith("{"):
        try:
            return json.loads(out)
        except ValueError:
            pass
    return None


def context_text(results):
    parts = []
    for rc, out, err in results:
        if rc == 2 and err.strip():
            parts.append(err.strip())
            continue
        if rc != 0:
            continue
        j = parse(out)
        if j is None:
            if out.strip():
                parts.append(out.strip())
            continue
        hso = j.get("hookSpecificOutput") or {}
        for t in (hso.get("additionalContext"), j.get("systemMessage"), j.get("reason")):
            if t:
                parts.append(str(t).strip())
    return rename("\n".join(parts))


def inject(text):
    if not text:
        return {}
    return {"injectSteps": [{"systemMessage": {"systemMessage": text}}]}


def base_payload(event, data, proj):
    return {"session_id": data.get("conversationId", ""),
            "transcript_path": data.get("transcriptPath", ""),
            "cwd": proj, "hook_event_name": event}


def root_note():
    default = os.path.join(os.path.expanduser("~"), ".gemini", "config", "plugins", CONF.get("plugin", ""))
    if os.path.realpath(default) == os.path.realpath(ROOT):
        return ""
    return ("Antigravity: plugin %s is installed at %s. Where its skills write "
            "${CLAUDE_PLUGIN_ROOT:-...}, use that folder (run commands as "
            "CLAUDE_PLUGIN_ROOT=\"%s\" bash ...; give read_file the absolute path)."
            % (CONF.get("plugin"), ROOT, ROOT))


def new_prompt(data):
    """True once per user prompt: PreInvocation fires before every model call."""
    key = hashlib.sha1((CONF.get("plugin", "") + "|" + str(data.get("conversationId", ""))).encode()).hexdigest()[:16]
    digest = hashlib.sha1(str(data.get("lastUserInput", "")).encode("utf-8", "replace")).hexdigest()
    state = os.path.join(tempfile.gettempdir(), "agy-hook-%s" % key)
    try:
        with open(state, encoding="utf-8") as f:
            if f.read().strip() == digest:
                return False
    except OSError:
        pass
    try:
        with open(state, "w", encoding="utf-8") as f:
            f.write(digest)
    except OSError:
        pass
    return True


def handle(event, data):
    proj = project_dir(data)

    if event == "SessionStart":
        payload = dict(base_payload("SessionStart", data, proj), source="startup")
        text = "\n".join(t for t in (root_note(), context_text(run_hooks("SessionStart", payload, proj))) if t)
        return inject(text)

    if event == "PreInvocation":
        if not data.get("lastUserInput") or not new_prompt(data):
            return {}
        payload = dict(base_payload("UserPromptSubmit", data, proj), prompt=data.get("lastUserInput", ""))
        return inject(context_text(run_hooks("UserPromptSubmit", payload, proj)))

    if event in ("PreToolUse", "PostToolUse"):
        call = data.get("toolCall") or {}
        name = call.get("name", "")
        tool = TOOL_TO_CLAUDE.get(name, name)
        payload = dict(base_payload(event, data, proj), tool_name=tool,
                       tool_input=tool_input(name, call.get("args")))
        if event == "PostToolUse":
            payload["tool_response"] = {"error": data.get("error", "")}
            run_hooks(event, payload, proj, tool)
            return {}
        best, reasons = "allow", []
        for rc, out, err in run_hooks(event, payload, proj, tool):
            decision, reason = None, ""
            if rc == 2:
                decision, reason = "deny", err.strip()
            elif rc == 0:
                j = parse(out) or {}
                hso = j.get("hookSpecificOutput") or {}
                d = hso.get("permissionDecision") or j.get("decision")
                decision = CLAUDE_DECISION.get(str(d).lower()) if d else None
                reason = hso.get("permissionDecisionReason") or j.get("reason") or ""
            if decision is None:
                continue
            if RANK[decision] > RANK[best]:
                best, reasons = decision, [reason] if reason else []
            elif RANK[decision] == RANK[best] and reason:
                reasons.append(reason)
        out = {"decision": best}
        if reasons:
            out["reason"] = rename("; ".join(reasons))
        return out

    if event == "Stop":
        if data.get("terminationReason") == "USER_CANCELED":
            return {"decision": "stop"}
        payload = dict(base_payload("Stop", data, proj), stop_hook_active=bool(data.get("continuationActive")))
        for rc, out, err in run_hooks("Stop", payload, proj):
            j = parse(out) or {}
            if rc == 2 and err.strip():
                return {"decision": "continue", "reason": rename(err.strip())}
            if j.get("decision") == "block":
                return {"decision": "continue", "reason": rename(str(j.get("reason", "")))}
        return {"decision": "stop"}

    return {}


def fallback(event):
    return {"PreToolUse": {"decision": "allow"}, "Stop": {"decision": "stop"}}.get(event, {})


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        out = handle(event, data)
    except Exception:  # fail open, like a crashing Antigravity hook
        out = fallback(event)
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
