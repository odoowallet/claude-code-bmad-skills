#!/usr/bin/env python3
"""The token settings of the coding agents: present for Claude Code, absent from the other editions.

  bash bmad-planning-orchestrator/scripts/py.sh tests/test_agent_tokens.py

Reads the sources and runs the two converters' agent step on a temporary copy.
"""
import importlib.util
import os
import shutil
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS = os.path.join(REPO, "dev-runner", "agents")
KEYS = ("disallowedTools", "autoCompactWindow", "experimental", "cacheTtl")


def head(path):
    with open(path, encoding="utf-8") as f:
        return f.read().split("\n---", 1)[0]


class AgentTokens(unittest.TestCase):
    def test_claude_code_agents_have_them(self):
        for a in ("developer", "fixer", "resolver"):
            h = head(os.path.join(AGENTS, a + ".md"))
            for line in ("disallowedTools: Skill", "autoCompactWindow: 225000", "experimental:\n  cacheTtl: 1h"):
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


if __name__ == "__main__":
    unittest.main()
