"""Assemble the public candidate from allowlisted files, then read it back."""
import base64
import hashlib
import json
import re
import zipfile
from pathlib import Path

assets={}
for name in ('crossing','tote','dense'):
    assets[name]={}
    for key,suffix,mime in [('poster','_mid.png','image/png'),('clip','.mp4','video/mp4')]:
        raw=Path(f'evidence/arena3d_{name}{suffix}').read_bytes()
        assets[name][key]='data:'+mime+';base64,'+base64.b64encode(raw).decode()
html=Path('evidence/report.html').read_text()
html=html.replace('const data=', 'const assets='+json.dumps(assets)+';const data=',1)
html=html.replace('arena3d_${d.task}_mid.png','${assets[d.task].poster}').replace('arena3d_${d.task}.mp4','${assets[d.task].clip}')
assert 'arena3d_' not in html and html.count('data:video/mp4')==3
demo=Path('EmbodiedArena-demo.html')
demo.write_text(html)
files=[Path(s) for s in ['README.md','requirements.txt','run_demo.py','docs/EmbodiedArena.pptx','evidence/manifest.json']]
files += [Path(s) for s in json.loads(files[-1].read_text())]
files += list(Path('docs').glob('*.md'))+list(Path('tools').glob('*.sh'))+[demo]
paths=sorted(set(files)-{Path('docs/提交清单.md')})
dest=Path('EmbodiedArena-submit.zip')
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as archive:
    for path in paths:
        assert str(path).split('/')[0] in ('docs','tools','sim','sim3d','tests','evidence') or path.parent==Path('.')
        assert path.suffix in ('.md','.txt','.pptx','.py','.mjs','.sh','.html','.png','.mp4','.json')
        assert not path.is_symlink() and path.resolve().is_relative_to(Path.cwd())
        if path.suffix not in ('.pptx','.png','.mp4'):
            assert not re.search(r'/Users/[a-zA-Z0-9]|BEGIN [A-Z ]*PRIVATE KEY|ghp_[A-Za-z0-9]{30}',path.read_text()),path
        archive.write(path)
with zipfile.ZipFile(dest) as z:
    assert z.testzip() is None
    for f,h in json.loads(z.read('evidence/manifest.json')).items():
        assert hashlib.sha256(z.read(f)).hexdigest()==h
    for p in paths:
        if p.suffix=='.md':
            for target in re.findall(r'\]\(([^)]+)\)',p.read_text()):
                if target.startswith(('https://','http://','#')):
                    continue
                assert str((p.parent/target.split('#')[0]).resolve().relative_to(Path.cwd())) in z.namelist(),(p,target)
print(len(paths),'files',dest.stat().st_size,'bytes')
