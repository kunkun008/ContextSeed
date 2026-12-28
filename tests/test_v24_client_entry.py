"""Attached pointers a client would never read, leftover examples, and an unwritable library."""
import errno
from pathlib import Path
import sys
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import tm  # noqa: E402
from test_v22_setup_and_raw import WorkspaceTest  # noqa: E402

CORE = ("--knowledge", "off", "--raw", "off", "--entry-scope", "global", "--files", "free")


class ClientEntry(WorkspaceTest):
    def setUp(self):
        super().setUp()
        self.home = self.root / "home"
        (self.home / ".codex").mkdir(parents=True)
        for name in ("CODEX_HOME", "CLAUDE_CONFIG_DIR"):
            self.env.pop(name, None)
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home))
        self.setup_cli(*CORE)
        self.entry = self.home / ".codex" / "AGENTS.md"

    def test_an_override_file_fails_the_check(self):
        self.write("home/.codex/AGENTS.override.md", "只读这一份\n")
        attached = self.run_cli("setup.py", "--attach-entry", str(self.entry))
        self.assertIn("AGENTS.override.md", attached.stdout)
        check = self.run_cli("setup.py", "--verify", code=1)
        self.assertIn("自检未通过", check.stdout)

    def test_an_empty_override_or_one_holding_the_pointer_is_fine(self):
        override = self.write("home/.codex/AGENTS.override.md", "")
        self.run_cli("setup.py", "--attach-entry", str(self.entry))
        self.assertNotIn("override", self.run_cli("setup.py", "--verify").stdout)
        self.run_cli("setup.py", "--attach-entry", str(override))
        self.assertNotIn("提醒", self.run_cli("setup.py", "--verify").stdout)

    def test_a_redirected_config_folder_is_mentioned_without_failing(self):
        other = self.home / "managed"
        self.env.update(CODEX_HOME=str(other), CLAUDE_CONFIG_DIR=str(other))
        (self.home / ".claude").mkdir()
        attached = self.run_cli("setup.py", "--attach-entry", str(self.entry),
                                "--attach-entry", str(self.home / ".claude" / "CLAUDE.md"))
        for name in ("CODEX_HOME", "CLAUDE_CONFIG_DIR"):
            self.assertIn(name, attached.stdout)
        self.assertIn("自检通过", self.run_cli("setup.py", "--verify").stdout)


class LeftoverExamples(WorkspaceTest):
    def first_setup(self, *args):
        import setup
        source = Path(__file__).resolve().parent.parent
        real = next(path for _, path, _ in setup.DEMO_BUNDLES if (source / path).is_file())
        self.write(real, (source / real).read_text(encoding="utf-8"))
        return self.run_cli("setup.py", "--yes", *CORE, *args).stdout

    def test_first_setup_says_when_examples_stay(self):
        self.assertIn("--clean-demo", self.first_setup())

    def test_nothing_is_said_after_cleaning(self):
        self.assertNotIn("内置示例卡", self.first_setup("--clean-demo"))


class UnwritableLibrary(unittest.TestCase):
    def message(self, error):
        parser = mock.Mock()
        parser.parse_args.return_value = mock.Mock(fn=mock.Mock(side_effect=error))
        with mock.patch.object(tm, "build_parser", return_value=parser), \
                mock.patch.object(tm, "die", side_effect=SystemExit) as die, self.assertRaises(SystemExit):
            tm.main()
        return die.call_args.args[0]

    def test_a_read_only_library_says_how_to_allow_it(self):
        for code in (errno.EROFS, errno.EACCES, errno.EPERM):
            self.assertIn("没有写入权限", self.message(OSError(code, "no")))

    def test_other_failures_keep_the_short_message(self):
        self.assertIn("OSError", self.message(OSError(errno.ENOSPC, "full")))


if __name__ == "__main__":
    unittest.main()
