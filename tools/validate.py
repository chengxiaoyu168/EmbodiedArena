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
    sections=re.split('^## ',Path('docs/路演文案.md').read_text(),flags=re.M)[1:7]
    assert len(sections)==6
    assert len([n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide[0-9]+.xml',n)])==11
    for i in range(1,12):
        for part in ['slides/slide','notesSlides/notesSlide']:
            root=ET.fromstring(z.read(f'ppt/{part}{i}.xml'))
            assert len(''.join(root.itertext()).strip())>10
        if i in (4,5,9,10,11):
            targets={r.attrib['Id']:r.attrib['Target'] for r in ET.fromstring(z.read(f'ppt/slides/_rels/slide{i}.xml.rels')) if r.attrib.get('TargetMode')=='External'}
            clicks=ET.fromstring(z.read(f'ppt/slides/slide{i}.xml')).findall('.//{*}hlinkClick')
            urls=[targets[next(v for k,v in a.attrib.items() if k.endswith('}id'))] for a in clicks]
            assert len(urls)==(2 if i==10 else 1)
            if i==4: assert urls[0].endswith('/arena?task=crossing&lang=zh#arena')
            if i==5: assert urls[0].endswith('/?lang=zh#arena')
        if i<=6:
            for para in sections[i-1].strip().split('\n\n')[1:]:
                assert para in ''.join(root.itertext()),(i,para)
files=[p for prefix in ['sim','sim3d','tools','tests'] for p in Path(prefix).glob('*.py')]
files += [Path('run_demo.py'),Path('requirements.txt'),*Path('tools').glob('*.sh'),*Path('tools').glob('*.mjs'),*folder.glob('*')]
manifest={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files) if p.is_file() and p.name!='manifest.json' and (p.parent!=folder or p.suffix in {'.json','.mp4','.png','.html','.txt'})}
(folder/'manifest.json').write_text(json.dumps(manifest,indent=2))
print('Verified',len(manifest),'files')
