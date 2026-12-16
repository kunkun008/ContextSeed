"""brief 第一行直接给 state_version；field 改 status 仍强制 --expect-version。"""
import hashlib
import re
import unittest

from tmtestlib import TempRepo


class BriefVersionTest(unittest.TestCase):
    def test_brief_version_drives_field(self):
        repo = TempRepo(self)
        tid, path = repo.new("ver")
        out = repo.run("brief", tid).stdout
        first = out.splitlines()[0]
        m = re.match(r"state_version: ([0-9a-f]{64})", first)
        self.assertTrue(m, first)
        self.assertEqual(m.group(1), hashlib.sha256(path.read_bytes()).hexdigest())
        # 不带版本 → 拒绝；带 brief 给的版本 → 成功
        r = repo.run("status", tid, "--as", "甲", "status=等用户", code=1)
        self.assertIn("brief", r.stdout + r.stderr)
        repo.run("status", tid, "--as", "甲", "--expect-version", m.group(1), "status=等用户")
        self.assertIn("status: 等用户", path.read_text(encoding="utf-8"))
        # 旧版本已失效 → 拒绝
        r = repo.run("status", tid, "--as", "甲", "--expect-version", m.group(1), "status=进行中", code=1)
        self.assertIn("版本已变化", r.stdout + r.stderr)

    def test_brief_version_matches_board(self):
        import json
        repo = TempRepo(self)
        tid, _ = repo.new("board")
        brief = repo.run("brief", tid).stdout.splitlines()[0].split()[1]
        board = json.loads(repo.run("brief", tid, "--json").stdout)["tasks"][0]["version"]
        self.assertEqual(brief, board)


if __name__ == "__main__":
    unittest.main()
