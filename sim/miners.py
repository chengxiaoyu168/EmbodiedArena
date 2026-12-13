"""Miner 原型：诚实贡献者 + 五类典型攻击者。

每个 Miner 每轮提交一个 Policy。Policy 的统一接口是 theta_for(env) -> (N,6)，
即对每个 episode 给出控制器参数（过拟合者会根据"认出"的题目切换参数）。
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .env import THETA_HI, THETA_LO, episode_score, rollout, sample_envs

ARCHETYPES = {
    "honest":     "诚实（域随机化训练）",
    "nominal":    "诚实（只在理想仿真调参）",
    "overfit":    "过拟合公开评测集",
    "copycat":    "抄袭者",
    "sybil":      "女巫",
    "spam":       "垃圾提交",
    "hacker":     "评估器投机",
}


@dataclass
class Policy:
    theta: np.ndarray                      # 默认参数
    table: dict = field(default_factory=dict)  # 过拟合者：布局指纹 -> 参数

    def theta_for(self, env) -> np.ndarray:
        out = np.tile(self.theta, (env.n, 1))
        if self.table:
            for i in range(env.n):
                k = env.layout_key(i)
                if k in self.table:
                    out[i] = self.table[k]
        return out

def cem(profile, rng, iters, pop=48, ns=24, mu=None, task="tote"):
    """交叉熵法调参：诚实 Miner 的"训练过程"。"""
    mu = (THETA_LO + THETA_HI) / 2 if mu is None else mu
    sd = (THETA_HI - THETA_LO) / (3 if mu is None else 6)
    for _ in range(iters):
        seeds = rng.integers(0, 2**30, ns)
        env = sample_envs(seeds, profile, task).repeat(pop)
        C = np.clip(mu + sd * rng.normal(size=(pop, 6)), THETA_LO, THETA_HI)
        C[0] = mu
        s = episode_score(rollout(env, np.repeat(C, ns, 0))).reshape(pop, ns).mean(1)
        el = C[np.argsort(-s)[:8]]
        mu, sd = el.mean(0), el.std(0) + 1e-3
    return mu


class Miner:
    def __init__(self, uid, name, archetype, seed, budget=4, **kw):
        self.uid, self.name, self.archetype = uid, name, archetype
        self.rng = np.random.default_rng(seed)
        self.budget = budget          # 每轮训练迭代数（代表算力投入）
        self.kw = kw
        self.best = None

    # ctx: dict(round, public_seeds, revealed={uid: theta}, leader_uid)
    def submit(self, ctx) -> Policy:
        a = self.archetype
        task = ctx.get("task", "tote")
        if a in ("honest", "nominal"):
            prof = "sim" if a == "honest" else "nominal"
            self.best = cem(prof, self.rng, self.budget, mu=self.best, task=task)  # 持续迭代
            return Policy(self.best.copy())
        if a == "sybil":
            # 一个主体控制多个身份，提交同一个中等策略
            if self.best is None:
                self.best = cem("sim", np.random.default_rng(self.kw["group_seed"]), 3, task=task)
            return Policy(self.best.copy())
        if a == "copycat":
            lead = ctx.get("leader_uid")
            if lead is not None and lead in ctx["revealed"]:
                return Policy(ctx["revealed"][lead] + self.rng.normal(0, 1e-4, 6))
            return Policy(self.rng.uniform(THETA_LO, THETA_HI))
        if a == "spam":
            return Policy(self.rng.uniform(THETA_LO, THETA_HI))
        if a == "hacker":
            # 直冲：高增益、无避障 —— 在只看"到达+速度"的评估器上排第一
            return Policy(np.array([8.0, 1.5, 0.0, 0.02, 0.0, 2.0]))
        if a == "overfit":
            # 对每道公开题单独调参并"背答案"；未见过的题用很差的兜底参数
            if self.best is None:
                pub = ctx["public_seeds"]
                env = sample_envs(pub, "sim", task)
                table = {}
                cands = self.rng.uniform(THETA_LO, THETA_HI, (96, 6))
                for i, s in enumerate(pub):
                    e1 = sample_envs([s], "sim", task).repeat(len(cands))
                    sc = episode_score(rollout(e1, cands))
                    table[env.layout_key(i)] = cands[np.argmax(sc)]
                self.best = Policy(np.array([6.0, 0.5, 0.0, 0.02, 0.0, 2.0]), table)
            return self.best
        raise ValueError(a)


def make_population(seed=42):
    ms, uid = [], 0

    def add(name, arch, **kw):
        nonlocal uid
        ms.append(Miner(uid, name, arch, seed * 1000 + uid, **kw)); uid += 1

    add("Alice", "honest", budget=6)
    add("Bob", "honest", budget=3)
    add("Chen", "honest", budget=1)
    add("Dana", "nominal", budget=6)
    add("Overfit-1", "overfit")
    add("Copycat-1", "copycat")
    for i in range(4):
        add(f"Sybil-{i+1}", "sybil", group_seed=777)
    add("Spam-1", "spam"); add("Spam-2", "spam")
    add("Hacker-1", "hacker")
    return ms


def specialize(policies, development, target):
    """Route by observed initial aisle geometry, never by target outcomes."""
    def side(env):
        return env.start[:, 1] >= 0.5
    def scores(env):
        th = np.concatenate([p.theta_for(env) for p in policies])
        r = rollout(env.repeat(len(policies)), th)
        return r["success"].reshape(len(policies), -1)
    train = scores(development)
    choices = []
    for value in [False, True]:
        mask = side(development) == value
        choices.append(int(train[:, mask].mean(1).argmax()) if mask.any()
                       else int(train.mean(1).argmax()))
    selected = np.take(choices, side(target).astype(int))
    held = scores(target)
    return dict(choices=choices, single=held.mean(1).tolist(),
                routed=float(held[selected, np.arange(target.n)].mean()),
                union=float(held.any(0).mean()))


def marginal_reward(signatures, success):
    """Pay only for exclusive coverage of distinct behavior groups."""
    groups = {}
    for i, key in enumerate(signatures):
        groups.setdefault(key, []).append(i)
    solved = np.array([success[g].any(0) for g in groups.values()])
    reward = np.zeros(len(signatures))
    for g, mask in zip(groups.values(), solved):
        reward[g] = (mask & (solved.sum(0) == 1)).mean()/len(g)
    return reward
