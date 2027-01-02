#!/usr/bin/env python3
"""The token settings of the coding agents: present for Claude Code, absent from the other editions.

  bash bmad-planning-orchestrator/scripts/py.sh tests/test_agent_tokens.py

Reads the sources and runs the two converters' agent step on a temporary copy.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS = os.path.join(REPO, "dev-runner", "agents")
KEYS = ("disallowedTools", "omitClaudeMd", "autoCompactWindow", "experimental", "cacheTtl")


def head(path):
    with open(path, encoding="utf-8") as f:
        return f.read().split("\n---", 1)[0]


class AgentTokens(unittest.TestCase):
    def test_claude_code_agents_have_them(self):
        for a in ("developer", "fixer", "resolver"):
            h = head(os.path.join(AGENTS, a + ".md"))
            for line in ("disallowedTools: Skill", "omitClaudeMd: true", "experimental:\n  cacheTtl: 1h"):
                self.assertIn("\n" + line, h, a)

    def test_other_editions_do_not(self):
        for host in ("antigravity", "copilot"):
            spec = importlib.util.spec_from_file_location("build_" + host, os.path.join(REPO, host, "build.py"))
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            with tempfile.TemporaryDirectory() as d:
                shutil.copytree(AGENTS, os.path.join(d, "agents"))
                built = m.build_agents(d, "x-")
                self.assertEqual(len(built), len(os.listdir(AGENTS)), host)
                for _name, _model, path in built:
                    for k in KEYS:
                        self.assertNotIn(k, head(path), host + " " + path)


def put(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


class Rules(unittest.TestCase):
    """The agents start without CLAUDE.md, so the brief must name each rule file once."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.top = os.path.realpath(t.name)
        self.repo = os.path.join(self.top, "ws", "repo")
        put(self.repo, "CLAUDE.md", "@AGENTS.md\nMail `@not.md` is no import.\n")
        put(self.repo, "AGENTS.md", "rules, see @.claude/more.md\n")
        put(self.repo, "not.md", "x")
        put(self.repo, ".claude/more.md", "more\n")
        put(self.repo, ".claude/rules/all.md", "all\n")
        put(self.repo, ".claude/rules/some.md", "---\npaths:\n  - src/**\n---\nsome\n")
        self.git("init", "-q")
        self.git("add", ".")
        self.git("commit", "-qm", "first")

    def git(self, *a):
        subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)

    def rules(self, root):
        code = ("import sys, json; sys.path.insert(0, %r); import runner; "
                "print(json.dumps(runner.project_rules()))" % os.path.join(REPO, "dev-runner", "scripts"))
        r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True,
                           env=dict(os.environ, CLAUDE_PROJECT_DIR=root, HOME=self.top))
        self.assertEqual(r.returncode, 0, r.stderr)
        return [os.path.relpath(p, root) for p in json.loads(r.stdout)]

    WANT = ["CLAUDE.md", "AGENTS.md", ".claude/more.md", ".claude/rules/all.md"]

    def test_each_file_once_with_its_imports(self):
        self.assertEqual(self.rules(self.repo), self.WANT)

    def test_another_checkout_of_the_same_repository_above_is_left_out(self):
        for kind in ("worktree", "clone"):
            inner = os.path.join(self.repo, ".worktrees", kind)
            if kind == "worktree":
                self.git("worktree", "add", "-q", inner)
            else:
                subprocess.run(["git", "clone", "-q", self.repo, inner], check=True, capture_output=True)
            self.assertEqual(self.rules(inner), self.WANT, kind)

    def test_a_real_parent_folder_counts(self):
        put(self.top, "ws/CLAUDE.md", "workspace rules\n")
        self.assertEqual(self.rules(self.repo), ["../CLAUDE.md"] + self.WANT)


class Guard(unittest.TestCase):
    def ask(self, cmd, agent="a1"):
        with tempfile.TemporaryDirectory() as d:
            put(d, "bmad-output/config.yaml", "paths:\n  output_folder: bmad-output\n")
            put(d, "bmad-output/.local/dev-run/state.json", "{}")
            r = subprocess.run([sys.executable, os.path.join(REPO, "dev-runner", "hooks", "scripts", "test_guard.py")],
                               input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}, "agent_id": agent}),
                               capture_output=True, text=True, env=dict(os.environ, CLAUDE_PROJECT_DIR=d))
            return "deny" in r.stdout

    def test_polling(self):
        for cmd in ("sleep 120; tail -5 x.log", "sleep 30", "tail x && sleep 5m"):
            self.assertTrue(self.ask(cmd), cmd)
        for cmd in ("sleep 5; curl localhost", "until curl -s localhost; do sleep 30; done", "grep sleep x.go"):
            self.assertFalse(self.ask(cmd), cmd)
        self.assertFalse(self.ask("sleep 120", agent=""))


if __name__ == "__main__":
    unittest.main()
