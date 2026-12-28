"""One command connects a client: rule file, the narrowest grant, the start overview. All of it reversible."""
import json
from pathlib import Path
import subprocess
import sys
import tomllib
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from test_v22_setup_and_raw import WorkspaceTest  # noqa: E402
import client_connect  # noqa: E402


class Grants(unittest.TestCase):
    def test_grant_covers_the_library_and_its_commands_only(self):
        root = Path("/srv/my lib")
        claude = client_connect.grants("claude", root)
        self.assertEqual(claude["additionalDirectories"], ["/srv/my lib"])
        self.assertIn('Bash(python3 "/srv/my lib/tools/tm.py" *)', claude["allow"])
        self.assertIn("Edit(//srv/my lib/docs/**)", claude["allow"])
        self.assertFalse([item for item in claude["allow"] if item in ("Bash", "Edit", "Bash(python3 *)")])
        self.assertEqual(client_connect.grants("codex", root), {"writable_roots": ["/srv/my lib"]})

    def test_a_path_that_would_widen_the_rule_is_refused(self):
        for bad in (Path("/"), Path.home().resolve(), Path("/srv/lib*"), Path("/srv/a(b)")):
            with self.assertRaises(client_connect.Manual, msg=str(bad)):
                client_connect.grants("claude", bad)

    def test_codex_edit_keeps_everything_else_and_comes_back(self):
        before = b'# mine\nmodel = "m"\n\n[sandbox_workspace_write]\nwritable_roots = ["/a"] # keep\n'
        after, added = client_connect.grant("codex", before, Path("/srv/lib"))
        data = tomllib.loads(after.decode())
        self.assertEqual(data["sandbox_workspace_write"]["writable_roots"], ["/srv/lib", "/a"])
        self.assertIn(b"# keep", after)
        self.assertEqual(client_connect.revoke("codex", after, added), before)

    def test_codex_read_only_or_profiles_are_left_to_the_person(self):
        for body in (b'sandbox_mode = "read-only"\n', b'default_permissions = "x"\n'):
            with self.assertRaises(client_connect.Manual):
                client_connect.grant("codex", body, Path("/srv/lib"))


class PythonCommand(unittest.TestCase):
    def test_the_plain_name_is_kept_when_it_is_new_enough(self):
        done = subprocess.CompletedProcess([], 0)
        with mock.patch("shutil.which", return_value="/usr/bin/python"), mock.patch("subprocess.run", return_value=done):
            self.assertIn(client_connect.python_command(), ("python", "python3"))

    def test_an_old_or_missing_system_python_is_not_written_into_the_commands(self):
        old = subprocess.CompletedProcess([], 1)
        for found, result in (("/usr/bin/python", old), (None, old)):
            with mock.patch("shutil.which", return_value=found), mock.patch("subprocess.run", return_value=result), \
                    mock.patch.object(sys, "executable", "/srv/runtime/python.exe"):
                self.assertEqual(client_connect.python_command(), "/srv/runtime/python.exe")
                allow = client_connect.grants("claude", Path("/srv/lib"))["allow"]
                self.assertIn('Bash(/srv/runtime/python.exe "/srv/lib/tools/tm.py" *)', allow)


class Connect(WorkspaceTest):
    def setUp(self):
        super().setUp()
        self.library = self.root
        self.home, self.project = self.outside("home"), self.outside("project")
        self.env.update(HOME=str(self.home), USERPROFILE=str(self.home))
        for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_CONFIG_HOME"):
            self.env.pop(name, None)
        self.setup_cli("--knowledge", "cards", "--entry-scope", "global")

    def outside(self, name):
        """A folder next to the library, because a library that holds the home folder is refused."""
        import shutil
        import tempfile
        folder = Path(tempfile.mkdtemp(prefix=name))
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        return folder

    def test_claude_is_connected_and_disconnected_without_losing_settings(self):
        settings = self.home / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text(json.dumps({"model": "m", "permissions": {"allow": ["Read(//x/**)"]}}), encoding="utf-8")
        out = self.run_cli("setup.py", "--connect", "claude").stdout
        self.assertIn("additionalDirectories", out)
        data = json.loads(settings.read_text(encoding="utf-8"))
        self.assertIn("Read(//x/**)", data["permissions"]["allow"])
        self.assertEqual(data["permissions"]["additionalDirectories"], [self.library.resolve().as_posix()])
        self.assertIn("contextseed", (self.home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertTrue(list(settings.parent.glob("settings.json.contextseed-bak-*")))
        again = settings.read_bytes()
        self.run_cli("setup.py", "--connect", "claude")
        self.assertEqual(settings.read_bytes(), again)
        self.run_cli("setup.py", "--disconnect", "claude")
        data = json.loads(settings.read_text(encoding="utf-8"))
        self.assertEqual((data["model"], data["permissions"]), ("m", {"allow": ["Read(//x/**)"]}))

    def test_installing_alone_is_reported_as_not_connected(self):
        out = self.setup_cli("--knowledge", "cards", "--entry-scope", "global").stdout
        self.assertEqual(json.loads(self.run_cli("setup.py", "--show").stdout)["connected"], [])
        self.run_cli("setup.py", "--connect", "codex")
        self.assertEqual(json.loads(self.run_cli("setup.py", "--show").stdout)["connected"], ["codex"])

    def test_a_preview_writes_nothing(self):
        before = self.snapshot()
        out = self.run_cli("setup.py", "--connect", "claude", "--connect", "codex", "--dry-run").stdout
        self.assertIn("预览", out)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(list(self.home.rglob("*")), [])

    def test_project_scope_stays_in_the_project(self):
        self.run_cli("setup.py", "--connect", "claude", "--entry-scope", "project", "--project", str(self.project))
        self.assertTrue((self.project / "CLAUDE.local.md").is_file())
        self.assertTrue((self.project / ".claude" / "settings.local.json").is_file())
        self.assertEqual(list(self.home.rglob("*")), [])
