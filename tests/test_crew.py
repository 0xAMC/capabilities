"""Tests for the crew plugin's scripts and hooks. Run: python3 -m unittest discover -s tests"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "crew"
sys.path.insert(0, str(PLUGIN / "lib"))
sys.path.insert(0, str(PLUGIN / "hooks"))
import crewlib as E  # noqa: E402
import guard  # noqa: E402


def git(root, *args):
    subprocess.run(
        ["git", "-c", "user.email=t@example.com", "-c", "user.name=t", "-c", "commit.gpgsign=false"] + list(args),
        cwd=str(root), check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )


def hook(name, payload, env=None):
    p = subprocess.run(
        ["bash", str(PLUGIN / "hooks" / "run.sh"), name],
        input=json.dumps(payload).encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env=dict(os.environ, **(env or {})),
    )
    out = p.stdout.decode().strip()
    return json.loads(out) if out.startswith("{") else out


class Repo(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="crew-test-"))
        git(self.dir, "init", "-q")
        (self.dir / "app.py").write_text("x = 1\n")
        (self.dir / "README.md").write_text("hi\n")
        # a verify step that always passes, so the gate has something to ask for
        (self.dir / ".crew").mkdir()
        (self.dir / ".crew" / "config.json").write_text(json.dumps({"verify": {"fast": ["true"], "full": ["true"], "security": []}}))
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "init")

    def tearDown(self):
        shutil.rmtree(str(self.dir), ignore_errors=True)

    def verify(self, *args):
        return subprocess.run([str(PLUGIN / "bin" / "crew-verify")] + list(args), cwd=str(self.dir),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)




class CrewIgnoredTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="crew-ignore-"))
        git(self.dir, "init", "-q")
        (self.dir / "app.py").write_text("x = 1\n")
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "init")

    def tearDown(self):
        shutil.rmtree(str(self.dir), ignore_errors=True)

    def status(self):
        out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=str(self.dir), stdout=subprocess.PIPE)
        return out.stdout.decode()

    def test_first_write_into_crew_makes_the_folder_ignored(self):
        spec = self.dir / ".crew" / "work" / "x" / "spec.md"
        hook("guard", {"session_id": "s1", "cwd": str(self.dir), "hook_event_name": "PreToolUse",
                       "tool_name": "Write", "tool_input": {"file_path": str(spec)}})
        self.assertEqual((self.dir / ".crew" / ".gitignore").read_text(), "*\n")
        spec.parent.mkdir(parents=True)
        spec.write_text("spec")
        (self.dir / ".crew" / "config.json").write_text("{}")
        self.assertEqual(self.status(), "")
        self.assertFalse((self.dir / ".gitignore").exists())

    def test_old_work_only_ignore_is_upgraded(self):
        (self.dir / ".crew").mkdir()
        (self.dir / ".crew" / ".gitignore").write_text("work/\n")
        (self.dir / ".crew" / "config.json").write_text("{}")
        hook("session_start", {"session_id": "s1", "cwd": str(self.dir), "hook_event_name": "SessionStart"})
        self.assertEqual(self.status(), "")

    def test_repos_without_crew_get_no_folder(self):
        hook("session_start", {"session_id": "s1", "cwd": str(self.dir), "hook_event_name": "SessionStart"})
        subprocess.run([str(PLUGIN / "bin" / "crew-verify"), "--list"], cwd=str(self.dir), stdout=subprocess.PIPE)
        self.assertFalse((self.dir / ".crew").exists())

class ProcessRefsTest(Repo):
    def test_clean_change_passes(self):
        (self.dir / "app.py").write_text("x = 1\n# retry once: the API drops the first request after idle\ny = 2\n")
        self.assertEqual(E.process_refs(self.dir), [])
        r = self.verify()
        self.assertEqual(r.returncode, 0, r.stdout.decode())
        self.assertIn("[ok]   no crew references", r.stdout.decode())

    def test_ids_paths_and_task_files_fail(self):
        (self.dir / "app.py").write_text("x = 1\n# AC-3: reject empty names\n")
        (self.dir / "t5_redirects.py").write_text("# moved here by task T5\n")
        (self.dir / "notes.md").write_text("see .crew/work/auth/plan.md\n")
        found = {(p, what) for p, _, what in E.process_refs(self.dir)}
        self.assertEqual(found, {("app.py", "criterion id"), ("t5_redirects.py", "file named after a task"),
                                 ("t5_redirects.py", "task id"), ("notes.md", "work-folder path")})
        r = self.verify()
        self.assertEqual(r.returncode, 1)
        self.assertIn("app.py:2  criterion id", r.stdout.decode())

    def test_only_added_lines_count(self):
        (self.dir / "old.py").write_text("# AC-1 was here before crew\n")
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "old")
        (self.dir / "old.py").write_text("# AC-1 was here before crew\nz = 3\n")
        self.assertEqual(E.process_refs(self.dir), [])

    def test_crew_folder_gitignore_and_generic_t_names_ignored(self):
        (self.dir / ".gitignore").write_text(".crew/work\n")
        (self.dir / "types.rs").write_text("fn f<T1: Clone>(a: T1) {}\nlet id = \"t1\";\n")
        self.assertEqual(E.process_refs(self.dir), [])

    def test_can_be_turned_off(self):
        (self.dir / ".crew" / "config.json").write_text(json.dumps({"verify": {"fast": ["true"]}, "processRefs": False}))
        (self.dir / "app.py").write_text("# AC-3\n")
        r = self.verify()
        self.assertEqual(r.returncode, 0, r.stdout.decode())
        self.assertNotIn("crew references", r.stdout.decode())

class TreeTest(Repo):
    def test_tree_is_content_based(self):
        (self.dir / "new.py").write_text("y = 2\n")
        before = E.worktree_tree(self.dir)
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "c")
        self.assertEqual(before, E.worktree_tree(self.dir))
        self.assertEqual(before, E.head_tree(self.dir))

    def test_same_second_same_size_edit_is_seen(self):
        before = E.worktree_tree(self.dir)
        (self.dir / "app.py").write_text("x = 7\n")  # same size as "x = 1", same second as the commit
        self.assertNotEqual(before, E.worktree_tree(self.dir))

    def test_real_index_untouched(self):
        (self.dir / "new.py").write_text("y = 2\n")
        E.worktree_tree(self.dir)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=str(self.dir), stdout=subprocess.PIPE).stdout.decode()
        self.assertIn("?? new.py", status)


class GateTest(Repo):
    def payload(self, **kw):
        d = {"session_id": "s1", "cwd": str(self.dir), "hook_event_name": "Stop", "stop_hook_active": False}
        d.update(kw)
        return d

    def start(self):
        hook("session_start", {"session_id": "s1", "cwd": str(self.dir), "hook_event_name": "SessionStart"})

    def edit(self, rel, text, sid="s1", **kw):
        """Change a file the way a session does: the guard sees the Write first."""
        d = {"session_id": sid, "cwd": str(self.dir), "hook_event_name": "PreToolUse",
             "tool_name": "Write", "tool_input": {"file_path": str(self.dir / rel)}}
        d.update(kw)
        self.assertEqual(hook("guard", d), "")
        (self.dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.dir / rel).write_text(text)

    def shell(self, cmd, sid="s1"):
        return hook("guard", {"session_id": sid, "cwd": str(self.dir), "hook_event_name": "PreToolUse",
                              "tool_name": "Bash", "tool_input": {"command": cmd}})

    def test_no_changes_allows(self):
        self.start()
        self.assertEqual(hook("stop_gate", self.payload()), "")

    def test_doc_only_change_allows(self):
        self.start()
        self.edit("README.md", "changed\n")
        self.assertEqual(hook("stop_gate", self.payload()), "")

    def test_code_change_blocks_then_verify_clears(self):
        self.start()
        self.edit("app.py", "x = 2\n")
        out = hook("stop_gate", self.payload())
        self.assertEqual(out["decision"], "block")
        self.assertIn("app.py", out["reason"])
        r = self.verify()
        self.assertEqual(r.returncode, 0, r.stdout.decode())
        self.assertIn("verify gate cleared", r.stdout.decode())
        self.assertEqual(hook("stop_gate", self.payload()), "")

    def test_second_stop_on_same_tree_passes_with_notice(self):
        self.start()
        self.edit("app.py", "x = 3\n")
        self.assertEqual(hook("stop_gate", self.payload())["decision"], "block")
        out = hook("stop_gate", self.payload(stop_hook_active=True))
        self.assertIn("systemMessage", out)
        self.assertNotIn("decision", out)

    def test_never_blocks_twice_in_a_turn_even_if_tree_keeps_changing(self):
        # regression: a file that kept changing defeated a same-tree loop guard
        self.start()
        self.edit("app.py", "x = 10\n")
        self.assertEqual(hook("stop_gate", self.payload())["decision"], "block")
        self.edit("app.py", "x = 11\n")
        out = hook("stop_gate", self.payload(stop_hook_active=True))
        self.assertNotIn("decision", out)
        self.assertIn("systemMessage", out)

    def test_noise_after_verify_stays_green(self):
        # regression: checks that write caches (__pycache__) or logs re-triggered the gate
        self.start()
        self.edit("app.py", "x = 8\n")
        self.assertEqual(self.verify().returncode, 0)
        (self.dir / "__pycache__").mkdir()
        (self.dir / "__pycache__" / "app.cpython-313.pyc").write_bytes(b"\x00\x01")
        (self.dir / "run.log").write_text("noise")
        (self.dir / "NOTES.md").write_text("docs too")
        self.assertEqual(hook("stop_gate", self.payload()), "")

    def test_noise_only_changes_allow(self):
        self.start()
        (self.dir / "debug.log").write_text("x")
        (self.dir / "target").mkdir()
        (self.dir / "target" / "out.bin").write_text("x")
        self.assertEqual(hook("stop_gate", self.payload()), "")

    def test_preexisting_dirty_tree_is_baseline(self):
        (self.dir / "app.py").write_text("x = 9\n")  # user's own edit before the session
        self.start()
        self.assertEqual(hook("stop_gate", self.payload()), "")

    def test_warn_and_off_modes(self):
        self.start()
        self.edit("app.py", "x = 4\n")
        self.assertIn("systemMessage", hook("stop_gate", self.payload(), env={"CREW_STOP_GATE": "warn"}))
        self.assertEqual(hook("stop_gate", self.payload(), env={"CREW_STOP_GATE": "off"}), "")

    def test_failing_verify_does_not_clear(self):
        (self.dir / ".crew" / "config.json").write_text(json.dumps({"verify": {"fast": [{"name": "boom", "cmd": "echo 'error: it broke'; exit 1"}]}}))
        git(self.dir, "commit", "-qam", "cfg")
        self.start()
        self.edit("app.py", "x = 5\n")
        r = self.verify()
        self.assertEqual(r.returncode, 1)
        text = r.stdout.decode()
        self.assertIn("[FAIL] boom", text)
        self.assertIn("error: it broke", text)
        self.assertEqual(hook("stop_gate", self.payload())["decision"], "block")

    def test_subagent_developer_gated_other_agents_not(self):
        self.start()
        self.edit("app.py", "x = 6\n", agent_type="crew:developer", agent_id="a1")
        dev = self.payload(hook_event_name="SubagentStop", agent_type="crew:developer", agent_id="a1", last_assistant_message="done")
        self.assertEqual(hook("stop_gate", dev)["decision"], "block")
        other = self.payload(hook_event_name="SubagentStop", agent_type="Explore", agent_id="a2")
        self.assertEqual(hook("stop_gate", other), "")


    def test_main_session_gated_only_in_crew_repos(self):
        # regression: the gate ran in a repo that was never set up for crew
        (self.dir / ".crew" / "config.json").unlink()
        (self.dir / "Makefile").write_text("verify:\n\ttrue\n")  # checks exist, but no crew setup
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "no crew config")
        self.start()
        self.edit("app.py", "x = 30\n")
        self.assertEqual(hook("stop_gate", self.payload()), "")
        self.assertEqual(hook("stop_gate", self.payload(), env={"CREW_STOP_GATE": "block"})["decision"], "block")
        self.edit("app.py", "x = 31\n", agent_type="crew:developer", agent_id="a1")
        dev = self.payload(hook_event_name="SubagentStop", agent_type="crew:developer", agent_id="a1", last_assistant_message="done")
        self.assertEqual(hook("stop_gate", dev)["decision"], "block")

    def test_other_sessions_changes_do_not_block(self):
        # regression: a session that only read a repo was blocked by another session's work there
        self.start()
        self.edit("app.py", "x = 20\n", sid="other")
        (self.dir / "lib.py").write_text("y = 1\n")
        self.assertEqual(self.shell("git status && grep -rn x ."), "")
        self.assertEqual(hook("stop_gate", self.payload()), "")
        self.assertEqual(hook("stop_gate", self.payload(session_id="other"))["decision"], "block")

    def test_only_own_files_are_listed(self):
        self.start()
        (self.dir / "lib.py").write_text("y = 2\n")  # another session's file
        self.edit("app.py", "x = 21\n")
        out = hook("stop_gate", self.payload())
        self.assertIn("1 file(s)", out["reason"])
        self.assertNotIn("lib.py", out["reason"])

    def test_session_started_elsewhere_gets_baseline_at_first_edit(self):
        (self.dir / "lib.py").write_text("y = 3\n")  # already dirty when this session arrives
        self.edit("app.py", "x = 22\n")
        self.edit("lib.py", "y = 4\n")
        out = hook("stop_gate", self.payload())
        self.assertIn("app.py", out["reason"])
        self.assertIn("lib.py", out["reason"])
        self.assertIn("2 file(s)", out["reason"])

    def test_file_changing_shell_counts_every_change(self):
        self.start()
        (self.dir / "lib.py").write_text("y = 5\n")
        self.assertEqual(self.shell("crew-verify --fix"), "")
        self.assertEqual(hook("stop_gate", self.payload()), "")
        self.assertEqual(self.shell("sed -i '' 's/5/6/' lib.py"), "")
        self.assertIn("lib.py", hook("stop_gate", self.payload())["reason"])


class ReportCheckTest(Repo):
    def sub(self, role, msg, active=False):
        return hook("stop_gate", {"session_id": "s1", "cwd": str(self.dir), "hook_event_name": "SubagentStop",
                                  "agent_type": "crew:" + role, "agent_id": "x", "stop_hook_active": active,
                                  "last_assistant_message": msg})

    def test_reviewer_needs_report_and_verdict(self):
        out = self.sub("principal-reviewer", "looks fine")
        self.assertEqual(out["decision"], "block")
        self.assertIn("REPORT", out["reason"])
        self.assertIn("VERDICT", out["reason"])

    def test_reviewer_ok(self):
        p = self.dir / ".crew" / "work" / "w" / "reviews"
        p.mkdir(parents=True)
        (p / "principal.md").write_text("x")
        out = self.sub("principal-reviewer", "Summary.\n**REPORT:** .crew/work/w/reviews/principal.md\nVERDICT: APPROVE_WITH_CONDITIONS")
        self.assertEqual(out, "")

    def test_missing_file_blocks(self):
        out = self.sub("security-reviewer", "REPORT: .crew/work/w/nope.md\nVERDICT: APPROVE")
        self.assertIn("was not found", out["reason"])

    def test_no_loop(self):
        self.assertEqual(self.sub("principal-reviewer", "nothing", active=True), "")

    def test_architect_needs_report_not_verdict(self):
        p = self.dir / ".crew" / "work" / "w"
        p.mkdir(parents=True)
        (p / "plan.md").write_text("x")
        self.assertEqual(self.sub("architect", "REPORT: .crew/work/w/plan.md"), "")


class GuardTest(unittest.TestCase):
    def test_write_scope(self):
        self.assertTrue(guard.write_allowed("qa-engineer", "tests/test_api.py"))
        self.assertTrue(guard.write_allowed("qa-engineer", "src/test/java/a/FooTest.java"))
        self.assertTrue(guard.write_allowed("qa-engineer", "web/src/api.test.ts"))
        self.assertFalse(guard.write_allowed("qa-engineer", "src/api.py"))
        self.assertTrue(guard.write_allowed("principal-reviewer", ".crew/work/x/reviews/principal.md"))
        self.assertTrue(guard.write_allowed("principal-reviewer", ".claude/agent-memory/principal-reviewer/MEMORY.md"))
        self.assertFalse(guard.write_allowed("principal-reviewer", "src/main.rs"))
        self.assertFalse(guard.write_allowed("security-reviewer", "docs/x.md"))
        self.assertTrue(guard.write_allowed("architect", "docs/adr/0003-queue.md"))
        self.assertTrue(guard.write_allowed("release-engineer", "CHANGELOG.md"))

    def test_mutating(self):
        for c in ("git commit -m x", "rm -f a", "sed -i '' s/a/b/ f", "echo x > out.txt", "cargo fmt",
                  "ruff format .", "npx prettier --write .", "git diff | tee d.txt", "crew-verify --fix",
                  "cd src && git checkout main", "xargs rm"):
            self.assertTrue(guard.mutates(c), c)
        for c in ("git diff main...HEAD", "git log --oneline -5", "rg -n 'fn foo() -> Result' src",
                  "cargo test 2>&1 | tail -20", "crew-verify", "ruff format --check .", "grep -rn '>' src",
                  "ls > /dev/null", "git show HEAD:src/a.rs", "cat a.txt >&2"):
            self.assertFalse(guard.mutates(c), c)

    def test_dangerous(self):
        for c in ("git push --force origin feat", "git push -f", "git push origin main", "git reset --hard HEAD~1",
                  "git clean -fd", "git checkout .", "rm -rf /", "terraform apply", "kubectl -n prod delete pod x",
                  "helm upgrade api ./chart", "npm publish", "cargo publish", "psql -c \"DROP TABLE users\"",
                  "gh pr merge 12", "aws ec2 terminate-instances --instance-ids i-1"):
            self.assertIsNotNone(guard.dangerous(c), c)
        for c in ("git push -u origin feat/main-menu", "git push origin HEAD", "rm -rf node_modules", "terraform plan",
                  "kubectl get pods", "git checkout -b feature", "cargo test", "git reset HEAD~1", "rg DROP"):
            self.assertIsNone(guard.dangerous(c), c)

    def test_hook_output(self):
        d = Path(tempfile.mkdtemp())
        try:
            git(d, "init", "-q")
            out = hook("guard", {"tool_name": "Write", "agent_type": "crew:principal-reviewer", "cwd": str(d),
                                 "tool_input": {"file_path": str(d / "src" / "a.py")}})
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
            out = hook("guard", {"tool_name": "Write", "agent_type": "crew:developer", "cwd": str(d),
                                 "tool_input": {"file_path": str(d / "src" / "a.py")}})
            self.assertEqual(out, "")
            out = hook("guard", {"tool_name": "Bash", "cwd": str(d), "tool_input": {"command": "git push --force"}})
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
            out = hook("guard", {"tool_name": "Bash", "cwd": str(d), "tool_input": {"command": "git push --force"}},
                       env={"CREW_GUARD": "off"})
            self.assertEqual(out, "")
        finally:
            shutil.rmtree(str(d), ignore_errors=True)


class DetectTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="crew-detect-"))
        git(self.dir, "init", "-q")

    def tearDown(self):
        shutil.rmtree(str(self.dir), ignore_errors=True)

    def test_justfile_wins(self):
        (self.dir / "justfile").write_text("verify:\n    echo ok\n\nverify-full: verify\n    echo full\n")
        d = E.detect(self.dir, {})
        if shutil.which("just"):
            self.assertEqual(d["source"], "justfile")
            self.assertEqual(d["steps"]["full"][0]["cmd"], "just verify-full")

    def test_config_wins(self):
        d = E.detect(self.dir, {"verify": {"fast": ["make check"]}})
        self.assertEqual(d["source"], ".crew/config.json")
        self.assertEqual(d["steps"]["fast"][0]["cmd"], "make check")

    @unittest.skipUnless(shutil.which("cargo"), "cargo not installed")
    def test_rust_and_subproject(self):
        (self.dir / "Cargo.toml").write_text('[package]\nname = "x"\nversion = "0.1.0"\nedition = "2024"\n')
        (self.dir / "ui").mkdir()
        (self.dir / "ui" / "package.json").write_text(json.dumps({"scripts": {"lint": "eslint .", "test": "vitest"}}))
        d = E.detect(self.dir, {})
        langs = {(p["lang"], p["dir"]) for p in d["projects"]}
        self.assertIn(("rust", "."), langs)
        cmds = [s["cmd"] for s in d["steps"]["fast"]]
        self.assertTrue(any("clippy" in c for c in cmds))
        if shutil.which("npm"):
            self.assertIn(("typescript", "ui"), langs)
            self.assertTrue(any(s["cwd"] == "ui" and s["name"] == "ui:lint" for s in d["steps"]["fast"]))
        self.assertTrue(d["format"][0].get("rust"))
        self.assertEqual(E.rust_edition(self.dir / "src" / "main.rs", self.dir), "2024")

    def test_rust_edition_per_file(self):
        # regression: a workspace root without [package] made crew format 2024 code as 2021
        w = self.dir
        (w / "Cargo.toml").write_text('[workspace]\nmembers = ["a", "b", "c"]\n\n[workspace.package]\nedition = "2024"\n')
        for name, line in (("a", "edition.workspace = true"), ("b", 'edition = "2021"'), ("c", "")):
            (w / name / "src").mkdir(parents=True)
            (w / name / "Cargo.toml").write_text('[package]\nname = "%s"\nversion = "0.1.0"\n%s\n\n[dependencies]\nx = { workspace = true }\n' % (name, line))
        self.assertEqual(E.rust_edition(w / "a" / "src" / "lib.rs", w), "2024")
        self.assertEqual(E.rust_edition(w / "b" / "src" / "lib.rs", w), "2021")
        self.assertEqual(E.rust_edition(w / "c" / "src" / "lib.rs", w), "2015")
        (w / "a" / "rustfmt.toml").write_text('edition = "2024"\n')
        self.assertIsNone(E.rust_edition(w / "a" / "src" / "lib.rs", w))

    def test_format_steps_group_by_edition(self):
        if not shutil.which("cargo") or not shutil.which("rustfmt"):
            self.skipTest("cargo and rustfmt not installed")
        w = self.dir
        (w / "Cargo.toml").write_text('[workspace]\nmembers = ["a", "b"]\n\n[workspace.package]\nedition = "2024"\n')
        for name, line in (("a", "edition.workspace = true"), ("b", 'edition = "2021"')):
            (w / name / "src").mkdir(parents=True)
            (w / name / "Cargo.toml").write_text('[package]\nname = "%s"\nversion = "0.1.0"\n%s\n' % (name, line))
            (w / name / "src" / "lib.rs").write_text("pub fn f() {}\n")
        out = subprocess.run([str(PLUGIN / "bin" / "crew-verify"), "--list"], cwd=str(w), stdout=subprocess.PIPE).stdout.decode()
        self.assertIn("rustfmt --check --edition 2024 a/src/lib.rs", out)
        self.assertIn("rustfmt --check --edition 2021 b/src/lib.rs", out)

    def test_condense_keeps_errors(self):
        text = "\n".join(["noise %d" % i for i in range(200)] + ["error[E0308]: mismatched types", "  --> src/a.rs:3:5"] + ["tail %d" % i for i in range(3)])
        out = E.condense(text)
        self.assertTrue(any("E0308" in l for l in out))
        self.assertLessEqual(len(out), 40)


class GitBinTest(unittest.TestCase):
    def test_broken_git_on_path_is_skipped(self):
        # regression: macOS /usr/bin/git is an xcrun stub that fails in sandboxes
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / "git"
            fake.write_text("#!/bin/sh\nexit 72\n")
            fake.chmod(0o755)
            code = "import sys; sys.path.insert(0, %r); import crewlib; print(crewlib.git_bin())" % str(PLUGIN / "lib")
            out = subprocess.run([sys.executable, "-I", "-c", code], env={"PATH": d},
                                 capture_output=True, text=True).stdout.strip()
            self.assertNotEqual(out, str(fake))


if __name__ == "__main__":
    unittest.main()
