"""Validate local deliverables and hash the evidence version."""
import json,sys,hashlib,zipfile,re
from pathlib import Path
from xml.etree import ElementTree as ET
import imageio.v2 as imageio

folder=Path('evidence')
for task in ['crossing','tote','dense']:
    reader=imageio.get_reader(str(folder/f'arena3d_{task}.mp4'))
    n=sum(1 for _ in reader)
    print(task,n,reader.get_meta_data()['duration'])
    assert n>25
    reader.close()
    assert len(json.loads((folder/f'film-{task}.json').read_text())['results'])==3
for path in [Path('README.md'),*Path('.').glob('执行方案.md'),*Path('docs').glob('*.md')]:
    for target in re.findall(r'\]\(([^)]+)\)',path.read_text()):
        if target in ('EmbodiedArena-demo.html','../evidence/manifest.json') or target.startswith(('https://','http://','#')):
            continue
        assert (path.parent/target.split('#')[0]).is_file(),(path,target)
with zipfile.ZipFile('docs/EmbodiedArena.pptx') as z:
    assert z.testzip() is None
    for i in range(1,9):
        for part in ['slides/slide','notesSlides/notesSlide']:
            root=ET.fromstring(z.read(f'ppt/{part}{i}.xml'))
            assert len(''.join(root.itertext()).strip())>10
files=[p for prefix in ['sim','sim3d','tools','tests'] for p in Path(prefix).glob('*.py')]
files += [Path('run_demo.py'),Path('requirements.txt'),*Path('tools').glob('*.sh'),*Path('tools').glob('*.mjs'),*folder.glob('*')]
manifest={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files) if p.is_file() and p.name!='manifest.json' and (p.parent!=folder or p.suffix in {'.json','.mp4','.png','.html','.txt'})}
(folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
print('Verified',len(manifest),'files')
