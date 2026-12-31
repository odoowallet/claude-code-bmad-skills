#!/usr/bin/env python3
"""Tests for hook_adapter.py: runs the built plugins' hooks with Copilot payloads.

  bash bmad-planning-orchestrator/scripts/py.sh copilot/test_hook_adapter.py

Builds into a temporary folder and uses temporary projects; touches nothing else.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.TemporaryDirectory()
OUT = os.path.join(TMP.name, "build")
CQ_LOG = """# CQ log

| ID | Question | Status | Affected stories |
|---|---|---|---|
| CQ-001 | Which database? | Open | all |

## CQ-001: Which database?
- **Status:** Open
"""


def setUpModule():
    subprocess.run([sys.executable, os.path.join(HERE, "build.py"), "--out", OUT],
                   check=True, capture_output=True)


def tearDownModule():
    TMP.cleanup()


def patch(*lines):
    return "\n".join(("*** Begin Patch",) + lines + ("*** End Patch", ""))


ADD_CODE = ("*** Add File: src/app.py", "+x = 1")
ADD_PLAN = ("*** Add File: bmad-output/notes.txt", "+x")


class Adapter(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.proj = os.path.realpath(self.dir.name)
        os.mkdir(os.path.join(self.proj, "bmad-output"))
        self.write("bmad-output/config.yaml", "bmad_version: 6\noutput_folder: bmad-output\n")
        self.write("bmad-output/cq-log.md", CQ_LOG)

    def write(self, rel, text):
        with open(os.path.join(self.proj, rel), "w", encoding="utf-8") as f:
            f.write(text)

    def hook(self, plugin, event, cli=True, **data):
        env = {k: v for k, v in os.environ.items() if k not in ("COPILOT_CLI", "CQ_GATE", "CQ_GATE_MODE")}
        if cli:
            env["COPILOT_CLI"] = "1"
        p = subprocess.run(
            ["bash", os.path.join(OUT, plugin, "hooks", "copilot", "run.sh"), event],
            input=json.dumps(dict(data, session_id="t", cwd=self.proj)).encode(),
            env=env, cwd=self.proj, capture_output=True, check=True)
        return json.loads(p.stdout.decode("utf-8"))

    def edit(self, plugin, tool_input, tool="Edit", **kw):
        return self.hook(plugin, "PreToolUse", tool_name=tool, tool_input=tool_input, **kw)

    # context
    def test_cli_context_is_top_level(self):
        a = self.hook("bmad-cq-gate", "SessionStart")
        self.assertIn("Copilot CLI: plugin bmad-cq-gate is installed at", a["additionalContext"])
        self.assertIn("CQ-001", a["additionalContext"])
        self.assertNotIn("hookSpecificOutput", a)

    def test_vscode_context_stays_nested(self):
        a = self.hook("bmad-cq-gate", "SessionStart", cli=False)
        self.assertIn("VS Code Copilot", a["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("additionalContext", a)

    def test_vietnamese_prompt(self):
        a = self.hook("bmad-cq-gate", "UserPromptSubmit", prompt="sửa lỗi đăng nhập")
        self.assertIn("CQ-001", a["additionalContext"])

    # CQ gate
    def test_gate_denies_code_patch(self):
        a = self.edit("bmad-cq-gate", patch(*ADD_CODE))
        self.assertEqual(a["permissionDecision"], "deny")
        self.assertIn("CQ-001", a["permissionDecisionReason"])

    def test_gate_denies_code_hidden_behind_planning_file(self):
        self.assertEqual(self.edit("bmad-cq-gate", patch(*ADD_PLAN, *ADD_CODE))["permissionDecision"], "deny")

    def test_gate_denies_update_delete_move(self):
        for p in (("*** Update File: src/a.py", "@@", "-x", "+y"),
                  ("*** Delete File: src/a.py",),
                  ("*** Update File: bmad-output/a.txt", "*** Move to: src/a.py", "@@", "-x", "+y")):
            with self.subTest(p[0]):
                self.assertEqual(self.edit("bmad-cq-gate", patch(*p))["permissionDecision"], "deny")

    def test_gate_denies_plain_cli_edits(self):
        for tool, i in (("Edit", {"path": "src/a.py", "old_str": "x", "new_str": "y"}),
                        ("create", {"path": "src/a.py", "file_text": "x"})):
            with self.subTest(tool):
                self.assertEqual(self.edit("bmad-cq-gate", i, tool)["permissionDecision"], "deny")

    def test_gate_lets_planning_and_decided_through(self):
        self.assertEqual(self.edit("bmad-cq-gate", patch(*ADD_PLAN)), {"continue": True})
        self.write("bmad-output/cq-log.md", CQ_LOG.replace("Open", "Provisional"))
        self.assertEqual(self.edit("bmad-cq-gate", patch(*ADD_CODE)), {"continue": True})

    def test_gate_ignores_headers_inside_file_text(self):
        p = patch("*** Add File: bmad-output/n.txt", "+*** Add File: src/app.py")
        self.assertEqual(self.edit("bmad-cq-gate", p), {"continue": True})

    def test_vscode_edit_unchanged(self):
        a = self.edit("bmad-cq-gate", {"filePath": "src/a.py", "content": "x"}, "create_file", cli=False)
        self.assertEqual(a["hookSpecificOutput"]["permissionDecision"], "deny")

    # bmad auto-allow must not widen
    def test_auto_allow_only_when_every_file_is_planning(self):
        self.assertEqual(self.edit("bmad", patch(*ADD_PLAN))["permissionDecision"], "allow")
        for p in ((*ADD_PLAN, *ADD_CODE), (*ADD_CODE, *ADD_PLAN),
                  ("*** Delete File: bmad-output/a.txt",),
                  ("*** Update File: bmad-output/a.txt", "*** Move to: bmad-output/b.txt", "@@", "-x", "+y"),
                  ("*** Add File: bmad-output/../src/a.py", "+x")):
            with self.subTest(p[0]):
                self.assertNotEqual(self.edit("bmad", patch(*p)).get("permissionDecision"), "allow")


if __name__ == "__main__":
    unittest.main()
