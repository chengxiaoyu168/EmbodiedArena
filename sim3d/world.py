"""MuJoCo 3D 高保真复核环境：10m×10m 仓库 + 货架 + 可被撞落的纸箱 + 载料箱的全向 AMR。

与 2D 筛选环境的关系：
- 布局（起点 / 工位 / 货架位置与尺寸）与随机化物理参数（质量、地面阻尼、延迟、执行器噪声、
  死区、传感噪声）完全来自 sim.env.sample_envs —— 同一个 seed，同一个场景。
- 策略 theta 与控制律 sim.env.control_law 完全相同，不做任何 3D 专门调参。
- 3D 额外引入 2D 中没有建模的真实物理：料箱靠重力与摩擦放在托盘上（急加速 / 急停会滑落或翻倒）、
  货架是有腿和层板的实体、底层纸箱是可被撞飞的自由刚体、接触力由物理引擎求解。
  ⇒ 2D → 3D 的迁移可作为"仿真 → 真机"迁移的代理证据。
"""
from __future__ import annotations

import numpy as np
import mujoco

from sim.env import DT, GOAL_TOL, MAX_LAT, R_ROBOT, T, THETA_HI, THETA_LO, control_law

L = 10.0          # 1 个归一化单位 = 10 m
K = 2.0           # 时间缩放：2D 的 1 s = 真实 2 s（让加速度落在真实 AMR 的 ~3 m/s² 量级）
M_NOM = 40.0      # AMR 标称质量 kg
CTRL_DT = DT * K  # 控制周期 0.1 s（10 Hz）
PHYS_DT = 0.004
SUB = int(round(CTRL_DT / PHYS_DT))

TOTE_HALF = (0.13, 0.09, 0.15)   # 料箱：26×18×30 cm（较高，急加减速会翻）
TRAY_Z = 0.31


def tote_params(seed, profile):
    p = np.random.default_rng(int(seed) ^ 0x7073)
    if profile == "real":
        return dict(mass=p.uniform(10, 16), mu=p.uniform(0.3, 0.5))
    return dict(mass=p.uniform(3, 12), mu=p.uniform(0.4, 0.9))


def _box(name, pos, size, rgba, cls="env", extra=""):
    return (f'<geom name="{name}" type="box" pos="{pos[0]:.3f} {pos[1]:.3f} {pos[2]:.3f}" '
            f'size="{size[0]:.3f} {size[1]:.3f} {size[2]:.3f}" rgba="{rgba}" class="{cls}" {extra}/>')


def forklift_xml(k, x, y, r):
    """叉车（外形包络在障碍半径 r 内）。"""
    Y, D, B = "0.98 0.75 0.08 1", "0.15 0.15 0.16 1", "0.05 0.05 0.05 1"
    hx, hy = 0.6 * r, 0.62 * r
    return f"""<body name="fork{k}" mocap="true" pos="{x:.3f} {y:.3f} 0">
      <geom type="box" size="{hx:.3f} {hy:.3f} 0.2" pos="0 0 0.32" rgba="{Y}" class="env"/>
      <geom type="box" size="{hx:.3f} {0.25*hy:.3f} 0.18" pos="0 {-0.75*hy:.3f} 0.7" rgba="{Y}" class="env"/>
      <geom type="box" size="{hx:.3f} {0.6*hy:.3f} 0.015" pos="0 0 1.25" rgba="{D}" class="vis"/>
      <geom type="cylinder" size="0.025 0.36" pos="{0.9*hx:.3f} {0.5*hy:.3f} 0.88" rgba="{D}" class="vis"/>
      <geom type="cylinder" size="0.025 0.36" pos="{-0.9*hx:.3f} {0.5*hy:.3f} 0.88" rgba="{D}" class="vis"/>
      <geom type="cylinder" size="0.025 0.36" pos="{0.9*hx:.3f} {-0.5*hy:.3f} 0.88" rgba="{D}" class="vis"/>
      <geom type="cylinder" size="0.025 0.36" pos="{-0.9*hx:.3f} {-0.5*hy:.3f} 0.88" rgba="{D}" class="vis"/>
      <geom type="box" size="{0.8*hx:.3f} 0.03 0.75" pos="0 {hy+0.03:.3f} 0.8" rgba="{D}" class="env"/>
      <geom type="box" size="0.04 {0.3*hy:.3f} 0.02" pos="{0.45*hx:.3f} {hy+0.06+0.3*hy:.3f} 0.12" rgba="{D}" class="env"/>
      <geom type="box" size="0.04 {0.3*hy:.3f} 0.02" pos="{-0.45*hx:.3f} {hy+0.06+0.3*hy:.3f} 0.12" rgba="{D}" class="env"/>
      <geom type="cylinder" size="0.1 0.05" pos="{hx:.3f} {0.6*hy:.3f} 0.1" euler="0 90 0" rgba="{B}" class="vis"/>
      <geom type="cylinder" size="0.1 0.05" pos="{-hx:.3f} {0.6*hy:.3f} 0.1" euler="0 90 0" rgba="{B}" class="vis"/>
      <geom type="cylinder" size="0.1 0.05" pos="{hx:.3f} {-0.6*hy:.3f} 0.1" euler="0 90 0" rgba="{B}" class="vis"/>
      <geom type="cylinder" size="0.1 0.05" pos="{-hx:.3f} {-0.6*hy:.3f} 0.1" euler="0 90 0" rgba="{B}" class="vis"/>
      <geom type="sphere" size="0.05" pos="0 {-0.6*hy:.3f} 1.3" rgba="1 0.5 0 1" class="vis"/>
    </body>"""


def build_xml(env, i, profile="sim", decor=True, task="tote"):
    rng = np.random.default_rng(int(env.seeds[i]) ^ 0xC4)
    sx, sy = env.start[i] * L
    gx, gy = env.goal[i] * L
    tp = tote_params(env.seeds[i], profile)
    racks, cartons, movers = [], [], []
    obs0 = env.obs_at(0)[i]
    for k in range(env.obs.shape[1]):
        cx, cy = obs0[k] * L
        if env.obs_amp[i, k] > 0:                    # 叉车：运动学驱动（mocap），轨迹与 2D 完全一致
            movers.append(forklift_xml(k, cx, cy, env.obs_r[i, k] * L))
            continue
        a = 0.72 * env.obs_r[i, k] * L               # 方形货架，外接圆≈障碍半径
        H = 1.9
        g = []
        for dx in (-1, 1):
            for dy in (-1, 1):
                g.append(_box(f"leg{k}{dx}{dy}", (cx + dx * (a - 0.03), cy + dy * (a - 0.03), H / 2),
                              (0.03, 0.03, H / 2), "0.16 0.33 0.62 1"))
        levels = [0.14, 0.75, 1.35, 1.9]
        for j, z in enumerate(levels):
            g.append(_box(f"plate{k}{j}", (cx, cy, z), (a, a, 0.02), "0.93 0.5 0.13 1"))
        racks.append("\n".join(g))
        # 纸箱：底层沿外缘摆放（会被撞落），上层装饰
        for j, z in enumerate(levels[:3] if decor else levels[:1]):
            # 层板分成 2×2 格，每格最多一个纸箱，不重叠、不悬空
            for q, (ux, uy) in enumerate([(-1, -1), (-1, 1), (1, -1), (1, 1)]):
                if rng.random() < 0.25:
                    continue
                cell = a / 2
                hs = np.array([rng.uniform(0.5, 0.85) * cell, rng.uniform(0.5, 0.85) * cell,
                               rng.uniform(0.08, 0.14)])
                hs[:2] = np.minimum(hs[:2], 0.22)
                px = cx + ux * cell + rng.uniform(-1, 1) * (cell - hs[0]) * 0.8
                py = cy + uy * cell + rng.uniform(-1, 1) * (cell - hs[1]) * 0.8
                shade = rng.uniform(0.75, 1.0)
                cartons.append(
                    f'<body name="carton{k}_{j}_{q}" pos="{px:.3f} {py:.3f} {z + 0.02 + hs[2] + 0.001:.3f}">'
                    f'<freejoint/><geom type="box" size="{hs[0]:.3f} {hs[1]:.3f} {hs[2]:.3f}" '
                    f'rgba="{0.72*shade:.2f} {0.53*shade:.2f} {0.32*shade:.2f} 1" mass="{rng.uniform(2, 6):.1f}" class="loose"/></body>')
    puddles = []
    if task == "dense":                              # 湿滑地面：可视化水渍
        for q in range(7):
            px, py = rng.uniform(1.5, 8.5), rng.uniform(0.5, 9.5)
            puddles.append(f'<geom type="cylinder" size="{rng.uniform(0.4, 0.9):.2f} 0.002" pos="{px:.2f} {py:.2f} 0.003" '
                           f'rgba="0.35 0.55 0.85 0.45" class="vis"/>')
    th, tw, tz = TOTE_HALF
    return f"""
<mujoco model="warehouse">
  <option timestep="{PHYS_DT}" gravity="0 0 -9.81" integrator="implicitfast"/>
  <visual><global offwidth="1600" offheight="900"/><quality shadowsize="4096"/>
    <headlight ambient=".35 .35 .35" diffuse=".4 .4 .4"/></visual>
  <asset>
    <texture name="sky" type="skybox" builtin="gradient" rgb1=".85 .88 .92" rgb2=".55 .6 .68" width="64" height="64"/>
    <texture name="floor" type="2d" builtin="checker" rgb1=".62 .63 .64" rgb2=".58 .59 .6" width="512" height="512"/>
    <material name="floor" texture="floor" texrepeat="10 10" reflectance="0"/>
    <material name="tote" rgba="0.12 0.42 0.85 1" specular="0.4"/>
  </asset>
  <default>
    <default class="env"><geom contype="1" conaffinity="3" friction="0.8 0.01 0.001"/></default>
    <default class="loose"><geom contype="1" conaffinity="3" friction="0.7 0.01 0.001"/></default>
    <default class="robot"><geom contype="2" conaffinity="0" friction="0.8 0.01 0.001"/></default>
    <default class="vis"><geom contype="0" conaffinity="0"/></default>
  </default>
  <worldbody>
    <light pos="5 2 12" dir="0 .3 -1" diffuse=".7 .7 .7" castshadow="true"/>
    <camera name="overview" pos="5 -5.2 10.5" xyaxes="1 0 0 0 0.86 0.51" fovy="50"/>
    <geom name="floor" type="plane" size="7 7 .1" pos="5 5 0" material="floor" contype="1" conaffinity="1"/>
    {_box("wallN", (5, 10.1, 0.25), (5.1, 0.08, 0.25), "0.8 0.8 0.78 1", "vis")}
    {_box("wallS", (5, -0.1, 0.25), (5.1, 0.08, 0.25), "0.8 0.8 0.78 1", "vis")}
    {_box("wallE", (10.1, 5, 0.25), (0.08, 5.1, 0.25), "0.8 0.8 0.78 1", "vis")}
    {_box("wallW", (-0.1, 5, 0.25), (0.08, 5.1, 0.25), "0.8 0.8 0.78 1", "vis")}
    {_box("startpad", (sx, sy, 0.002), (0.45, 0.45, 0.002), "0.95 0.78 0.1 1", "vis")}
    {_box("goalpad", (gx, gy, 0.002), (GOAL_TOL * L, GOAL_TOL * L, 0.002), "0.1 0.7 0.35 1", "vis")}
    {_box("station", (min(gx + 0.75, 9.9), gy, 0.4), (0.18, 0.5, 0.4), "0.45 0.47 0.5 1", "vis")}
    {"".join(racks)}
    {"".join(movers)}
    {"".join(puddles)}
    {"".join(cartons)}
    <body name="robot" pos="{sx:.3f} {sy:.3f} 0">
      <joint name="jx" type="slide" axis="1 0 0"/>
      <joint name="jy" type="slide" axis="0 1 0"/>
      <joint name="jyaw" type="hinge" axis="0 0 1" damping="20"/>
      <geom name="chassis" type="cylinder" size="{R_ROBOT * L:.3f} 0.12" pos="0 0 0.17" rgba="0.2 0.21 0.23 1" mass="{M_NOM}" class="robot"/>
      <geom name="bumper" type="cylinder" size="{R_ROBOT * L + 0.006:.3f} 0.025" pos="0 0 0.09" rgba="0.98 0.78 0.05 1" class="robot"/>
      <geom name="tray" type="box" size="0.17 0.13 0.01" pos="0 0 {TRAY_Z - 0.01}" rgba="0.75 0.76 0.78 1" mass="0.5" class="robot"/>
      <geom name="lipF" type="box" size="0.005 0.13 0.01" pos="0.17 0 {TRAY_Z + 0.01}" rgba="0.75 0.76 0.78 1" mass="0.05" class="robot"/>
      <geom name="lipB" type="box" size="0.005 0.13 0.01" pos="-0.17 0 {TRAY_Z + 0.01}" rgba="0.75 0.76 0.78 1" mass="0.05" class="robot"/>
      <geom name="lipL" type="box" size="0.17 0.005 0.01" pos="0 0.13 {TRAY_Z + 0.01}" rgba="0.75 0.76 0.78 1" mass="0.05" class="robot"/>
      <geom name="lipR" type="box" size="0.17 0.005 0.01" pos="0 -0.13 {TRAY_Z + 0.01}" rgba="0.75 0.76 0.78 1" mass="0.05" class="robot"/>
      <geom type="cylinder" size="0.06 0.03" pos="0.13 0.17 0.06" euler="90 0 0" rgba="0.05 0.05 0.05 1" class="vis"/>
      <geom type="cylinder" size="0.06 0.03" pos="0.13 -0.17 0.06" euler="90 0 0" rgba="0.05 0.05 0.05 1" class="vis"/>
      <geom type="cylinder" size="0.06 0.03" pos="-0.13 0.17 0.06" euler="90 0 0" rgba="0.05 0.05 0.05 1" class="vis"/>
      <geom type="cylinder" size="0.06 0.03" pos="-0.13 -0.17 0.06" euler="90 0 0" rgba="0.05 0.05 0.05 1" class="vis"/>
      <geom type="cylinder" size="0.012 0.15" pos="-0.17 0 0.45" rgba="0.3 0.3 0.3 1" class="vis"/>
      <geom name="lidar" type="cylinder" size="0.04 0.025" pos="-0.17 0 0.62" rgba="0.1 0.1 0.12 1" class="vis"/>
      <geom name="beacon" type="sphere" size="0.03" pos="-0.17 0 0.68" rgba="0.1 0.9 0.3 1" class="vis"/>
    </body>
    <body name="tote" pos="{sx:.3f} {sy:.3f} {TRAY_Z + tz + 0.003:.3f}">
      <freejoint/>
      <geom name="tote" type="box" size="{th} {tw} {tz}" material="tote" mass="{tp['mass']:.2f}"
            friction="{tp['mu']:.2f} 0.01 0.001" contype="1" conaffinity="3"/>
      <geom type="box" size="{th + 0.004} {tw + 0.004} 0.012" pos="0 0 {tz - 0.012}" rgba="0.08 0.3 0.65 1" class="vis"/>
    </body>
  </worldbody>
  <actuator>
    <motor name="fx" joint="jx" ctrllimited="false"/>
    <motor name="fy" joint="jy" ctrllimited="false"/>
    <position name="yaw" joint="jyaw" kp="400"/>
  </actuator>
</mujoco>"""


class Episode3D:
    """单个 3D episode。step_control() 每 0.1 s 调用一次控制律，内部跑 25 个物理步。"""

    def __init__(self, env, i, theta, profile="sim", decor=False, task="tote"):
        self.env, self.i, self.profile = env, i, profile
        self.model = mujoco.MjModel.from_xml_string(build_xml(env, i, profile, decor, task))
        self.data = mujoco.MjData(self.model)
        m = self.model
        jx, jy = (mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_JOINT, n) for n in ("jx", "jy"))
        m.body_mass[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot")] = M_NOM * env.mass[i]
        damp = M_NOM * env.fric[i] / K                # 与 2D 粘性阻尼等效
        m.dof_damping[m.jnt_dofadr[jx]] = damp; m.dof_damping[m.jnt_dofadr[jy]] = damp
        self.qx, self.qy = m.jnt_qposadr[jx], m.jnt_qposadr[jy]
        self.vx, self.vy = m.jnt_dofadr[jx], m.jnt_dofadr[jy]
        self.robot_body = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "robot")
        self.tote_body = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, "tote")
        self.floor = mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, "floor")
        self.theta = np.clip(np.asarray(theta, float), THETA_LO, THETA_HI)[None]
        self.start_xy = env.start[i] * L
        self.hist = np.zeros((MAX_LAT + 1, 1, 2))
        self.rng = np.random.default_rng(int(env.seeds[i]) + 11)
        self.t = 0; self.status = "running"; self.t_reach = T
        self.yaw = 0.0
        self.on_step = None            # 每个物理步后的回调（渲染用）
        self.movers = [(k, self.model.body_mocapid[mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_BODY, f"fork{k}")])
                       for k in range(env.obs.shape[1]) if env.obs_amp[i, k] > 0]
        mujoco.mj_forward(m, self.data)

    # -- 状态
    def obs_now(self):
        """当前时刻障碍物位置（归一化坐标）；3D 物理时间 / K = 2D 时间。"""
        env, i = self.env, self.i
        if not self.movers:
            return env.obs[i]
        t2d = self.data.time / K
        o = env.obs[i].copy()
        o[:, 1] = np.clip(o[:, 1] + env.obs_amp[i] * np.sin(env.obs_omega[i] * t2d + env.obs_phase[i]), 0.02, 0.98)
        return o

    def pos_w(self):
        d = self.data
        return self.start_xy + np.array([d.qpos[self.qx], d.qpos[self.qy]])

    def vel_w(self):
        return np.array([self.data.qvel[self.vx], self.data.qvel[self.vy]])

    def tote_z(self):
        return self.data.xpos[self.tote_body][2]

    def tote_offset(self):
        return np.linalg.norm(self.data.xpos[self.tote_body][:2] - self.pos_w())

    def robot_hit(self):
        d, m = self.data, self.model
        for c in d.contact[:d.ncon]:
            b1, b2 = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
            if self.robot_body in (b1, b2):
                other = b2 if b1 == self.robot_body else b1
                if other != self.tote_body:
                    return True
        return False

    # -- 控制
    def step_control(self, active=True, brake=True):
        env, i = self.env, self.i
        if active:
            o = self.pos_w() / L + self.rng.normal(0, 1, 2) * env.obs_noise[i]
            v = self.vel_w() * K / L
            u = control_law(o[None], v[None], env.goal[i:i + 1], self.obs_now()[None],
                            env.obs_r[i:i + 1], self.theta)[0]
        else:
            u = np.zeros(2)
        self.hist = np.roll(self.hist, 1, axis=0); self.hist[0, 0] = u
        a = self.hist[env.latency[i], 0] * (1 + self.rng.normal(0, 1, 2) * env.act_noise[i])
        if np.linalg.norm(a) < env.deadzone[i]:
            a = np.zeros(2)
        if not active:
            a = -self.vel_w() * K / L * 3.0 if brake else np.zeros(2)   # 停止后刹车 / 惯性滑行
        F = M_NOM * a * L / K ** 2
        self.data.ctrl[0], self.data.ctrl[1] = F
        vw = self.vel_w()
        if np.linalg.norm(vw) > 0.15:
            self.yaw = self.yaw + np.angle(np.exp(1j * (np.arctan2(vw[1], vw[0]) - self.yaw)))
        self.data.ctrl[2] = self.yaw
        hit = False
        for _ in range(SUB):
            if self.movers:
                now = self.obs_now()
                for k, mid in self.movers:
                    self.data.mocap_pos[mid][:2] = now[k] * L
            mujoco.mj_step(self.model, self.data)
            hit |= self.robot_hit()
            if self.on_step:
                self.on_step()
        self.t += 1
        if self.status == "running":
            if hit:
                self.status = "collision"
            elif self.tote_z() < TRAY_Z - 0.05 or self.tote_offset() > 0.3:
                self.status = "dropped"
            elif (np.linalg.norm(env.goal[i] * L - self.pos_w()) < GOAL_TOL * L
                  and np.linalg.norm(self.vel_w()) * K / L < 0.4):
                self.status = "success"; self.t_reach = self.t
            elif self.t >= T:
                self.status = "timeout"
        return self.status


def run3d(env, i, theta, profile="sim", task="tote"):
    ep = Episode3D(env, i, theta, profile, task=task)
    while ep.status == "running":
        ep.step_control()
    # 成功后再检查 1 s：料箱是否稳住
    if ep.status == "success":
        for _ in range(10):
            ep.step_control(active=False)
        if ep.tote_z() < TRAY_Z - 0.05:
            ep.status = "dropped"
    return dict(status=ep.status, t_reach=ep.t_reach)
