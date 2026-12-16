"""Release regressions exercised against disposable workspaces."""
import hashlib
import os
import shutil
import subprocess
import sys
import unittest

from tmtestlib import REPO, TempRepo


class LocalReleaseTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self, extra=("模板", ".gitignore", "agents/COMMON.md"), git_mode="every")

    def complete_state(self, tid, *, owner="甲", next_step="none"):
        self.repo.run("write", tid, "state", "--as", owner, stdin=(
            "- 目标: Verify the sample\n- 现状: Sample verified\n- 待验证假设: none\n- 阻碍: none\n"
            f"- 下一步: {next_step}\n- 关键限制: Sample data only\n- 用户决定: none\n- 产物引用: none\n"))

    def test_no_git_then_bootstrap_only_managed_paths(self):
        nogit = self.repo.base / "no-git"
        nogit.mkdir()
        self.repo.env["PATH"] = str(nogit)
        self.assertIsNone(shutil.which("git", path=self.repo.env["PATH"]))
        marker = self.repo.root / ".export-public"
        marker.touch()
        self.repo.run("setup", "--lang", "en", "--no-remote")
        self.assertFalse(marker.exists())
        self.assertFalse((self.repo.root / ".git").exists())

        tid, path = self.repo.new("local-card", "--type", "light")
        self.assertTrue(path.name.endswith("-misc-local-card.md"))
        self.repo.run("write", tid, "progress", "--as", "甲", "--evidence", "sample output", "Verified sample")
        self.repo.run("status", tid, "--as", "甲", "blocked_by=None")
        self.repo.run("find", "local-card")
        self.assertNotIn("### 接手必读", self.repo.run("brief", tid).stdout)
        self.repo.run("flag", tid, "--as", "乙", "Sample reminder")
        self.repo.run("upgrade", tid, "--as", "甲")
        self.repo.run("claim", tid, "--as", "乙")
        self.repo.run("move", tid, "--as", "乙", "--to", "server", "--reason", "Sample move")
        self.complete_state(tid, owner="乙")
        self.repo.run("write", tid, "handover", "--as", "乙", "- See sample.txt")
        self.repo.run("index")
        self.repo.run("agent-doc", "sample-role")
        self.repo.run("check", "--strict")
        self.repo.run("archive", tid, "--as", "乙", "--result", "done")
        for cmd, code in (("sync", 4), ("commit", 3)):
            result = self.repo.run(cmd, code=code)
            self.assertIn("setup --remote", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

        self.repo.env["PATH"] = os.environ["PATH"]
        private = self.repo.base / "private.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(private)], check=True)
        unrelated = self.repo.root / "personal-draft.txt"
        unrelated.touch()
        self.repo.run("setup", "--remote", str(private))
        files = subprocess.check_output(["git", "-C", str(self.repo.root), "ls-tree", "-r", "--name-only", "HEAD"], text=True, encoding="utf-8", errors="replace")
        self.assertIn("INDEX.md", files)
        self.assertNotIn(".tm-local.json", files)
        self.assertNotIn(unrelated.name, files)
        self.assertTrue(unrelated.exists())
        unrelated.unlink()
        self.repo.run("sync")
        self.assertEqual(subprocess.check_output(["git", "-C", str(private), "rev-parse", "main"]),
                         subprocess.check_output(["git", "-C", str(self.repo.root), "rev-parse", "main"]))

    def test_english_only_changes_new_filenames_and_closes_exact_empty_values(self):
        _, chinese = self.repo.new("before-language")
        self.repo.run("setup", "--lang", "en")
        tid, english = self.repo.new("english-slug", "--type", "light")
        self.assertTrue(chinese.exists())
        self.assertTrue(english.name.endswith("-misc-english-slug.md"))
        self.complete_state(tid, next_step="done, review tomorrow")
        self.repo.run("status", tid, "--as", "甲", "blocked_by=N/A")
        refusal = self.repo.run("archive", tid, "--as", "甲", "--result", "done", code=1)
        self.assertIn("仍有下一步", refusal.stderr)
        self.repo.run("write", tid, "next", "--as", "甲", "none")
        self.repo.run("archive", tid, "--as", "甲", "--result", "done")

    def test_light_upgrade_keeps_progress_and_enables_handoff(self):
        tid, path = self.repo.new("upgrade-card", "--type", "light")
        for section in ("excluded", "decision", "handover"):
            result = self.repo.run("write", tid, section, "--as", "甲", "Sample", code=1)
            self.assertIn("tm.py upgrade", result.stderr)
        for args in (("claim", tid, "--as", "乙"), ("status", tid, "--as", "甲", "status=ready")):
            self.assertIn("tm.py upgrade", self.repo.run(*args, code=1).stderr)
        self.repo.run("write", tid, "progress", "--as", "甲", "--evidence", "sample", "First progress")
        progress = path.read_bytes().split("### 进展记录".encode(), 1)[1]
        self.repo.run("upgrade", tid, "--as", "甲")
        self.assertEqual(path.read_bytes().split("### 进展记录".encode(), 1)[1], progress)
        self.complete_state(tid)
        self.repo.run("write", tid, "handover", "--as", "甲", "See sample.txt")
        self.repo.run("check", "--task", tid, "--strict")
        self.repo.run("claim", tid, "--as", "乙")
        self.assertNotIn("待处理提醒", self.repo.run("brief", tid).stdout)
        self.repo.run("flag", tid, "--as", "甲", "Relevant reminder")
        result = self.repo.run("write", tid, "next", "--as", "乙", "Check sample")
        self.assertIn("Relevant reminder", result.stderr)
        self.assertNotIn("｜接手｜", result.stderr)

    def test_check_recognizes_write_status_and_setup_commits(self):
        tid, _ = self.repo.new("audit-verbs", "--type", "light")
        private = self.repo.base / "private.git"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(private)], check=True)
        self.repo.run("setup", "--remote", str(private))
        self.repo.run("setup", "--no-remote")
        self.repo.run("write", tid, "progress", "--as", "甲", "--evidence", "sample", "Sample result")
        self.repo.run("status", tid, "--as", "甲", "blocked_by=none")
        self.assertNotIn("非 tm.py 提交", self.repo.run("check").stdout)
        self.repo.env.pop("TM_GIT_MODE")
        self.repo.env["TM_GIT"] = "off"
        cmd = ["git", "-C", str(self.repo.root), "rev-parse", "HEAD"]
        head = subprocess.check_output(cmd)
        self.repo.run("write", tid, "next", "--as", "甲", "Local only")
        self.assertEqual(subprocess.check_output(cmd), head)

    def test_role_draft_markers_in_first_five_lines(self):
        for name, mark in (("sample-draft", "草稿"), ("sample-trial", "试用稿")):
            role = self.repo.root / "agents" / name
            role.mkdir(parents=True)
            (role / "AGENT.md").write_text(f"# Role\n\nFirst line\n\n{mark}\n", encoding="utf-8")
        result = self.repo.run("check")
        self.assertIn("agents/sample-draft/AGENT.md 是草稿", result.stdout)
        self.assertIn("agents/sample-trial/AGENT.md 是草稿", result.stdout)

    def test_windows_text_round_trip_without_python_utf8_mode(self):
        self.repo.env["PYTHONUTF8"] = "0"
        self.repo.env.pop("PYTHONIOENCODING", None)
        tid, path = self.repo.new("windows-text", "--type", "light")
        state = ("\ufeff- 目标：核对中文输入\r\n- 现状：样例已验证\r"
                 "- 阻碍：无\r\n- 下一步：无\r\n").encode("utf-8")
        result = subprocess.run([sys.executable, str(REPO / "tools/tm.py"), "write", tid, "state", "--as", "甲"],
                                env=self.repo.env, input=state, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", errors="replace"))
        content = path.read_bytes()
        self.assertNotIn(b"\r", content)
        self.assertNotIn("\ufeff".encode("utf-8"), content)
        path.write_bytes("\ufeff".encode("utf-8") + content.replace(b"\n", b"\r\n"))
        self.assertIn("核对中文输入", self.repo.run("brief", tid).stdout)
        self.repo.run("check", "--task", tid, "--strict")
        self.repo.run("archive", tid, "--as", "甲", "--result", "done")


    def test_yaml_role_with_utf8_bom_and_crlf(self):
        role = self.repo.root / "agents/example"
        role.mkdir()
        (role / "config.yaml").write_bytes("\ufeffbot_name: 示例角色\r\ndomains: [misc]\r\n".encode("utf-8"))
        (role / "AGENT.md").write_bytes("\ufeff# 示例正文\r\n".encode("utf-8"))
        result = self.repo.run("agent-doc", "示例角色")
        self.assertIn("agents/example/AGENT.md", result.stdout)
        self.assertNotIn("\ufeff", result.stdout)

    def test_pipe_closed_is_silent(self):
        self.repo.env["PYTHONUTF8"] = "0"
        self.repo.env.pop("PYTHONIOENCODING", None)
        tid, _ = self.repo.new("closed-pipe")
        read, write = os.pipe()
        os.close(read)
        try:
            result = subprocess.run([sys.executable, str(REPO / "tools/tm.py"), "brief", tid],
                                    env=self.repo.env, stdout=write, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        finally:
            os.close(write)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
