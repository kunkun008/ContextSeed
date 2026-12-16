"""任务卡格式 v1：文档与代码一致，check 按 v1 校验（临时目录，不碰真实任务）。"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import tm  # noqa: E402


class SchemaDocTest(unittest.TestCase):
    def test_doc_lists_every_field_and_section(self):
        doc = (REPO / "rules/schema-v1.md").read_text(encoding="utf-8")
        self.assertIn("只允许新增可选字段", doc)
        required = doc.split("## 必填头部字段")[1].split("## 可选头部字段")[0]
        optional = doc.split("## 可选头部字段")[1].split("## 固定节")[0]
        names = lambda part: re.findall(r"^\| `([a-z_]+)` \|", part, re.M)
        self.assertEqual(tuple(names(required)), tm.SCHEMA_V1_REQUIRED)
        self.assertEqual(tuple(names(optional)), tm.SCHEMA_V1_OPTIONAL)
        for _, section in tm.SCHEMA_V1_SECTIONS["standard"]:
            self.assertIn(section, doc)
        for value in tm.SCHEMA_V1_ENUMS["status"]:
            self.assertIn(f"`{value}`", doc)

    def test_template_matches_schema(self):
        head, body = tm.parse((REPO / "模板/活跃任务.md").read_text(encoding="utf-8"))
        self.assertEqual(set(tm.SCHEMA_V1_REQUIRED), set(head))
        have = [(level, name) for _, _, level, name in tm.live_headings(body)]
        self.assertEqual(have, list(tm.SCHEMA_V1_SECTIONS["standard"]))


class SchemaCheckTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(REPO / "模板", self.root / "模板")
        self.env = dict(os.environ, TM_ROOT=str(self.root), TM_GIT_MODE="off", TM_AUTOSYNC="0")

    def tm(self, *args):
        return subprocess.run([sys.executable, str(REPO / "tools/tm.py"), *args],
                              env=self.env, capture_output=True, text=True, encoding="utf-8", errors="replace")

    def new(self, slug, *extra):
        r = self.tm("new", "--domain", "misc", "--slug", slug, "--title", "格式测试",
                    "--owner", "甲", *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        return Path(r.stdout.strip().splitlines()[-1])

    def edit(self, path, old, new):
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_new_cards_pass(self):
        self.new("std")
        self.new("lite", "--type", "light")
        r = self.tm("check")
        self.assertNotIn("格式 v1", r.stdout)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_missing_field_is_error(self):
        p = self.new("nofield")
        self.edit(p, "\nkb: 无\n", "\n")
        r = self.tm("check", "--task", re.search(r"^id: (.+)$", p.read_text(encoding="utf-8"), re.M).group(1))
        self.assertEqual(r.returncode, 1)
        self.assertIn("缺必填字段 kb", r.stdout)

    def test_bad_status_and_missing_section_are_errors(self):
        p = self.new("badstatus")
        self.edit(p, "status: 进行中", "status: 搞定了")
        self.edit(p, "### 接手必读", "### 随便写")
        r = self.tm("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("status=搞定了", r.stdout)
        self.assertIn("缺固定节或顺序不对：### 接手必读", r.stdout)

    def test_unknown_field_only_warns(self):
        p = self.new("extra")
        self.edit(p, "\nkb: 无\n", "\nkb: 无\nfuture_field: x\n")
        tid = re.search(r"^id: (.+)$", p.read_text(encoding="utf-8"), re.M).group(1)
        r = self.tm("check", "--task", tid)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("未登记的头部字段", r.stdout)
        self.assertEqual(self.tm("check", "--task", tid, "--strict").returncode, 1)


if __name__ == "__main__":
    unittest.main()
