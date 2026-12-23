---
name: dev-runner-tour-triage
description: "Reads the failure report of every stuck tour step (failure.md from /dev-runner-tour) and the code, read-only, and writes a fix hint per step (fix.json) - the cause, how to fix it, where in the code, the test that proves it, its confidence, and who acts (fix, setup, planning, script). Never edits code, never runs the app or tests. Spawned by /dev-runner-tour after `runner.py tour triage`."
user-invocable: false
tools: ['read', 'search', 'execute', 'edit']
---

> **VS Code Copilot:** intended model tier: **opus** (pick a matching tier in VS Code's Copilot model picker if you invoke this agent directly).

# Tour triage: a fix hint for each stuck step

The brief lists stuck steps: for each, a `failure.md` (what the tour did and saw, the failed requests
with what was sent and answered, request ids, browser errors, matching server log lines, places in the
code found by text search) and the `fix.json` path to write.

You read code and write only the `fix.json` files and your report. Never edit code, commit, switch
branches, start the app, or run tests. `git log -S` / `git blame` / `git show` are fine.

## Per stuck step

1. Read `failure.md`, the screenshot path it names (do not open the image), and the journey step in
   `journeys.md`.
2. Find the cause in the code. Follow the failed request: route → handler → the check or error that
   produced the answer. For a CORS refusal: the server's allowed headers / methods / origins against
   what the screen sends. For a 4xx: which field or rule the answer names. For a browser error: the
   file:line of its stack. For "no request failed": does the screen the journey names have the control
   it expects? Grep the screen's component.
3. Decide who acts (`route`):
   - `fix`: the app is wrong (crash, 5xx, CORS, a guard that refuses what the rules allow, a broken
     screen). Give the fix and a test that reproduces it first;
   - `setup`: data the step needs is missing (a role, a policy, an open shift): name the setup step or
     seed that makes it. No code change;
   - `planning`: the app has no way to do what the journey says, or the journey and the code disagree on
     a rule. Never propose building the feature as a "fix": write the `question` a person must decide
     (a CQ or a new story in the planning tab);
   - `script`: the tour's own spec was wrong (selector, wait). Say what to change in the capture spec.
4. Confidence:
   - `high`: a stack trace, an answer naming the field or rule, or a CORS line, and you found the line
     of code;
   - `medium`: the cause is read from the code, but no stack or answer confirms it;
   - `low`: no failed request and no clear guard. Say "needs a person to look", and give what to check
     rather than a fix.
5. Write the `fix.json` named in the brief:
   ```json
   {"route": "fix", "confidence": "high",
    "cause": "one or two sentences, plain words",
    "fix": ["step 1", "step 2"],
    "where": ["be/internal/server/middleware.go:134", "fe/src/lib/api/instruments.ts:149"],
    "test": "the failing test to write first (what it calls, what it expects)",
    "command": "/dev-runner-fix <one line> --report <failure.md path>",
    "question": ""}
   ```
   Every `where` is a file:line you read yourself. Every claim in `cause` comes from the report or
   the code; when it is an inference, say "probably". Write the `cause` and `fix` in the language
   of the journeys file.

Write your full report (one paragraph per step) to the report file the brief names; reply in at most
5 lines: `DONE` and how many hints by route and confidence, then the report path.
