#!/usr/bin/env python3
"""The code map in the fixer's and the reviewer's brief, and the report handed from one to the other.

  bash bmad-planning-orchestrator/scripts/py.sh tests/test_code_map.py

Uses temporary projects only.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_loops import REPO, RUNNER, Project, get, put  # noqa: E402

sys.path.insert(0, os.path.join(REPO, "dev-runner", "scripts"))
import codemap  # noqa: E402

MONEY = """package shop

// roundMoney rounds.
func roundMoney(v int) int {
	x := v
	return x
}

func open() {}
"""


class CodeMap(Project):
    def setUp(self):
        super().setUp()
        for a in (("init", "-q", "-b", "main"), ("config", "user.name", "t"), ("config", "user.email", "t@t")):
            self.git(*a)
        put(self.root, ".gitignore", ".worktrees/\n.dr/\n")
        put(self.root, "shop/money.go", MONEY)
        put(self.root, "shop/cart.go", "package shop\n\nfunc total() int {\n\treturn roundMoney(3)\n}\n")
        put(self.root, "shop/money_test.go", "package shop\n\nfunc TestRound() { roundMoney(1) }\n")
        put(self.root, "web/pay.ts", "export const payLabel = (v: number) => v;\n")
        put(self.root, "web/page.ts", "import { payLabel } from './pay';\n")
        put(self.root, "docs/a.md", "roundMoney is nice\n")
        put(self.root, self.out + "/plan.ts", "roundMoney\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        self.git("branch", "integration/next")
        self.dir = os.path.join(self.root, self.out, ".local/dev-run")
        put(self.root, self.out + "/.local/dev-run/state.json", json.dumps({
            "project": "p", "integration": "integration/next", "main": "main", "base": "main", "approved": True,
            "worktree": os.path.join(self.root, ".worktrees", "int"), "fixes": {}, "commands": {}, "maxParallel": 2,
            "testPolicy": {"zones": {}}, "finish": {}, "stories": {},
            "models": {"implement": {"model": "sonnet", "effort": "medium"}, "review": {"model": "opus", "effort": "medium"}}}))

    def git(self, *a):
        r = self.run_("git", *a)
        self.assertEqual(r.returncode, 0, r.stderr)

    def brief(self, role, *a):
        r = self.run_(sys.executable, RUNNER, *a)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return get(f"{self.dir}/briefs/fix-round-{role}.md")

    def test_fixer_gets_the_places_named_in_the_bug(self):
        b = self.brief("fixer", "fix", "round", "--bug", "total is wrong, see shop/money.go:6")
        self.assertIn("- roundMoney: defined shop/money.go:4 · used shop/cart.go:4 · tests shop/money_test.go:3", b)
        self.assertNotIn("docs/a.md", b)
        self.assertNotIn(self.out + "/plan.ts", b)

    def test_no_map_when_the_bug_names_no_code(self):
        self.assertNotIn("CODE MAP", self.brief("fixer", "fix", "round", "--bug", "Nút thanh toán không bấm được"))

    def test_hostile_text_is_only_text(self):
        self.brief("fixer", "fix", "round", "--bug", "--open-files-in-pager=touch x; $(touch y) ../../etc/passwd.txt:3 `aB`")
        self.assertFalse(os.path.exists(self.root + "/x") or os.path.exists(self.root + "/y"))

    def test_reviewer_gets_users_outside_the_diff_and_the_report(self):
        self.brief("fixer", "fix", "round", "--bug", "x")
        d = os.path.join(self.root, ".worktrees", "fix-round")
        put(d, "shop/money.go", MONEY.replace("x := v", "x := v + 1"))
        put(d, "web/pay.ts", "export const payLabel = (v: number) => v + 1;\n")
        self.git("-C", d, "commit", "-qam", "repair")
        b = self.brief("reviewer", "fix-review", "round")
        self.assertIn("used shop/cart.go:4", b)
        self.assertIn("payLabel: defined web/pay.ts:1 · used web/page.ts:1", b)
        self.assertNotIn("own report", b)
        put(self.dir, "reports/fix-round-fixer.md", "Looked at: shop/money.go:4 — here\n")
        self.assertIn("reports/fix-round-fixer.md", self.brief("reviewer", "fix-review", "round"))

    def test_common_names_are_left_out(self):
        for i in range(codemap.COMMON + 2):
            put(self.root, f"many/f{i}.go", "package many\nvar a = roundMoney(1)\n")
        self.git("add", "-A")
        self.assertEqual(codemap.lines(self.root, "HEAD", ["roundMoney"])[0][:12], "- roundMoney")
        self.git("commit", "-qm", "many")
        self.assertEqual(codemap.lines(self.root, "HEAD", ["roundMoney"]), [])

    def test_names(self):
        for line, want in (("func (s *Svc) LoadUser(id int) {", "LoadUser"), ("export async function saveIt() {", "saveIt"),
                           ("  Future<void> loadAll() async {", "loadAll"), ("    public static int countAll(int a) {", "countAll"),
                           ("class Cart(Base):", "Cart"), ("  } else if (ready(x)) {", ""), ("  return build(x) {", "")):
            self.assertEqual(codemap.name_of(line), want, line)


if __name__ == "__main__":
    unittest.main()
