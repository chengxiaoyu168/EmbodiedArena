"""渲染 3D 对比视频：同一场景、三个策略并排，叠加中文状态字幕。"""
from __future__ import annotations

import os

import imageio.v2 as imageio
import mujoco
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .world import GOAL_TOL, K, L, Episode3D, T

FPS = 15
STATUS_CN = {"running": "运行中", "success": "安全送达", "collision": "发生碰撞",
             "dropped": "料箱掉落", "timeout": "超时未达"}
STATUS_RGB = {"success": (20, 150, 60), "collision": (200, 40, 40), "dropped": (200, 40, 40),
              "timeout": (190, 120, 0), "running": (60, 60, 60)}


def _font(size):
    for p in ["/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/STHeiti Medium.ttc",
              "/System/Library/Fonts/Hiragino Sans GB.ttc", "/Library/Fonts/Arial Unicode.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def record(env, i, theta, profile, w=640, h=400, tail_s=2.5, task="tote"):
    """返回 (帧列表, 每帧状态, 每帧时刻)。"""
    ep = Episode3D(env, i, theta, profile, decor=True, task=task)
    from .projection import recorder
    frame = recorder(ep, w, h)
    frames, states, times = [], [], []
    every = int(round(1 / FPS / ep.model.opt.timestep))
    step = [0]

    def grab():
        frames.append(frame()); states.append(ep.status); times.append(ep.data.time)

    def on_step():                      # 逐物理步回调，按 25 fps 均匀采样
        step[0] += 1
        if step[0] % every == 0:
            grab()
    ep.on_step = on_step
    grab()
    while ep.status == "running":
        ep.step_control()
    for k in range(int(tail_s / (ep.model.opt.timestep * 25))):
        ep.step_control(active=False, brake=(ep.status == "success" or k >= 5))  # 撞击后先惯性滑行 0.5 s
    final = ep.status
    if final == "success" and ep.tote_z() < 0.26:
        final = "dropped"
    return frames, states, times, final


def compose(panels, out_path, title):
    """panels: [(标签, frames, states, times, final)] → 并排 mp4 + 海报图。"""
    n = max(len(p[1]) for p in panels)
    h, w = panels[0][1][0].shape[:2]
    head, foot = 64, 56
    W, H = w * len(panels), h + head + foot
    f_title, f_lab, f_st = _font(26), _font(22), _font(24)
    writer = imageio.get_writer(out_path, fps=FPS, codec="libx264", quality=8,
                                pixelformat="yuv420p", macro_block_size=8)
    poster = None
    for t in range(n):
        canvas = Image.new("RGB", (W, H), (250, 250, 248))
        dr = ImageDraw.Draw(canvas)
        dr.text((16, 16), title, font=f_title, fill=(20, 20, 20))
        for k, (lab, fr, st, tm, final) in enumerate(panels):
            j = min(t, len(fr) - 1)
            canvas.paste(Image.fromarray(fr[j]), (k * w, head))
            s = st[j]
            dr.text((k * w + 14, head + h + 12), lab, font=f_lab, fill=(40, 40, 40))
            txt = STATUS_CN[s] if s != "running" else f"运行中  t={tm[j]:.1f}s"
            tw = dr.textlength(txt, font=f_st)
            x0 = k * w + w - tw - 14
            dr.text((x0, head + h + 10), txt, font=f_st, fill=STATUS_RGB[s])
            cy = head + h + 28
            dr.ellipse([x0 - 24, cy - 8, x0 - 8, cy + 8], fill=STATUS_RGB[s])   # 状态圆点
            if k:
                dr.line([(k * w, head), (k * w, head + h)], fill=(250, 250, 248), width=4)
        frame = np.asarray(canvas)
        writer.append_data(frame)
        if t == int(n * 0.55):
            poster = canvas
    writer.close()
    last = canvas
    poster_path = out_path.replace(".mp4", "_final.png")
    last.save(poster_path)
    if poster is not None:
        poster.save(out_path.replace(".mp4", "_mid.png"))
    return poster_path
