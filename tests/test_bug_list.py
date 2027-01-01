#!/usr/bin/env python3
"""A folder of bug reports: read, triage results, one approval, parallel fixes (/dev-runner:fix-list).

  bash bmad-planning-orchestrator/scripts/py.sh tests/test_bug_list.py
"""
import glob
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dev-runner", "scripts"))
from test_loops import RUNNER, Project, get, put  # noqa: E402

REPORT = """---
status: draft
---
# BUG-%s · %s

- Type: Function · Priority: %s

![[%s.png]]

## Steps
1. Open it

## Expected
It works
"""


class BugList(Project):
    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@t")
        put(self.root, ".gitignore", ".worktrees/\n%s/\n.dr/\nqa/\n" % self.out)
        for f in ("a.go", "b.go", "c.go"):
            put(self.root, f, "x\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        self.git("branch", "integration/next")
        self.dir = os.path.join(self.root, self.out, ".local/dev-run")
        self.state()
        for area in ("L1-admin", "L2-shop"):
            for n, level in (("F01", "High"), ("F02", "Low")):
                put(self.root, f"qa/{area}/bugs/BUG-{n}.md", REPORT % (n, f"{area} {n} is wrong", level, f"{area}-{n}"))
                put(self.root, f"qa/{area}/bugs/pics/{area}-{n}.png", "p")

    def state(self, **finish):
        put(self.root, self.out + "/.local/dev-run/state.json", json.dumps({
            "project": "p", "integration": "integration/next", "main": "main", "base": "main", "approved": True,
            "worktree": os.path.join(self.root, ".worktrees", "int"), "fixes": {}, "commands": {}, "maxParallel": 2,
            "testPolicy": {"zones": {}}, "finish": finish,
            "models": {"implement": {"model": "sonnet", "effort": "medium"}, "review": {"model": "opus", "effort": "medium"}},
            "stories": {"1.1.x": {"short": "1.1", "title": "X", "file": "s.md", "branch": "story/1.1", "scope": [], "deps": [],
                                  "wave": 1, "status": "merged", "sha": "", "note": "", "rounds": 0, "events": []}}}))

    def git(self, *a):
        r = self.run_("git", *a)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def r(self, *a, code=0):
        p = self.run_(sys.executable, RUNNER, *a)
        out = p.stdout + p.stderr
        self.assertNotIn("Traceback", out)
        self.assertEqual(p.returncode, code, out)
        return out

    def list(self, name="qa"):
        return json.loads(get(f"{self.dir}/bug-lists/{name}.json"))

    def triage(self, n=1, **rows):
        """rows: L1_F01={'route': …}; fills in what the route needs."""
        bugs, out = self.list()["bugs"], []
        for k, t in rows.items():
            x = k.replace("_", "/")
            out.append({"id": x, "hash": bugs[x]["hash"], "cause": "the code is wrong", "where": ["a.go:1"], "test": "t", **t})
        put(self.dir, f"bug-lists/qa/triage-{n}-1.json", json.dumps(out))

    def read(self):
        return self.r("bug-list", "read", "qa")

    def ready(self, **rows):
        self.read()
        self.r("bug-list", "triage")
        self.triage(**rows)

    def fixed(self, name, f):
        d = os.path.join(self.root, ".worktrees", "fix-" + name)
        put(d, f, "fixed\n")
        self.git("-C", d, "commit", "-qam", "repair")
        return self.r("merge-fix", name)

    def test_reads_folder_and_summary_once(self):
        put(self.root, "qa/all.md", "# All\n\n| a | b |\n\n" + "".join(
            f"## {a[:2]}/{n} · {a} {n} is wrong\n\n**High** · x\n\n### Steps\n\n```\n# F99 not a heading\n```\n\n"
            for a in ("L1-admin", "L2-shop") for n in ("F01", "F02")))
        put(self.root, "qa/README.md", "# How we work\nhello\n")
        put(self.root, "qa/more.xlsx", "x")
        out = self.read()
        self.assertIn("4 bug(s) read", out)
        self.assertIn("2 high, 2 low", out)
        self.assertIn("skipped: README.md", out)
        self.assertIn("more.xlsx", out)
        b = self.list()["bugs"]
        self.assertEqual(sorted(b), ["L1/F01", "L1/F02", "L2/F01", "L2/F02"])
        self.assertTrue(b["L2/F01"]["images"][0].endswith("L2-shop-F01.png"))

    def test_same_ids_in_two_folders_and_one_big_file(self):
        self.read()
        self.assertEqual(sorted(self.list()["bugs"]), ["L1/F01", "L1/F02", "L2/F01", "L2/F02"])
        put(self.root, "big.md", "# Bugs\n## Bug 1: one\n**High** · a\nexpected x\n## Bug 2: two\nexpected y\n")
        self.assertIn("2 bug(s) read", self.r("bug-list", "read", "big.md"))
        b = self.list("big")["bugs"]["BUG-2"]
        self.assertIn("expected y", get(b["file"]))
        self.assertNotIn("expected x", get(b["file"]))
        self.assertEqual(self.list("big")["bugs"]["BUG-1"]["severity"], "high")

    def test_triage_needs_no_run(self):
        os.remove(self.dir + "/state.json")
        self.ready(L1_F01={"route": "fix"}, L1_F02={"route": "done", "proof": "a.go:1"},
                   L2_F01={"route": "story"}, L2_F02={"route": "setup"})
        self.assertIn("To fix: 1", self.r("bug-list", "plan"))
        self.assertIn("no run yet", self.r("bug-list", "ok", code=1))

    def test_bad_results_are_asked_for_again(self):
        self.ready(L1_F01={"route": "fix", "where": []}, L1_F02={"route": "done"}, L2_F01={"route": "ask"}, L2_F02={"route": "fix"})
        out = self.r("bug-list", "plan", code=1)
        for x in ("needs `where`", "needs `proof`", "needs `question`", "3 bug(s) have no usable result"):
            self.assertIn(x, out)
        out = self.r("bug-list", "triage")
        self.assertIn("3 bug(s) to look at in 1 group(s)", out)
        brief = get(glob.glob(self.dir + "/briefs/bug-list-qa-2-1-triage.md")[0])
        self.assertIn("refused last time", brief)
        self.assertNotIn("- L2/F02 (hash", brief)

    def test_parallel_fixes_to_the_end(self):
        self.ready(L1_F01={"route": "fix"}, L1_F02={"route": "fix"}, L2_F01={"route": "fix", "where": ["b.go:3", "n.go (new)"]},
                   L2_F02={"route": "fix", "same_as": "L2/F01", "where": ["b.go:9"]})
        self.assertIn("not approved", self.r("fix", "bug-l1-f01", "--bugs", "L1/F01", code=1))
        out = self.r("bug-list", "ok")
        self.assertIn("3 fix(es) approved", out)
        import buglist
        self.assertEqual(buglist.files_of(self.list(), "L2/F01"), ["b.go", "n.go"])
        self.assertIn("fix bug-l1-f01 --list qa --bugs L1/F01", out)
        self.assertIn("fix bug-l2-f01", out)
        self.assertNotIn("fix bug-l1-f02", out)             # same file as L1/F01
        self.assertIn("NEXT: bug-list", self.r("next-step", "--offline"))
        self.r("fix", "bug-l1-f01", "--list", "qa", "--bugs", "L1/F01")
        self.r("fix", "bug-l2-f01", "--list", "qa", "--bugs", "L2/F01")
        brief = get(self.dir + "/briefs/fix-bug-l2-f01-fixer.md")
        for x in ("L2-shop/bugs/BUG-F01.md", "L2-shop/bugs/BUG-F02.md", "L2-shop-F01.png", "reproduce first"):
            self.assertIn(x, brief)
        self.assertIn("0 can start", self.r("bug-list", "next"))
        self.assertIn("BUG-F01.md", (self.r("fix-review", "bug-l2-f01"), get(self.dir + "/briefs/fix-bug-l2-f01-reviewer.md"))[1])
        self.fixed("bug-l1-f01", "a.go")
        self.assertIn("fix bug-l1-f02", self.r("bug-list", "next"))
        self.fixed("bug-l2-f01", "b.go")
        self.assertEqual(self.list()["bugs"]["L2/F02"]["state"], "merged")
        self.r("fix", "bug-l1-f02", "--list", "qa", "--bugs", "L1/F02")
        self.r("fix-set", "bug-l1-f02", "parked", "--note", "which rule?")
        self.assertIn("the list is done", self.r("bug-list", "next"))
        self.assertNotIn("NEXT: bug-list", self.r("next-step", "--offline"))
        self.r("bug-list", "answer", "L1/F02", "--route", "fix", "--note", "the strict one")
        self.assertIn("fix bug-l1-f02", self.r("bug-list", "next"))
        self.r("fix", "bug-l1-f02", "--list", "qa", "--bugs", "L1/F02")
        self.assertIn("the strict one", get(self.dir + "/briefs/fix-bug-l1-f02-fixer.md"))
        self.assertIn("fixed\n", self.git("show", "integration/next:b.go") + "\n")

    def test_questions_and_partial_approval(self):
        ask = {"route": "ask", "question": "q?", "recommend": {"route": "fix", "answer": "block it"}}
        self.ready(L1_F01=dict(ask), L1_F02={"route": "fix", "where": ["c.go"]}, L2_F01={"route": "story"}, L2_F02={"route": "fix", "where": ["b.go"]})
        out = self.r("bug-list", "plan")
        self.assertIn("recommended (fix): block it", out)
        self.assertIn("/bmad:correct-course bmad-output/reports/bugs-qa.md", out)
        self.r("bug-list", "answer", "--recommended")
        self.assertIn("1 fix(es) approved: L1/F01", self.r("bug-list", "ok", "--severity", "high"))
        self.assertIn("2 fix(es) approved", self.r("bug-list", "ok", "--skip", "L2/F02"))
        self.assertIn("**Answer:** block it", get(self.root + "/bmad-output/reports/bugs-qa.md"))

    def test_second_reading_keeps_the_work(self):
        self.ready(L1_F01={"route": "fix"}, L1_F02={"route": "fix"}, L2_F01={"route": "story"}, L2_F02={"route": "story"})
        self.r("bug-list", "ok")
        self.r("fix", "bug-l1-f01", "--list", "qa", "--bugs", "L1/F01")
        self.fixed("bug-l1-f01", "a.go")
        for n in ("F01", "F02"):
            put(self.root, f"qa/L1-admin/bugs/BUG-{n}.md", REPORT % (n, f"L1-admin {n} is wrong", "High", "x") + "more\n")
        self.assertIn("2 picture(s) named but not found", self.read())
        b = self.list()["bugs"]
        self.assertEqual(b["L1/F01"]["state"], "merged")
        self.assertNotIn("triage", b["L1/F02"])
        self.assertEqual(b["L2/F01"]["triage"]["route"], "story")
        self.assertIn("1 bug(s) to look at", self.r("bug-list", "triage"))

    def test_merged_run_gets_its_own_branch(self):
        self.state(merged_at="2027-01-01 10:00", pr=1)
        self.ready(L1_F01={"route": "fix"}, L1_F02={"route": "story"}, L2_F01={"route": "story"}, L2_F02={"route": "story"})
        self.assertIn("into bugfix/qa", self.r("bug-list", "ok"))
        self.r("fix", "bug-l1-f01", "--list", "qa", "--bugs", "L1/F01")
        self.fixed("bug-l1-f01", "a.go")
        self.assertEqual(self.git("show", "bugfix/qa:a.go"), "fixed")
        self.assertEqual(self.git("show", "integration/next:a.go"), "x")
        self.assertIn("the user pushes it", self.r("bug-list", "next"))

    def test_circle_of_duplicates(self):
        self.ready(L1_F01={"route": "fix", "same_as": "L2/F01"}, L2_F01={"route": "fix", "same_as": "L1/F01"},
                   L1_F02={"route": "story"}, L2_F02={"route": "story"})
        self.assertIn("1 fix(es) approved: L1/F01", self.r("bug-list", "ok"))


del Project

if __name__ == "__main__":
    unittest.main()
