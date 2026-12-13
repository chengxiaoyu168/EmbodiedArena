"""子网协议层：任务悬赏 → Miner 提交 → Validator 评估 → 防作弊 → Yuma 共识 → 结算 → 真机验收回写。

8 道防线可单独开关（用于消融实验）：
  defenses=False : "天真子网"——公开固定评测集、只看到达与速度、无去重、权重按质押加权平均、无审计、无红队
  defenses=True  : 本方案——全部 8 道防线
  defenses=set() : 任意组合，元素取自 DEFENSES
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np

from .env import TASKS, episode_score, rollout, sample_envs, seed_from
from .proof import audit, challenge, commit, reveal, receipts, winner
from .miners import make_population
from .redteam import make_scouts, verify

# 防线 → (中文名, 主要针对的攻击)
DEFENSES = {
    "private_seeds": ("逐轮私有种子", "过拟合公开评测集"),
    "safety": ("安全硬约束", "评估器投机"),
    "robust": ("鲁棒性惩罚", "仿真到真机掉链子"),
    "copy_detect": ("行为指纹查抄袭", "抄袭"),
    "sybil_split": ("女巫聚类均分", "女巫"),
    "consensus_clip": ("共识裁剪", "验证者合谋"),
    "audit": ("评测审计抽查", "验证者偷懒抄权重"),
    "redteam": ("红队对抗池 + 互补奖励", "同质化 / 未知弱点"),
}
REDTEAM_SHARE = 0.06                # 红队赛道占每轮排放的比例（从矿工份额中划出）

EMISSION_PER_ROUND = 100.0          # 每轮子网排放（alpha 代币）
SPLIT = dict(miners=0.41, validators=0.41, owner=0.18)
REG_BURN = 1.0                      # 每个 UID 每轮的注册/占位成本


def tseed(task, *parts):
    """按任务派生种子（tote 任务保持与早期版本一致的种子）。"""
    return seed_from(*parts) if task == "tote" else seed_from(task, *parts)


def fp_seeds(task):
    return [tseed(task, "fingerprint", i) for i in range(8)]


def public_seeds(task):
    return [tseed(task, "public-benchmark", i) for i in range(32)]


PUBLIC_SEEDS = public_seeds("tote")


# ---------------------------------------------------------------- 任务规格
@dataclass
class TaskSpec:
    site: str
    task_name: str
    n_obstacles: int
    sla_success: float
    sla_collision: float
    bounty_usd: float
    days: int
    task: str = "tote"


def parse_work_order(text: str, task: str = "tote") -> TaskSpec:
    """自然语言工单 → 结构化任务规格（生产环境由 LLM 解析 + schema 校验，这里用规则演示）。"""
    num = lambda p, d: float(m.group(1)) if (m := re.search(p, text)) else d
    return TaskSpec(
        site=(re.match(r"(\S+?)[：:]", text) or [None, "未知站点"])[1],
        task_name=TASKS[task]["name"],
        n_obstacles=int(num(r"(\d+)\s*个货架", 4)),
        sla_success=num(r"成功率\s*[≥>=]+\s*(\d+)%", 70) / 100,
        sla_collision=num(r"碰撞率\s*[≤<=]+\s*(\d+)%", 8) / 100,
        bounty_usd=num(r"(\d+)\s*美元", 5000),
        days=int(num(r"(\d+)\s*天", 14)),
        task=task,
    )


# ---------------------------------------------------------------- Validator
class Validator:
    def __init__(self, vid, name, stake, colluding_with=None, lazy=False):
        self.vid, self.name, self.stake = vid, name, stake
        self.secret = f"vsecret-{vid}"
        self.colluding_with = colluding_with or []
        self.lazy = lazy          # 偷懒：不跑仿真，直接抄上一轮的共识权重

    def evaluate(self, rnd, policies, D, lam=0.3, n_seeds=64, task="tote", adv_seeds=None, nonce=None):
        """返回 (score, 归一化权重, 对抗题池解出率)。D：启用的防线集合。"""
        if "private_seeds" in D:   # 每轮、每个验证者私有的新种子：无法被提前背题
            seeds = [tseed(task, self.secret, nonce, rnd, i) for i in range(n_seeds)]
        else:                      # 公开固定评测集
            seeds = public_seeds(task)
        safety = "safety" in D
        env = sample_envs(seeds, "sim", task)
        M, n = len(policies), len(seeds)
        th = np.concatenate([p.theta_for(env) for p in policies])
        res = rollout(env.repeat(M), th, collision_terminates=safety)
        s = episode_score(res, safety=safety).reshape(M, n)
        self.receipt = receipts(seeds, s)
        score = s.mean(1) - (lam * s.std(1) if "robust" in D else 0)   # 鲁棒性惩罚
        w = np.maximum(score - 0.1, 0)                                  # 低于质量地板 => 0
        adv_rate = None
        if adv_seeds:              # 互补奖励：解出"榜首解不了的场景"越多，权重越高（最多翻倍）
            e2 = sample_envs(adv_seeds, "sim", task)
            r2 = rollout(e2.repeat(M), np.concatenate([p.theta_for(e2) for p in policies]))
            adv_rate = (r2["success"] & ~r2["collided"]).reshape(M, -1).mean(1)
            w = w * (1 + adv_rate)
        if self.colluding_with:                                         # 合谋：给自家矿工刷分
            w[self.colluding_with] += 1.0 * w.sum() / len(self.colluding_with)
        return score, w / (w.sum() + 1e-12), adv_rate


# ---------------------------------------------------------------- 防作弊
def fingerprints(policies, task="tote"):
    env = sample_envs(fp_seeds(task), "nominal", task)
    big = env.repeat(len(policies))
    th = np.concatenate([p.theta_for(env) for p in policies])
    tr = rollout(big, th, record=True, rec_every=10, collision_terminates=False)["traj"]
    return tr.reshape(len(policies), env.n, -1, 2)


def fp_dist(a, b):
    return float(np.linalg.norm(a - b, axis=-1).mean())


class Registry:
    """行为指纹登记簿：记录每种行为第一次出现的轮次和 UID（用于判定抄袭先后）。"""
    def __init__(self, thr=0.003):
        self.entries, self.thr = [], thr   # [(fp, round, owners:set)]

    def match(self, fp):
        for e in self.entries:
            if fp_dist(fp, e[0]) < self.thr:
                return e
        return None


def anti_gaming(rnd, fps, registry, thr=0.003, copy=True, split=True):
    """返回每个 UID 的权重乘子 + 事件日志。"""
    M = len(fps); mult = np.ones(M); events = []
    # 1) 抄袭：行为与"别人更早登记"的指纹一致 → 清零
    owners_now = {}
    for j in range(M):
        e = registry.match(fps[j])
        if copy and e is not None and j not in e[2] and e[1] < rnd:
            mult[j] = 0; events.append(("copycat", j, sorted(e[2])))
        owners_now[j] = e
    # 2) 同轮行为聚类：多个 UID 行为一致 → 视作一个主体，奖励均分
    seen = set()
    for j in range(M):
        if not split or j in seen or mult[j] == 0:
            continue
        cl = [k for k in range(M) if mult[k] > 0 and fp_dist(fps[j], fps[k]) < thr]
        seen.update(cl)
        if len(cl) > 1:
            mult[cl] /= len(cl); events.append(("sybil-cluster", j, cl))
    # 登记新指纹
    for j in range(M):
        e = owners_now[j]
        if e is None:
            e2 = registry.match(fps[j])
            if e2 is None:
                registry.entries.append((fps[j], rnd, {j}))
            elif e2[1] == rnd:
                e2[2].add(j)
    return mult, events


# ---------------------------------------------------------------- 共识与排放
def weighted_median(x, w):
    o = np.argsort(x); cw = np.cumsum(w[o]) / w.sum()
    return x[o][np.searchsorted(cw, 0.5)]


def yuma(W, S, clip=True):
    """简化版 Yuma 共识：按质押加权中位数裁剪偏离共识的权重。"""
    if S.sum() <= 0:
        return np.zeros(W.shape[1]), np.zeros(len(S)), np.zeros(len(S))
    S = S / S.sum()
    if clip:                # 零质押（被审计作废）的验证者在加权中位数里权重为 0，自然不起作用
        c = np.array([weighted_median(W[:, j], S) for j in range(W.shape[1])])
        Wc = np.minimum(W, c)
    else:
        Wc = W
    inc = S @ Wc; inc = inc / (inc.sum() + 1e-12)
    tot = W.sum(1)
    agree = np.where(tot > 0, Wc.sum(1) / np.maximum(tot, 1e-12), 0.0)   # 每个验证者与共识的一致度
    div = S * agree; div = div / div.sum() if div.sum() > 0 else S
    return inc, div, agree


# ---------------------------------------------------------------- 主循环
def run_subnet(defenses=True, rounds=6, seed=42, lam=0.3, task="tote", replay=True):
    D = set(DEFENSES) if defenses is True else (set() if defenses is False else set(defenses))
    miners = make_population(seed)
    M = len(miners)
    scouts = make_scouts(M, seed) if "redteam" in D else []
    sybil_uids = [m.uid for m in miners if m.archetype == "sybil"]
    vals = [Validator(0, "V-Alpha", 35), Validator(1, "V-Beta", 25),
            Validator(2, "V-Gamma", 20), Validator(3, "V-Shady", 20, colluding_with=sybil_uids),
            Validator(4, "V-Lazy", 15, lazy=True)]
    S = np.array([v.stake for v in vals], float)
    registry = Registry()
    ctx = dict(public_seeds=public_seeds(task), revealed={}, leader_uid=None, task=task)
    hist = dict(score=[], incentive=[], miner_emis=[], val_emis=[], events=[], agree=[],
                scout_emis=[], scout_ok=[], scout_bad=[], pool=[], adv_rate=[])
    prev_inc = np.full(M, 1.0 / M)
    seen, layouts, log = set(), {}, []
    for r in range(rounds):
        ctx["round"] = r
        pols = [m.submit(ctx) for m in miners]
        salts = [challenge(task, r, (seed,j) if replay else None) for j in range(M)]
        commits = [commit(p,task,r,j,salts[j]) for j,p in enumerate(pols)]
        nonce = challenge(task, r, seed if replay else None)
        record = dict(commits=commits, salts=salts, nonce=nonce, audit=[], near=[], reveals=[])
        log.append(record)
        for j,p in enumerate(pols):
            try:
                reveal(commits[j],p,task,r,j,salts[j])
            except ValueError:
                record["rejected"] = j
                raise
            record["reveals"].append(dict(theta=p.theta.tolist(),table={k:v.tolist() for k,v in p.table.items()}))
        # 红队：针对上一轮榜首提交场景，验证后组成本轮对抗题池
        pool, ok, bad = [], {}, {}
        if scouts and ctx["leader_uid"] is not None:
            subs = {sc.uid: sc.submit(ctx) for sc in scouts}
            pool, ok, bad = verify(subs, ctx["revealed"][ctx["leader_uid"]], task, seen, layouts, record["near"])
        record["pool"] = pool
        scores, W, adv = [], [], []
        for v in vals:
            if v.lazy:             # 偷懒验证者：不评测，照抄上一轮共识（commit-reveal 下只能拿到上一轮的）
                base = prev_inc if prev_inc.sum() > 0 else np.ones(M)   # 上一轮全零时退化为均匀
                scores.append(np.full(M, np.nan)); W.append(base / base.sum())
                continue
            sc_, w_, a_ = v.evaluate(r, pols, D, lam, task=task, adv_seeds=pool or None, nonce=nonce)
            scores.append(sc_); W.append(w_)
            if a_ is not None:
                adv.append(a_)
        scores, W = np.array(scores), np.array(W)
        ev = []
        if "copy_detect" in D or "sybil_split" in D:
            mult, ev = anti_gaming(r, fingerprints(pols, task), registry,
                                   copy="copy_detect" in D, split="sybil_split" in D)
            W = W * mult; W = W / (W.sum(1, keepdims=True) + 1e-12)
        S_used = S.copy()
        if "audit" in D:
            draw = challenge(task, r, ("audit", seed) if replay else None)
            record["draw"] = draw
            for v in vals:
                seeds = ([tseed(task, v.secret, nonce, r, i) for i in range(64)]
                         if "private_seeds" in D else public_seeds(task))
                claimed = getattr(v, "receipt", None)
                check = audit(pols, seeds, claimed, task, "safety" in D, .1, (draw,v.vid))
                record["audit"].append(dict(uid=v.vid,seeds=seeds,hashes=claimed,**check))
                if not check["ok"]:
                    S_used[v.vid] = 0.0
                    ev.append(("audit", v.vid, []))
        inc, div, agree = yuma(W, S_used, clip="consensus_clip" in D)
        for v in vals:
            if S_used[v.vid] == 0:
                agree[v.vid] = 0.0
        hist["events"].append(ev)
        red_share = REDTEAM_SHARE if pool and S_used.sum() else 0.0
        em_m = EMISSION_PER_ROUND * (SPLIT["miners"] - red_share) * inc - REG_BURN
        em_v = EMISSION_PER_ROUND * SPLIT["validators"] * div
        tot_ok = sum(ok.values())
        hist["scout_emis"].append([EMISSION_PER_ROUND * red_share * ok.get(sc.uid, 0) / tot_ok - REG_BURN
                                   if tot_ok else -REG_BURN for sc in scouts])
        hist["scout_ok"].append([ok.get(sc.uid, 0) for sc in scouts])
        hist["scout_bad"].append([bad.get(sc.uid, 0) for sc in scouts])
        hist["pool"].append(len(pool))
        hist["adv_rate"].append(np.mean(adv, 0) if adv else np.full(M, np.nan))
        hist["score"].append(np.nanmean(scores, 0)); hist["incentive"].append(inc)
        hist["miner_emis"].append(em_m); hist["val_emis"].append(em_v); hist["agree"].append(agree)
        # reveal：本轮参数公开（开源沉淀），下一轮抄袭者会抄领头者，红队会针对领头者找难例
        ctx["revealed"] = {m.uid: p.theta for m, p in zip(miners, pols)}
        ctx["leader_uid"] = winner(inc[None,:])
        prev_inc = inc.copy()
    for k in ["score", "incentive", "miner_emis", "val_emis", "agree", "scout_emis", "scout_ok",
              "scout_bad", "pool", "adv_rate"]:
        hist[k] = np.array(hist[k])
    return dict(proofs=log, miners=miners, validators=vals, scouts=scouts, policies=pols, hist=hist,
                defended=(D == set(DEFENSES)), defenses=sorted(D))


def public_vs_private(policies, task="tote", rnd=99):
    """同一批最终策略：公开评测集得分 vs 私有新种子得分（过拟合检测）。"""
    def sc(seeds):
        env = sample_envs(seeds, "sim", task)
        res = rollout(env.repeat(len(policies)),
                      np.concatenate([p.theta_for(env) for p in policies]))
        return episode_score(res).reshape(len(policies), -1).mean(1)
    return sc(public_seeds(task)), sc([tseed(task, "fresh", rnd, i) for i in range(64)])


def acceptance_test(policy, spec: TaskSpec, n=60, profile="real"):
    """需求方真机验收（这里用 real 档位模拟真机偏差）。"""
    env = sample_envs([tseed(spec.task, "customer-site", i) for i in range(n)], profile, spec.task)
    res = rollout(env, policy.theta_for(env))
    succ, coll = res["success"].mean(), res["collided"].mean()
    return dict(success=float(succ), collision=float(coll),
                passed=bool(succ >= spec.sla_success and coll <= spec.sla_collision))
