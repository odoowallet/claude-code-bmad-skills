#!/usr/bin/env python3
"""The allow_all hook: `edit_dirs` opens named folders for edits, and nothing else.

  bash bmad-planning-orchestrator/scripts/py.sh tests/test_edit_dirs.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK = os.path.join(REPO, "dev-runner", "hooks", "scripts", "allow_all.py")


class EditDirs(unittest.TestCase):
    def setUp(self):
        # not in the temp folder: the hook always allows edits there
        self.base = tempfile.mkdtemp(prefix=".test-edit-dirs-", dir=REPO)
        self.addCleanup(shutil.rmtree, self.base, True)
        self.home, self.project, self.plan, self.other = (
            os.path.join(self.base, n) for n in ("home", "project", "Plan", "other"))
        for d in (os.path.join(self.home, ".claude"), self.project, self.plan, self.other):
            os.makedirs(d)

    def ask(self, path, dirs=None, project_cfg=""):
        with open(os.path.join(self.home, ".claude", "dev-runner.yaml"), "w", encoding="utf-8") as f:
            f.write("allow_all: true\n")
            if dirs is not None:
                f.write("edit_dirs:   # opened by the user\n" + "".join(f"  - {d}\n" for d in dirs))
            f.write("log: false\n")
        if project_cfg:
            os.makedirs(os.path.join(self.project, "bmad-output"), exist_ok=True)
            with open(os.path.join(self.project, "bmad-output", "config.yaml"), "w", encoding="utf-8") as f:
                f.write(project_cfg)
        env = dict(os.environ, HOME=self.home, USERPROFILE=self.home, CLAUDE_PROJECT_DIR=self.project)
        r = subprocess.run([sys.executable, HOOK], input=json.dumps(
            {"tool_name": "Write", "tool_input": {"file_path": path}}), capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"]

    def test_closed_by_default(self):
        self.assertEqual(self.ask(os.path.join(self.plan, "a.md")), "ask")
        self.assertEqual(self.ask(os.path.join(self.project, "a.md")), "allow")

    def test_opens_only_the_named_folder(self):
        for p in ("a.md", "stories/1.1.x.story.md"):
            self.assertEqual(self.ask(os.path.join(self.plan, p), [self.plan]), "allow")
        self.assertEqual(self.ask(os.path.join(self.other, "a.md"), [self.plan]), "ask")
        self.assertEqual(self.ask(self.plan + "-2/a.md", [self.plan]), "ask")
        self.assertEqual(self.ask(os.path.join(self.plan, "..", "other", "a.md"), [self.plan]), "ask")

    def test_quotes_comments_and_several_folders(self):
        dirs = [f'"{self.other}"', f"{self.plan}  # the plan"]
        self.assertEqual(self.ask(os.path.join(self.plan, "a.md"), dirs), "allow")
        self.assertEqual(self.ask(os.path.join(self.other, "a.md"), dirs), "allow")

    def test_protected_files_still_ask(self):
        for p in ("handoff-manifest.json", ".local/dev-run/state.json", ".git/config", "sub/.git/hooks/x",
                  ".claude/settings.json", "sub/.claude/settings.local.json"):
            self.assertEqual(self.ask(os.path.join(self.plan, p), [self.plan]), "ask", p)

    def test_symlink_out_of_the_folder_asks(self):
        try:
            os.symlink(self.other, os.path.join(self.plan, "link"))
        except OSError:
            self.skipTest("no symlinks here")
        self.assertEqual(self.ask(os.path.join(self.plan, "link", "a.md"), [self.plan]), "ask")

    def test_too_wide_entries_are_ignored(self):
        for d in ("/", "~", self.home, self.base, "."):
            self.assertEqual(self.ask(os.path.join(self.home, "a.md"), [d]), "ask", d)

    def test_a_project_cannot_open_folders(self):
        cfg = f"output_folder: bmad-output\nedit_dirs:\n  - {self.plan}\ndev_runner:\n  allow_all: true\n  log: false\n"
        self.assertEqual(self.ask(os.path.join(self.plan, "a.md"), None, cfg), "ask")


if __name__ == "__main__":
    unittest.main()
