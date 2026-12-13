"""Replay receipt challenges, consensus economics and pre-action routing."""
import json
import time
import sys
from pathlib import Path
import numpy as np
from .env import sample_envs, rollout, episode_score, seed_from
from .miners import Policy, specialize, marginal_reward
from .protocol import yuma
from .proof import audit, receipts


def audit_study(seed, policy):
    scenes = [seed_from("stress",seed,i) for i in range(64)]
    env = sample_envs(scenes,"sim","crossing")
    hashes = receipts(scenes,episode_score(rollout(env,policy.theta_for(env)))[None,:])
    data = []
    for rate in [0,.05,.1,.2]:
        for kind,n in [("honest",0),("partial",8),("fake",64),("missing",64)]:
            claimed = [] if kind=="missing" else ["wrong"]*n+hashes[n:]
            start = time.perf_counter()
            tests = [audit([policy],scenes,claimed,"crossing",True,rate,(seed,j)) for j in range(10)]
            rejects = sum(not a["ok"] for a in tests)
            data.append(dict(kind=kind,rate=rate,rejected=rejects,trials=len(tests),
                             seconds=time.perf_counter()-start,
                             replays=sum(len(a["indices"]) for a in tests),
                             net=10*(1-rejects/len(tests))-.01*(64-n)))
    return data


def economy(seed):
    # Hold policy quality fixed, duplicate only the last group.
    quality=np.random.default_rng(seed).uniform(.2,1,(4,4))
    for accounts in [1,4,8]:
        for stake in [.2,.4,.6]:
            for collude in [False, True]:
                W=np.column_stack([quality[:,:3],np.repeat(quality[:,3:],accounts,1)])
                if collude:
                    W[3,3:]+=W[3].sum()/accounts
                W[:,3:]/=accounts
                W/=W.sum(1,keepdims=True)
                inc,div,_=yuma(W,np.array([(1-stake)/3]*3+[stake]))
                for fee in [0,.5,1,1.5]:
                    for cost in [0,5]:
                        for scale in [.5,1]:
                            payout=scale*(35*inc[3:].sum()+41*div[3])
                            yield dict(accounts=accounts,stake=stake,collude=collude,fee=fee,cost=cost,
                                       scale=scale,net=payout-accounts*fee-cost)


def run(folder,seed):
    study=json.loads((folder/f"learning-{seed}.json").read_text())
    policies=[Policy(np.array(a)) for a in study["trained"]]
    def sample(k):
        return sample_envs([seed_from("routing",seed,k,i) for i in range(96)],"sim","crossing")
    dev, test=sample("dev"),sample("test")
    routing=specialize(policies,dev,test)
    outcome=np.array([rollout(dev,p.theta_for(dev))["success"] for p in policies])
    routing["marginal"]=marginal_reward(["plain","red"],outcome).tolist()
    routing["duplicate"]=marginal_reward(["plain","red","red"],outcome[[0,1,1]]).tolist()
    return dict(seed=seed,audit=audit_study(seed,policies[0]),economy=list(economy(seed)),routing=routing)


if __name__=="__main__":
    folder=Path(sys.argv[1])
    for seed in range(42,47):
        (folder/f"stress-{seed}.json").write_text(json.dumps(run(folder,seed)))
