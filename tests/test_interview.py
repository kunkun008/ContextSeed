"""Acceptance contracts. Every invocation runs on a disposable synthetic workspace."""
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'tests/scenarios'
KEY = 'show-20260913-drama'
OTHER = 'show-20260914-short'
V = '--expect-version'


class Interview(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = Path(t.name)
        self.d = self.tmp / 'local'
        shutil.copytree(ROOT/'tools', self.d/'tools')
        for name in ('AGENTS.md','CLAUDE.md','GEMINI.md','.gitignore'):
            shutil.copy(ROOT/name,self.d/name)

    def call(self, *args, tool='tm', fail=False):
        r = subprocess.run([sys.executable,'tools/'+tool+'.py',*map(str,args)], cwd=self.d,
                env=dict(os.environ,TM_ROOT=str(self.d),TM_NO_GIT='1',PYTHONUTF8='1'),
                capture_output=True,encoding='utf8',timeout=15)
        out = r.stdout+r.stderr
        self.assertNotIn('Traceback',out)
        self.assertNotIn("can't open file",out)
        self.assertEqual(r.returncode!=0,fail,out)
        return out

    def setup(self,*args):
        self.call('--yes','--actor','甲',*args,tool='setup')

    def kb(self,*args,**kw):
        return self.call(*args,tool='context',**kw)

    def new(self,*args,key=KEY):
        self.call('new','--title','潮声花絮','--id',key,'--owner','甲',*args)

    def brief(self,*args,key=KEY):
        return self.call('brief',key,*args)

    def v(self):
        return re.search('version: (\\w+)',self.brief())[1]

    def test_matrix(self):
        with (DATA/'interview.tsv').open(encoding='utf8') as f:
            rows=list(csv.DictReader(f,delimiter='\t'))
        self.assertEqual([int(x['题号']) for x in rows],list(range(1,23)))
        for x in rows:
            self.assertTrue(all(x.values()) and hasattr(self,'test_'+x['程序测试']))

    def test_setup(self):
        for mode in ['solo','shared','roles']:
            self.setup('--mode',mode)
            self.call('new','--domain','art','--slug',mode,'--title',mode,'--next','看稿')
            self.assertIn(mode,self.call('find',mode))
            self.assertEqual(json.loads((self.d/'.tm-local.json').read_text())['mode'],mode)
        self.call('check','--strict')

    def test_park(self):
        self.new('--idea','等离线字幕')
        self.new('--todo','以后审稿',key=OTHER)
        third='show-20260915-extra'
        self.new('--next','交片',key=third)
        version=re.search('version: (\\w+)',self.brief(key=third))[1]
        self.call('close',third,'--as','甲',V,version,'--status','parked')
        for x in [KEY,OTHER,third]:
            self.assertIn(x,self.call('find','--parked'))
            self.assertNotIn(x,self.call('find'))
            self.assertIn('搁置',self.brief(key=x))
        self.assertNotIn('交片',self.call('find','--all'))
        self.call('check','--strict')

    def test_grow(self):
        self.new('--idea','听海的人想拍无声片','--source','对话7')
        self.assertIn('听海的人想拍无声片',self.brief())
        self.call('write',KEY,'summary','--as','甲',V,self.v(),'--status','active','--next','画分镜','开始筹备')
        self.assertIn('进行中',self.brief())
        self.assertIn('听海的人想拍无声片',self.brief('--full'))
        self.assertIn('对话7',self.brief('--full'))
        self.assertEqual(len(list(self.d.rglob(KEY+'.md'))),1)

    def test_boundary(self):
        self.setup('--exclude','蓝幕机位')
        self.new('--idea','只考虑短片')
        for cmd in [('note',KEY,'蓝幕机位'),('write',KEY,'log','蓝幕机位'),
                    ('new','--id',OTHER,'--title','蓝幕机位','--light')]:
            self.call(*cmd,fail=True)
        self.assertFalse(any('蓝幕机位' in p.read_text(encoding='utf8') for p in self.d.rglob('*.md')))
        self.assertIn('搁置',self.brief())

    def test_link(self):
        self.new('--idea','蓝幕')
        self.call('write',KEY,'log','--as','甲','--mention','这次想试方言')
        self.new('--idea','另做灯塔展','--related',KEY,key=OTHER)
        self.assertIn(KEY,self.brief(key=OTHER))
        self.assertIn('方言',self.brief('--full'))
        self.assertIn('搁置',self.brief())
        self.assertIn('提及 2',self.call('find','--parked'))
        self.call('new','--id','art-20261201-test','--title','另项','--owner','甲','--related','err-20261201-bad',fail=True)

    def test_source(self):
        doc=self.d/'script.md'
        doc.write_text('剧本正文'*40,encoding='utf8')
        self.new('--next','核对剧本')
        self.new('--light','--related',KEY,'--next','等导演回音',key=OTHER)
        self.assertEqual(self.call('find').count('｜下一步：'),2)
        v=re.search('version: (\\w+)',self.brief(key=OTHER))[1]
        self.call('close',OTHER,V,v,'--as','甲','--status','waiting')
        self.assertIn('等用户',self.call('find',OTHER))
        self.assertEqual(doc.read_text(encoding='utf8'),'剧本正文'*40)

    def test_cross(self):
        self.new('--next','核对原件')
        a=('write',KEY,'log','--as','乙')
        self.call(*a,'我猜已验证',fail=True)
        self.call(*a,'--evidence','签收单3','样张到货')
        self.call('note',KEY,'--as','乙','建议取消')
        self.assertIn('建议取消',self.brief())
        self.call('write',KEY,'decisions','--as','乙','--kind','原话','--source','用户回信7',V,self.v(),'--status','parked','先搁置')
        self.assertIn('负责人：甲',self.brief())
        self.assertIn('搁置',self.brief())
        self.assertIn('签收单3',self.brief('--full'))
        self.call('write',KEY,'summary','--as','乙',V,self.v(),'猜测',fail=True)
        self.call('write',KEY,'summary','--as','乙',V,self.v(),'--authorized','用户要求整理#8','已确认')
        self.assertIn('用户要求整理#8',self.brief('--full'))

    def test_reversal(self):
        self.new('--next','周五发布')
        self.call('write',KEY,'notes','--as','甲','禁用风琴')
        a=('write',KEY,'decisions','--as','甲','--kind','原话','--source','访谈3')
        self.call(*a,'发布')
        first=self.v()
        self.call(*a,V,first,'--replaces','1','--retire','1','--status','parked','撤回计划，解除乐器限制')
        b=self.brief()
        self.assertIn('搁置',b)
        self.assertNotIn('禁用风琴',b)
        self.assertNotIn('周五发布',b)
        self.assertIn('禁用风琴',self.brief('--full'))
        self.call('write',KEY,'summary','--as','甲',V,first,'过期',fail=True)

    def test_collect(self):
        self.new('--next','选角')
        feed=DATA/'events.jsonl'
        self.setup('--knowledge','cards')
        self.kb('collect','--feed',feed,fail=True)
        self.kb('collect')
        self.assertIn('选角',self.kb('queue'))
        self.assertNotIn('暖色',self.kb('queue'))
        self.setup('--knowledge','extended')
        self.kb('collect','--feed',feed)
        q=self.kb('queue')
        self.assertIn('撤回暖色',q)
        self.kb('collect','--feed',feed)
        self.assertEqual(q,self.kb('queue'))
        self.call('write',KEY,'log','--as','甲','选角结束')
        self.kb('collect')
        self.assertIn('选角结束',self.kb('queue'))

    def test_location(self):
        self.setup('--knowledge','cards')
        self.new('--next','先选角')
        self.kb('collect')
        self.assertTrue((self.d/'knowledge').is_dir())
        p=self.tmp/'external library'
        self.setup('--kb-root',p)
        self.assertNotIn('先选角',self.kb('queue'))
        self.kb('collect')
        self.assertIn('先选角',self.kb('queue'))
        self.assertNotIn(str(p),self.brief('--full'))

    def add(self,kind,text,scope='public',**kw):
        return self.kb('add','构图',text,'--scope',scope,'--kind',kind,'--source','演练12',**kw)

    def test_confirm(self):
        self.setup('--knowledge','cards')
        self.add('draft','可能偏爱喜剧')
        self.assertNotIn('喜剧',self.kb('read','构图'))
        self.assertIn('喜剧',self.kb('queue'))
        self.add('confirmed','本人明确选择记录片','public',fail=True)
        self.kb('add','构图','本人更喜欢纪录片','--kind','confirmed','--source','访谈3','--confirmation','本人：选纪录片')
        self.assertIn('纪录片',self.kb('read','构图'))
        self.assertNotIn('喜剧',self.kb('read','构图'))

    def test_observe(self):
        self.setup('--knowledge','cards')
        self.add('observation','这次练习缺景深','learn')
        self.assertNotIn('景深',self.kb('read','构图','--scope','learn'))
        r=self.kb('read','构图','--scope','learn','--history','--observations')
        for s in ['景深','演练12','learn','甲']:
            self.assertIn(s,r)
        self.assertRegex(r,r'20\d\d-\d\d-\d\d')
        self.assertNotIn('景深',self.kb('read','构图','--history','--observations'))

    def confirm(self,topic,text,scope='public'):
        self.kb('add',topic,text,'--kind','confirmed','--scope',scope,'--source','对话Q','--confirmation','本人：'+text)

    def test_scope(self):
        self.setup('--knowledge','cards')
        self.confirm('排版','短段落')
        self.confirm('编号','保留编号','author')
        self.confirm('旁白','禁用旁白','show-a')
        self.add('draft','这次专业一点','author')
        r=self.kb('read','--scope','author')
        self.assertIn('短段落',r)
        self.assertIn('保留编号',r)
        self.assertNotIn('旁白',r)
        self.assertNotIn('专业',r)
        self.assertNotIn('编号',self.kb('read'))
        self.assertNotIn('保留编号',self.call('find','--all'))

    def test_trajectory(self):
        self.setup('--knowledge','cards')
        self.confirm('看片','只看分镜')
        self.confirm('看片','优先脚本')
        self.assertNotIn('只看分镜',self.kb('read','看片'))
        r=self.kb('read','看片','--history')
        self.assertLess(r.index('只看分镜'),r.index('优先脚本'))
        self.assertIn('对话Q',r)
        self.assertIn('优先脚本',self.kb('read','看片'))

    def test_recall(self):
        self.setup('--knowledge','cards')
        self.new('--idea','做海报')
        self.confirm('配色','橙色')
        self.confirm('配色','绿色')
        r=self.kb('review')
        for x in ['橙色','绿色',KEY]:
            self.assertIn(x,r)
        self.assertIn('搁置',self.brief())

    def test_opportunity(self):
        self.new('--idea','拍花絮','--when','离线字幕')
        self.assertNotIn(KEY,self.call('find','--opportunity','改进配色'))
        self.assertIn(KEY,self.call('find','--opportunity','工具乙新增离线字幕支持'))
        self.assertIn('搁置',self.brief())

    def transfer(self,*args,**kwargs):
        return self.call(*args,tool='transfer',**kwargs)

    def seed(self):
        self.src=self.tmp/'legacy'
        self.snap=self.tmp/'snapshot'
        self.out=self.tmp/'restored'
        for path,text in [
            ('memory/show/active/old.md','---\nid: '+KEY+'\nowner: 甲\nstatus: 进行中\n---\n# 夜航\n## 当前状态\n等待交片'),
            ('memory/show/archive/2025-01/lost.md','---\nid: '+OTHER+'\nstatus: 已取消\n---\n# 旧想法\n批量整理，依据缺失'),
            ('todos/notes.md','再核对一次预告'),
            ('artifacts/paper.txt','模拟附件'),
            ('events/reminder.md','暂停发布')]:
            p=self.src/path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text(text,encoding='utf8')
        self.transfer('snapshot',self.src,self.snap)
        self.plan=self.snap/'review.json'
        self.rows=json.loads(self.plan.read_text(encoding='utf8'))

    def test_inventory(self):
        self.seed()
        self.assertEqual(len(self.rows),5)
        self.assertIn(KEY,str(self.rows))
        self.assertIn(OTHER,str(self.rows))
        self.transfer('verify',self.snap,'--source',self.src)
        (self.src/'todos/late.md').write_text('第三项',encoding='utf8')
        self.transfer('verify',self.snap,'--source',self.src,fail=True)
        self.plan.write_text(json.dumps(self.rows[:-1]))
        self.transfer('verify',self.snap,fail=True)

    def resolve(self):
        for row in self.rows:
            row.update(action='keep',evidence='已读附件，保留')
            if row['id']==OTHER:
                row.update(action='uncertain',evidence='无取消原话')
            if row['id']==KEY:
                row.update(action='waiting',title='夜航',summary='样片已交',next='等导演',owner='甲',evidence='访谈7')
        self.plan.write_text(json.dumps(self.rows))

    def test_uncertain(self):
        self.seed()
        self.transfer('stage',self.snap,self.out,'--source',self.src,fail=True)
        self.assertFalse(self.out.exists())
        self.resolve()
        self.transfer('stage',self.snap,self.out,'--source',self.src)
        self.d=self.out
        self.assertIn('等用户',self.brief())
        self.assertIn('待核实',self.brief(key=OTHER))
        self.assertIn('搁置',self.brief(key=OTHER))
        self.assertNotIn(OTHER,self.call('find'))
        self.assertIn('批量整理',self.brief('--full',key=OTHER))
        self.call('check','--strict')

    def test_rollback(self):
        self.seed()
        self.transfer('restore',self.snap,self.out)
        self.transfer('verify',self.snap,'--source',self.out)
        self.transfer('restore',self.snap,self.out,fail=True)
        f=next((self.snap/'original').rglob('paper.txt'))
        f.write_text('破损',encoding='utf8')
        self.transfer('restore',self.snap,self.tmp/'bad',fail=True)

if __name__ == '__main__':
    unittest.main()
