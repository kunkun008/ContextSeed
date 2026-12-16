"""路径：卡里写 <AI根目录>/...，按本机根目录展开。"""
import os
from pathlib import Path
import re
import sys
import unittest

from tmtestlib import TempRepo, REPO

OLD_CARD = """---
id: misc-20261101-legacy
title: 旧路径卡
domain: misc
owner: 甲
status: 进行中
host: box
created: 2026-11-01 10:00
updated: 2026-11-01 10:00
updated_by: 甲
next: 继续
blocked_by: 无
kb: 无
workdir: /workspace/bots/demo/
---
# 旧路径卡
<!-- task-format-v2 -->

## 当前状态
- 目标：演示
- 现状：产出在 /workspace/bots/demo/out.md，知识库见`/workspace/knowledge-base/索引.md`，data/workspace 不是路径
- 下一步：继续

## 过程记录
### 已排除
- 无

### 用户决定
- 无

### 接手必读
1. /workspace/agent-work/README.md

### 进展记录
- 2026-11-01 10:00 甲：历史记录里的 /workspace/bots/demo 保持原样
"""


class PathTest(unittest.TestCase):
    def setUp(self):
        self.repo = TempRepo(self)
        self.ai = self.repo.base            # 仓库上一级 = <AI根目录>
        (self.ai / "bots/demo").mkdir(parents=True)
        card = self.repo.root / "memory/misc/active/misc-20261101-legacy.md"
        card.parent.mkdir(parents=True)
        card.write_text(OLD_CARD, encoding="utf-8")
        self.card = card

    def test_new_stores_relative_and_path_expands(self):
        tid, p = self.repo.new("rel", "--workdir", str(self.ai / "bots/demo"))
        self.assertIn("workdir: <AI根目录>/bots/demo\n", p.read_text(encoding="utf-8"))
        out = self.repo.run("path", tid).stdout.strip()
        self.assertEqual(Path(out), self.ai / "bots/demo")
        # field 改 workdir 也存相对写法
        self.repo.run("status", tid, "--as", "甲", f"workdir={self.ai}/bots/other")
        self.assertIn("workdir: <AI根目录>/bots/other\n", p.read_text(encoding="utf-8"))

    def test_env_overrides_root(self):
        tid, _ = self.repo.new("envroot", "--workdir", "<AI根目录>/bots/x")
        override = self.ai / "elsewhere"
        self.repo.env["TM_AI_ROOT"] = str(override)
        self.assertEqual(Path(self.repo.run("path", tid).stdout.strip()), override / "bots/x")





if __name__ == "__main__":
    unittest.main()
