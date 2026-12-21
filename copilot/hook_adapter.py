#!/usr/bin/env python3
"""VS Code GitHub Copilot -> Claude Code hook adapter.

copilot/build.py copies this file into every VS Code Copilot build of a plugin as
hooks/copilot/adapter.py, next to config.json (the plugin's original Claude Code hooks plus
the skill-name map). VS Code Copilot calls it once per event:

    bash ./hooks/copilot/run.sh <CopilotEvent>      (JSON on stdin, JSON on stdout)

It translates the VS Code Copilot payload into the Claude Code hook payload, runs the
plugin's own hook scripts unchanged (same env vars they get in Claude Code:
CLAUDE_PLUGIN_ROOT, CLAUDE_PROJECT_DIR; cwd = the project), and translates their answers
back into VS Code Copilot's hook output contract:

    Copilot Event      Claude Code hooks run      answer
    SessionStart       SessionStart               hookSpecificOutput.additionalContext
    UserPromptSubmit   UserPromptSubmit           hookSpecificOutput.additionalContext
    PreToolUse         PreToolUse                 deny > ask > allow (or {"continue": true})
    PostToolUse        PostToolUse                {}
    Stop               Stop                       hookSpecificOutput {decision: "block", reason}

Exit 2 becomes "deny" (PreToolUse) or "block" (Stop). Any adapter error fails open so a
crashing hook never wedges VS Code Copilot. Stdlib only.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))  # <plugin>/hooks/copilot/adapter.py

# VS Code Copilot built-in tool names -> Claude Code tool names
TOOL_TO_CLAUDE = {
    "run_in_terminal": "Bash",
    "terminal": "Bash",
    "bash": "Bash",
    "shell": "Bash",
    "powershell": "PowerShell",
    "create_file": "Write",
    "write_file": "Write",
    "replace_string_in_file": "Edit",
    "multi_replace_string_in_file": "MultiEdit",
    "edit_file": "Edit",
    "edit_notebook_file": "NotebookEdit",
    "read_file": "Read",
    "file_search": "Glob",
    "grep_search": "Grep",
    "semantic_search": "Grep",
    "fetch_webpage": "WebFetch",
    "open_simple_browser": "WebFetch",
    "github_repo": "WebSearch",
}
RANK = {"none": 0, "allow": 1, "ask": 2, "deny": 3}
CLAUDE_DECISION = {
    "allow": "allow",
    "approve": "allow",
    "ask": "ask",
    "deny": "deny",
    "block": "deny",
}
ROOT_EXPR = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT:-[^}]*\}")


def load_conf():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        return json.load(f)


CONF = load_conf()
NAME_RE = (
    re.compile(
        r"(?<![\w-])(" + "|".join(re.escape(p) for p in CONF.get("prefixes", [])) + r"):([a-z][a-z0-9-]*)"
    )
    if CONF.get("prefixes")
    else None
)


def rename(text):
    """bmad:prd -> bmad-prd in hook output, so Copilot sees the Copilot skill/agent names."""
    if not text or NAME_RE is None:
        return text
    names = CONF.get("names", {})
    return NAME_RE.sub(lambda m: names.get(m.group(0), m.group(0)), text)


def project_dir(data):
    d = data.get("cwd") or data.get("workspaceFolder") or ""
    if not d:
        ws = data.get("workspacePaths") or data.get("workspaceFolders") or []
        d = ws[0] if ws else ""
    return d if d and os.path.isdir(d) else os.getcwd()


def normalize_tool_input(tool_name, raw_input):
    """Translate VS Code Copilot tool_input shapes to Claude Code tool_input shapes."""
    if isinstance(raw_input, str):
        try:
            a = json.loads(raw_input)
        except ValueError:
            a = {}
    else:
        a = dict(raw_input or {})

    lname = (tool_name or "").lower()
    if lname in ("run_in_terminal", "terminal", "bash", "shell", "powershell"):
        cmd = a.get("command") or a.get("cmd") or ""
        cmd = ROOT_EXPR.sub("${CLAUDE_PLUGIN_ROOT}", cmd)
        return {
            "command": cmd,
            "description": a.get("explanation") or a.get("description") or "",
        }
    if lname in ("create_file", "write_file"):
        return {
            "file_path": a.get("filePath") or a.get("file_path") or a.get("path") or "",
            "content": a.get("content") or "",
        }
    if lname in ("replace_string_in_file", "edit_file", "edit_notebook_file"):
        return {
            "file_path": a.get("filePath") or a.get("file_path") or a.get("path") or "",
            "old_string": a.get("oldString") or a.get("old_string") or "",
            "new_string": a.get("newString") or a.get("new_string") or "",
        }
    if lname == "multi_replace_string_in_file":
        reps = a.get("replacements") or []
        first = reps[0] if reps and isinstance(reps[0], dict) else {}
        return {
            "file_path": first.get("filePath") or a.get("filePath") or a.get("file_path") or "",
            "edits": reps,
        }
    if lname == "read_file":
        return {"file_path": a.get("filePath") or a.get("file_path") or a.get("path") or ""}
    return a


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
    env.update(
        {
            "CLAUDE_PLUGIN_ROOT": ROOT,
            "CLAUDE_PROJECT_DIR": proj,
            "BMAD_HOST": "copilot",
            "CLAUDE_CODE_ENTRYPOINT": "vscode-copilot",
        }
    )
    results = []
    for group in CONF.get("hooks", {}).get(event, []):
        if not matches(group.get("matcher"), tool):
            continue
        for h in group.get("hooks", []):
            cmd = h.get("command")
            if not cmd:
                continue
            try:
                p = subprocess.run(
                    [bash_exe(), "-c", cmd],
                    input=json.dumps(payload),
                    cwd=proj,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=float(h.get("timeout", 60)),
                )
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


def base_payload(event, data, proj):
    return {
        "session_id": data.get("session_id") or data.get("sessionId") or "",
        "transcript_path": data.get("transcript_path") or data.get("transcriptPath") or "",
        "cwd": proj,
        "hook_event_name": event,
    }


def root_note():
    default = os.path.join(os.path.expanduser("~"), ".copilot", "plugins", CONF.get("plugin", ""))
    if os.path.realpath(default) == os.path.realpath(ROOT):
        return ""
    return (
        "VS Code Copilot: plugin %s is installed at %s. Where its skills write "
        "${CLAUDE_PLUGIN_ROOT:-...}, use that folder (run commands as "
        'CLAUDE_PLUGIN_ROOT="%s" bash ...; give read_file the absolute path).'
        % (CONF.get("plugin"), ROOT, ROOT)
    )


def copilot_rules():
    """Read the plugin's Copilot translation rules so SessionStart always injects them,
    even on VS Code builds that do not auto-load instructions/ from plugins."""
    p = os.path.join(ROOT, "instructions", "%s-copilot.instructions.md" % CONF.get("plugin", ""))
    if not os.path.isfile(p):
        return ""
    try:
        with open(p, encoding="utf-8") as f:
            text = f.read()
        if text.startswith("---"):
            end = text.find("\n---", 3)
            if end >= 0:
                text = text[end + 4:].lstrip("\n")
        return text.strip()
    except OSError:
        return ""


def handle(event, data):
    proj = project_dir(data)
    ev_lower = event.lower()

    if ev_lower == "sessionstart":
        payload = dict(base_payload("SessionStart", data, proj), source=data.get("source") or "startup")
        text = "\n\n".join(
            t for t in (root_note(), copilot_rules(), context_text(run_hooks("SessionStart", payload, proj))) if t
        )
        if not text:
            return {}
        return {
            "hookSpecificOutput": {
                "hookEventName": "SessionStart",
                "additionalContext": text,
            }
        }

    if ev_lower in ("userpromptsubmit", "userpromptsubmitted"):
        prompt = data.get("prompt") or data.get("userPrompt") or ""
        payload = dict(base_payload("UserPromptSubmit", data, proj), prompt=prompt)
        text = context_text(run_hooks("UserPromptSubmit", payload, proj))
        if not text:
            return {}
        return {
            "hookSpecificOutput": {
                "hookEventName": "UserPromptSubmit",
                "additionalContext": text,
            }
        }

    if ev_lower in ("pretooluse", "posttooluse"):
        claude_event = "PreToolUse" if ev_lower == "pretooluse" else "PostToolUse"
        raw_name = data.get("tool_name") or data.get("toolName") or ""
        raw_args = data.get("tool_input") if "tool_input" in data else data.get("toolArgs")
        tool = TOOL_TO_CLAUDE.get(raw_name.lower(), raw_name)
        payload = dict(
            base_payload(claude_event, data, proj),
            tool_name=tool,
            tool_input=normalize_tool_input(raw_name, raw_args),
        )
        if claude_event == "PostToolUse":
            payload["tool_response"] = data.get("tool_response") or data.get("toolResult") or {}
            run_hooks("PostToolUse", payload, proj, tool)
            return {}

        best, reasons = "none", []
        for rc, out, err in run_hooks("PreToolUse", payload, proj, tool):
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

        if best == "none":
            return {"continue": True}
        hso = {"hookEventName": "PreToolUse", "permissionDecision": best}
        if reasons:
            hso["permissionDecisionReason"] = rename("; ".join(reasons))
        return {"continue": True, "hookSpecificOutput": hso}

    if ev_lower in ("stop", "agentstop"):
        payload = dict(
            base_payload("Stop", data, proj),
            stop_hook_active=bool(data.get("stop_hook_active") or data.get("stopHookActive")),
        )
        for rc, out, err in run_hooks("Stop", payload, proj):
            j = parse(out) or {}
            if rc == 2 and err.strip():
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "Stop",
                        "decision": "block",
                        "reason": rename(err.strip()),
                    }
                }
            if j.get("decision") == "block":
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "Stop",
                        "decision": "block",
                        "reason": rename(str(j.get("reason", ""))),
                    }
                }
        return {}

    return {}


def fallback(event):
    if event.lower() == "pretooluse":
        return {"continue": True}
    return {}


def main():
    event = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        out = handle(event, data)
    except Exception:  # fail open so Copilot never stalls on a hook error
        out = fallback(event)
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
