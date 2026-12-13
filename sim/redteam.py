"""红队矿工（场景矿工）：第二条贡献赛道。

职责：提交"能让上一轮榜首失败"的场景，并附上一个能解开该场景的见证策略（solvability witness）。
验证规则（每个验证者独立复算，结果确定、一致）：
  1. 上一轮榜首的公开策略在该场景上失败；
  2. 红队给出的见证策略在该场景上安全送达（成功且无碰撞）——证明场景可解，杜绝"无解场景"刷分；
  3. 同一场景只计一次。
通过验证的场景进入本轮的"对抗题池"：验证者用它给所有策略加试，解出榜首解不了的场景的策略获得互补奖励。
这让不写控制算法的人（现场工程师、数据/仿真工程师）也能通过"找难例"参与协作，并持续给评测集补充对抗样本。
"""
from __future__ import annotations

import numpy as np

from .env import THETA_HI, THETA_LO, rollout, sample_envs

MAX_SUBMIT = 8        # 每个红队每轮最多提交的场景数
POOL_CAP = 16         # 每轮对抗题池上限


def solves(env, theta):
    r = rollout(env, theta)
    return r["success"] & ~r["collided"]


class Scout:
    """kind = "scout"：认真找难例；kind = "junk"：随手提交随机场景 + 随机"见证"（不可解或见证无效）。"""

    def __init__(self, uid, name, kind, seed):
        self.uid, self.name, self.kind = uid, name, kind
        self.archetype = "redteam" if kind == "scout" else "redjunk"
        self.rng = np.random.default_rng(seed)

    def submit(self, ctx):
        task = ctx["task"]
        lead = ctx.get("leader_uid")
        if lead is None or lead not in ctx["revealed"]:
            return []
        if self.kind == "junk":
            return [dict(seed=int(s), witness=self.rng.uniform(THETA_LO, THETA_HI))
                    for s in self.rng.integers(0, 2**30, MAX_SUBMIT)]
        leader = ctx["revealed"][lead]
        cands = self.rng.integers(0, 2**30, 160)
        env = sample_envs(cands, "sim", task)
        fail = np.where(~solves(env, leader))[0]
        # 见证策略候选：其他矿工公开的策略 + 随机参数
        pool = [th for uid, th in ctx["revealed"].items() if uid != lead]
        pool = np.array(pool + list(self.rng.uniform(THETA_LO, THETA_HI, (24, 6))))
        out = []
        for i in fail[:24]:
            e1 = sample_envs([cands[i]], "sim", task).repeat(len(pool))
            ok = np.where(solves(e1, pool))[0]
            if len(ok):
                out.append(dict(seed=int(cands[i]), witness=pool[ok[0]].copy()))
            if len(out) >= MAX_SUBMIT:
                break
        return out


def verify(subs_by_scout, leader_theta, task, history=None, layouts=None, near=None):
    """返回 (对抗题池 seeds, 每个红队的有效场景数, 每个红队的被拒数)。"""
    valid, n_ok, n_bad, seen = [], {}, {}, set()
    if history is not None:
        seen = history
    for uid, subs in subs_by_scout.items():
        n_ok[uid], n_bad[uid] = 0, max(0,len(subs)-MAX_SUBMIT)
        for sub in subs[:MAX_SUBMIT]:
            s = sub["seed"]
            if s in seen or len(valid) >= POOL_CAP:
                n_bad[uid] += 1
                continue
            env = sample_envs([s], "sim", task)
            if solves(env, leader_theta)[0] or not solves(env, sub["witness"])[0]:
                n_bad[uid] += 1
                continue
            if layouts is not None:
                key = tuple(np.concatenate([env.start[0], env.goal[0], env.obs[0].ravel()]).round(1))
                if key in layouts and near is not None:
                    near.append((s, layouts[key]))
                layouts.setdefault(key, s)
            seen.add(s); valid.append(s); n_ok[uid] += 1
    return valid[:POOL_CAP], n_ok, n_bad


def make_scouts(start_uid, seed=42):
    return [Scout(start_uid, "Scout-1", "scout", seed * 7 + 1),
            Scout(start_uid + 1, "RedJunk-1", "junk", seed * 7 + 2)]
