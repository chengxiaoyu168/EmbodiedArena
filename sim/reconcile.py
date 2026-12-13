"""Counterfactual: reconstruct weights from verified scores in the E4 quality model."""
import json,sys
from pathlib import Path
import numpy as np
from .protocol import yuma


def normalize(quality,accounts):
    weights=np.column_stack([quality[:,:3],np.repeat(quality[:,3:],accounts,1)])
    weights[:,3:]/=accounts
    return weights/weights.sum(1,keepdims=True)


def reconcile(scores, submitted, accounts):
    expected=normalize(scores,accounts)
    mismatch=~np.isclose(submitted,expected,atol=1e-9,rtol=0).all(1)
    return expected,mismatch


def experiment(seed,stake):
    q=np.random.default_rng(seed).uniform(.2,1,(4,4))
    honest=normalize(q,4)
    submitted=np.column_stack([q[:,:3],np.repeat(q[:,3:],4,1)])
    submitted[3,3:]+=submitted[3].sum()/4
    submitted[:,3:]/=4
    submitted/=submitted.sum(1,keepdims=True)
    repaired,flags=reconcile(q,submitted,4)
    def gross(w):
        inc,div,_=yuma(w,np.array([(1-stake)/3]*3+[stake]))
        return float(35*inc[3:].sum()+41*div[3])
    return dict(seed=seed,stake=stake,flagged=np.flatnonzero(flags).tolist(),
                before=gross(submitted)-gross(honest),after=gross(repaired)-gross(honest))


if __name__=="__main__":
    folder=Path(sys.argv[1])
    data=[experiment(i,s) for i in range(42,47) for s in [.2,.4,.6]]
    for x in data:
        rows=json.loads((folder/f"stress-{x['seed']}.json").read_text())["economy"]
        a,b=[r["net"] for r in rows if r["accounts"]==4 and r["stake"]==x['stake']
             and r["cost"]==0 and r["fee"]==r["scale"]==1]
        assert np.isclose(b-a,x["before"]) and x["after"]==0 and x["flagged"]==[3]
    (folder/"reconcile.json").write_text(json.dumps(data,indent=2))
