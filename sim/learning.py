"""Paired red-team experiment. Each arm spends 2560 2D episodes after warm-up."""
import json
import time
from pathlib import Path
import numpy as np
from .env import THETA_HI, THETA_LO, rollout, sample_envs, seed_from, episode_score
from .miners import cem
from sim3d.world import run3d

TASK = "crossing"


def evaluate(batch, seeds, profile="sim"):
    env = sample_envs(seeds, profile, TASK).repeat(len(batch))
    r = rollout(env, np.repeat(batch, len(seeds), axis=0))
    return tuple(a.reshape(len(batch), -1) for a in
                 (r["success"], r["collided"], episode_score(r)))


def experiment(seed):
    start = time.perf_counter()
    def ids(group, n):
        return [seed_from("learning", TASK, seed, group, i) for i in range(n)]
    rng = np.random.default_rng(seed)
    # Record all scenes consumed by the shared CEM warm-up.
    warm = []
    class Traced:
        def integers(self, *args, **kw):
            a = rng.integers(*args, **kw)
            warm.extend(a.tolist())
            return a
        normal = rng.normal
    base = cem("sim", Traced(), 3, task=TASK)
    witness = np.clip(base + rng.normal(size=(3, 6)) * (THETA_HI-THETA_LO)*.15,
                      THETA_LO, THETA_HI)
    def find(group):
        scenes = ids(group, 160)
        ok = evaluate(np.vstack([base, witness]), scenes)[0]
        return [(s, int(np.argmax(ok[1:, j]))) for j, s in enumerate(scenes)
                if not ok[0,j] and any(ok[1:,j])]
    pairs = find("search")
    hard = find("test-hard")
    train = set(warm + ids("search",160) + ids("ordinary", 80))
    test = set(ids("test-hard",160)+ids("simple",96)+ids("shift",96)+ids("3d",30))
    assert train.isdisjoint(test)
    # Same 32 candidate perturbations across arms per step.
    draws = rng.normal(size=(2,32,6))
    def fit(red):
        mu = base.copy()
        for i in range(2):
            scenes = ids("ordinary",80)[40*i:40*i+40]
            if red:
                chosen = [s for s,_ in pairs[6*i:6*i+6]]
                scenes = scenes[:30-len(chosen)] + chosen
            batch = np.clip(mu + draws[i]*(THETA_HI-THETA_LO)*(.12/(i+1)), THETA_LO, THETA_HI)
            batch[0] = mu
            score = evaluate(batch, scenes)[2].mean(1)
            mu = batch[score.argsort()[-5:]].mean(0)
        return mu
    policies = np.array([fit(False), fit(True)])
    out = dict(seed=seed, start=base.tolist(), trained=policies.tolist(), witnesses=witness.tolist(),
               used=pairs[:12], unseen=True, hard_n=len(hard), budget=[2560,2560])
    for name, scenes, profile in [('ordinary',ids('simple',96),'sim'),
                                  ('hard',[s for s,_ in hard],'sim'),('shift',ids('shift',96),'real')]:
        if not scenes:
            out[name] = None
            continue
        ok, coll, _ = evaluate(policies, scenes, profile)
        out[name] = dict(success=ok.mean(1).tolist(), collision=coll.mean(1).tolist(),
                         unique=(ok & ~ok[::-1]).sum(1).tolist(), union=int(ok.any(0).sum()))
    env = sample_envs(ids("3d",30),"real",TASK)
    labels = [[run3d(env,i,p,"real",TASK)["status"] for i in range(30)] for p in policies]
    out['3d'] = dict(labels=labels, **{k:[a.count(k)/30 for a in labels] for k in ['success','collision']})
    out['seconds'] = time.perf_counter()-start
    return out


if __name__ == '__main__':
    import sys
    seed = int(sys.argv[1])
    result = experiment(seed)
    Path(sys.argv[2],f'learning-{seed}.json').write_text(json.dumps(result,indent=2))
    print(seed,result['seconds'],result['hard_n'])
