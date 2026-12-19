"""脱敏实测回归。测试只使用临时目录。"""
import datetime, unittest, tempfile, subprocess, os, sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1]/'tools/tm.py'


class RealRegression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root/'tasks/demo/active').mkdir(parents=True)
        self.card = self.root/'tasks/demo/active/demo-20261201-plan.md'

    def check(self, summary='讨论方案', history='', status='waiting', step='等本人反馈', extra='', rc=0):
        self.card.write_text(f"""---
id: demo-20261201-plan
domain: demo
title: 讨论方案
status: {status}
owner: 测试员
updated: {datetime.date.today()} 12:00 测试员
next: {step}
{extra}---
# 讨论方案

## 摘要
{summary}

## 用户决定
{history}
""", encoding='utf8')
        before = self.card.read_bytes()
        result = subprocess.run([sys.executable,str(TOOL),'check','--strict','--review'],
            cwd=self.root,env=dict(os.environ,TM_ROOT=str(self.root),TM_NO_GIT='1'),
            capture_output=True,text=True,encoding='utf8')
        self.assertEqual(before,self.card.read_bytes())
        self.assertEqual(result.returncode,rc,result.stdout+result.stderr)
        return result.stdout

    def test_history(self):
        for section in ['用户决定','迁移前原件','日志']:
            with self.subTest(section=section):
                self.assertIn('[历史]',self.check(history='## '+section+'\n旧 /workspace/example' if section!='用户决定' else '原话 <AI根目录>/demo'))

    def test_mixed(self):
        out=self.check('/workspace/live','原话 /workspace/past',rc=1)
        self.assertIn('[警]',out)

    def test_next(self):
        self.assertIn('[警]',self.check(step='查 <AI根目录>/demo',rc=1))

    def test_parked_live_path(self):
        self.assertIn('[警]',self.check('/workspace/live',status='parked',rc=1))

    def test_missing(self):
        self.assertIn('[错]',self.check('必要文件：demo.txt',rc=1))
        (self.root/'demo.txt').touch()
        self.check('必要文件：demo.txt')

    def test_external(self):
        self.assertIn('[警]',self.check('必要文件：../outside',rc=1))

    def test_silence(self):
        self.assertIn('[复核]',self.check())
        self.assertNotIn('[复核]',self.check(status='parked'))

    def test_completed_related(self):
        folder=self.root/'tasks/demo/archive/2026'
        folder.mkdir(parents=True)
        self.check()
        (folder/'demo-20261201-next.md').write_text(
            self.card.read_text().replace('demo-20261201-plan','demo-20261201-next')
            .replace('status: waiting','status: done'))
        self.assertIn('关联卡已完成',self.check(extra='related: demo-20261201-next\n'))
        self.assertIn("关联卡已完成",self.check("核对 demo-20261201-next 交付情况",status="active"))
        self.assertNotIn("关联卡已完成",self.check(history="旧记录 demo-20261201-next",status="active"))
