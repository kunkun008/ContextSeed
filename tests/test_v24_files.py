"""Where documents and finished files go, how old ones are archived, and how an outdated entry block is noticed."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from devices import DeviceTest  # noqa: E402
from test_v22_setup_and_raw import BASE, WorkspaceTest  # noqa: E402

CORE = ("--knowledge", "off", "--raw", "off", "--entry-scope", "global")
OK = ("--run", "--authorized", "本人同意归档")


class Placement(WorkspaceTest):
    def entry(self, *args):
        return self.run_cli("setup.py", "--print-entry", *args).stdout

    def start(self):
        return self.run_cli("tm.py", "start").stdout

    def test_together_tells_every_assistant_where_files_go(self):
        self.assertIn("bots/<助手>/", self.setup_cli(*CORE, "--files", "together").stdout)
        self.assertIn(f"{self.root.as_posix()}/bots/甲/", self.entry("--actor", "甲"))
        self.assertIn("/bots/<YOUR_NAME>/", self.entry("--lang", "English"))
        self.assertIn("/bots/<你的署名>/", self.entry("--actor", "../甲"))
        self.assertIn("成品放 bots/", self.start())

    def test_free_adds_no_rule_about_places(self):
        self.setup_cli(*CORE, "--files", "free")
        self.assertNotIn("/bots/", self.entry("--actor", "甲"))
        self.assertNotIn("成品放 bots/", self.start())

    def test_the_block_and_the_start_text_show_the_same_version(self):
        self.setup_cli(*CORE, "--files", "free")
        first = json.loads(self.run_cli("setup.py", "--show").stdout)["entry_version"]
        for text in (self.entry(), self.entry("--lang", "English"), self.start(), self.run_cli("setup.py", "--verify").stdout):
            self.assertIn(first, text)
        soul = self.write("bot/RULES.md", "")
        self.run_cli("setup.py", "--attach-entry", str(soul))
        self.assertIn("重新打印并整段替换", self.setup_cli("--files", "together").stdout)
        self.assertNotIn(first, self.entry() + self.start())
        self.assertIn("指针已过期", self.run_cli("setup.py", "--verify", code=1).stdout)
        self.assertNotIn("重新打印", self.setup_cli("--files", "together").stdout)

    def test_an_older_library_is_told_but_not_blocked(self):
        self.setup_cli(*CORE, "--files", "free")
        cfg = json.loads((self.root / ".tm-local.json").read_bytes())
        del cfg["files"]
        self.write(".tm-local.json", json.dumps(cfg))
        self.assertIn("还没选文档和成品", self.run_cli("setup.py", "--verify").stdout)

    def test_archive_folder_must_exist_outside_the_library(self):
        self.setup_cli(*CORE, "--files", "free")
        for bad in ("相对目录", str(self.root / "没有"), str(self.root), str(self.root.parent)):
            self.run_cli("setup.py", "--yes", "--archive-dir", bad, code=2)
        self.assertIsNone(json.loads(self.run_cli("setup.py", "--show").stdout)["archive_dir"])

    def test_clean_demo_removes_the_example_files_only_when_untouched(self):
        names = ("docs/demo-20261210-backup-audit/plan.md", "bots/demo/restore-checklist.md")
        for touched in (False, True):
            with self.subTest(touched=touched):
                shutil.copytree(BASE / "tasks", self.root / "tasks", dirs_exist_ok=True)
                for name in names:
                    self.write(name, (BASE / name).read_text(encoding="utf-8"))
                if touched:
                    self.write(names[1], "我改过\n")
                self.run_cli("setup.py", "--clean-demo")
                self.assertFalse(list((self.root / "tasks").rglob("demo-2026*.md")))
                self.assertFalse((self.root / names[0]).parent.exists())
                self.assertEqual((self.root / names[1]).exists(), touched)


class Archive(DeviceTest):
    def setUp(self):
        super().setUp()
        self.env["TM_DEVICE"] = "书房电脑"
        self.disk = self.top / "大盘"
        self.disk.mkdir()
        self.tool(self.a, "setup.py", "--yes", *CORE, "--files", "together", "--archive-dir", str(self.disk))

    def finished(self, slug="film", folder="bots/甲/短片", old=True, close=True):
        tid = self.new(slug)
        (self.a / folder / "素材").mkdir(parents=True)
        (self.a / folder / "成片.mp4").write_bytes(b"\0\xff" * 700)
        (self.a / folder / "素材/空.bin").write_bytes(b"")
        self.tm(self.a, "out", tid, folder, "--note", "短片")
        if close:
            self.tm(self.a, "close", tid, "--done", "--summary", "做完了", "--expect-version", self.version(self.a, tid))
        if old:
            self.age(tid, folder)
        return tid

    def age(self, tid, folder):
        for path in [*(self.a / "tasks").rglob(tid + ".md")]:
            text = path.read_text(encoding="utf-8")
            line = next(x for x in text.splitlines() if x.startswith("updated: "))
            path.write_text(text.replace(line, "updated: 2026-01-02 10:00 甲"), encoding="utf-8")
        for path in (self.a / folder).rglob("*"):
            os.utime(path, (1.76e9, 1.76e9))

    def moved(self, name):
        return next(self.disk.glob("*/" + name), None)

    def test_listing_changes_nothing(self):
        self.finished()
        text = self.tm(self.a, "archive-files")
        self.assertIn("可以归档 1 项", text)
        self.assertIn("bots/甲/短片", text)
        self.assertIn("没登记到任务卡上的文件不在这份清单里", text)
        self.assertTrue((self.a / "bots/甲/短片/成片.mp4").is_file())
        self.assertFalse(list(self.disk.iterdir()))

    def test_run_moves_checks_and_updates_the_card(self):
        tid = self.finished()
        self.tm(self.a, "archive-files", "--run", code=2)
        self.assertTrue((self.a / "bots/甲/短片").is_dir())
        self.assertIn("完成 1 项", self.tm(self.a, "archive-files", *OK))
        self.assertFalse((self.a / "bots/甲/短片").exists())
        new = self.moved("bots/甲/短片")
        self.assertEqual((new / "成片.mp4").read_bytes(), b"\0\xff" * 700)
        self.assertTrue((new / "素材/空.bin").is_file())
        self.assertEqual(len(next(self.disk.glob("*/SHA256SUMS")).read_text(encoding="utf-8").splitlines()), 2)
        brief = self.tm(self.a, "brief", tid, "--full")
        self.assertIn(f"{new.as_posix()}｜短片｜仅在 书房电脑", brief)
        self.assertIn("授权：本人同意归档", brief)
        self.assertNotIn("本机没有这份文件", brief)
        self.assertEqual(self.git(self.a, "status", "--porcelain", "tasks").strip(), "")
        self.assertIn("可以归档 0 项", self.tm(self.a, "archive-files"))

    def test_what_is_still_needed_stays(self):
        self.finished("open", "bots/甲/没做完", close=False)
        self.finished("recent", "bots/甲/刚做完", old=False)
        self.finished("used", "bots/甲/别处在用")
        self.tm(self.a, "write", "net-20261220-open", "log", "参考 bots/甲/别处在用/成片.mp4")
        synced = self.finished("mixed", "bots/甲/带文字")
        self.put(self.a, "bots/甲/带文字/说明.md", "说明\n")
        self.tm(self.a, "out", synced, "bots/甲/带文字/说明.md")
        self.age(synced, "bots/甲/带文字")
        linked = self.finished("linked", "bots/甲/有链接")
        (self.a / "bots/甲/有链接/外面").symlink_to(self.top)
        text = self.tm(self.a, "archive-files", *OK)
        self.assertIn("完成 0 项", text)
        self.assertFalse(list(self.disk.iterdir()))
        listing = self.tm(self.a, "archive-files")
        for reason in ("结案不到 30 天", "没做完的任务还在用", "里面有随库同步的文件", "里面有链接"):
            self.assertIn(reason, listing)
        self.tm(self.a, "archive-files", "bots/甲/没做完", code=2)
        self.assertIn("完成 1 项", self.tm(self.a, "archive-files", "bots/甲/刚做完", *OK))
        self.assertTrue(linked)

    @unittest.skipUnless(hasattr(os, "geteuid") and os.geteuid(), "root can delete anything")
    def test_originals_that_cannot_be_deleted_are_never_copied(self):
        tid = self.finished()
        for locked in ("bots/甲", "bots/甲/短片/素材"):
            with self.subTest(locked=locked):
                (self.a / locked).chmod(0o555)
                try:
                    self.assertIn("没有权限删原件", self.tm(self.a, "archive-files"))
                    text = self.tm(self.a, "archive-files", "bots/甲/短片", *OK)
                finally:
                    (self.a / locked).chmod(0o755)
                self.assertIn("没有权限删原件", text)
                self.assertIn("完成 0 项", text)
                self.assertFalse(list(self.disk.iterdir()))
                self.assertNotIn("原件已删", self.tm(self.a, "brief", tid, "--full"))
        self.assertIn("完成 1 项", self.tm(self.a, "archive-files", *OK))
        self.assertIn("原件已删）", self.tm(self.a, "brief", tid, "--full"))

    def test_a_delete_that_fails_midway_is_not_recorded_as_done(self):
        tid = self.finished()
        code = ("import shutil, sys\n"
                f"sys.path.insert(0, {str(BASE / 'tools')!r})\n"
                "import tm\n"
                "def refuse(path, *a, **k):\n    raise PermissionError(path)\n"
                "shutil.rmtree = refuse\n"
                f"sys.argv = ['tm.py', 'archive-files', *{list(OK)!r}]\n"
                "tm.main()\n")
        result = subprocess.run([sys.executable, "-c", code], cwd=self.a, env={**self.env, "TM_ROOT": str(self.a)},
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 3, result.stderr)
        self.assertIn("没删干净", result.stderr)
        brief = self.tm(self.a, "brief", tid, "--full")
        self.assertIn("原件没删干净", brief)
        self.assertNotIn("原件已删", brief)
        self.assertIn(self.moved("bots/甲/短片").as_posix(), brief)
        self.assertEqual(self.git(self.a, "status", "--porcelain", "tasks").strip(), "")

    def test_a_different_copy_in_the_archive_stops_before_deleting(self):
        self.finished()
        self.tm(self.a, "archive-files", *OK)
        month = next(self.disk.iterdir())
        self.finished("again")
        self.assertTrue((month / "bots/甲/短片").is_dir())
        (month / "bots/甲/短片/成片.mp4").write_bytes(b"x")
        self.tm(self.a, "archive-files", *OK, code=3)
        self.assertEqual((self.a / "bots/甲/短片/成片.mp4").read_bytes(), b"\0\xff" * 700)

    def test_a_missing_disk_is_not_replaced_by_a_new_folder(self):
        self.finished()
        self.disk.rmdir()
        self.assertIn("硬盘", self.tm(self.a, "archive-files", *OK, code=3))
        self.assertFalse(self.disk.exists())
        self.assertTrue((self.a / "bots/甲/短片").is_dir())

    def test_a_single_file_and_a_shared_folder_update_every_card(self):
        one, two = self.finished("one"), self.new("two")
        self.tm(self.a, "out", two, "bots/甲/短片/成片.mp4", "--private")
        self.tm(self.a, "close", two, "--done", "--summary", "做完了", "--expect-version", self.version(self.a, two))
        self.age(two, "bots/甲/短片")
        single = self.new("single")
        (self.a / "bots/甲/图.png").write_bytes(b"\x89PNG\xff")
        self.tm(self.a, "out", single, "bots/甲/图.png")
        self.tm(self.a, "close", single, "--done", "--summary", "做完了", "--expect-version", self.version(self.a, single))
        self.assertIn("完成 2 项", self.tm(self.a, "archive-files", "bots/甲/图.png", "bots/甲/短片", *OK))
        for tid, name in ((one, "短片｜短片"), (two, "短片/成片.mp4"), (single, "图.png")):
            brief = self.tm(self.a, "brief", tid)
            self.assertIn(self.disk.as_posix(), brief)
            self.assertIn(name, brief)
        self.assertIn("私密，仅在 书房电脑", self.tm(self.a, "brief", two))


if __name__ == "__main__":
    unittest.main()
