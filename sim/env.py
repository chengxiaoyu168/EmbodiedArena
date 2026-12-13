"""轻量 2D 具身任务环境（向量化）。

任务：机器人（质点）把料箱从起点送到目标工位，途中避开货架障碍物。
- 动力学：质量、粘性摩擦、执行器噪声、控制延迟、传感噪声、死区 —— 均可随机化。
- 三种环境档位：
    nominal : 无域随机化（只随机布局），代表"只在理想仿真里调过"的世界
    sim     : 域随机化仿真，Validator 用它打分
    real    : 模拟"真机"——带有仿真里没完全覆盖的偏差（更大延迟、死区、噪声），
              由需求方持有，用于验收与回写
所有函数对一批 episode 并行计算，策略统一表示为参数向量 theta（见 CONTROLLER_PARAMS）。
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

import numpy as np

T = 220            # 最大步数
DT = 0.05
GOAL_TOL = 0.04
R_ROBOT = 0.02
MAX_LAT = 4

# theta = [kp, kd, k_rep, rho, k_tan, umax]
CONTROLLER_PARAMS = ["kp", "kd", "k_rep", "rho", "k_tan", "umax"]
THETA_LO = np.array([0.5, 0.2, 0.0, 0.02, 0.0, 0.3])
THETA_HI = np.array([8.0, 5.0, 0.12, 0.30, 3.0, 2.0])


def seed_from(*parts) -> int:
    """确定性派生种子（模拟 VRF / commit 后才可知的随机数）。"""
    h = hashlib.sha256("|".join(map(str, parts)).encode()).digest()
    return int.from_bytes(h[:8], "little") & 0x7FFFFFFF


@dataclass
class EnvBatch:
    seeds: np.ndarray
    start: np.ndarray      # (N,2)
    goal: np.ndarray       # (N,2)
    obs: np.ndarray        # (N,K,2)
    obs_r: np.ndarray      # (N,K)
    mass: np.ndarray       # (N,)
    fric: np.ndarray       # (N,)
    latency: np.ndarray    # (N,) int
    act_noise: np.ndarray  # (N,)
    obs_noise: np.ndarray  # (N,)
    deadzone: np.ndarray   # (N,)
    obs_amp: np.ndarray = None    # (N,K) 移动障碍沿 y 方向往返的振幅（0 = 静态货架）
    obs_omega: np.ndarray = None  # (N,K)
    obs_phase: np.ndarray = None  # (N,K)

    def __post_init__(self):
        for f in ("obs_amp", "obs_omega", "obs_phase"):
            if getattr(self, f) is None:
                setattr(self, f, np.zeros(self.obs_r.shape))

    @property
    def moving(self):
        return bool((self.obs_amp > 0).any())

    def obs_at(self, t):
        """第 t 步（2D 时间 t*DT）时的障碍物位置。叉车沿 y 方向往返。"""
        if not self.moving:
            return self.obs
        o = self.obs.copy()
        o[..., 1] = np.clip(o[..., 1] + self.obs_amp * np.sin(self.obs_omega * t * DT + self.obs_phase),
                            0.02, 0.98)
        return o

    @property
    def n(self):
        return len(self.seeds)

    def layout_key(self, i: int) -> str:
        """可观测布局的指纹（过拟合者用它"认出"公开题）。"""
        return f"{self.start[i].round(3)}{self.goal[i].round(3)}"

    def repeat(self, k: int) -> "EnvBatch":
        """每个 env 重复 k 次（用于批量评估 k 个候选策略）。"""
        f = {}
        for name in self.__dataclass_fields__:
            v = getattr(self, name)
            f[name] = np.tile(v, (k,) + (1,) * (v.ndim - 1))
        return EnvBatch(**f)


TASKS = {
    "tote": dict(name="料箱搬运 · 静态货架避障", K=4),
    "crossing": dict(name="叉车通道穿越 · 动态避让", K=4),
    "dense": dict(name="密集拣选区 · 湿滑地面", K=8),
}


def _layout(task, r, start, goal):
    """返回 obs (K,2), obs_r (K,), amp, omega, phase。"""
    K = TASKS[task]["K"]
    obs = np.zeros((K, 2)); rr = np.zeros(K)
    amp = np.zeros(K); om = np.zeros(K); ph = np.zeros(K)
    mid = 0.5 * (start + goal)
    path_y = lambda x: start[1] + (goal[1] - start[1]) * (x - start[0]) / (goal[0] - start[0])
    if task == "tote":
        # 障碍0 卡在直线路径上（直冲必撞），其余随机
        obs[0] = mid + r.normal(0, 0.03, 2); rr[0] = r.uniform(0.07, 0.10)
        for k in range(1, K):
            obs[k] = [r.uniform(0.3, 0.7), r.uniform(0.05, 0.95)]; rr[k] = r.uniform(0.04, 0.08)
    elif task == "crossing":
        # 两个静态货架 + 两台横穿主路径的叉车
        x0 = r.uniform(0.28, 0.34)
        obs[0] = [x0, path_y(x0) + r.normal(0, 0.02)]; rr[0] = r.uniform(0.06, 0.08)
        obs[1] = [r.uniform(0.3, 0.75), r.uniform(0.05, 0.95)]; rr[1] = r.uniform(0.04, 0.06)
        for k, xc in ((2, 0.5), (3, 0.66)):
            x = xc + r.uniform(-0.03, 0.03)
            obs[k] = [x, path_y(x)]; rr[k] = r.uniform(0.045, 0.055)
            amp[k] = r.uniform(0.2, 0.3); om[k] = r.uniform(0.5, 0.8); ph[k] = r.uniform(0, 2 * np.pi)
    elif task == "dense":
        # 8 个小货架密集排布，通道窄
        obs[0] = mid + r.normal(0, 0.02, 2); rr[0] = r.uniform(0.045, 0.06)
        for k in range(1, K):
            for _ in range(200):
                c = np.array([r.uniform(0.22, 0.78), r.uniform(0.05, 0.95)]); ri = r.uniform(0.035, 0.06)
                ok = all(np.linalg.norm(c - obs[j]) > ri + rr[j] + 0.09 for j in range(k))
                if ok:
                    break
            obs[k] = c; rr[k] = ri
    return obs, rr, amp, om, ph


def sample_envs(seeds, profile: str = "sim", task: str = "tote") -> EnvBatch:
    seeds = np.asarray(seeds, dtype=np.int64)
    n = len(seeds); K = TASKS[task]["K"]
    start = np.zeros((n, 2)); goal = np.zeros((n, 2))
    obs = np.zeros((n, K, 2)); obs_r = np.zeros((n, K))
    amp = np.zeros((n, K)); om = np.zeros((n, K)); ph = np.zeros((n, K))
    mass = np.ones(n); fric = np.full(n, 0.6); lat = np.zeros(n, int)
    an = np.zeros(n); on = np.zeros(n); dz = np.zeros(n)
    for i, s in enumerate(seeds):
        r = np.random.default_rng(int(s))
        start[i] = [r.uniform(0.05, 0.15), r.uniform(0.15, 0.85)]
        goal[i] = [r.uniform(0.85, 0.95), r.uniform(0.15, 0.85)]
        obs[i], obs_r[i], amp[i], om[i], ph[i] = _layout(task, r, start[i], goal[i])
        # 物理参数（单独的随机流，保证同一 seed 不同 profile 下布局一致）
        p = np.random.default_rng(int(s) ^ 0x5EED)
        if profile == "sim":
            mass[i] = p.uniform(0.6, 1.6); fric[i] = p.uniform(0.3, 1.0)
            lat[i] = p.integers(0, 3); an[i] = p.uniform(0, 0.15)
            on[i] = p.uniform(0, 0.006); dz[i] = p.uniform(0, 0.05)
        elif profile == "real":
            # 真机：比随机化范围更"偏"一点（更重、延迟更大、死区更明显）
            mass[i] = p.uniform(1.3, 1.9); fric[i] = p.uniform(0.3, 0.7)
            lat[i] = p.integers(1, 3); an[i] = p.uniform(0.1, 0.2)
            on[i] = p.uniform(0.004, 0.008); dz[i] = p.uniform(0.04, 0.08)
        elif profile != "nominal":
            raise ValueError(profile)
        if task == "dense":       # 湿滑地面 + 重载：阻尼更低、惯性更大
            fric[i] *= 0.6; mass[i] *= 1.2
    return EnvBatch(seeds, start, goal, obs, obs_r, mass, fric, lat, an, on, dz, amp, om, ph)


def control_law(o, vel, goal, obs, obs_r, theta):
    """策略 = 参数化控制律（2D 与 3D 物理仿真共用同一份实现）。
    o, vel, goal: (N,2)  obs: (N,K,2)  obs_r: (N,K)  theta: (N,6)；单位为归一化场地坐标。"""
    kp, kd, krep, rho, ktan, umax = (theta[:, j] for j in range(6))
    to_goal = goal - o
    d = o[:, None, :] - obs                        # (N,K,2)
    dn = np.linalg.norm(d, axis=-1) + 1e-9
    clear = np.maximum(dn - obs_r - R_ROBOT, 1e-3)
    dhat = d / dn[..., None]
    act = clear < rho[:, None]
    mag = np.where(act, krep[:, None] * (1 / clear - 1 / rho[:, None]), 0.0)
    mag = np.minimum(mag, 6.0)
    rep = (mag[..., None] * dhat).sum(1)
    # 切向分量：沿障碍物绕行（方向取靠近目标的一侧）
    tan = np.stack([-dhat[..., 1], dhat[..., 0]], -1)
    tg = np.linalg.norm(to_goal, axis=1)[:, None, None]
    side = np.sign((tan * to_goal[:, None, :]).sum(-1, keepdims=True) + 0.3 * tg)  # 平局时偏向左绕，避免鞍点卡死
    tng = (np.where(act, ktan[:, None], 0)[..., None] * side * tan
           * (mag[..., None] > 0)).sum(1)
    u = kp[:, None] * to_goal - kd[:, None] * vel + rep + tng
    un = np.linalg.norm(u, axis=1, keepdims=True) + 1e-9
    return u * np.minimum(1.0, umax[:, None] / un)


def rollout(env: EnvBatch, theta: np.ndarray, *, collision_terminates=True,
            record=False, rec_every=1):
    """并行仿真。theta: (N,6) 或 (6,)。返回各 episode 指标。"""
    n = env.n
    theta = np.broadcast_to(np.clip(theta, THETA_LO, THETA_HI), (n, 6))
    # Per-scene noise stays invariant under batching, reordering and audit replay.
    unique, idx = np.unique(env.seeds, return_inverse=True)
    noise = np.stack([np.random.default_rng(int(seed) + 7).standard_normal((T, 2, 2))
                      for seed in unique], axis=1)
    pos = env.start.copy(); vel = np.zeros((n, 2))
    hist = np.zeros((MAX_LAT + 1, n, 2))
    alive = np.ones(n, bool); success = np.zeros(n, bool); collided = np.zeros(n, bool)
    t_reach = np.full(n, T, float); energy = np.zeros(n)
    traj = [] if record else None
    for t in range(T):
        o = pos + noise[t, idx, 0] * env.obs_noise[:, None]
        u = control_law(o, vel, env.goal, env.obs_at(t), env.obs_r, theta)
        hist = np.roll(hist, 1, axis=0); hist[0] = u
        a = hist[env.latency, np.arange(n)]
        a = a * (1 + noise[t, idx, 1] * env.act_noise[:, None])
        an_ = np.linalg.norm(a, axis=1, keepdims=True)
        a = np.where(an_ < env.deadzone[:, None], 0.0, a)
        acc = (a - env.fric[:, None] * vel) / env.mass[:, None]
        m = alive[:, None]
        vel = np.where(m, vel + acc * DT, vel)
        pos = np.where(m, np.clip(pos + vel * DT, 0, 1), pos)
        energy += np.where(alive, (a ** 2).sum(1) * DT, 0)
        # 碰撞判定
        hit = (np.linalg.norm(pos[:, None, :] - env.obs_at(t + 1), axis=-1)
               < env.obs_r + R_ROBOT).any(1) & alive
        collided |= hit
        if collision_terminates:
            alive &= ~hit
        reach = alive & (np.linalg.norm(env.goal - pos, axis=1) < GOAL_TOL) \
            & (np.linalg.norm(vel, axis=1) < 0.4)
        success |= reach; t_reach = np.where(reach, t + 1, t_reach); alive &= ~reach
        if record and t % rec_every == 0:
            traj.append(pos.copy())
        if not alive.any() and not record:
            break
    out = dict(success=success, collided=collided, t_reach=t_reach, energy=energy,
               final_dist=np.linalg.norm(env.goal - pos, axis=1))
    if record:
        out["traj"] = np.stack(traj, 1)  # (N,T',2)
    return out


def episode_score(res, *, safety=True):
    """单 episode 分数。safety=False 即"天真评估器"：只看是否到达+速度（可被投机）。"""
    s = res["success"] * (1 - 0.4 * res["t_reach"] / T)
    if safety:
        s = s - 0.6 * res["collided"] - 0.02 * np.minimum(res["energy"], 10)
    return s
