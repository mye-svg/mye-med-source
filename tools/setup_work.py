"""Creates the work folder the scripts expect, and copies the helper scripts into it.
Run once:  python tools/setup_work.py     (Windows: py tools\setup_work.py)
Work folder = env MYE_WORK, or <temp dir>/mye. Prints its path.
After that put prod tree in <work>/recon/prod4 (copy of the site/ folder + packs/), see README_BUILD.md."""
import os,shutil,tempfile
W=os.environ.get('MYE_WORK') or os.path.join(tempfile.gettempdir(),'mye')
here=os.path.dirname(os.path.abspath(__file__))
for d in ['',"w",'recon','apk','apk870','apk883','cvsw12/dist','zan']:
    os.makedirs(os.path.join(W,d),exist_ok=True)
for f in os.listdir(here):
    if f.endswith(('.py','.sh','.js')) and f!='setup_work.py':
        shutil.copy(os.path.join(here,f),W)
        if f.endswith('.js'): shutil.copy(os.path.join(here,f),os.path.join(W,'w'))
print('work folder:',W)
