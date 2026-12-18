"""Always operate on a fresh temporary copy of the synthetic workspace."""
import tempfile,shutil,os,sys,subprocess,re,hashlib,json
from pathlib import Path
here=Path(__file__).resolve().parent
source=here.parent/'workspace'
rows=[]
def call(*argv,rc=0):
 p=subprocess.run([sys.executable,'tools/tm.py',*argv],cwd=d,env=dict(os.environ,TM_ROOT=str(d),TM_NO_GIT='1',PYTHONUTF8='1'),capture_output=True,encoding='utf8',timeout=20)
 out=p.stdout+p.stderr
 if 'Traceback' in out or (rc is not None and p.returncode!=rc): raise RuntimeError((argv,p.returncode,out[:300]))
 return p.returncode,out
def read(*args):return call(*args)[1]
def version(key):return re.search('version: (\\w+)',read('brief',key))[1]
def check(label,condition,detail=''):
 rows.append(dict(name=label,passed=bool(condition),detail=detail))
 print('PASS' if condition else 'GAP',label,detail)
def digest(root):
 return {str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in root.rglob('*') if x.is_file()}
initial=digest(source)
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp)/'field'
 shutil.copytree(source,d)
 active=list(d.glob('tasks/*/active/*.md'))
 archive=list(d.glob('tasks/*/archive/*/*.md'))
 check('样本规模与长卡分布',[len(active),len(archive),sum(len(p.read_text(encoding="utf8"))>5000 for p in active),sum(len(p.read_text(encoding="utf8"))>5000 for p in archive)]==[55,151,11,16])
 check('索引与全量检索',sum('｜下一步：' in x for x in read('find','--all').splitlines())==206)
 check('归档需要显式检索','双端复核' in read('brief','studio-20251006-pack') and 'studio-20251006-pack' in read('find','--all','初始化') and 'studio-20251006-pack' not in read('find','初始'))
 hits=read('find','字幕')
 check('相似任务保留春秋两张候选',all(('studio-20261216-'+x) in hits for x in ['spring','fall']))
 check('等待状态','等用户' in read('brief','life-20261216-lamp'))
 check('取消不能算完成','已取消' in read('brief','life-20251006-crate'))
 check('产物引用','artifacts/hall/list.md' in read('brief','hall-20261216-boxes') and '17' in (d/'artifacts/hall/list.md').read_text(encoding='utf8'))
 brief=read('brief','net-20261216-retry');full=read('brief','net-20261216-retry','--full')
 check('长卡按需追溯',len(brief)<len(full)/2 and '两次导入均无效' in full and '禁止覆盖原件' in brief,f'{len(brief)} / {len(full)} 字符')
 c,k=call('check','--kb-root','knowledge',rc=None)
 check('知识页改名与断链',c==1 and '新版图例' in k and 'old-chart' in k)
 check('失败经过在默认简报中有明确提示','导入均无效' in brief or '已排除' in brief,'原始记录仅在长日志开头')
 v=read('brief','studio-20261216-pull')
 check('旧卡撤回后不继续呈现冲突动作','周五发出' not in v or '冲突' in v,'预置旧卡，未通过新写入流程')
 key='studio-20261216-music'
 check('未处理留言可见','暂停提交' in read('brief',key))
 check('未处理留言阻止归档',call('close',key,'--done','--as','剪辑员','--expect-version',version(key),rc=None)[0]!=0)
 first=next((d/'tasks/studio/inbox'/key).glob('*.md'))
 read('note',key,'--as','记录员','新增提醒：检查配乐授权')
 read('note',key,'--as','剪辑员','--ack',first.name)
 check('确认第一条不影响新增留言','新增提醒' in read('brief',key))
 key='studio-20261216-cuts';v=version(key)
 read('write',key,'log','--as','剪辑员','第四段已完成')
 check('过期摘要拒绝覆盖',call('write',key,'summary','--as','剪辑员','--expect-version',v,'旧稿',rc=None)[0]!=0 and '第四段已完成' in read('brief',key,'--full'))
 read('close',key,'--as','剪辑员','--status','handoff','--next','核对片尾','--expect-version',version(key))
 read('close',key,'--as','复核员','--owner','复核员','--expect-version',version(key))
 out=read('brief',key)
 check('接手后负责人及下一步','负责人：复核员' in out and '核对片尾' in out)
 check('只换负责人后不再待接手','待接手' not in out,'close --owner 未指定 --status')
 code,_=call('close',key,'--as','旁观员','--owner','旁观员','--expect-version',version(key),rc=None)
 check('接手后阻止第三人再次认领',code!=0,'不使用强制选项')
 key='press-20261216-poster'
 read('close',key,'--as','复核员','--owner','复核员','--status','active','--expect-version',version(key))
 check('显式设进行中后拒绝再次认领',call('close',key,'--as','旁观员','--owner','旁观员','--expect-version',version(key),rc=None)[0]!=0)
 key='route-20261216-trip'
 read('write',key,'decisions','--as','调度员','--kind','原话','--source','演练','--replaces','1','--expect-version',version(key),'撤回南线，暂停调度')
 check('新写入撤回保存历史并暂停','选南线' not in read('brief',key) and '选南线' in read('brief',key,'--full') and '核对最新决定' in read('brief',key))
 key='life-20261216-lamp'
 read('close',key,'--as','协作示例','--done','--summary','已收到体验员验证','--expect-version',version(key))
 check('结案后保留依据','已收到体验员验证' in read('brief',key,'--full'))
 check('结案简报能直接看到最终结果','已收到体验员验证' in read('brief',key),'仅使用 close --done --summary')
 key='hall-20261216-boxes'
 # Inject old-format duplicate into disposable fixtures only.
 src=d/'tasks/hall/active'/(key+'.md')
 legacy=src.parent.parent/src.name
 legacy.write_text(src.read_text(encoding='utf8').replace('核对西区数量','沿用旧库存'),encoding='utf8')

 code,out=call('check',rc=None)
 check('新旧路径同号冲突可检出',code!=0 and key in out,'普通 check，排除严格警告干扰')
 check('同号冲突时拒绝直接读卡',call('brief',key,rc=None)[0]!=0)
 code,out=call('write',key,'log','--as','场务员','写入重复卡',rc=None)
 check('同号冲突时拒绝写入',code!=0,'检查两个文件是否发生分叉')
 check('原始工作区字节不变',digest(source)==initial)
(here/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf8')
print(sum(r['passed'] for r in rows),'/',len(rows))
sys.exit(1 if not all(r['passed'] for r in rows) else 0)
