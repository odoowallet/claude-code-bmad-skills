#!/usr/bin/env python3
"""Regression tests for the places where a session used to go round in circles.

  bash bmad-planning-orchestrator/scripts/py.sh tests/test_loops.py

Uses temporary projects only.
"""
import datetime
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BMAD = os.path.join(REPO, "bmad-planning-orchestrator")
ROUTER = os.path.join(BMAD, "skills", "help", "scripts", "recommend-next.sh")
SYNC = os.path.join(BMAD, "skills", "cq", "scripts", "cq_sync.py")
RUNNER = os.path.join(REPO, "dev-runner", "scripts", "runner.py")


def put(root, rel, text):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return p


def get(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()


class Project(unittest.TestCase):
    out = "bmad-output"

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = os.path.realpath(t.name)
        put(self.root, self.out + "/config.yaml", 'bmad_version: "6.x"\nproject:\n  track: "enterprise"\n'
            'paths:\n  output_folder: "%s"\n' % self.out)
        for f in ("project-context", "prd", "epics", "architecture", "journeys", "ux-design"):
            put(self.root, "%s/%s.md" % (self.out, f), "# x\n- **Track:** enterprise\n")
        put(self.root, self.out + "/decision-log.md", "### D-001 · 2026-01-01 — Track selected: enterprise\n")

    def run_(self, *args, **kw):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root, HOME=self.root, DEV_RUNNER_HOME=self.root + "/.dr")
        env.update(kw.pop("more", {}))
        env.pop("BMAD_CONFIG", None)
        return subprocess.run(args, cwd=kw.pop("cwd", self.root), env=env, capture_output=True, text=True, **kw)

    def next(self, *args, **kw):
        out = self.run_("bash", ROUTER, *args, **kw).stdout
        return out.split("NEXT_SKILL=")[1].strip(), out

    def story(self, sid, box="", status="backlog"):
        return put(self.root, "%s/stories/%s.x.story.md" % (self.out, sid),
                   "# S\n**Status:** %s\n\n## Clarifications (CQ)\n%s\n" % (status, box))

    def handed(self, *ids):
        put(self.root, self.out + "/handoff-manifest.json", json.dumps({"stories": [{"id": i + ".x"} for i in ids]}))
        put(self.root, self.out + "/dev-run-prompt.md", "go")

    def log(self, *cqs):
        text = "| ID | Title | Status | Affected stories |\n|---|---|---|---|\n"
        text += "".join("| %s | t | Open | 1.1 |\n" % c[0] for c in cqs)
        text += "<!--\n## CQ-NNN: t\n- **Status:** Open\n-->\n"
        for cid, status, extra in cqs:
            text += "\n## %s: Title %s\n\n- **Status:** %s\n%s" % (cid, cid, status, extra)
        return put(self.root, self.out + "/cq-log.md", text)

    def sync(self, *a):
        r = self.run_(sys.executable, SYNC, self.out, *a)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout


class Router(Project):
    def test_project_root_is_not_uninitialized(self):
        self.assertEqual(self.next(self.root)[0], self.next()[0])
        self.assertNotEqual(self.next(self.root)[0], "bmad:init")

    def test_decided_cq_with_open_box_does_not_block(self):
        self.story("1.1", "- [ ] CQ-001 — t (Open)")
        self.log(("CQ-001", "Provisional", "- **Decided by:** user\n"))
        self.story("1.2", status="ready-for-dev")
        self.handed("1.2")
        skill, out = self.next()
        self.assertEqual(skill, "bmad:epics-and-stories")
        self.assertIn("outdated", out)

    def test_open_and_unraised_cq_block(self):
        self.story("1.1", "- [ ] CQ-001 — t (Open)")
        self.story("1.2", "- [ ] CQ-? — unknown (needs raising)")
        self.story("1.3", status="ready-for-dev")
        self.log(("CQ-001", "Open", ""))
        self.handed("1.3")
        skill, out = self.next()
        self.assertEqual(skill, "bmad:cq")
        self.assertIn("1 handed-off", out)
        self.assertIn("(1.1,1.2)", out)

    def test_parked_cq_holds_only_its_story(self):
        self.story("1.1", "- [ ] CQ-001 — t (Open)")
        self.story("1.2", status="ready-for-dev")
        self.log(("CQ-001", "Open", "- **Parked:** 2026-01-02 — audit failed twice; needs: API owner\n"))
        skill, out = self.next()
        self.assertEqual(skill, "bmad:dev-handoff")
        self.assertIn("parked CQ", out)

    def test_enterprise_devops_is_a_note_once_stories_are_ready(self):
        self.story("1.1")
        self.assertEqual(self.next()[0], "bmad:devops")
        self.story("1.1", status="ready-for-dev")
        skill, out = self.next()
        self.assertEqual(skill, "bmad:dev-handoff")
        self.assertIn("bmad:devops", out)


    def ready(self, sid, blocked="none", extra=""):
        p = self.story(sid, status="ready-for-dev")
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n## Tasks\n%s\n## Dependency Maps\n\n- **Blocked by:** %s\n" % (extra or "- [ ] do it (AC: #1)\n", blocked))

    def test_complete_stories_do_not_wait_for_the_rest(self):
        self.log(("CQ-001", "Open", ""))
        self.story("2.1", "- [ ] CQ-001 — t (Open)")
        self.ready("1.1")
        self.ready("1.2", "1.1 — reads v2.1 of its schema")
        self.assertEqual(self.next()[0], "bmad:dev-handoff")
        self.ready("1.3")
        self.assertEqual(self.next()[0], "bmad:parallel-plan")
        put(self.root, self.out + "/waves.json", "{}")
        skill, out = self.next()
        self.assertEqual(skill, "bmad:dev-handoff")
        self.assertIn("open CQ: 2.1", out)
        self.handed("1.1", "1.2", "1.3")                        # the dev side has work: go on planning
        self.assertEqual(self.next()[0], "bmad:cq")
        self.ready("1.4")
        self.assertIn("1 more are marked ready-for-dev", self.next()[1])
        for sid in ("1.1", "1.2", "1.3"):
            self.story(sid, status="done")
        self.assertEqual(self.next()[0], "bmad:dev-handoff")        # it ran dry: hand over the next batch

    def test_never_hands_off_held_or_built_stories(self):
        self.story("2.1")
        self.ready("1.1", "`2.1` — needs its table")
        self.ready("1.2", "1.1 — behind a held one")
        self.ready("1.3", extra="- [x] do it (AC: #1)\n")
        skill, out = self.next()
        self.assertNotIn(skill, ("bmad:dev-handoff", "bmad:parallel-plan"))
        self.assertIn("1.1,1.2", out)
        self.assertIn("probably built already", out)


class OtherFolder(Router):
    out = "planning"


class Sync(Project):
    def test_fix_ticks_only_decided_boxes(self):
        s = self.story("1.1", "- [ ] CQ-001 — a (Open)\r\n- [ ] CQ-002 — b (Open)\r\n- [ ] CQ-003 — c")
        log = self.log(("CQ-001", "Provisional", "- **Decided by:** user\n"), ("CQ-002", "Open", ""),
                       ("CQ-003", "Provisional", "- **Decided by:** AI (auto-preflight)\n- **Audit:** FAIL · x\n"))
        out = self.sync("--fix")
        t = get(s)
        self.assertIn("- [x] CQ-001 — a (Provisional)\r\n", t)
        self.assertIn("- [ ] CQ-002 — b (Open)\r\n", t)
        self.assertIn("- [ ] CQ-003 — c", t)
        self.assertIn("AUDIT: 1", out)
        self.assertIn("| CQ-001 | t | Provisional | 1.1 |", get(log))
        self.assertIn("| CQ-002 | t | Open | 1.1 |", get(log))
        self.assertIn("STALE: 0", self.sync())

    def test_open_list_leaves_parked_out(self):
        log = self.log(("CQ-001", "Open", "- **Parked:** x\n"), ("CQ-002", "Open", ""), ("CQ-003", "Confirmed", ""))
        r = self.run_("sh", os.path.join(BMAD, "skills/cq/scripts/cq-count.sh"), log, "--open")
        self.assertEqual(r.stdout, "CQ-002\tTitle CQ-002\n")


class KeepGoing(Project):
    def state(self, stories, approved=True, session="tab", **extra):
        st = {"project": "p", "integration": "integration/next", "base": "main", "main": "main", "maxParallel": 2,
              "approved": approved, "finish": {}, "fixes": {}, "commands": {}, "stories": {
                  k: {"short": k, "status": v, "wave": 1, "deps": d, "note": "", "ui": [], "journeys": []}
                  for k, (v, d) in stories.items()}}
        st.update(extra)
        put(self.root, self.out + "/.local/dev-run/state.json", json.dumps(st))
        put(self.root, self.out + "/.local/dev-run/lease.json", json.dumps({"session": session, "beat": 0}))

    def stop(self, **data):
        r = self.run_(sys.executable, RUNNER, "keep-going", input=json.dumps(dict({"session_id": "tab"}, **data)))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["reason"] if r.stdout.strip() else ""

    def transcript(self, *events):
        return put(self.root, "t/events.jsonl", "".join(json.dumps(e) + "\n" for e in events))

    def test_free_slot_starts_even_while_agents_work(self):
        self.state({"1.1": ("running", []), "1.2": ("queued", []), "1.3": ("queued", ["1.1"])})
        self.assertIn("can start: 1.2.", self.stop(background_tasks=[{"status": "running"}]))

    def test_waits_for_working_agents_only(self):
        self.state({"1.1": ("review", [])})
        self.assertEqual(self.stop(background_tasks=[{"status": "running"}]), "")
        self.assertEqual(self.stop(), "")                       # host does not say: the state counts
        self.assertIn("1.1", self.stop(background_tasks=[]))

    def test_copilot_transcript(self):
        self.state({"1.1": ("running", [])})
        start = {"type": "subagent.started", "agentId": "a", "data": {}}
        idle = {"type": "system.notification", "data": {"kind": {"type": "agent_idle", "agentId": "a"}}}
        woken = {"type": "assistant.turn_start", "agentId": "a", "data": {}}
        shell = {"type": "tool.execution_complete", "data": {"result": {"content": "x\n<shellId: 7>"}}}
        ended = {"type": "system.notification", "data": {"kind": {"type": "shell_completed", "shellId": "7"}}}
        self.assertEqual(self.stop(transcript_path=self.transcript(start)), "")
        self.assertEqual(self.stop(transcript_path=self.transcript(start, idle, woken)), "")
        self.assertEqual(self.stop(transcript_path=self.transcript(start, idle, shell)), "")
        self.assertIn("no agent is working", self.stop(transcript_path=self.transcript(start, idle, shell, ended)))

    def test_goes_on_to_the_final_tests(self):
        self.state({"1.1": ("merged", []), "1.2": ("parked", [])})
        self.assertIn("`tests`", self.stop(background_tasks=[]))

    def test_gives_up_when_stuck(self):
        self.state({"1.1": ("queued", [])})
        self.assertTrue(self.stop())
        self.assertTrue(self.stop())
        self.assertEqual(self.stop(), "")

    def test_leaves_everyone_else_alone(self):
        q = {"1.1": ("queued", [])}
        self.state(q, session="other")
        self.assertEqual(self.stop(), "")
        self.state(q, approved=False)
        self.assertEqual(self.stop(), "")
        self.state(q)
        self.run_(sys.executable, RUNNER, "pause")
        self.assertEqual(self.stop(), "")
        self.state({"1.1": ("parked", [])})
        self.assertEqual(self.stop(), "")
        self.assertIn("nothing-merged (stop", self.run_(sys.executable, RUNNER, "next-step", "--offline").stdout)


class PartialHandoff(Project):
    def test_runner_parks_a_story_behind_an_unplanned_one(self):
        self.story("2.1")
        for c in (["git", "init", "-q", "-b", "main"], ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit",
                  "-q", "--allow-empty", "-m", "x"]):
            self.run_(*c)
        man = {"schemaVersion": "1.11", "projectName": "p", "stories": [
            {"id": "1.1.a", "title": "a", "dependencies": ["2.1"], "ownedScope": ["a"], "wave": 1},
            {"id": "1.2.b", "title": "b", "dependencies": ["0.9"], "ownedScope": ["b"], "wave": 1}]}

        def init():
            put(self.root, self.out + "/handoff-manifest.json", json.dumps(man))
            r = self.run_(sys.executable, RUNNER, "init")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            st = json.loads(get(os.path.join(self.root, self.out, ".local/dev-run/state.json")))["stories"]
            return {k: (v["status"], v["note"]) for k, v in st.items()}
        st = init()
        self.assertEqual(st["1.1.a"], ("parked", "waits for planning: 2.1"))
        self.assertEqual(st["1.2.b"][0], "queued")
        man["stories"].append({"id": "2.1.x", "title": "x", "dependencies": [], "ownedScope": ["c"], "wave": 1})
        self.assertEqual(init()["1.1.a"][0], "queued")


class RunBooks(Project):
    """The run's books say what git says: no commit = not merged, and sprint-status follows the run."""

    def setUp(self):
        super().setUp()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        put(self.root, ".gitignore", self.out + "/\n.worktrees/\n.dr/\n")
        self.commit("start")
        self.git("branch", "integration/next")

    def git(self, *a):
        r = self.run_("git", *a)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self, name):
        put(self.root, name + ".txt", name)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", name)

    def r(self, *a):
        p = self.run_(sys.executable, RUNNER, *a)
        return p.returncode, p.stdout + p.stderr

    def plan(self, *ids, **deps):
        put(self.root, self.out + "/handoff-manifest.json", json.dumps({
            "schemaVersion": "1.11", "runPolicy": {"integrationBranch": "integration/next"},
            "testPolicy": {"finalPr": "integration/next -> main"},
            "stories": [{"id": i, "title": i, "wave": 1, "storyFilePath": "%s/stories/%s.x.story.md" % (self.out, i),
                         "dependencies": deps.get("deps", []), "ownedScope": []} for i in ids]}))
        for i in ids:
            self.story(i, status="ready-for-dev")

    def sprint(self, *rows):
        put(self.root, self.out + "/sprint-status.yaml", "stories:\n" + "".join(
            '  - id: "%s"\n    title: "t"\n    status: %s   # note\n' % r for r in rows))

    def sprint_of(self, sid):
        text = get(os.path.join(self.root, self.out, "sprint-status.yaml"))
        return text.split('id: "%s"' % sid)[1].split("status: ")[1].split("\n")[0]

    def story_state(self, sid):
        return json.loads(get(os.path.join(self.root, self.out, ".local/dev-run/state.json")))["stories"][sid]

    def init(self):
        rc, out = self.r("init")
        self.assertEqual(rc, 0, out)

    def test_an_empty_branch_is_not_merged(self):
        self.plan("1.1", "1.2")
        self.git("branch", "story/1.1", "integration/next")
        # cut from the base before the base was merged into the integration branch
        self.commit("base-moves")
        self.git("branch", "story/1.2")
        self.git("switch", "-q", "integration/next")
        self.git("merge", "-q", "--no-ff", "-m", "merge main into integration/next", "main")
        self.init()
        self.assertEqual([self.story_state(i)["status"] for i in ("1.1", "1.2")], ["queued", "queued"])

    def test_a_stacked_empty_branch_is_not_merged(self):
        self.plan("1.1", "1.10")
        self.git("switch", "-q", "-c", "story/1.10", "integration/next")
        self.commit("work")
        self.git("branch", "story/1.1")
        self.git("switch", "-q", "integration/next")
        self.git("merge", "-q", "--no-ff", "-m", "merge story 1.10 (wave 1)", "story/1.10")
        self.init()
        self.assertEqual([self.story_state(i)["status"] for i in ("1.1", "1.10")], ["queued", "merged"])

    def test_a_merged_branch_is_found_when_the_state_is_lost(self):
        self.plan("1.1", "1.2")
        for sid, msg in (("1.1", "merge story 1.1 (wave 1)"), ("1.2", "Merge pull request #7 from org/story/1.2")):
            self.git("switch", "-q", "-c", "story/" + sid, "integration/next")
            self.commit("work-" + sid)
            self.git("switch", "-q", "integration/next")
            self.git("merge", "-q", "--no-ff", "-m", msg, "story/" + sid)
        self.init()
        self.assertEqual([self.story_state(i)["status"] for i in ("1.1", "1.2")], ["merged", "merged"])

    def test_merge_refuses_a_branch_without_commits(self):
        self.plan("1.1")
        self.init()
        self.git("branch", "story/1.1", "integration/next")
        rc, out = self.r("merge", "1.1")
        self.assertEqual(rc, 1, out)
        self.assertIn("NOTHING TO MERGE", out)
        self.assertEqual(self.story_state("1.1")["status"], "queued")

    def test_sprint_status_follows_ids_with_a_slug(self):
        self.plan("1.1")
        self.sprint(("1", "backlog"), ("1.10.other", "backlog"), ("1.1.first-story", "ready-for-dev"))
        self.init()
        self.r("set", "1.1", "running")
        self.assertEqual(self.sprint_of("1.1.first-story"), "in-progress   # note")
        self.assertEqual(self.sprint_of("1.10.other"), "backlog   # note")

    def test_a_merge_reaches_sprint_status(self):
        self.plan("1.1")
        self.sprint(("1.1.first-story", "ready-for-dev"))
        self.init()
        self.git("switch", "-q", "-c", "story/1.1", "integration/next")
        self.commit("work")
        rc, out = self.r("merge", "1.1")
        self.assertEqual(self.story_state("1.1")["status"], "merged", out)
        self.assertEqual(self.sprint_of("1.1.first-story"), "review   # note")

    def test_a_done_dependency_does_not_wait_for_planning(self):
        self.plan("2.1", deps=["1.1"])
        self.story("1.1", status="ready-for-dev")
        self.sprint(("1.1.first-story", "ready-for-dev"))
        self.init()
        self.assertEqual(self.story_state("2.1")["note"], "waits for planning: 1.1")
        self.sprint(("1.1.first-story", "done"))
        self.init()
        self.assertEqual(self.story_state("2.1")["status"], "queued")


class Board(Project):
    def board(self, *a):
        r = self.run_(sys.executable, os.path.join(BMAD, "scripts", "board.py"), *a)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_every_story_is_in_one_column(self):
        put(self.root, self.out + "/epics.md", "## Epic 1: A\n| ID | Slug | Status |\n|---|---|---|\n"
            + "".join("| 1.%d | s | backlog |\n" % i for i in range(1, 10)) + "## Notes\n| 9.9 | version | x |\n")
        self.story("1.1", status="ready-for-dev")                            # merged in git, status late
        self.story("1.2", status="ready-for-dev")                            # running
        self.story("1.3", status="ready-for-dev")                            # parked
        self.story("1.4", status="ready-for-dev")                            # handed off
        self.story("1.5", status="ready-for-dev")                            # ready
        self.story("1.6", "- [ ] CQ-001 (Open)")                             # undecided
        self.story("1.7", "- **Blocked by:** 1.6 — x", "ready-for-dev")      # waiting
        self.story("1.8", "- [ ] CQ-002 (Open)")                             # decided, box stale: a draft
        self.log(("CQ-001", "Open", ""), ("CQ-002", "Confirmed", ""))
        self.handed("1.1", "1.2", "1.3", "1.4")
        put(self.root, self.out + "/.local/dev-run/state.json", json.dumps({"stories": {
            "1.2.x": {"status": "running"}, "1.3.x": {"status": "parked", "note": "needs a key"},
            "1.4.x": {"status": "queued"}}}))
        put(self.root, self.out + "/waves.json", json.dumps({"waves": [{"wave": 1, "stories": [{"id": "1.1"}, {"id": "1.2"}]}]}))
        for c in (["git", "init", "-q", "-b", "main"], ["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit",
                  "-q", "--allow-empty", "-m", "merge story 1.1 (wave 1)"]):
            self.run_(*c)
        out = self.board()
        self.assertIn("| **all** | 9 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |", out)
        for s in ("**running** (1): 1.2", "**stuck** (1): 1.3 (needs a key)", "**queued** (1): 1.4", "**ready** (1): 1.5",
                  "**waiting** (1): 1.7 (after 1.6)", "**undecided** (1): 1.6 (CQ-001)", "**unfinished** (1): 1.8",
                  "**unwritten** (1): 1.9", "counted as done): 1.1", "| 1 | 2 | 1 | 1 |", "| no wave yet | 7 |"):
            self.assertIn(s, out)
        self.assertNotIn("9.9", out)
        self.assertIn("| **all** | 2 | 1 | 1 |", self.board(self.out, "--stories", "1.5,1.6"))
        self.assertIn("No stories", self.board("--epics", "7"))


class PlanGo(Project):
    GO = os.path.join(BMAD, "skills", "parallel-plan", "scripts", "plan_go.py")

    def full(self, sid, blocked="none", acs=3, extra="", cq="- [x] D-001 — decided"):
        put(self.root, "%s/stories/%s.x.story.md" % (self.out, sid), "# S\n**Status:** backlog\n%s\n## Clarifications (CQ)\n%s\n\n"
            "## Acceptance Criteria\n%s\n## Tasks / Subtasks\n- [ ] T1\n\n## Dev Notes\nx [Source: prd.md#a]\n\n## Testing\n- unit\n\n"
            "## Dependency Maps\n- **Blocked by:** %s\n\n## Owned File/Module Scope\n- `src/%s.ts`\n"
            % (extra, cq, "".join("%d. Given a, when b, then c.\n" % (i + 1) for i in range(acs)), blocked, sid))

    def go(self, *a, **kw):
        r = self.run_(sys.executable, self.GO, *a, **kw)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def stop(self, session="s1", **data):
        out = self.go("stop-hook", input=json.dumps(dict({"session_id": session}, **data)))
        return json.loads(out)["reason"] if out.strip() else ""

    def status(self, sid):
        return get(glob.glob(os.path.join(self.root, self.out, "stories", sid + ".*"))[0]).split("**Status:** ")[1].split("\n")[0]

    def test_a_go_ends_with_a_handoff_even_when_the_model_only_stops(self):
        self.full("1.1", acs=9)                                              # a little over the size limit: fine
        self.full("1.2", "1.1 — reads it; 7.7 — waits for 9.9")
        self.full("1.3", acs=15)
        self.full("1.4", extra="Chưa rõ API; giữ backlog.")
        self.full("1.5", cq="- [ ] CQ-001 (Open)")
        self.full("1.6", "none; 1.4 đã gộp")
        self.full("2.1")
        self.log(("CQ-001", "Open", "- **Parked:** 2026-01-01 — audit failed twice\n"))
        put(self.root, self.out + "/sprint-status.yaml", 'stories:\n  - id: "1.1.x"\n    title: "t"\n    status: backlog   # note\n')
        out = self.go("start", self.out, "--epics", "1")
        self.assertIn("NEXT: hand off the 3 ready stories", out)
        self.assertEqual([self.status(s) for s in ("1.1", "1.2", "1.3", "1.4", "1.6", "2.1")],
                         ["ready-for-dev", "ready-for-dev", "backlog", "backlog", "ready-for-dev", "backlog"])
        self.assertIn("status: ready-for-dev   # note", get(os.path.join(self.root, self.out, "sprint-status.yaml")))
        self.assertIn("hand off", self.stop())
        self.assertEqual(self.stop("another-tab"), "")
        self.assertEqual(self.stop(background_tasks=[{"status": "running"}]), "")
        self.handed("1.1", "1.2", "1.6")
        text = self.stop()
        self.assertIn("1.3: 15 acceptance criteria", text)
        self.assertIn("1.4: the story says it must stay backlog", text)
        self.full("1.4")                                                     # the model fixes one
        self.assertIn("hand off the 1 ready", self.stop())
        self.handed("1.1", "1.2", "1.4", "1.6")
        seen = [self.stop() for _ in range(6)]
        last = [s for s in seen if s][-1]
        self.assertIn("FINISHED. Handed off (4)", last)
        self.assertIn("1.5: waits for parked CQ-001", last)
        self.assertIn("1.3: 15 acceptance", last)
        self.assertEqual(seen[-1], "")

    def typed(self, prompt, session="s1"):
        return self.go("prompt-hook", input=json.dumps({"session_id": session, "prompt": prompt}))

    def test_typing_the_command_opens_the_go(self):
        self.full("1.1")
        self.full("2.1", acs=0)
        self.full("3.1")
        put(self.root, self.out + "/batches.md", "| 1 | Day | 1.1 |\n| 2 | Night | 2.1 |\n| 3 | Late | epic 3 |\n")
        state = os.path.join(self.root, self.out, ".local", "plan-go.json")
        for p in ("what does /bmad:parallel-plan do?", "/bmad:status", "/bmad:parallel-plan validate", "/bmad:epics-and-stories 2.1",
                  "Hoàn thiện story 2.1, giữ backlog", "/bmad:parallel-plan đợt 9"):
            self.assertEqual(self.typed(p), "", p)
        self.assertFalse(os.path.exists(state))
        copilot = 'The user explicitly invoked the "/bmad:%s" skill. Follow.\n<skill-context name="x">\nvalidate đợt 9\n%s</skill-context>'
        for p, batch in (("/bmad:parallel-plan", "1"), ("/bmad:parallel-plan đợt 2-3", "2"), ("chốt đợt 3", "3"),
                         (copilot % ("parallel-plan", ""), "1"), (copilot % ("parallel-plan", "\nARGUMENTS: lượt 3\n"), "3"),
                         (copilot % ("epics-and-stories", "\nARGUMENTS: — hoàn thiện backlog lượt 2\n"), "2")):
            self.assertIn("OPEN for --batch %s:" % batch, self.typed(p), p)
            self.assertEqual(json.loads(get(state))["args"], {"--batch": [batch]})
        self.assertIn("2.1", self.stop())                                    # the model did nothing: sent back at once
        self.assertEqual(self.stop("another-tab"), "")
        self.go("start", self.out, "--batch", "2")                           # the model runs start as well: the same go
        self.assertEqual(json.loads(get(state))["session"], "s1")
        nudge = ["bash", os.path.join(BMAD, "hooks", "scripts", "suggest-next.sh"), "--context"]
        self.assertEqual(self.run_(*nudge, input="{}").stdout, "")           # one voice: the driver's
        self.assertIn("closed", self.typed("dừng lại"))
        self.assertNotEqual(self.run_(*nudge, input="{}").stdout, "")
        self.assertEqual(self.stop(), "")

    def test_a_question_parked_for_a_check_is_decided(self):
        for sid, cq in (("1.1", "CQ-001"), ("1.2", "CQ-002"), ("1.3", "CQ-003")):
            self.full(sid, cq="- [ ] %s (Open)" % cq)
        self.log(("CQ-001", "Open", "- **Parked:** needs: đối chiếu API và client trên base (ADR-003).\n"),
                 ("CQ-002", "Open", "- **Parked:** 2026-01-01 — every option breaks D-012\n"),
                 ("CQ-003", "Open", "- **Parked:** 2026-01-01 — audit delta trả FAIL lần hai\n"))
        text = self.go("start", self.out)
        self.assertIn("Decide all for CQ-001 (they hold 1.1)", text)
        self.assertIn("2 left out", text)
        put(self.root, self.out + "/config.yaml", "cq:\n  decider: user   # x\n\n  preflight: \"ask\"   # y\n")
        self.assertIn("FINISHED", self.go("next", self.out))

    def test_it_stays_out_of_the_way(self):
        self.assertEqual(self.stop(), "")                                    # no go open
        self.full("1.1", acs=0)
        token = self.go("start", self.out).split("]")[0].strip("[")
        other = put(self.root, "other.jsonl", "nothing here")
        self.assertEqual(self.stop("s2", transcript_path=other), "")
        self.assertIn("Acceptance Criteria' is missing", self.stop("s1", transcript_path=put(self.root, "mine.jsonl", token)))
        self.go("end", self.out)
        self.assertEqual(self.stop(), "")
        put(self.root, self.out + "/night/.active", "x")
        self.assertEqual(self.run_(sys.executable, self.GO, "start", self.out).returncode, 2)


class AuditedGo(Project):
    """bmad:epics-and-stories: written is not ready; only an audit newer than the last edit is."""
    GO, full, go, stop, status, typed = PlanGo.GO, PlanGo.full, PlanGo.go, PlanGo.stop, PlanGo.status, PlanGo.typed

    def report(self, sid, verdict, rnd=1, fresh=0, age=0):
        day = datetime.date.today().isoformat()
        p = put(self.root, "%s/audit/validate-story-%s-%s%s%s.md" % (
            self.out, sid, day, "-f%d" % fresh if fresh else "", "-r%d" % rnd if rnd > 1 else ""), "# A\n**Verdict:** %s\n" % verdict)
        self.at(p, age)

    def at(self, p, age):
        p = os.path.join(self.root, p)
        os.utime(p, (time.time() - age,) * 2)

    def write(self, sid, age=0, **kw):
        self.full(sid, **kw)
        self.at("%s/stories/%s.x.story.md" % (self.out, sid), age)

    def test_only_a_pass_makes_ready_and_begun_work_comes_first(self):
        self.write("1.1", 100)
        self.write("1.2", 100)
        self.write("2.1", 100)
        put(self.root, self.out + "/epics.md", "## Epic 1: A\n| ID | Slug | Intent | Status |\n|---|---|---|---|\n| 1.1 | a | x | backlog |\n"
            "| 1.2 | b | x | backlog |\n| 1.3 | c | x | backlog |\n")
        put(self.root, self.out + "/sprint-status.yaml", 'stories:\n  - id: "1.1.x"\n    status: backlog   # note\n')
        text = self.go("start", self.out, "--audit", "--epics", "1")
        self.assertIn("get these 2 stories audited", text)                   # 1.3 is not written before these passed
        self.assertNotIn("1.3", text)
        self.assertEqual(self.status("1.1"), "backlog")
        self.report("1.1", "PASS", age=50)
        self.report("1.2", "FAIL", age=50)
        text = self.go("next", self.out)
        self.assertEqual([self.status(s) for s in ("1.1", "1.2", "2.1")], ["ready-for-dev", "backlog", "backlog"])
        self.assertIn("| 1.1 | a | x | ready-for-dev |\n| 1.2 | b | x | backlog |", get(os.path.join(self.root, self.out, "epics.md")))
        self.assertIn("status: ready-for-dev   # note", get(os.path.join(self.root, self.out, "sprint-status.yaml")))
        self.assertIn("fix the audit findings of these 1", text)
        self.write("1.2", 40)
        text = self.go("next", self.out)
        self.assertIn("1.2: MODE=delta PREVIOUS=", text)
        self.assertIn("-r2.md", text)
        self.report("1.2", "CONCERNS", 2, age=30)
        text = self.go("next", self.out)                                     # the cap: on to the next story
        self.assertIn("1.3: write the story file", text)
        self.go("skip", "1.3", self.out, "--why", "which bank? I recommend A")
        text = self.go("next", self.out)
        self.assertIn("FINISHED. Ready-for-dev (1): 1.1", text)
        self.assertIn("NOT ready, still drafts (2)", text)
        self.assertIn("still says CONCERNS after 2 rounds", text)
        self.assertNotIn("dev-handoff", text)
        self.assertEqual(self.run_(sys.executable, self.GO, "accept", "1.2", self.out, "--why", "ok").returncode, 2)
        self.assertIn("Ready-for-dev (2): 1.1, 1.2", self.go("accept", "1.2", self.out, "--why", "D-007"))

    def test_a_pass_older_than_the_edit_does_not_count(self):
        self.report("1.1", "PASS", age=50)
        self.write("1.1", 10)
        self.assertIn("1.1: MODE=full REPORT=", self.go("start", self.out, "--audit"))
        self.assertEqual(self.status("1.1"), "backlog")
        self.report("1.1", "PASS", fresh=1)
        self.assertIn("Ready-for-dev (1): 1.1", self.go("next", self.out))

    def test_a_fail_is_not_accepted_and_holds_parallel_plan_too(self):
        self.write("1.1", 100)
        self.report("1.1", "FAIL", age=50)
        self.assertIn("its audit says FAIL", self.go("start", self.out))
        self.assertEqual(self.status("1.1"), "backlog")
        self.assertEqual(self.run_(sys.executable, self.GO, "accept", "1.1", self.out, "--why", "D-007").returncode, 2)
        self.write("1.1")
        self.assertIn("hand off the 1 ready", self.go("next", self.out))

    def test_a_story_fixed_after_an_earlier_go_gets_a_fresh_audit(self):
        self.write("1.1", 100)
        self.report("1.1", "FAIL", age=90)
        self.report("1.1", "FAIL", 2, age=80)
        self.assertIn("still says FAIL after 2 rounds", self.go("start", self.out, "--audit"))
        self.write("1.1", 70)
        self.assertIn("1.1: MODE=full", self.go("start", self.out, "--audit"))

    def test_empty_agents_are_not_paid_for_forever(self):
        self.write("1.1", 100, acs=0)
        self.go("start", self.out, "--audit")
        self.assertIn("NOTHING CHANGED since the last step (1 of 3", self.go("next", self.out))
        self.assertIn("another model", self.go("next", self.out))
        self.assertIn("nothing came back for it", self.go("next", self.out))

    def test_the_agents_get_the_hosts_model(self):
        self.write("1.1", 100)
        home = os.path.join(self.root, "home")
        put(self.root, "home/host-models.json", json.dumps({"copilot": {"implement": "model-a", "review": "model-b"}}))
        text = self.go("start", self.out, "--audit", more={"BMAD_HOST": "copilot", "DEV_RUNNER_HOME": home})
        self.assertIn("story-author = model-a, readiness-auditor = model-b", text)

    def test_typing_opens_the_audited_go(self):
        self.write("3.1", 100)
        put(self.root, self.out + "/batches.md", "| 2 | Night | 3.1 |\n")
        for p in ("/bmad:epics-and-stories viết story epic 3", "/bmad:epics-and-stories đợt 2", "hoàn thiện hết story đợt 2"):
            self.assertIn("audited go is OPEN", self.typed(p), p)
        self.assertIn("audited go is not finished", self.stop())
        self.assertIn("One go is OPEN", self.typed("/bmad:parallel-plan đợt 2"))
        self.assertEqual(self.status("3.1"), "ready-for-dev")                # its own rule is unchanged: no audit
        self.assertEqual(self.typed("/bmad:epics-and-stories create stories for epic 9"), "")


class StatusFiles(Project):
    def test_comments_stay(self):
        p = put(self.root, self.out + "/sprint-status.yaml", 'last_updated: "x"   # by hand\nstories:\n  - id: "1.1.a"   # c\n    status: backlog   # D-1\n'
                '  - id: "1.10.a"\n    status: backlog\n')
        r = self.run_("sh", os.path.join(BMAD, "scripts", "update-status.sh"), "story", "--id", "1.1", "--status", "done", "--output", self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        text = get(os.path.join(self.root, self.out, "sprint-status.yaml"))
        self.assertIn("status: done   # D-1", text)
        self.assertIn('Z"   # by hand', text)
        self.assertIn('"1.10.a"\n    status: backlog', text)

    def test_done_in_sprint_status_is_not_ready(self):
        self.story("1.1", status="ready-for-dev")
        self.story("1.2", "- **Blocked by:** 1.1 — x", "ready-for-dev")
        put(self.root, self.out + "/sprint-status.yaml", 'stories:\n  - id: "1.1.a"\n    status: done\n  - id: "1.3.a"\n    status: review   # x\n')
        self.story("1.3", status="ready-for-dev")
        r = self.run_(sys.executable, os.path.join(BMAD, "skills", "help", "scripts", "ready_now.py"), self.out)
        self.assertIn("READY_NEW_IDS=1.2\n", r.stdout)

    def test_a_merge_of_an_earlier_plan_does_not_count(self):
        self.story("1.1", status="ready-for-dev")
        self.story("1.2", status="ready-for-dev")
        self.run_("git", "init", "-q", "-b", "main")
        for sid, day in (("1.1", "2025-12-09"), ("1.2", "2026-01-05")):      # the plan's first decision: 2026-01-01
            self.run_("git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "merge story %s (wave 1)" % sid,
                      more={"GIT_COMMITTER_DATE": day + "T12:00:00"})
        r = self.run_(sys.executable, os.path.join(BMAD, "scripts", "board.py"), self.out, "--ids", "ready")
        self.assertEqual(r.stdout.strip(), "1.1", r.stderr)


class Waves(Project):
    def test_batch_to_waves(self):
        def s(sid, dep, scope, status="ready-for-dev"):
            put(self.root, "%s/stories/%s.x.story.md" % (self.out, sid), "# S\n**Status:** %s\n\n## Dependency Maps\n\n%s\n"
                "## Owned File/Module Scope\n\n- `%s`\n" % (status, dep, scope))
        s("1.1", "- **Blocked by:** none", "a", "done")
        s("1.2", "- **Blocked by:** none", "b")
        s("1.3", "- **Blocked by:** 1.2 — reads 1.4 of the API", "c")
        s("1.4", "- **Blocked by:** none", "d")
        s("1.5", "", "e")
        s("2.1", "- **Blocked by:** none", "f")
        s("3.1", "- **Blocked by:** none", "g")
        put(self.root, self.out + "/batches.md", "| Batch | Name | Stories |\n|---|---|---|\n| 2 | Day | epic 1 |\n| 3 | Night | 2.1 |\n")
        put(self.root, self.out + "/sprint-status.yaml", 'stories:\n  - id: "1.1.x"\n    status: done\n')
        board, d = os.path.join(BMAD, "scripts", "board.py"), os.path.join(BMAD, "skills", "parallel-plan", "scripts")
        ids = self.run_(sys.executable, board, self.out, "--batch", "2", "--ids", "ready,queued").stdout.strip()
        self.assertEqual(ids, "1.2,1.3,1.4,1.5")
        self.assertIn("| 3 Night | 1 |", self.run_(sys.executable, board, self.out, "--batch", "2-3").stdout)
        self.assertEqual(self.run_(sys.executable, board, self.out, "--batch", "9").returncode, 2)

        def waves(*a):
            g = self.run_(sys.executable, d + "/build-dependency-graph.py", "--status", self.out + "/sprint-status.yaml",
                          "--stories", self.out + "/stories", "--out", "g.json", *a)
            self.assertEqual(g.returncode, 0, g.stderr)
            w = self.run_(sys.executable, d + "/plan-parallel-waves.py", "--graph", "g.json", "--out", "w.json")
            self.assertEqual(w.returncode, 0, w.stderr)
            return [[x["id"] for x in v["stories"]] for v in json.loads(get(self.root + "/w.json"))["waves"]]
        self.assertEqual(waves("--only", ids), [["1.2", "1.4"], ["1.3", "1.5"]])
        self.assertNotIn("1.1", sum(waves(), []))


class Audits(Project):
    def test_rounds(self):
        script = os.path.join(BMAD, "scripts", "audit_round.py")

        def ask(*a):
            return self.run_(sys.executable, script, "--artifact", "prd", *a).stdout
        rep = [l for l in ask().splitlines() if l.startswith("REPORT=")][0][7:]
        put(self.root, os.path.relpath(os.path.join(self.root, rep), self.root), "**Verdict:** FAIL\n")
        self.assertIn("ACTION=stop", ask("--go"))
        self.assertIn("ACTION=audit", ask())
        rep = [l for l in ask().splitlines() if l.startswith("REPORT=")][0][7:]
        put(self.root, os.path.relpath(os.path.join(self.root, rep), self.root), "**Verdict:** FAIL\n")
        self.assertIn("ACTION=stop", ask())


class Hosts(Project):
    """The same Stop hook through the built Copilot and Antigravity editions."""
    state = KeepGoing.state

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        for host in ("copilot", "antigravity"):
            subprocess.run([sys.executable, os.path.join(REPO, host, "build.py"), "--out", os.path.join(cls.tmp.name, host)],
                           check=True, capture_output=True)

    def hook(self, host, event, cli=False, **data):
        script = os.path.join(self.tmp.name, host, "dev-runner/hooks", {"antigravity": "agy"}.get(host, host), "run.sh")
        env = {k: v for k, v in os.environ.items() if k not in ("COPILOT_CLI", "CLAUDE_PROJECT_DIR", "BMAD_CONFIG")}
        env.update(HOME=self.root, DEV_RUNNER_HOME=self.root + "/.dr")
        if cli:
            env["COPILOT_CLI"] = "1"
        r = subprocess.run(["bash", script, event], input=json.dumps(data), env=env, cwd=self.root,
                           capture_output=True, text=True, check=True)
        return json.loads(r.stdout)

    def waiting(self):
        self.state({"1.1": ("queued", [])}, session="old-tab")

    def test_copilot(self):
        for cli, tool in ((True, "bash"), (False, "run_in_terminal")):
            self.waiting()
            me = {"session_id": "new", "cwd": self.root, "cli": cli}
            self.assertNotIn("block", json.dumps(self.hook("copilot", "Stop", **me)))
            self.hook("copilot", "PostToolUse", tool_name=tool, tool_input={"command": "bash py.sh runner.py start 1.1"}, **me)
            out = self.hook("copilot", "Stop", **me)
            self.assertEqual((out if cli else out["hookSpecificOutput"])["decision"], "block", out)

    def test_antigravity(self):
        self.waiting()
        me = {"conversationId": "new", "workspacePaths": [self.root]}
        self.assertEqual(self.hook("antigravity", "Stop", **me)["decision"], "stop")
        self.hook("antigravity", "PostToolUse", toolCall={
            "name": "run_command", "args": {"CommandLine": "bash py.sh runner.py start 1.1", "Cwd": self.root}}, **me)
        self.assertEqual(self.hook("antigravity", "Stop", **me)["decision"], "continue")
        self.assertEqual(self.hook("antigravity", "Stop", terminationReason="USER_CANCELED", **me)["decision"], "stop")



class Models(Project):
    SCRIPT = os.path.join(BMAD, "scripts", "host_models.py")

    def call(self, *a, fake="", host="copilot"):
        bin_ = os.path.join(self.root, "bin")
        gh = 'echo "  Logged in to github.com account free-one (keyring)"; echo "  - Active account: true"\n'
        for name, body in (("copilot", fake), ("agy", fake), ("gh", gh)):
            os.chmod(put(self.root, "bin/" + name, "#!/bin/sh\n" + body), 0o755)
        env = dict(os.environ, HOME=self.root, DEV_RUNNER_HOME=self.root + "/.dr", BMAD_HOST=host,
                   PATH=bin_ + os.pathsep + os.environ["PATH"])
        return subprocess.run([sys.executable, self.SCRIPT, *a], env=env, cwd=self.root, capture_output=True, text=True)

    def choice(self, host="copilot"):
        return json.loads(get(self.root + "/.dr/host-models.json"))[host]

    def line(self, role, model, host):
        code = "import sys; sys.path.insert(0, %r); import runner; print(runner.host_model(%r, {'model': %r, 'effort': 'medium'}))" % (
            os.path.dirname(RUNNER), role, model)
        env = dict(os.environ, HOME=self.root, DEV_RUNNER_HOME=self.root + "/.dr", BMAD_HOST=host, CLAUDE_PROJECT_DIR=self.root)
        r = subprocess.run([sys.executable, "-c", code], env=env, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    @staticmethod
    def acp(*models, off=()):
        rows = [{"modelId": m, "_meta": {"copilotEnablement": "required" if m in off else "enabled", "copilotPriceCategory": "high"}} for m in models]
        res = dict({"sessionId": "s"}, **({"models": {"availableModels": [{"modelId": "auto"}] + rows}} if rows else {}))
        return "".join("read x; echo '%s'\n" % json.dumps({"jsonrpc": "2.0", "id": n, "result": r}) for n, r in ((1, {}), (2, res), (3, {})))

    def test_auto_only_account(self):
        r = self.call("check", fake=self.acp())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(self.choice()["auto_only"])
        self.assertIn("now: free-one", r.stdout)
        self.assertTrue(self.line("review", "opus", "copilot").startswith("pass NO model"))

    def test_newest_listed_model_wins(self):
        r = self.call("check", fake=self.acp("claude-sonnet-5.9", "claude-sonnet-5.10", "claude-sonnet-7", "claude-opus-6", "claude-opus-5.6", off=("claude-sonnet-7",)))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.choice()["implement"], self.choice()["review"]), ("claude-sonnet-5.10", "claude-opus-6"))
        self.assertIn("model claude-opus-6", self.line("review", "opus", "copilot"))

    def test_user_choice_stays_while_listed(self):
        self.call("check", fake=self.acp("claude-sonnet-6", "claude-opus-6", "gpt-7-sol"))
        self.assertEqual(self.call("set", "--review", "nope-1").returncode, 2)
        self.assertEqual(self.call("set", "--review", "gpt-7-sol").returncode, 0)
        self.call("check", fake=self.acp("claude-sonnet-6", "claude-opus-7", "gpt-7-sol"))
        self.assertEqual(self.choice()["review"], "gpt-7-sol")
        self.call("check", fake=self.acp("claude-sonnet-6", "claude-opus-7"))
        self.assertEqual(self.choice()["review"], "claude-opus-7")

    def test_errors_save_nothing(self):
        r = self.call("check", fake="exit 1\n")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.root + "/.dr/host-models.json"))

    def test_antigravity(self):
        self.assertEqual(self.line("review", "opus", "antigravity"), "Model pro")
        self.call("check", host="antigravity", fake='echo "gemini-4-neon-high  Neon"; echo "claude-opus-5-5-high x"\n')
        self.assertEqual((self.choice("antigravity")["implement"], self.choice("antigravity")["review"]), ("flash", "gemini-4-neon-high"))
        self.assertEqual(self.line("review", "opus", "antigravity"), "Model gemini-4-neon-high; refused: pro")
        self.assertEqual(self.call("set", "--review", "claude-opus-5-5-high", host="antigravity").returncode, 2)
        self.call("set", "--review", "pro", host="antigravity")
        self.assertEqual(self.line("review", "opus", "antigravity"), "Model pro")
        self.call("set", "--review", "default", host="antigravity")
        self.assertEqual(self.choice("antigravity")["review"], "gemini-4-neon-high")

    def test_claude_code_is_unchanged(self):
        self.assertEqual(self.line("review", "opus", "claude"), "model opus, effort medium")


GO = shutil.which("go") or next((g for g in (os.path.expanduser("~/.pixi/envs/go/bin/go"),) if os.path.isfile(g)), "")


class FasterTests(Project):
    """`runner.py test failed` narrows down, a Go time limit is named as one, a big Go package is split."""

    def setUp(self):
        super().setUp()
        self.wt = os.path.join(self.root, "wt")
        os.makedirs(self.wt)
        for c in (["init", "-q", "-b", "main"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                  "--allow-empty", "-m", "x"]):
            subprocess.run(["git", "-C", self.wt, *c], check=True)

    def config(self, lines):
        put(self.root, self.out + "/config.yaml", 'project:\n  track: "x"\npaths:\n  output_folder: "%s"\n'
            "dev_runner:\n%s" % (self.out, "".join("  " + x + "\n" for x in lines)))

    def save(self, log, **commands):
        put(self.root, "full.log", log)
        put(self.root, self.out + "/.local/dev-run/state.json", json.dumps({
            "project": "p", "integration": "integration/next", "main": "main", "worktree": self.wt, "wave_cap": 1,
            "approved": True, "fixes": {}, "commands": commands, "stories": {}, "testPolicy": {},
            "finish": {"test_results": {"full": {"result": "fail", "sha": "abc", "log": "full.log", "at": "x"}}}}))

    def test(self, *args):
        r = self.run_(sys.executable, RUNNER, "test", *args)
        return r.returncode, r.stdout + r.stderr

    def test_failed_runs_only_what_still_fails(self):
        self.config(['test_failed: "bash ../t.sh {targets}"'])
        self.save("FAIL\ta/one\t1.0s\nFAIL\ta/two\t1.0s\nFAIL\ta/three\t1.0s\n")
        put(self.root, "t.sh", 'echo "$@" >> ../ran\necho "ok  \ta/one\t1.0s"\n'
            'if [ ! -f ../green ]; then printf "FAIL\\ta/two\\t1.0s\\n"; exit 1; fi\n')
        ran = lambda: get(os.path.join(self.root, "ran")).splitlines()
        self.assertEqual(self.test("failed")[0], 1)
        self.assertEqual(self.test("failed")[0], 1)
        self.assertEqual(ran(), ["a/one a/two a/three", "a/two"])
        self.assertEqual(self.test("failed", "--all")[0], 1)
        self.assertEqual(ran()[-1], "a/one a/two a/three")
        put(self.root, "green", "")
        self.assertEqual(self.test("failed")[0], 0)
        self.assertEqual(ran()[-1], "a/two")
        code, out = self.test("failed")                       # same commit, all green: nothing to run again
        self.assertEqual((code, len(ran())), (0, 4))
        self.assertIn("not run again", out)
        subprocess.run(["git", "-C", self.wt, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                        "--allow-empty", "-m", "y"], check=True)
        self.test("failed")                                   # a new commit: the whole list again
        self.assertEqual(ran()[-1], "a/one a/two a/three")

    def test_time_limit_is_not_a_failing_test(self):
        self.config(['test_failed: "cat ../t.log; false {targets}"'])
        self.save("FAIL\ta/big\t601.0s\n")
        put(self.root, "t.log", "panic: test timed out after 10m0s\n\trunning tests:\n\t\tTestX (1s)\n"
            "FAIL\ta/small\t3.1s\nFAIL\ta/big\t601.015s\n")
        out = self.test("failed")[1]
        self.assertIn("TIME LIMIT, not a failing test: a/big was stopped by Go after 10m.", out)
        self.assertNotIn("a/small was stopped", out)

    def test_go_timeout_setting(self):
        self.config(['test_go_timeout: "40m"', 'test_failed: "echo flags=$GOFLAGS {targets}"'])
        self.save("FAIL\ta/big\t601.0s\n")
        self.assertEqual(self.test("failed")[0], 0)
        log = get(glob.glob(os.path.join(self.root, self.out, ".local/dev-run/test-logs/failed-*"))[0])
        self.assertIn("-timeout=40m a/big", log)

    def progress(self, log, **job):
        code = "import sys, json; sys.path.insert(0, sys.argv[1]); import testrun; print(testrun.progress(json.loads(sys.argv[2])))"
        path = put(self.root, "logs/full-3.log", log)
        r = self.run_(sys.executable, "-c", code, os.path.dirname(RUNNER), json.dumps(dict(job, log=path, kind="full")))
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def test_progress_line(self):
        log = "ok  \tm/a\t1.2s\nFAIL\nFAIL\tm/b\t3.0s\n"
        self.assertEqual(self.progress(log, targets=["m/a", "m/b", "m/cmd/app"]),
                         "2/3 packages or files done · 1 failed: m/b · left: m/cmd/app")
        put(self.root, "logs/full-3.log.progress/9.json", json.dumps(
            {"dir": "/x/cmd/app", "done": 5, "total": 9, "failed": 1, "processes": 4, "running": 4}))
        self.assertIn("left: m/cmd/app (5/9 tests, 1 failed)", self.progress(log, targets=["m/a", "m/b", "m/cmd/app"]))
        put(self.root, "logs/full-2.log", "".join("ok  \tm/p%d\t(cached)\n" % i for i in range(7)))
        self.assertEqual(self.progress(log), "2 of about 7 packages done · 1 failed: m/b · in cmd/app: 5/9 tests, 1 failed")
        self.assertEqual(self.progress("compiling\n", targets=["m/a"]).split(" · ")[0], "0/1 packages or files done")

    @unittest.skipUnless(GO and os.name != "nt", "needs go")
    def test_status_counts_inside_a_split_package(self):
        put(self.root, "wt/go.mod", "module toy\n\ngo 1.21\n")
        put(self.root, "wt/big/big_test.go", 'package big\n\nimport ("os"; "testing"; "time")\n\n' + "".join(
            "func TestA%d(t *testing.T) {%s}\n" % (i, ' for { if _, e := os.Stat("../../go"); e == nil { return }; '
            "time.Sleep(50 * time.Millisecond) } " if i > 5 else "") for i in range(8)))
        self.config(['test_go_split: "big=2"', "test_failed: \"GOCACHE='%s' '%s' test -json {targets}\"" % (
            os.path.join(tempfile.gettempdir(), "go-split-test-cache"), GO)])
        self.save("FAIL\ttoy/big\t1.0s\n")
        env = dict(os.environ, CLAUDE_PROJECT_DIR=self.root, HOME=self.root, DEV_RUNNER_HOME=self.root + "/.dr")
        p = subprocess.Popen([sys.executable, RUNNER, "test", "failed"], cwd=self.root, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        out = ""
        for _ in range(60):
            out = self.test("status")[1]
            if "6/8 tests" in out:
                break
            time.sleep(0.5)
        put(self.root, "go", "")
        end = p.communicate(timeout=60)[0]
        self.assertIn("progress: 0/1 packages or files done · 0 failed · left: toy/big (6/8 tests)", out)
        self.assertEqual(p.returncode, 0, end)
        self.assertEqual(glob.glob(os.path.join(self.root, self.out, ".local/dev-run/test-logs/*.progress")), [])

    @unittest.skipUnless(GO and os.name != "nt", "needs go")
    def test_split_package_runs_every_test_once(self):
        put(self.root, "wt/go.mod", "module toy\n\ngo 1.21\n")
        names = ["TestA%d" % i for i in range(12)]
        body = "".join('func %s(t *testing.T) { hit("%s"); if os.Getenv("BAD") == "%s" { t.Fatal("no") } }\n' % (n, n, n)
                       for n in names)
        put(self.root, "wt/big/big_test.go", 'package big\n\nimport ("fmt"; "os"; "testing")\n\n'
            "func hit(n string) { f, _ := os.OpenFile(os.Getenv(\"HITS\"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600); "
            'fmt.Fprintln(f, n, os.Getpid()); f.Close() }\n\n' + body)
        put(self.root, "wt/small/s_test.go", 'package small\n\nimport "testing"\n\nfunc TestS(t *testing.T) {}\n')
        hits = os.path.join(self.root, "hits")
        for json_flag in ("", "-json "):
            for bad in ("", "TestA7"):
                self.config(['test_go_split: "big=3"', 'test_go_timeout: "5m"'])
                self.save("", full="HITS='%s' BAD='%s' GOCACHE='%s' '%s' test %s./..." % (
                    hits, bad, os.path.join(tempfile.gettempdir(), "go-split-test-cache"), GO, json_flag))
                open(hits, "w").close()
                code, out = self.test("full", "--force")
                log = get(max(glob.glob(os.path.join(self.root, self.out, ".local/dev-run/test-logs/full-*")),
                              key=os.path.getmtime))
                rows = [x.split() for x in get(hits).splitlines()]
                self.assertEqual(sorted(r[0] for r in rows), sorted(names), out + log)
                self.assertEqual(len({r[1] for r in rows}), 3)
                self.assertEqual(code, 1 if bad else 0, out + log)
                self.assertIn("toy/small", log)
                if bad:
                    self.assertIn("--- FAIL: TestA7", log)
                if json_flag:
                    ev = [json.loads(x) for x in log.splitlines() if x.startswith("{")]
                    done = {e["Test"]: e["Action"] for e in ev if e.get("Test") and e["Action"] in ("pass", "fail")}
                    self.assertEqual({k for k, v in done.items() if v == "fail"}, {bad} - {""})
                    self.assertEqual(len(done), 13)
                    end = [e["Action"] for e in ev if e["Package"] == "toy/big" and not e.get("Test")
                           and e["Action"] in ("pass", "fail")]
                    self.assertEqual(end, ["fail" if bad else "pass"])


class Look(Project):
    """Built screens are compared with the UX board: who gets the drawing, and what may merge."""

    def setUp(self):
        super().setUp()
        put(self.root, self.out + "/config.yaml", 'paths:\n  output_folder: "%s"\nevidence:\n  look: "auto"\n' % self.out)
        put(self.root, ".gitignore", self.out + "/\n.worktrees/\n.dr/\n")
        self.git("init", "-q", "-b", "main")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "x")
        self.git("branch", "integration/next")
        for b, f in (("story/1.1", "web/cart.tsx"), ("story/1.2", "api/a.go")):
            self.git("checkout", "-q", "-b", b, "integration/next")
            put(self.root, f, "x\n")
            self.git("add", f)
            self.git("commit", "-qm", "work")
        self.git("checkout", "-q", "main")
        put(self.root, self.out + "/ux/board.json", json.dumps({"screens": [
            {"id": "S-05", "name": "Cart", "app": "pos", "route": "/cart/:id", "viewport": "tablet"},
            {"id": "S-06", "name": "Staff", "app": "admin", "route": "/staff", "viewport": "1440x900"}]}))
        for n in ("S-05--default", "S-05--empty", "S-06--default"):
            put(self.root, self.out + "/ux/shots/%s.png" % n, n)
        put(self.root, self.out + "/s11.md", "[Source: ux/board.json#S-05 (state empty)]\n")
        put(self.root, self.out + "/s12.md", "no screen\n")
        base = {"scope": [], "deps": [], "wave": 1, "status": "review", "sha": "", "note": "", "rounds": 0, "events": []}
        put(self.root, self.out + "/.local/dev-run/state.json", json.dumps({
            "project": "p", "integration": "integration/next", "main": "main", "base": "main", "approved": True,
            "worktree": os.path.join(self.root, ".worktrees", "int"), "fixes": {}, "commands": {}, "testPolicy": {"zones": {}},
            "models": {"implement": {"model": "sonnet", "effort": "medium"}, "review": {"model": "opus", "effort": "medium"}},
            "stories": {"1.1.cart": dict(base, short="1.1", title="Cart", file=self.out + "/s11.md", branch="story/1.1",
                                         ui=[{"app": "apps/pos", "route": "/cart/[id]", "states": ["empty"], "ref": ""}]),
                        "1.2.api": dict(base, short="1.2", title="Api", file=self.out + "/s12.md", branch="story/1.2", ui=[])}}))
        self.dir = os.path.join(self.root, self.out, ".local/dev-run")

    def git(self, *a):
        subprocess.run(["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)

    def r(self, *a):
        p = self.run_(sys.executable, RUNNER, *a)
        self.assertNotIn("Traceback", p.stderr)
        return p.returncode, p.stdout + p.stderr

    def shot(self, name="1.1/S-05--empty"):
        put(self.dir, "look/%s.png" % name, "built")

    def report(self, text, name="1.1"):
        put(self.dir, "reports/%s-look.md" % name, text)

    def story_state(self, sid="1.1.cart"):
        return json.loads(get(self.dir + "/state.json"))["stories"][sid]

    def test_developer_gets_the_drawing(self):
        self.r("brief", "1.1")
        b = get(glob.glob(self.dir + "/**/1.1-developer.md", recursive=True)[0])
        for x in ("LOOK", "ux/shots/S-05--empty.png", "look/1.1/S-05--empty.png", "1024×768", "FREE port"):
            self.assertIn(x, b)
        self.assertNotIn("S-06", b)
        self.r("brief", "1.2")
        self.assertNotIn("LOOK", get(glob.glob(self.dir + "/**/1.2-developer.md", recursive=True)[0]))

    def test_merge_waits_for_the_look(self):
        self.assertIn("no picture of story 1.1", self.r("brief", "1.1", "--role", "reviewer")[1])
        self.shot()
        self.report("PASS\nPictures opened: 2\n")
        self.assertIn("dev-runner:look-reviewer", self.r("brief", "1.1", "--role", "reviewer")[1])
        code, out = self.r("merge", "1.1")                    # the older verdict went with the new brief
        self.assertEqual((code, "were not reviewed" in out), (6, True), out)
        self.report("BLOCKING\nPictures opened: 2\n1. Cart · empty — two columns drawn, one built\n")
        code, out = self.r("merge", "1.1")
        self.assertEqual((code, "two columns drawn" in out), (6, True), out)
        self.report("PASS\nPictures opened: 2\n")
        self.assertEqual(self.r("merge", "1.1")[0], 0)
        self.assertEqual(self.story_state()["look"]["verdict"], "PASS")
        self.assertIn("nothing to compare", self.r("ui", "plan", "S-05--empty", "--changed")[1])
        put(self.root, self.out + "/ux/shots/S-05--empty.png", "redrawn")
        self.assertIn("1 screen(s)", self.r("ui", "plan", "S-05--empty", "--changed")[1])

    def test_a_pass_without_pictures_is_not_a_pass(self):
        self.shot()
        self.report("PASS\nlooks fine from the code\n")
        self.assertEqual(self.r("merge", "1.1")[0], 0)
        self.assertEqual(self.story_state()["look"]["verdict"], "NOT-VERIFIED")
        self.r("report")
        self.assertIn("look not checked", get(glob.glob(self.dir + "/report-*.md")[0]))

    def test_later_needs_a_reason_and_is_reported(self):
        self.assertEqual(self.r("look", "1.1", "later")[0], 1)
        self.assertEqual(self.r("look", "1.1", "later", "--reason", "header too tall")[0], 0)
        self.assertEqual(self.r("merge", "1.1")[0], 0)
        self.r("pr-draft")
        self.assertIn("still looks different from the design (header too tall)", get(self.dir + "/pr-body.md"))

    def test_no_screen_or_check_off_merges_as_before(self):
        self.assertEqual(self.r("merge", "1.2")[0], 0)
        put(self.root, self.out + "/config.yaml", 'paths:\n  output_folder: "%s"\nevidence:\n  look: "off"\n' % self.out)
        self.assertEqual(self.r("merge", "1.1")[0], 0)

    def test_design_applied_later(self):
        code, out = self.r("ui", "plan")
        self.assertIn("2 screen(s)", out)
        self.assertIn("nothing", self.r("ui", "plan", "--app", "nope")[1])
        self.shot("ui/S-05--default")
        self.assertIn("1 of 2", self.r("ui", "review")[1])
        self.report("BLOCKING\nPictures opened: 2\n1. shared — button colour\n", "ui-1")
        self.assertIn("button colour", self.r("ui", "done")[1])
        self.assertIn("not on the UX board", self.r("fix", "ui-a", "--screens", "S-99")[1])
        self.r("fix", "ui-a", "--screens", "S-05", "--bug", "button colour")
        self.assertIn("LOOK", get(glob.glob(self.dir + "/**/fix-ui-a-fixer.md", recursive=True)[0]))
        self.assertEqual(self.r("merge-fix", "ui-a")[0], 6)
        self.shot("fix-ui-a/S-05--default")
        self.assertIn("look-reviewer", self.r("fix-review", "ui-a")[1])
        self.report("PASS\nPictures opened: 2\n", "fix-ui-a")
        self.assertEqual(self.r("merge-fix", "ui-a")[0], 0)

    def test_audit_needs_no_run(self):
        os.remove(self.dir + "/state.json")
        self.assertIn("2 screen(s)", self.r("ui", "plan")[1])


class ColourSource(Project):
    """A design source may give its colours only, and names the option that was picked."""

    def test_role_and_variant(self):
        sample = os.path.join(BMAD, "skills/ux/templates/board-sample")
        shutil.copytree(sample, os.path.join(self.root, self.out, "ux"))
        path = os.path.join(self.root, self.out, "ux/board.json")
        board = json.loads(get(path))
        n = len(board["sources"])
        board["sources"].append({"id": "DS-90", "kind": "figma", "role": "colors", "title": "Palettes", "variant": "Option 2, green"})
        script = os.path.join(BMAD, "skills/ux/scripts/ux_board.py")

        def run(cmd):
            put(self.root, self.out + "/ux/board.json", json.dumps(board))
            r = self.run_(sys.executable, script, cmd)
            self.assertNotIn("Traceback", r.stderr)
            return r.stdout + r.stderr
        self.assertNotIn("DS-90", run("check"))
        run("render")
        html = get(os.path.join(self.root, self.out, "ux/ux-board.html"))
        self.assertIn("Option 2, green", html)
        self.assertIn("r-colors", html)
        board["screens"][0]["source"] = {"id": "DS-90"}
        self.assertIn("gives colours only", run("check"))
        self.assertEqual(len(board["sources"]), n + 1)


if __name__ == "__main__":
    unittest.main()
