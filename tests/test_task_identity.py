import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


REPO = Path(__file__).resolve().parents[1]


class TaskIdentityTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(REPO / "模板", self.root / "模板")
        self.env = dict(os.environ, TM_ROOT=str(self.root), TM_GIT_MODE="off",
                        TM_AUTOSYNC="0")

    def tm(self, *args, exit_code=0):
        result = subprocess.run([sys.executable, REPO / "tools/tm.py", *args],
                                env=self.env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(result.returncode, exit_code, result.stderr + result.stdout)
        return result.stdout.strip()

    def new(self, slug, *extra):
        return Path(self.tm("new", "--domain", "misc", "--slug", slug,
                            "--title", "测试中文标题", "--owner", "甲",
                            "--start", "20261126", *extra))


    def test_legacy_and_colliding_titles(self):
        legacy = self.new("legacy", "--legacy-path")
        self.assertEqual(legacy.name, "misc-20261126-legacy.md")
        self.assertIn(legacy.name, self.tm("find", legacy.name))
        one = self.new("one")
        two = self.new("two")
        self.assertNotEqual(one.name, two.name)
        self.assertIn("misc-20261126-one", self.tm("find", one.name))
        self.assertIn("misc-20261126-two", self.tm("find", two.name))


    def test_light_archive_and_standard_upgrade(self):
        task = self.new("light", "--type", "light", "--goal", "验证导出")
        tid = "misc-20261126-light"
        check = self.tm("check", "--task", tid, "--strict", exit_code=1)
        self.assertIn("验收结论", check)
        self.tm("archive", tid, "--as", "甲", "--result", "done", exit_code=1)
        result = subprocess.run([sys.executable, REPO / "tools/tm.py", "write", tid, "结论",
                                 "--as", "甲"],
                                input="导出已逐项验证", env=self.env, text=True, encoding="utf-8", errors="replace",
                                capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.tm("check", "--task", tid, "--strict")
        self.tm("archive", tid, "--as", "甲", "--result", "done")
        self.assertFalse(task.exists())

        task = self.new("upgrade", "--type", "light", "--goal", "保留原目标")
        tid = "misc-20261126-upgrade"
        self.tm("upgrade", tid, "--as", "甲")
        content = task.read_text(encoding="utf-8")
        self.assertIn("record_type: standard", content)
        self.assertIn("保留原目标", content)
        self.assertIn(f"id: {tid}", content)
        self.assertIn("产物引用", content)
        self.tm("archive", tid, "--as", "甲", "--result", "done", exit_code=1)

    def test_structured_log_and_scope_gate(self):
        task = self.new("log")
        tid = "misc-20261126-log"
        self.tm("new", "--domain", "misc", "--slug", "daily", "--title",
                "11月26日工作", "--owner", "甲", exit_code=1)
        self.tm("write", tid, "进展记录", "--as", "甲", "缺依据", exit_code=1)
        self.tm("write", tid, "进展记录", "--as", "甲", "另外处理 net-20261126-other", exit_code=1)
        for text in ("已记录第一步", "已记录第二步"):
            self.tm("write", tid, "进展记录", "--as", "甲", "--evidence", "日志相对路径",
                    "--verification", "待验证", text)
        content = task.read_text(encoding="utf-8")
        self.assertEqual(content.count("#### "), 1)
        self.assertEqual(content.count("- 日志 JSON "), 2)
        task.write_text(content.replace('"verification": "待验证"', '"verification": "不存在"'),
                        encoding="utf-8")
        self.assertIn("验证状态无效", self.tm("check", "--task", tid, "--strict", exit_code=1))



