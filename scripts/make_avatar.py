# -*- coding: utf-8 -*-
"""生成「夜航月」图标源图（单一源，市场头像与网页 PWA 图标字节完全一致）。

用法：python scripts/make_avatar.py
输出：
- release/workbuddy/icon-512.png（WorkBuddy 市场头像）
- web/icon-512.png（网页 favicon / apple-touch-icon / PWA 图标，邀请页共用）

同时提供 render_layers(size)，供 scripts/make_app_icons.py 拆分生成安卓
自适应图标背景/前景与各密度启动器图标，保证全链路视觉同源、不再出现白边。
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTS = (
    os.path.join(ROOT, "release", "workbuddy", "icon-512.png"),
    os.path.join(ROOT, "web", "icon-512.png"),
)
SIZE = 512
# 安卓自适应图标前景安全区：108dp 视口内、居中 66dp 直径的圆
SAFE_R = (66.0 / 108.0) / 2.0


def smoothstep(e0: float, e1: float, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _to_rgba(rgb: np.ndarray, alpha: np.ndarray) -> Image.Image:
    arr = np.empty((*rgb.shape[:2], 4), dtype=np.uint8)
    arr[..., :3] = np.clip(np.rint(rgb), 0, 255).astype(np.uint8)
    arr[..., 3] = np.clip(np.rint(alpha * 255.0), 0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def _blend(base: np.ndarray, color: tuple[float, float, float], alpha: np.ndarray) -> np.ndarray:
    a = np.clip(alpha, 0.0, 1.0)[..., None]
    return base * (1.0 - a) + np.array(color, dtype=np.float64) * a


def render_layers(size: int = 1024) -> tuple[Image.Image, Image.Image]:
    """返回 (背景 RGB 图, 前景 RGBA 图)，均为 size×size，坐标按 0..1 归一化。"""
    u = (np.arange(size, dtype=np.float64) + 0.5) / size
    x, y = np.meshgrid(u, u)

    # ---- 背景：深靛蓝到暮蓝的柔和纵向渐变 + 月晕 + 极轻暗角 ----
    top = np.array((12.0, 24.0, 48.0))
    mid = np.array((22.0, 42.0, 76.0))
    bot = np.array((36.0, 64.0, 104.0))
    t1 = smoothstep(0.0, 0.58, y)[..., None]
    t2 = smoothstep(0.45, 1.0, y)[..., None]
    bg = top * (1.0 - t1) + mid * t1
    bg = bg * (1.0 - t2) + bot * t2
    # 月光径向柔光（与前景月牙呼应）
    moon_glow = np.exp(-(((x - 0.505) ** 2 + (y - 0.392) ** 2) / (2.0 * 0.29 ** 2))) * 0.30
    bg = _blend(bg, (102.0, 142.0, 196.0), moon_glow)
    # 底部雾感收暗，让水波更有层次
    bottom_haze = smoothstep(0.72, 1.0, y) * 0.08
    bg = _blend(bg, (10.0, 20.0, 38.0), bottom_haze)
    # 轻微暗角
    edge = np.clip(np.hypot(x - 0.5, y - 0.5) / 0.74, 0.0, 1.0) ** 2 * 0.10
    bg = _blend(bg, (6.0, 12.0, 26.0), edge)
    bg_img = Image.fromarray(np.clip(np.rint(bg), 0, 255).astype(np.uint8), "RGB")

    # ---- 前景：安全圆内的暖月牙、星点与微涟漪 ----
    # 弯月：外圆减去向右上偏移的内圆，解析距离场抗锯齿
    d_outer = np.hypot(x - 0.500, y - 0.392)
    d_inner = np.hypot(x - 0.542, y - 0.358)
    feather = 1.8 / size
    moon_a = smoothstep(0.152 + feather, 0.152 - feather, d_outer) * smoothstep(
        0.136 - feather, 0.136 + feather, d_inner
    )
    # 月面暖象牙渐变：上亮下略暖
    mt = np.clip((y - 0.24) / 0.30, 0.0, 1.0)[..., None]
    moon_rgb = np.array((254.0, 245.0, 222.0)) * (1.0 - mt) + np.array((235.0, 212.0, 172.0)) * mt
    fg = _blend(np.zeros((size, size, 3)), moon_rgb, moon_a)

    # 两层月晕（先算柔光，再压在月牙下方）
    m_layer = _to_rgba(moon_rgb, moon_a)
    halo_wide = np.asarray(m_layer.getchannel("A").filter(ImageFilter.GaussianBlur(size * 0.045)), dtype=np.float64) / 255.0
    halo_tight = np.asarray(m_layer.getchannel("A").filter(ImageFilter.GaussianBlur(size * 0.016)), dtype=np.float64) / 255.0
    glow = np.clip(halo_wide * 0.42 + halo_tight * 0.30, 0.0, 1.0)
    fg = _blend(fg, (255.0, 232.0, 186.0), glow * (1.0 - moon_a))
    fg = _blend(fg, moon_rgb, moon_a)

    # 累计前景 alpha：月晕 + 月牙 + 星点 + 轻雨涟漪
    overlay_a = np.clip(glow * (1.0 - moon_a) + moon_a, 0.0, 1.0)

    # 星点（安全区内，少量且疏密有致）
    stars = [
        (0.330, 0.278, 0.0044, 1.00, True),
        (0.690, 0.312, 0.0034, 0.86, False),
        (0.290, 0.468, 0.0029, 0.72, False),
        (0.710, 0.495, 0.0025, 0.66, False),
        (0.382, 0.572, 0.0023, 0.60, False),
        (0.625, 0.215, 0.0024, 0.64, False),
    ]
    for sx, sy, sr, sb, sparkle in stars:
        d = np.hypot(x - sx, y - sy)
        sa = smoothstep(sr + 1.8 / size, 0.0, d) * sb
        if sparkle:
            cross = (
                np.exp(-((x - sx) ** 2) / (2.0 * 0.0020 ** 2)) * np.exp(-((y - sy) ** 2) / (2.0 * 0.022 ** 2))
                + np.exp(-((y - sy) ** 2) / (2.0 * 0.0020 ** 2)) * np.exp(-((x - sx) ** 2) / (2.0 * 0.022 ** 2))
            ) * 0.42
            sa = np.clip(sa + cross, 0.0, 1.0)
        fg = _blend(fg, (255.0, 248.0, 226.0), sa)
        overlay_a = np.clip(overlay_a + sa * (1.0 - overlay_a), 0.0, 1.0)

    # 底部三道轻雨涟漪，两端渐隐
    for base_y, amp, phase, width, alpha_v in [
        (0.612, 0.014, 0.0, 0.0028, 0.55),
        (0.646, 0.018, 1.35, 0.0023, 0.40),
        (0.680, 0.011, 2.45, 0.0019, 0.26),
    ]:
        wave_y = base_y + amp * np.sin(x / 0.115 + phase)
        line = smoothstep(width + 1.4 / size, 0.0, np.abs(y - wave_y))
        fade = smoothstep(0.195, 0.30, x) * smoothstep(0.805, 0.70, x)
        wa = line * fade * alpha_v
        fg = _blend(fg, (164.0, 204.0, 242.0), wa)
        overlay_a = np.clip(overlay_a + wa * (1.0 - overlay_a), 0.0, 1.0)

    # 整体约束在自适应安全圆内，避免系统圆形遮罩裁出硬边
    safe_a = smoothstep(SAFE_R + 0.004, SAFE_R - 0.004, np.hypot(x - 0.5, y - 0.5))
    fg_img = Image.fromarray(
        np.dstack((
            np.clip(np.rint(fg), 0, 255).astype(np.uint8),
            np.clip(np.rint(overlay_a * safe_a * 255.0), 0, 255).astype(np.uint8),
        )),
        "RGBA",
    )
    return bg_img, fg_img


def render(size: int = SIZE) -> bytes:
    """合成完整 512 源图并编码为 RGB PNG 字节。"""
    import io

    bg, fg = render_layers(size)
    canvas = bg.convert("RGBA")
    canvas.alpha_composite(fg)
    buf = io.BytesIO()
    canvas.convert("RGB").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def main() -> None:
    data = render()
    assert len(data) <= 500 * 1024, "头像超过 500KB"
    for out in OUTS:
        with open(out, "wb") as f:
            f.write(data)
        print(f"ok: {os.path.relpath(out, ROOT)} 512x512 PNG, {len(data)/1024:.1f} KB")


if __name__ == "__main__":
    main()
