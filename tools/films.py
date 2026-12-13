"""Render from the recorded final reveal without retraining."""
import sys,json
import numpy as np
from pathlib import Path
from sim.miners import Policy
from sim3d.study import video
from sim.proof import commit


def render(folder,task):
    data=json.loads((folder/f'{task}-42.json').read_text())
    record=json.loads((folder/f'{task}-42-proof.json').read_text())[-1]
    policies={}
    for j,(item,m) in enumerate(zip(record['reveals'], data['on']['miners'])):
        p=Policy(np.array(item['theta']),{k:np.array(v) for k,v in item['table'].items()})
        assert commit(p,task,6,j,'delivery')==m['version']
        policies[m['name']]=p
    w=data['on']['winner']
    a=data['groups']['A']['winner']
    video(str(folder),task,(w,policies[w]),(a,policies[a]),('Sybil-1',policies['Sybil-1']))


if __name__=='__main__':
    render(Path(sys.argv[1]),sys.argv[2])
