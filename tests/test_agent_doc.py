"""岗位说明回退：agents/<短名>/AGENT.md 缺失时用 agents/COMMON.md，不报错。"""
import shutil
import unittest

from tmtestlib import TempRepo, REPO

PLANNER = REPO / "agents/planner-auditor"


class AgentDocTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self)
        agents = self.repo.root / "agents"
        agents.mkdir()
        shutil.copy2(REPO / "agents/COMMON.md", agents / "COMMON.md")
        if PLANNER.is_dir():                         # 私有仓库才有；公开版只测合成岗位
            shutil.copytree(PLANNER, agents / "planner-auditor")
        (agents / "demo").mkdir()
        (agents / "demo/config.yaml").write_text("bot_name: 示例助手\nagent_id: demo\ndomains:\n  - misc\n", encoding="utf-8")
        (agents / "demo/PROMPT.md").write_text("描述\n", encoding="utf-8")
        (agents / "demo/AGENT.md").write_text("# 示例助手（demo）\n\n只做示例。\n", encoding="utf-8")
        shutil.copytree(REPO / "skills/task-memory", self.repo.root / "skills/task-memory")
        (agents / "nodoc").mkdir()
        (agents / "nodoc/config.yaml").write_text("bot_name: 无说明助手\nagent_id: x\ndomains:\n  - misc\n", encoding="utf-8")
        (agents / "nodoc/PROMPT.md").write_text("描述\n", encoding="utf-8")

    def test_own_doc_by_short_or_bot_name(self):
        for who in ("demo", "示例助手"):
            out = self.repo.run("agent-doc", who).stdout
            self.assertIn("来源：agents/demo/AGENT.md", out)
            self.assertIn("# 示例助手（demo）", out)

    @unittest.skipUnless(PLANNER.is_dir(), "公开版不含 planner-auditor")
    def test_planner_auditor_doc(self):
        for who in ("planner-auditor", "规划与审计"):
            out = self.repo.run("agent-doc", who).stdout
            self.assertIn("来源：agents/planner-auditor/AGENT.md", out)
            self.assertIn("# 规划与审计（planner-auditor）", out)

    def test_fallback_to_common(self):
        for who in ("nodoc", "无说明助手", "从没登记过的bot", ".."):
            out = self.repo.run("agent-doc", who).stdout
            self.assertIn("使用公共说明", out)
            self.assertIn("# 公共岗位说明", out)

    def test_check_does_not_flag_missing_agent_md(self):
        out = self.repo.run("check", code=None).stdout
        self.assertNotIn("nodoc/ 缺", out)

    @unittest.skipUnless(PLANNER.is_dir(), "公开版不含 planner-auditor")
    def test_planner_auditor_config_is_valid(self):
        out = self.repo.run("check", code=None).stdout
        self.assertNotIn("agents/planner-auditor/config.yaml", out)
        self.assertNotIn("agents/planner-auditor/ 缺", out)


if __name__ == "__main__":
    unittest.main()
