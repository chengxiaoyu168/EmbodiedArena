"""Check claims, signatures and recorded commitments before making a submission."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
from sim.miners import Policy
from sim.proof import audit, reveal
from sim.settlement import resolve
from sim.protocol import TaskSpec

folder=Path(sys.argv[1])
for path in sorted(folder.glob('*-proof.json')):
    results=json.loads(path.with_name(path.name.replace('-proof','')).read_text())
    proof=json.loads(path.read_text())
    task=results['task']
    assert len(proof)==6
    used=set()
    for rnd,rec in enumerate(proof):
        assert not used.intersection(rec['pool'])
        used.update(rec['pool'])
        policies=[]
        for i,obj in enumerate(rec['reveals']):
            policy=Policy(np.array(obj['theta']),{k:np.array(v) for k,v in obj["table"].items()})
            reveal(rec["commits"][i],policy,task,rnd,i,rec["salts"][i])
            policies.append(policy)
        assert len(rec['audit'])==5
        for item in rec['audit']:
            check=audit(policies,item["seeds"],item['hashes'],task,True,.1,(rec['draw'],item['uid']))
            assert all(check[k]==item[k] for k in check)
    o=results['on']
    spec=TaskSpec(**results["spec"])
    s=resolve(o,spec,results['reviews'])
    assert s==o["settlement"]
    if s['released']:
        assert round(sum(s['miners'].values())+sum(s['validators'].values())+s['insurance']+s['protocol'],2)==spec.bounty_usd
    print(path.name,s['status'])
