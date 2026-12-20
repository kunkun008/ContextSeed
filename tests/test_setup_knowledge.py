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
                              env=self.env, cwd=self.root, capture_output=True, encoding="utf-8")

    def mode(self):
        return json.loads((self.root / ".tm-local.json").read_text(encoding="utf-8"))["knowledge"]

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
        self.assertEqual(self.mode(), "off")
        self.assertFalse((self.root / "knowledge").exists())
        self.assertIn("已按默认关闭", r.stdout)
        again = self.run_tool("setup.py", "--yes")
        self.assertNotIn("已按默认关闭", again.stdout)

    def test_explicit_choice_survives_rerun(self):
        for mode in ("cards", "extended", "off"):
            self.assertEqual(self.run_tool("setup.py", "--yes", "--knowledge", mode).returncode, 0)
            self.assertNotIn("已按默认关闭", self.run_tool("setup.py", "--yes").stdout)
            self.assertEqual(self.mode(), mode)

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
        for answer, mode in (("", "off"), ("1", "off"), ("9\n2", "cards"), ("3", "extended")):
            with self.subTest(answer=answer):
                (self.root / ".tm-local.json").unlink(missing_ok=True)
                r = self.interactive(f"\n\n{answer}\n\n")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(self.mode(), mode)
                for text in ("关闭（默认）", "从任务整理", "任务加指定资料", "不会删除"):
                    self.assertIn(text, r.stdout)
        r = self.interactive("\n\n\n")
        self.assertNotIn("任务加指定资料", r.stdout)

    def test_manual_and_prompt_agree(self):
        manual = (BASE / "SETUP.md").read_text(encoding="utf-8").replace("**", "")
        prompt = (BASE / "tools/kb_locale.py").read_text(encoding="utf-8").split('"setup_knowledge": """')[1].split('"""')[0]
        for line in prompt.splitlines():
            if line.strip().startswith(("1.", "2.", "3.")):
                self.assertIn(line.strip().replace("AI 只从", "我只从"), manual)


if __name__ == "__main__":
    unittest.main()
