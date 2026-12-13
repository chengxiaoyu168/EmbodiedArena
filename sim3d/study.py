"""MuJoCo independent 3D review and illustrative video."""
import os
from sim.env import TASKS, sample_envs
from sim.protocol import tseed
from .world import run3d
from .render import compose, record

def eval3d(policy, profile, task, n=30, tag="site3d"):
    env = sample_envs([tseed(task, tag, i) for i in range(n)], profile, task)
    th = policy.theta_for(env)
    st = [run3d(env, i, th[i], profile, task)["status"] for i in range(n)]
    return {k: st.count(k) / n for k in ("success", "collision", "dropped", "timeout")}


def pick_scene(pol_a, pol_b, task, profile="real", tries=40):
    """找一个"本方案冠军成功、天真冠军失败"的客户现场场景用于视频。"""
    for i in range(tries):
        env = sample_envs([tseed(task, "customer-site", i)], profile, task)
        ra = run3d(env, 0, pol_a.theta_for(env)[0], profile, task)["status"]
        if ra != "success":
            continue
        rb = run3d(env, 0, pol_b.theta_for(env)[0], profile, task)["status"]
        if rb != "success":
            return env
    return sample_envs([tseed(task, "customer-site", 0)], profile, task)


def review(policies, task, versions):
    return {name: dict(version=versions[name], n=30,
                       real3d=eval3d(p, "real", task, 30, "site3d"))
            for name,p in policies.items()}


def video(folder, task, on, off, alternative):
    env = pick_scene(on[1], off[1], task)
    panels = []
    for label,p in [("完整规则  "+on[0],on[1]),("公开速度组  "+off[0],off[1]),("对照  "+alternative[0],alternative[1])]:
        panels.append((label,*record(env,0,p.theta_for(env)[0],"real",task=task)))
    import json
    with open(os.path.join(folder, f"film-{task}.json"),"w") as f:
        json.dump(dict(seed=int(env.seeds[0]),results={p[0]:p[-1] for p in panels}),f,ensure_ascii=False)
    compose(panels,os.path.join(folder,f"arena3d_{task}.mp4"),
            TASKS[task]["name"]+"    MuJoCo 3D 压力测试    预选场景回放")
