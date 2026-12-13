"""消融实验：全部防线 / 逐一关掉某一道 / 全部关闭，看哪种作弊会"复活"。"""
from __future__ import annotations

import numpy as np

from .proof import winner
from .protocol import DEFENSES, acceptance_test, run_subnet

ATTACK = ("overfit", "copycat", "sybil", "spam", "hacker")
ARCH_CN = {"overfit": "过拟合", "copycat": "抄袭", "sybil": "女巫", "spam": "垃圾提交", "hacker": "评估器投机"}


def metrics(run, spec):
    h, ms = run["hist"], run["miners"]
    net = h["miner_emis"].sum(0)
    gross = net + h["miner_emis"].shape[0]          # 加回每轮 1 α 的注册燃烧
    att = sum(gross[m.uid] for m in ms if m.archetype in ATTACK)
    hon = sum(gross[m.uid] for m in ms if m.archetype not in ATTACK)
    by_arch = {a: float(sum(net[m.uid] for m in ms if m.archetype == a))
               for a in ("honest", "nominal") + ATTACK}
    by_arch_gross = {a: float(sum(gross[m.uid] for m in ms if m.archetype == a))
                     for a in ("honest", "nominal") + ATTACK}
    hon_net = sorted([net[m.uid] for m in ms if m.archetype == "honest"], reverse=True)
    w = winner(h["incentive"])
    acc = acceptance_test(run["policies"][w], spec) if w is not None else dict(passed=False,success=0,collision=0)
    vd = {v.name: float(h["val_emis"][:, v.vid].sum()) for v in run["validators"]}
    return dict(attack_share=float(att / (att + hon)) if att + hon else None, by_arch=by_arch, by_arch_gross=by_arch_gross,
                winner=ms[w].name if w is not None else None, winner_arch=ms[w].archetype if w is not None else None, accepted=acc["passed"],
                acc_success=acc["success"], acc_collision=acc["collision"],
                honest_earning=int(sum(x > 0 for x in hon_net)),
                honest_top_share=float(max(hon_net[0], 0) / max(sum(max(x, 0) for x in hon_net), 1e-9)),
                val_div=vd)


def run_ablation(spec, base_on=None, base_off=None, task="tote", lam=0.3):
    """base_on/base_off：可复用主流程已经跑过的全开/全关结果，省时间。"""
    rows = []
    rows.append(dict(key="all", label="全部防线开启",
                     **metrics(base_on or run_subnet(True, lam=lam, task=task), spec)))
    for k, (cn, target) in DEFENSES.items():
        run = run_subnet(set(DEFENSES) - {k}, lam=lam, task=task)
        rows.append(dict(key=k, label=f"关掉：{cn}", target=target, **metrics(run, spec)))
    rows.append(dict(key="none", label="全部关闭（天真子网）",
                     **metrics(base_off or run_subnet(False, lam=lam, task=task), spec)))
    for r in rows:
        r["revived"] = revived(r, rows[0])
    return rows


def revived(row, base):
    """相对全开，毛收益（未扣注册燃烧）明显增加的攻击类型。"""
    return [ARCH_CN[a] for a in ATTACK if row["by_arch_gross"][a] - base["by_arch_gross"][a] > 3.0]
