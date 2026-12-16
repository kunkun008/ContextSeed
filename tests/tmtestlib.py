"""测试公用：在临时目录里起一个最小仓库（只复制模板等必需文件），用它跑 tools/tm.py。绝不碰真实任务数据。"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

REPO = Path(__file__).resolve().parents[1]


class TempRepo:
    def __init__(self, testcase, extra=("模板",), git_mode="off"):
        temp = TemporaryDirectory()
        testcase.addCleanup(temp.cleanup)
        self.t = testcase
        self.base = Path(temp.name)
        self.root = self.base / "ai_agent_work"   # 上一级 base 就是 <AI根目录>
        self.root.mkdir()
        for name in extra:
            src = REPO / name
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (shutil.copytree if src.is_dir() else shutil.copy2)(src, self.root / name)
        self.env = dict(os.environ, TM_ROOT=str(self.root), TM_GIT_MODE=git_mode, TM_AUTOSYNC="0")
        self.env.pop("TM_AI_ROOT", None)

    def run(self, *args, code=0, stdin=None):
        r = subprocess.run([sys.executable, str(REPO / "tools/tm.py"), *args], env=self.env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", input=stdin)
        if code is not None:
            self.t.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r

    def new(self, slug, *extra, owner="甲"):
        out = self.run("new", "--domain", "misc", "--slug", slug, "--title", "测试卡", "--owner", owner, *extra).stdout
        path = Path(out.strip().splitlines()[-1])
        tid = re.search(r"^id: (.+)$", path.read_text(encoding="utf-8"), re.M).group(1)
        return tid, path


def private_only(test):
    """只在私有仓库跑：测的是公开版已删除的旧命令或内部维护命令；export_public.py 导出时删掉这些测试。"""
    return test
