from pathlib import Path
import unittest

from tools.rules import graduation, render, soul_diff, TEMPORARY, TRIAL_CHECKS


ROOT = Path(__file__).resolve().parents[1]


class RulesTest(unittest.TestCase):
    def test_generated_outputs_and_managed_preview(self):
        sources = render(ROOT)
        self.assertEqual(len(sources), 3 if (ROOT / "VERSION").is_file() else 4)
        self.assertTrue(all((ROOT / name).read_text(encoding="utf-8") == value
                            for name, value in sources.items()))
        diff = soul_diff("自定义职责\n改设备前须经用户批准\n", "v2")
        self.assertIn("+rules_version: v2", diff)
        self.assertNotIn("-自定义职责", diff)
        self.assertNotIn("-改设备前须经用户批准", diff)
        self.assertIn("agent-doc <bot名>", diff)
        self.assertIn("上下文已有适用正文则沿用", diff)
        self.assertIn("skills/task-memory/SKILL.md", sources["AGENTS.md"])
        self.assertTrue(TEMPORARY.search("## 临时排障\n样例"))
        self.assertFalse(TEMPORARY.search("## 长期职责\n引用任务卡"))

    def test_trial_requires_evidence_and_owner_approval(self):
        record = {"phase": "trial", "evidence": {item: "test.md#sample" for item in TRIAL_CHECKS}}
        self.assertEqual(graduation(record), ["owner_approval"])
        self.assertFalse(graduation({**record, "owner_approval": "decision.md#accepted"}))
