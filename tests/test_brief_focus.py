"""Verify focused brief output using isolated task repositories."""
from pathlib import Path
import unittest

from tmtestlib import TempRepo


class BriefFocusTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self)
        self.tid, self.path = self.repo.new("focused-brief")

    def brief(self):
        return self.repo.run("brief", self.tid).stdout

    def required(self, text):
        self.repo.run("write", self.tid, "接手必读", "--as", "甲", stdin=text)

    def decision(self, text):
        self.repo.run("write", self.tid, "用户决定", "--as", "甲", "--reason", "合成消息", text)
        return next(line for line in self.path.read_text(encoding="utf-8").splitlines()
                    if f"｜{text}｜" in line)





    def test_single_required_decision_prints_original_with_line_number(self):
        decision = self.decision("先保留样例")
        self.required("1. 本文件「当前状态」与「用户决定」。")
        self.repo.run("write", self.tid, "进展记录", "--as", "甲", "--evidence", "合成消息", "历史样例")
        number = self.path.read_text(encoding="utf-8").splitlines().index(decision) + 1
        path = self.path.relative_to(self.repo.root).as_posix()
        out = self.brief()
        self.assertIn(f"{path}#L{number}\n{decision}", out)
        self.assertNotIn("历史样例", out)

    def test_multiple_decisions_require_an_exact_reference(self):
        older = self.decision("较早决定")
        current = self.decision("较新决定")
        content = self.path.read_text(encoding="utf-8").replace(older, older.replace(older[2:18], "2026-01-01 00:00", 1))
        self.path.write_text(content, encoding="utf-8")
        self.required("- 本卡「用户决定」")
        out = self.brief()
        self.assertIn("请查「用户决定」原节", out)
        self.assertNotIn("较早决定", out)
        self.assertNotIn("较新决定", out)
        self.required(f"- 本卡「用户决定」（{current[2:18]}）")
        out = self.brief()
        self.assertIn(current, out)
        self.assertNotIn("较早决定", out)
        self.assertNotIn("请查「用户决定」原节", out)

    def test_explicit_decisions_show_stored_quotes_and_sources(self):
        self.repo.run("write", self.tid, "用户决定", "--as", "甲", "--reason", "合成确认",
                      "--client", "工坊", "--session", "样例会话", "--msg-id", "M-7", "预览保持原顺序，仅留下 <!-- 样例记号 -->")
        self.required("- 只读当前状态")
        self.assertNotIn("预览保持原顺序", self.brief())
        queried = self.repo.run("brief", self.tid, "--decisions").stdout
        self.assertIn("预览保持原顺序，仅留下 <!-- 样例记号 -->", queried)
        self.assertIn("出处：客户端 工坊，会话 样例会话，消息 M-7", queried)
        self.assertIn("#L", queried)
        self.assertNotIn("### 接手必读", queried)
        self.repo.run("archive", self.tid, "--as", "甲", "--result", "cancelled")
        archived = self.repo.run("brief", self.tid, "--decisions").stdout
        self.assertIn("archive", Path(archived).parts)
        self.assertIn("预览保持原顺序", archived)

    def test_decisions_query_requires_card_and_reports_no_record(self):
        self.assertIn("未记录用户决定", self.repo.run("brief", self.tid, "--decisions").stdout)
        self.assertIn("用法", self.repo.run("brief", "--decisions", code=1).stderr)
        self.repo.run("brief", self.tid, "--decisions", "--json", code=1)

    def test_optional_decisions_are_not_expanded(self):
        self.decision("按需查看的决定")
        self.required("- 按需：本卡「用户决定」")
        self.assertNotIn("按需查看的决定", self.brief())


if __name__ == "__main__":
    unittest.main()
