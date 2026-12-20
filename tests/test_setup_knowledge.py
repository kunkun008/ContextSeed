import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import pty
except ImportError:
    pty = None

BASE = Path(__file__).resolve().parent.parent


class SetupKnowledgeChoice(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copy(BASE / "AGENTS.md", self.root / "AGENTS.md")
        (self.root / "tasks").mkdir()
        self.env = dict(os.environ, TM_ROOT=str(self.root), TM_NO_GIT="1", PYTHONUTF8="1")
        self.env.pop("TM_ACTOR", None)

    def run_tool(self, script, *args):
        return subprocess.run([sys.executable, str(BASE / "tools" / script), *args],
                              env=self.env, cwd=self.root, stdin=subprocess.DEVNULL,
                              capture_output=True, encoding="utf-8", timeout=30)

    def config(self):
        return json.loads((self.root / ".tm-local.json").read_bytes())

    def interactive(self, answers):
        master, slave = pty.openpty()
        try:
            os.write(master, answers.encode())
            return subprocess.run([sys.executable, str(BASE / "tools/setup.py")],
                                  env=self.env, cwd=self.root, stdin=slave, capture_output=True,
                                  encoding="utf-8", timeout=30)
        finally:
            os.close(master)
            os.close(slave)

    def test_unspecified_is_off_and_says_so(self):
        r = self.run_tool("setup.py", "--yes")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.config()["knowledge"], "off")
        self.assertFalse((self.root / "knowledge").exists())
        self.assertIn("已按默认关闭", r.stdout)
        self.assertIn("确认长期知识库与原文层两项选择", r.stdout)
        again = self.run_tool("setup.py", "--yes")
        self.assertNotIn("确认长期知识库与原文层两项选择", again.stdout)

    def test_explicit_choice_survives_rerun(self):
        for mode in ("cards", "extended", "off"):
            self.assertEqual(self.run_tool("setup.py", "--yes", "--knowledge", mode).returncode, 0)
            self.assertNotIn("已按默认关闭", self.run_tool("setup.py", "--yes").stdout)
            self.assertEqual(self.config()["knowledge"], mode)

    def test_turning_off_keeps_notes_and_blocks_use(self):
        self.run_tool("setup.py", "--yes", "--knowledge", "cards")
        note = self.root / "knowledge/mine.md"
        note.write_text("keep", encoding="utf-8")
        self.run_tool("setup.py", "--yes", "--knowledge", "off")
        self.assertEqual(note.read_text(encoding="utf-8"), "keep")
        r = self.run_tool("context.py", "collect")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("取得同意", r.stdout + r.stderr)

    def test_late_enable_can_collect_earlier_cards(self):
        self.run_tool("setup.py", "--yes")
        r = self.run_tool("tm.py", "new", "--domain", "demo", "--slug", "early", "--title", "Early card",
                          "--as", "demo", "--owner", "demo", "--next", "check")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.run_tool("setup.py", "--yes", "--knowledge", "cards")
        r = self.run_tool("context.py", "collect")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("新增候选 0", r.stdout)

    @unittest.skipUnless(pty, "needs a POSIX terminal")
    def test_interactive_choices(self):
        choices = (("", "", "off", "off"), ("1", "n", "off", "off"),
                   ("9\n2", "maybe\ny", "cards", "on"), ("1", "2", "off", "on"),
                   ("3", None, "extended", "on"))
        for knowledge_answer, raw_answer, knowledge, raw in choices:
            with self.subTest(knowledge_answer=knowledge_answer, raw_answer=raw_answer):
                (self.root / ".tm-local.json").unlink(missing_ok=True)
                raw_input = f"{raw_answer}\n" if raw_answer is not None else ""
                r = self.interactive(f"\n\n{knowledge_answer}\n{raw_input}\n")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.config()["knowledge"], knowledge)
                self.assertEqual(self.config()["raw"], raw)
                for text in ("关闭（默认）", "从任务整理", "任务加指定资料", "不会删除"):
                    self.assertIn(text, r.stdout)
                if raw_answer is not None:
                    self.assertIn("adapters/README.md 的 9 字段统一 JSONL", r.stdout)
                    self.assertLess(r.stdout.index("请选择 1、2 或 3"), r.stdout.index("原文层 ["))
                else:
                    self.assertNotIn("原文层 [", r.stdout)
        r = self.interactive("\n\n\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("任务加指定资料", r.stdout)
        self.assertNotIn("原文层 [", r.stdout)

    def test_noninteractive_setup_requires_confirmation_before_writing(self):
        demo = Path("tasks/demo/active/demo-20261210-quick-check.md")
        (self.root / demo).parent.mkdir(parents=True)
        has_builtin = (BASE / demo).is_file()
        if has_builtin:
            shutil.copyfile(BASE / demo, self.root / demo)
        else:
            (self.root / demo).write_text("---\nid: demo-20261210-quick-check\ntitle: Demo\n---\n", encoding="utf-8")
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        for options in ((), ("--lang", "简体中文", "--clean-demo"),
                        ("--knowledge", "off", "--raw", "on")):
            with self.subTest(options=options):
                r = self.run_tool("setup.py", *options)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                for phrase in ("非交互终端", "确认长期知识库与原文层", "可按需自定义",
                               "--yes、--knowledge 和 --raw"):
                    self.assertIn(phrase, r.stderr)
                self.assertEqual({p.relative_to(self.root): p.read_bytes()
                                  for p in self.root.rglob("*") if p.is_file()}, before)
                self.assertFalse((self.root / "raw").exists())
        self.assertFalse((self.root / ".tm-local.json").exists())

        cleanup = self.run_tool("setup.py", "--clean-demo")
        self.assertEqual(cleanup.returncode, 0, cleanup.stderr)
        if has_builtin:
            self.assertFalse((self.root / demo).exists())
        else:
            self.assertTrue((self.root / demo).exists())
        self.assertFalse((self.root / ".tm-local.json").exists())

    def test_noninteractive_guard_and_partial_yes_reminder_in_english(self):
        r = self.run_tool("setup.py", "--lang", "English")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("long-term knowledge base and raw archive", r.stderr)
        r = self.run_tool("setup.py", "--yes", "--lang", "English", "--knowledge", "off")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("omitted at least one core option", r.stdout)
        self.assertIn("confirm both the long-term knowledge base and raw archive", r.stdout)

    def test_manual_and_prompt_agree(self):
        manual = (BASE / "SETUP.md").read_text(encoding="utf-8").replace("**", "")
        prompt = (BASE / "tools/kb_locale.py").read_text(encoding="utf-8").split('"setup_knowledge": """')[1].split('"""')[0]
        for line in prompt.splitlines():
            if line.strip().startswith(("1.", "2.", "3.")):
                self.assertIn("> " + line.strip(), manual.splitlines())


    def test_first_setup_and_unsupported_client_manual_contract(self):
        manual = (BASE / "SETUP.md").read_text(encoding="utf-8")
        for phrase in ("首次安装前先问用户（硬规则）", "必须停下来", "等用户回复后再运行",
                       "长期知识库和原文层", "首轮没有提到某项，必须先问",
                       "协作方式（单人/多对话/固定岗位）、语言、私有 Git 同步、Obsidian 图谱、整理频率和禁记词",
                       "9 字段统一 JSONL 协议，自行核实", "只读导出和转换方案",
                       "adapters/export_openmausbot.py", "--dry-run", "<private>",
                       "用户确认方案和导出范围后，才写入", "`agent-work` 或 `ContextSeed`"):
            self.assertIn(phrase, manual)


if __name__ == "__main__":
    unittest.main()
