import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import agent_gate as gate
import notify_n8n as notify

ROOT = pathlib.Path(__file__).resolve().parents[2]
POLICY = (ROOT / "agents/policies/execution.yaml").read_text(encoding="utf-8")
DENY = gate.policy_list(POLICY, "denied_edit_paths")


def issue(scope="`backend/app/pipelines/`", questions="(없음)"):
    return (f"# NB-1 제목\n\n## Context\n내용\n\n## Acceptance Criteria\n- [ ] 조건\n\n## Scope\n- In scope: {scope}\n"
            f"- Out of scope: `supabase/`\n\n## Verification\n`명령`\n\n## Open Questions\n{questions}\n")


class ScopeTest(unittest.TestCase):
    def test_template_in_rules_is_accepted(self):
        text = (ROOT / "rules/issue-writing.md").read_text(encoding="utf-8")
        body = text.split("```markdown\n")[1].split("```")[0]
        gate.check_issue(body)
        self.assertEqual(len(gate.parse_scope(body, POLICY)[0]), 2)

    def test_policy_matches_documented_paths(self):
        text = (ROOT / "rules/scope.md").read_text(encoding="utf-8")
        for path in DENY + gate.policy_list(POLICY, "allowed_edit_roots"):
            self.assertTrue(f"`{path}`" in text or f"`{path}/`" in text, path)

    def test_folder_becomes_glob_and_agents_package_stays_editable(self):
        globs, deny = gate.parse_scope(issue(), POLICY)
        self.assertEqual(globs, ["backend/app/pipelines/**"])
        self.assertTrue(gate.in_scope("backend/app/pipelines/agents/collector.py", globs, deny))
        self.assertEqual(gate.tool_rules(globs, deny)["disallowed"], "")

    def test_broad_scope_blocks_protected_file_inside(self):
        globs, deny = gate.parse_scope(issue("`backend/app/`"), POLICY)
        self.assertFalse(gate.in_scope("backend/app/core/auth.py", globs, deny))
        self.assertIn("Edit(backend/app/core/auth.py)", gate.tool_rules(globs, deny)["disallowed"])

    def test_rejects_bad_paths(self):
        for path in ["supabase/", ".github/workflows/ci.yml", "/etc/", "backend/app/../../x", "docs/),Bash(*", "docs/a b",
                     "**", "backend/", "frontend/systems/account.tsx", "docs/legal/", "backend/application/x.py", "./docs/"]:
            with self.subTest(path), self.assertRaises(gate.Stop):
                gate.parse_scope(issue(f"`{path}`"), POLICY)

    def test_open_questions_and_missing_sections_stop(self):
        with self.assertRaises(gate.Stop):
            gate.check_issue(issue(questions="- 어느 쪽인가?"))
        with self.assertRaises(gate.Stop):
            gate.check_issue("## Scope\n- In scope: `docs/`\n")
        gate.check_issue(issue(questions="- 없음"))

    def test_tools_follow_scope(self):
        rules = gate.tool_rules(["frontend/components/**"], DENY)
        self.assertTrue(rules["frontend"])
        self.assertFalse(rules["backend"])
        self.assertNotIn("pytest", rules["allowed"])

    def test_tool_rules_anchor_edit_paths_to_repo_root(self):
        rules = gate.tool_rules(["backend/tests/test_x.py"], [], "/home/runner/work/NewBe/NewBe")
        self.assertEqual(rules["allowed"].split(",")[0], "Edit(//home/runner/work/NewBe/NewBe/backend/tests/test_x.py)")
        self.assertTrue(gate.tool_rules(["backend/tests/test_x.py"], [])["allowed"].startswith("Edit(backend/tests/test_x.py)"))


class GitTest(unittest.TestCase):
    """실제 git 저장소에서 구현과 수리의 관문을 확인한다."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        self.repo, self.work = pathlib.Path(temp.name, "repo"), pathlib.Path(temp.name, "work")
        self.repo.mkdir()
        self.work.mkdir()
        os.chdir(self.repo)
        self.git("init", "-q", "-b", "main")
        for key, value in (("user.name", "t"), ("user.email", "t@example.com"), ("core.autocrlf", "false"), ("commit.gpgsign", "false")):
            self.git("config", key, value)
        self.commit({"docs/a.md": "a", "supabase/x.sql": "x"})
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("switch", "-q", "-c", "nb-1-agent")
        self.scope = {"edit": ["docs/**"]}

    def git(self, *args):
        return subprocess.run(["git", *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()

    def commit(self, files):
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def claude(self, subtype="success", **out):
        path = self.work / "claude.json"
        path.write_text(json.dumps({"subtype": subtype, "total_cost_usd": 0.5, "structured_output": out}), encoding="utf-8")
        return path

    def implement(self, claude):
        return gate.implement_result(claude, self.scope, DENY, "origin/main")

    def test_implement_passes_only_with_clean_in_scope_commit(self):
        done = lambda: self.claude(status="completed", summary="s")
        self.assertEqual(self.implement(done())["status"], "stopped")
        self.commit({"docs/한글.md": "new"})
        self.assertEqual(self.implement(done()), {"status": "ready_to_push", "reason": "", "cost_usd": 0.5})
        self.assertEqual(self.implement(self.claude(status="stopped", summary="막힘"))["status"], "stopped")
        self.assertIn("error_max_budget_usd", self.implement(self.claude("error_max_budget_usd"))["reason"])
        pathlib.Path("docs/dirty.md").write_text("x")
        self.assertIn("커밋하지 않은", self.implement(done())["reason"])

    def test_implement_rejects_moved_file_from_outside(self):
        self.git("mv", "supabase/x.sql", "docs/x.sql")
        self.git("commit", "-q", "-m", "move")
        self.assertIn("supabase/x.sql", self.implement(self.claude(status="completed", summary=""))["reason"])

    def test_missing_claude_output_is_stopped(self):
        self.assertEqual(self.implement(self.work / "none.json")["status"], "stopped")

    def test_repair_reverts_out_of_scope_change(self):
        start = self.commit({"docs/a.md": "b", "supabase/x.sql": "changed", "supabase/new.sql": "n"})
        review = {"findings": [{"severity": "high", "file": f} for f in ("supabase/x.sql", "supabase/new.sql", "docs/a.md")]
                  + [{"severity": "medium", "file": "docs/a.md"}], "acceptance_criteria": [{"status": "unmet", "criterion": "c"}]}
        base = self.git("merge-base", "origin/main", "HEAD")
        items, revert = gate.repair_items(review, self.scope["edit"], DENY, base)
        self.assertEqual([i["id"] for i in items], ["F1", "A2"])
        gate.revert_files(revert, base, "NB-1")
        self.assertEqual((self.repo / "supabase/x.sql").read_text(), "x")
        self.assertFalse((self.repo / "supabase/new.sql").exists())
        result = gate.repair_result(self.work / "none.json", [], self.scope, DENY, start, revert, False)
        self.assertEqual(result["status"], "ready_to_push")

    def test_repair_outcomes(self):
        start, items = self.git("rev-parse", "HEAD"), [{"id": "F1"}]
        answer = lambda action: self.claude(status="completed", summary="s", responses=[{"id": "F1", "action": action, "note": ""}])
        run = lambda claude: gate.repair_result(claude, items, self.scope, DENY, start, [], True)["status"]
        self.assertEqual(run(answer("disputed")), "paused")
        self.assertEqual(run(answer("fixed")), "stopped")
        self.assertEqual(run(self.claude(status="completed", summary="s", responses=[])), "stopped")
        self.commit({"docs/a.md": "fixed"})
        self.assertEqual(run(answer("fixed")), "ready_to_push")


class ReviewTest(unittest.TestCase):
    def review(self, verdict="APPROVE", severity=None, status="met"):
        finding = {"severity": severity, "rule": "outside", "file": "a.py", "line": 3, "description": "d", "suggestion": "s"}
        return {"verdict": verdict, "summary": "요약", "findings": [finding] if severity else [],
                "acceptance_criteria": [{"criterion": "조건", "status": status, "evidence": "a.py:1"}]}

    def test_stricter_verdict_wins(self):
        for args, expected in [((), "APPROVE"), (("APPROVE", "low"), "APPROVE"), (("APPROVE", "high"), "CHANGES_REQUESTED"),
                               (("APPROVE", "medium"), "NEEDS_HUMAN"), (("APPROVE", None, "unmet"), "CHANGES_REQUESTED"),
                               (("APPROVE", None, "unknown"), "NEEDS_HUMAN"), (("CHANGES_REQUESTED",), "CHANGES_REQUESTED")]:
            with self.subTest(args):
                self.assertEqual(gate.final_verdict(self.review(*args))["verdict"], expected)
        self.assertEqual(gate.final_verdict({**self.review(), "acceptance_criteria": []})["verdict"], "NEEDS_HUMAN")

    def test_comment_lists_findings(self):
        text = gate.review_comment(self.review("APPROVE", "high"), "CHANGES_REQUESTED", "a" * 40, "NB-1")
        self.assertIn("**[high]**", text)
        self.assertIn("| 조건 | met | a.py:1 |", text)


class NotifyTest(unittest.TestCase):
    ENV = {"KIND": "repair", "FALLBACK_STATUS": "failed", "ISSUE_ID": "NB-1", "GITHUB_REPOSITORY": "o/r", "GITHUB_RUN_ID": "7",
           "GITHUB_SERVER_URL": "https://github.com", "PR_NUMBER": "3", "ROUND": "1"}

    def test_payload(self):
        body = notify.payload({**self.ENV, "RESULT": '{"status":"repaired","cost_usd":0.2}'})
        self.assertEqual((body["status"], body["pr_number"], body["round"], body["cost_usd"]), ("repaired", 3, 1, 0.2))
        self.assertEqual(body["run_url"], "https://github.com/o/r/actions/runs/7")

    def test_lost_result_and_failed_push_are_failures(self):
        self.assertEqual(notify.payload({**self.ENV, "RESULT": ""})["status"], "failed")
        self.assertEqual(notify.payload({**self.ENV, "RESULT": '{"status":"ready_to_push"}'})["status"], "failed")


if __name__ == "__main__":
    unittest.main()
