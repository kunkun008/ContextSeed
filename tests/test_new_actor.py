import os,sys,subprocess,tempfile,unittest,json
from pathlib import Path
class NewActor(unittest.TestCase):
 def test_identity(self):
  for mode,opts,owner in [('roles',[],'乙'),('roles',['--owner','甲'],'甲'),('shared',[],'@shared'),('shared',['--owner','甲'],'甲')]:
   with self.subTest(mode=mode,owner=owner),tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp)
    if mode=='shared':
     cfg=d/'.tm-local.json'
     cfg.write_text(json.dumps(dict(mode=mode)),encoding='utf8')
    env=dict(os.environ,TM_ROOT=tmp,TM_NO_GIT='1')
    env.pop('TM_ACTOR',None)
    subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'tools/tm.py'),'new','--idea','声音展','--as','乙',*opts],env=env,cwd=d,check=True,capture_output=True)
    t=next(d.glob('tasks/*/active/*.md')).read_text(encoding='utf8')
    for want in ['creator: 乙','owner: '+owner,'status: parked']: self.assertIn(want,t)
