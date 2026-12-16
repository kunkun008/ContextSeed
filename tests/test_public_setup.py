"""Public-template setup and sync checks using only temporary Git repositories."""
import json
import os
import subprocess
import sys
import unittest

from tmtestlib import REPO, TempRepo


class PublicSetupTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self, extra=("模板", ".gitignore"), git_mode="every")
        self.repo.env.pop("TM_SYNC", None)
        self.public = self.repo.base / "template.git"
        self.private = self.repo.base / "private.git"
        self.git("init", "-q", "-b", "main")
        (self.repo.root / ".export-public").write_text("synthetic export marker\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-qm", "synthetic template")
        self.base_tip = self.git("rev-parse", "HEAD")
        for remote in (self.public, self.private):
            subprocess.run(["git", "clone", "-q", "--bare", str(self.repo.root), str(remote)], check=True)
        # Use a real clone to exercise the inherited origin and tracked upstream.
        self.repo.root = self.repo.base / "checkout"
        subprocess.run(["git", "clone", "-q", str(self.public), str(self.repo.root)], check=True)
        self.repo.env["TM_ROOT"] = str(self.repo.root)

    def git(self, *args, root=None, check=True):
        result = subprocess.run(["git", "-C", str(root or self.repo.root),
                                 "-c", "user.name=Sample", "-c", "user.email=sample@example.invalid",
                                 *args], text=True, encoding="utf-8", errors="replace", capture_output=True, check=check)
        return result.stdout.strip()

    def new(self, slug, code=0):
        return self.repo.run("new", "--domain", "misc", "--slug", slug,
                             "--title", "合成任务", "--owner", "演练助手", code=code)

    def assert_public_unchanged(self):
        self.assertEqual(self.git("rev-parse", "main", root=self.public), self.base_tip)

    def test_public_clone_default_is_local_and_private_remote_is_explicit(self):
        premature = self.new("no-setup", code=4)
        self.assertIn("公开模板副本须先用 setup", premature.stderr)
        self.assert_public_unchanged()
        same_source = self.repo.run("setup", "--remote", self.public.as_uri(), "--yes", code=1)
        self.assertIn("公开模板源不能作为任务远端", same_source.stderr)
        result = self.repo.run("setup", "--lang", "en", "--yes")
        self.assertIn("local commits only", result.stdout)
        self.assertEqual(self.git("remote"), "")
        self.new("local")
        self.repo.run("setup", "--remote", str(self.private), "--yes")
        self.assertEqual(self.git("remote", "get-url", "--push", "origin"), str(self.private))
        self.new("private")
        self.assertEqual(self.git("rev-parse", "main", root=self.private), self.git("rev-parse", "HEAD"))
        self.assert_public_unchanged()
        before = (self.repo.root / ".tm-local.json").read_bytes()
        self.repo.run("setup", "--yes")
        self.assertEqual((self.repo.root / ".tm-local.json").read_bytes(), before)

    def test_setup_accepts_private_path_with_spaces_and_rejects_file_uri_alias(self):
        private = self.repo.base / "private repository.git"
        subprocess.run(["git", "clone", "-q", "--bare", str(self.private), str(private)], check=True)
        self.repo.run("setup", "--remote", self.public.as_uri(), code=1)
        self.repo.run("setup", "--remote", str(private))
        self.new("sync-spaces")
        self.assertEqual(self.git("rev-parse", "main", root=private), self.git("rev-parse", "HEAD"))
        self.git("config", "remote.origin.pushurl", private.as_uri())
        self.new("sync-equivalent-push-url")
        self.assertEqual(self.git("rev-parse", "main", root=private), self.git("rev-parse", "HEAD"))
        self.assert_public_unchanged()

    def test_windows_file_uri_cannot_rebind_public_template(self):
        # Mock only the origin's address through regular Git config; no network access.
        self.git("config", "remote.origin.url", r"C:\Sample Folder\Public Template.git")
        alias = "file:///c:/sample%20folder/Public%20Template.git"
        result = self.repo.run("setup", "--remote", alias, code=1)
        self.assertIn("公开模板源不能作为任务远端", result.stderr)
        self.assertTrue((self.repo.root / ".export-public").is_file())
        for suffix in ("?option=value", "#anchor"):
            result = self.repo.run("setup", "--remote", alias + suffix, code=1)
            self.assertIn("凭据或查询参数", result.stderr)

    def test_drifted_push_url_cannot_receive_writes(self):
        self.git("config", "remote.origin.pushurl", str(self.public))
        self.repo.run("setup", "--remote", str(self.private), "--yes")
        self.git("config", "remote.origin.pushurl", str(self.public))
        self.new("push-drift", code=4)
        self.assert_public_unchanged()
        self.repo.run("setup", "--yes")
        self.new("push-recovered")
        self.assertEqual(self.git("rev-parse", "main", root=self.private), self.git("rev-parse", "HEAD"))
        self.assert_public_unchanged()

    def test_detaches_only_marker_and_second_clone_syncs(self):
        staged = self.repo.root / "sample-staged.txt"
        staged.write_text("synthetic staged file", encoding="utf-8")
        self.git("add", "--", staged.name)
        staged.write_text("additional unstaged change", encoding="utf-8")
        self.repo.run("setup", "--remote", str(self.private))
        self.assertFalse((self.repo.root / ".export-public").exists())
        self.assertEqual(self.git("diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD"), ".export-public")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), staged.name)
        self.assertEqual(self.git("show", f":{staged.name}"), "synthetic staged file")
        self.assertEqual(staged.read_text(), "additional unstaged change")
        # Restore a clean worktree for sync without changing the tested setup commit.
        self.git("reset", "-q", "--", staged.name)
        staged.unlink()
        self.new("dual-machine")
        tid = self.repo.run("find", "dual-machine").stdout.split()[0]
        self.assert_public_unchanged()

        second = self.repo.base / "second-machine"
        subprocess.run(["git", "clone", "-q", str(self.private), str(second)], check=True)
        self.repo.root = second
        self.repo.env["TM_ROOT"] = str(second)
        self.assertFalse((second / ".export-public").exists())
        self.assertFalse((second / ".tm-local.json").exists())
        self.repo.run("write", tid, "next", "--as", "演练助手", "Review changes")
        self.repo.run("sync")
        self.repo.run("setup", stdin="")
        self.assertEqual(self.git("rev-parse", "HEAD", root=self.private), self.git("rev-parse", "HEAD"))

    def test_setup_failures_keep_marker_and_original_source(self):
        self.git("config", f"url.{self.public.as_uri()}.pushInsteadOf", str(self.private))
        r = self.repo.run("setup", "--remote", str(self.private), code=1)
        self.assertIn("实际抓取或推送地址", r.stderr)
        marker = self.repo.root / ".export-public"
        self.assertTrue(marker.is_file())
        self.assertEqual(self.git("rev-parse", "HEAD"), self.base_tip)
        self.git("config", "--unset", f"url.{self.public.as_uri()}.pushInsteadOf")

        config = self.repo.root / ".tm-local.json"
        config.mkdir()
        self.repo.run("setup", "--remote", str(self.private), code=1)
        self.assertTrue(marker.is_file())
        config.rmdir()
        self.repo.run("setup", "--remote", str(self.public), code=1)
        self.repo.run("setup", "--remote", str(self.private))
        self.assertFalse(marker.exists())
        self.new("recovered")
        self.assert_public_unchanged()

    @unittest.skipUnless(hasattr(os, "openpty"), "此平台无 POSIX 伪终端")
    def test_parameterized_setup_never_reads_terminal(self):
        master, slave = os.openpty()
        try:
            with subprocess.Popen([sys.executable, str(REPO / "tools/tm.py"), "setup", "--lang", "en",
                                   "--mode", "bot", "--no-remote"], stdin=slave, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=self.repo.env, text=True, encoding="utf-8", errors="replace") as proc:
                try:
                    stdout, stderr = proc.communicate(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.communicate()
                    self.fail("setup blocked on terminal input")
                self.assertEqual(proc.returncode, 0, stdout + stderr)
                self.assertIn("local commits only", stdout)
        finally:
            os.close(master)
            os.close(slave)

    @unittest.skipUnless(hasattr(os, "openpty"), "此平台无 POSIX 伪终端")
    def test_interactive_first_setup_and_accepting_saved_defaults(self):
        def interactive(lines):
            master, slave = os.openpty()
            try:
                proc = subprocess.Popen([sys.executable, str(REPO / "tools/tm.py"), "setup"],
                                        stdin=slave, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        cwd=self.repo.root, env=self.repo.env, text=True, encoding="utf-8", errors="replace")
                os.write(master, ("\n".join(lines) + "\n").encode())
                stdout, stderr = proc.communicate(timeout=8)
                self.assertEqual(proc.returncode, 0, stdout + stderr)
                return stdout
            finally:
                os.close(master)
                os.close(slave)

        first = interactive(["zh", "solo", "练习员", str(self.repo.base), ""])
        self.assertIn("未配远端", first)
        config = self.repo.root / ".tm-local.json"
        contents = config.read_bytes()
        values = json.loads(contents)
        self.assertEqual((values["lang"], values["mode"], values["name"]), ("zh", "solo", "练习员"))
        self.assertEqual(self.git("remote"), "")
        self.assertIn("名字 练习员", interactive(["", "", "", "", ""]))
        self.assertEqual(config.read_bytes(), contents)
        self.assert_public_unchanged()


if __name__ == "__main__":
    unittest.main()
