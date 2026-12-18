"""Run the frozen original RC5 field harness on a synthetic copy of the current candidate."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

src=Path(__file__).resolve().parents[1]
def build(dest):
    work=dest/'workspace'
    review=dest/'review'
    review.mkdir(parents=True,exist_ok=False)
    for f in ('build.py','run.py'):
        shutil.copy(src/'tests/scenarios'/f,review/f)
    for d in ('tools','agents','templates'):
        shutil.copytree(src/d,work/d,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for name in ('AGENTS.md','CLAUDE.md','GEMINI.md','GUIDE.md','SETUP.md','VERSION','.gitignore','LICENSE'):
        if (src/name).exists():
            shutil.copy(src/name,work/name)
    for f in ('build.py','run.py'):
        subprocess.run([sys.executable,review/f],cwd=dest,check=True,
                       env=dict(os.environ,TM_ROOT=str(work),TM_NO_GIT='1',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1'))
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path,help='save exercise in a NEW folder')
    args=ap.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=False)
        build(args.out.resolve())
    else:
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
