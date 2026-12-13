"""Local, replayable commitments and blind audit of per-scenario score hashes."""
import hashlib
import json
import secrets
from math import ceil

import numpy as np

from .env import sample_envs, rollout, episode_score, seed_from


def digest(obj):
    raw = json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def commit(policy, task, rnd, uid, salt):
    return digest(["ea/0.2", task, rnd, "policy", uid, policy.theta.tolist(),
                   {k: v.tolist() for k, v in policy.table.items()}, salt])


def reveal(expected, policy, task, rnd, uid, salt):
    if not secrets.compare_digest(expected, commit(policy, task, rnd, uid, salt)):
        raise ValueError("COMMIT_MISMATCH")


def challenge(task, rnd, seed=None):
    return secrets.token_hex(24) if seed is None else digest(["replay", task, rnd, seed])


def receipts(seeds, scores):
    return [digest([int(seed), col.round(8).tolist()]) for seed, col in zip(seeds, scores.T)]


def audit(policies, seeds, claimed, task, safety, fraction, nonce):
    if not 0 <= fraction <= 1:
        raise ValueError("invalid rate")
    n = ceil(len(seeds)*fraction)
    if not n:
        return dict(ok=True, reason="off", indices=[])
    if not claimed or len(claimed) != len(seeds):
        return dict(ok=False, reason="missing", indices=[])
    ix = np.random.default_rng(seed_from("sample",nonce)).permutation(len(seeds))[:n].tolist()
    selected = [seeds[i] for i in ix]
    env = sample_envs(selected, "sim", task)
    th = np.concatenate([p.theta_for(env) for p in policies])
    res = rollout(env.repeat(len(policies)), th, collision_terminates=safety)
    hashes = receipts(selected, episode_score(res, safety=safety).reshape(len(policies),n))
    ok = hashes == [claimed[i] for i in ix]
    return dict(ok=ok, reason="matched" if ok else "mismatch", indices=ix)


def winner(incentive):
    totals = incentive.sum(axis=0)
    if totals.max() <= 0:
        return None
    return int(np.lexsort((np.arange(len(totals)), -incentive[-1], -totals))[0])
