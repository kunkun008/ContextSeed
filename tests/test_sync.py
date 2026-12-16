"""tm.py sync 复现与回归：「Cannot rebase onto multiple branches」及同名 tag 抢占分支。
本地 bare 仓库当远程，两个临时克隆当两台机器；不联网、不碰真实仓库。"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

REPO = Path(__file__).resolve().parents[1]


def git(cwd, *args, check=True):
    r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, LC_ALL="C"))
    if check and r.returncode:
        raise AssertionError(f"git {' '.join(args)} 失败：{r.stderr}")
    return r


class SyncTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.remote = base / "remote.git"
        git(base, "init", "-q", "--bare", "-b", "main", str(self.remote))
        seed = base / "seed"
        seed.mkdir()
        shutil.copytree(REPO / "模板", seed / "模板")
        (seed / ".gitignore").write_text(".tm.lock\n.tmp-*\n__pycache__/\n", encoding="utf-8")
        shutil.copy(REPO / ".gitattributes", seed / ".gitattributes")   # 索引/审计日志按 union 合并
        git(seed, "init", "-q", "-b", "main")
        self.ident(seed)
        git(seed, "add", "-A"); git(seed, "commit", "-qm", "seed")
        git(seed, "remote", "add", "origin", str(self.remote))
        git(seed, "push", "-q", "origin", "main")
        self.a, self.b = base / "a", base / "b"
        for clone in (self.a, self.b):
            git(base, "clone", "-q", str(self.remote), str(clone))
            self.ident(clone)

    @staticmethod
    def ident(repo):
        git(repo, "config", "user.name", "t"); git(repo, "config", "user.email", "t@example.invalid")

    def tm(self, root, *args):
        env = dict(os.environ, TM_ROOT=str(root), TM_GIT_MODE="every", TM_AUTOSYNC="0")
        return subprocess.run([sys.executable, str(REPO / "tools/tm.py"), *args], env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")

    def card(self, root, slug):
        r = self.tm(root, "new", "--domain", "misc", "--slug", slug, "--title", slug, "--owner", "甲")
        self.assertEqual(r.returncode, 0, r.stderr)

    def diverge(self):
        """A 推了新卡，B 本地也有新卡没推：B sync 必须先 rebase 到 A 之上再推。"""
        self.card(self.a, "from-a")
        self.assertEqual(self.tm(self.a, "sync").returncode, 0)
        self.card(self.b, "from-b")

    def assert_synced(self):
        r = self.tm(self.b, "sync")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("multiple branches", r.stdout + r.stderr)
        log = git(self.remote, "log", "--format=%s", "refs/heads/main").stdout
        self.assertIn("from-a", log); self.assertIn("from-b", log)
        self.assertEqual(git(self.b, "rev-parse", "HEAD").stdout, git(self.remote, "rev-parse", "refs/heads/main").stdout)

    def test_reproduce_multiple_merge_heads(self):
        """复现：branch.main.merge 有两个值时，git 自己的 pull --rebase 报「Cannot rebase onto multiple branches」。"""
        git(self.a, "push", "-q", "origin", "main:multiwrite-test")
        self.diverge()
        git(self.b, "config", "--add", "branch.main.merge", "refs/heads/multiwrite-test")
        plain = git(self.b, "pull", "--rebase", "--no-autostash", check=False)
        self.assertIn("Cannot rebase onto multiple branches", plain.stderr)
        git(self.b, "rebase", "--abort", check=False)
        self.assert_synced()                                  # tm.py sync 不受这种配置影响

    def test_extra_fetch_refspecs(self):
        """远程配置里多出的 fetch 规则（如单独映射 main）不影响 sync。"""
        git(self.b, "config", "--add", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
        git(self.b, "config", "--add", "remote.origin.fetch", "+refs/heads/*:refs/remotes/origin/*")
        self.diverge()
        self.assert_synced()

    def test_tag_with_same_name_as_branch(self):
        """远程有和分支同名的 tag（main）：旧实现 pull origin main 会拉到 tag 而不是分支。"""
        git(self.a, "tag", "main", "HEAD")
        git(self.a, "push", "-q", "origin", "refs/tags/main")
        self.diverge()
        self.assert_synced()


if __name__ == "__main__":
    unittest.main()
