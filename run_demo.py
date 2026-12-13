"""Rebuild the local subnet experiment, then settle after independent review."""
import argparse
import json
import time
from pathlib import Path
import numpy as np

from sim.protocol import (parse_work_order, acceptance_test, run_subnet, public_seeds,
                          tseed, DEFENSES)
from sim.proof import winner, commit
from sim.env import sample_envs, rollout, episode_score, TASKS
from sim.settlement import resolve
from sim.ablation import ATTACK

WORK_ORDERS = {
    "tote": ("华东3号仓：把料箱从入库口送到分拣工位，途中避开4个货架，"
             "真机成功率≥70%，碰撞率≤8%，预算8000美元，14天交付"),
    "crossing": ("华南冷链中心：AMR 需横穿叉车作业通道，把料箱送到出库口，2台叉车往返作业，"
                 "真机成功率≥70%，碰撞率≤15%，预算12000美元，21天交付"),
    "dense": ("电商前置仓：在8个货架的密集拣选区内配送，地面常有湿滑，负载更重，"
              "真机成功率≥60%，碰撞率≤20%，预算10000美元，21天交付"),
}
def summary(run, spec):
    miners, pols, h = run["miners"], run["policies"], run["hist"]
    idx = winner(h["incentive"])
    weights = h["incentive"].sum(0)
    rows = []
    for m,p,weight in zip(miners,pols,weights):
        acc = acceptance_test(p,spec)
        rows.append(dict(name=m.name, arch=m.archetype, weight=weight, real_passed=acc["passed"],
                         acceptance=acc, version=commit(p,spec.task,len(h["pool"]),m.uid,"delivery"),
                         net=h["miner_emis"][:,m.uid].sum()))
    validators = [dict(name=v.name, dividend=h["val_emis"][:,v.vid].sum()) for v in run["validators"]]
    scouts = [dict(name=v.name, ok=int(h["scout_ok"][:,i].sum()),bad=int(h["scout_bad"][:,i].sum()),
                   net=h["scout_emis"][:,i].sum()) for i,v in enumerate(run["scouts"])]
    gross = h["miner_emis"].sum(0)+len(h["pool"])
    return dict(miners=rows, winner=rows[idx]["name"] if idx is not None else None,
                acceptance=rows[idx]["acceptance"] if idx is not None else None,
                share=float(sum(g for m,g in zip(miners,gross) if m.archetype in ATTACK)/gross.sum()) if gross.sum() else None,
                validators=validators, scouts=scouts, pool=h["pool"].tolist())


def baselines(run,spec,seed):
    pols,miners=run["policies"],run["miners"]
    groups={}
    for key in ("A","B","C"):
        start=time.perf_counter()
        seeds=public_seeds(spec.task) if key=="A" else [tseed(spec.task,"hold",seed,i) for i in range(32)]
        env=sample_envs(seeds,"sim",spec.task)
        r=rollout(env.repeat(len(pols)),np.concatenate([p.theta_for(env) for p in pols]),
                  collision_terminates=key!="A")
        scores=episode_score(r,safety=key!="A").reshape(len(pols),-1)
        w=np.maximum(0,scores.mean(1)-(.3*scores.std(1) if key=="C" else 0)-.1)
        ix=winner(w[None,:])
        groups[key]=dict(winner=miners[ix].name if ix is not None else None,
                         share=sum(x for x,m in zip(w,miners) if m.archetype in ATTACK)/w.sum() if w.sum() else None,
                         seconds=time.perf_counter()-start)
    return groups


def trial(task, seed, folder, use3d=True, films=False, ablate=False, replay=True):
    spec=parse_work_order(WORK_ORDERS[task],task)
    start=time.perf_counter()
    run=run_subnet(task=task,seed=seed,replay=replay)
    elapsed=time.perf_counter()-start
    info=summary(run,spec)
    groups=baselines(run,spec,seed)
    groups["D"]=dict(winner=info["winner"],share=info["share"],seconds=elapsed)
    pols={m.name:p for m,p in zip(run["miners"],run["policies"])}
    versions={m["name"]:m["version"] for m in info["miners"]}
    reviews={}
    if use3d:
        from sim3d.study import review,video
        reviews=review(pols,task,versions)
    info["settlement"]=resolve(info,spec,reviews)
    for row in groups.values():
        name=row["winner"]
        acc=next((x for x in info["miners"] if x["name"]==name),None)
        if name and reviews:
            test=reviews[name]["real3d"]
            row.update(success=test["success"],collision=test["collision"],
                       best=test["success"]==max(x["real3d"]["success"] for x in reviews.values()),
                       passed=acc["real_passed"] and test["success"]>=spec.sla_success and test["collision"]<=spec.sla_collision)
    result=dict(task=task, seed=seed, spec=vars(spec), replay=replay, on=info, groups=groups,
                review_seconds=time.perf_counter()-start-elapsed, reviews=reviews, ablation={})
    if ablate:
        for key in ["private_seeds","sybil_split","audit","copy_detect","consensus_clip","safety","robust","redteam","none"]:
            alt=run_subnet(False if key=="none" else set(DEFENSES)-{key},task=task,seed=seed,replay=replay)
            a=summary(alt,spec)
            result["ablation"][key]=dict(winner=a["winner"],share=a["share"],lazy=a["validators"][-1]["dividend"])
            print(task,key,result["ablation"][key],flush=True)
    prefix=folder/f"{task}-{seed}"
    prefix.with_suffix(".json").write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))
    Path(str(prefix)+"-proof.json").write_text(json.dumps(run["proofs"],ensure_ascii=False,allow_nan=False))
    print(task,seed,groups,info["settlement"],flush=True)
    if films and use3d and info["winner"] and groups["A"]["winner"]:
        w=info["winner"]
        a=groups["A"]["winner"]
        video(str(folder),task,(w,pols[w]),(a,pols[a]),("Sybil-1",pols["Sybil-1"]))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--tasks",default="crossing,tote,dense")
    ap.add_argument("--seed",type=int,default=42)
    ap.add_argument("--output",type=Path,default=Path("runs"))
    for option in ["no3d","films","ablate","fresh","from-cache"]:
        ap.add_argument("--"+option,action="store_true")
    args=ap.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    if not args.from_cache:
        for task in args.tasks.split(","):
            trial(task,args.seed,args.output,not args.no3d,args.films,args.ablate,not args.fresh)
    if args.seed==42:
        from sim.report import build
        build(args.output)
