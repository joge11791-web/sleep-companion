"""「夜航月」纯矢量图标单一源：同一组几何参数生成 Android VectorDrawable XML 与 PNG。

设计约束：
- 108dp 自适应图标视口，所有月牙/星点落在 33dp 安全圆内，圆角/圆形由系统裁切；
- 只有路径、圆形与线性渐变，不使用位图纹理，保证 1–3 KB 的矢量体积；
- Android 6/7 旧设备与网页 PWA 图标由同一参数渲染，视觉不漂移。
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

# 视口 108dp 归一化参数
MOON = (0.500, 0.440, 0.185)       # 外圆 cx, cy, r
CUT = (0.555, 0.405, 0.165)        #  subtracted inner circle
GLOWS = [
    (0.500, 0.440, 0.260, (0.92, 0.85, 0.70), 0.14),
    (0.500, 0.440, 0.160, (0.92, 0.85, 0.70), 0.12),
]
STARS = [
    (0.300, 0.290, 0.0040, 0.90),
    (0.680, 0.320, 0.0030, 0.75),
    (0.600, 0.260, 0.0025, 0.60),
    (0.350, 0.550, 0.0022, 0.50),
    (0.700, 0.530, 0.0020, 0.45),
    (0.260, 0.460, 0.0018, 0.40),
]
HILLS = [
    # (base_y, amp, phase, rgb, alpha)
    (0.760, 0.055, 0.4, (17, 28, 64), 0.92),
    (0.840, 0.042, 2.2, (9, 17, 42), 0.96),
]
BG_TOP = (10.0, 18.0, 48.0)
BG_BOTTOM = (42.0, 47.0, 107.0)
MOON_TOP = (255.0, 240.0, 211.0)
MOON_BOTTOM = (235.0, 217.0, 178.0)


def _circle_path(cx: float, cy: float, r: float) -> str:
    c, x, y, rr = cx * 108, cy * 108, cy * 108, r * 108
    return (f"M {c - rr:.2f},{y:.2f} A {rr:.2f},{rr:.2f} 0 1,0 {c + rr:.2f},{y:.2f} "
            f"A {rr:.2f},{rr:.2f} 0 1,0 {c - rr:.2f},{y:.2f} Z")


def _hill_path(idx: int) -> str:
    """两端收尖的封闭山丘，避免透明前景在纯色启动底上出现矩形硬边。"""
    if idx == 0:
        return "M 13,90 Q 32,73 54,82 T 95,90 Q 54,99 13,90 Z"
    return "M 22,96 Q 40,84 58,90 T 86,96 Q 54,102 22,96 Z"


def vector_xml() -> str:
    """生成可直接放进 res/drawable/ic_launcher_foreground.xml 的 VectorDrawable。"""
    outer = _circle_path(*MOON)
    inner = _circle_path(*CUT)
    parts = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"',
        '    xmlns:aapt="http://schemas.android.com/aapt"',
        '    android:width="108dp"',
        '    android:height="108dp"',
        '    android:viewportWidth="108"',
        '    android:viewportHeight="108">',
    ]
    for cx, cy, r, rgb, a in GLOWS:
        rr, gg, bb = (round(v * 255) for v in rgb)
        alpha = round(a * 255)
        parts.append(f'    <path android:fillColor="#{alpha:02X}{rr:02X}{gg:02X}{bb:02X}"'
                     f' android:pathData="{_circle_path(cx, cy, r)}"/>')
    parts += [
        '    <path android:fillType="evenOdd" android:pathData="' + outer + ' ' + inner + '">',
        '        <aapt:attr name="android:fillColor">',
        '            <gradient android:type="linear" android:startX="54" android:startY="27"'
        ' android:endX="54" android:endY="68">',
        '                <item android:offset="0.0" android:color="#FFFFF0D3"/>',
        '                <item android:offset="1.0" android:color="#FFEBD9B2"/>',
        '            </gradient>',
        '        </aapt:attr>',
        '    </path>',
    ]
    for idx, (_, _, _, rgb, a) in enumerate(HILLS):
        alpha = round(a * 255)
        parts.append(f'    <path android:fillColor="#{alpha:02X}{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"'
                     f' android:pathData="{_hill_path(idx)}"/>')
    for cx, cy, r, a in STARS:
        alpha = round(a * 255)
        parts.append(f'    <path android:fillColor="#{alpha:02X}FFF6E0"'
                     f' android:pathData="{_circle_path(cx, cy, r)}"/>')
    parts.append('</vector>')
    return "\n".join(parts) + "\n"


def render_rgba(size: int) -> Image.Image:
    """按同一组参数渲染透明底前景（用于旧设备与网页图标）。"""
    n = size * 2
    y, x = np.mgrid[0:n, 0:n].astype(float) / n
    f = 1.6 / n
    d_outer = np.hypot(x - MOON[0], y - MOON[1])
    d_inner = np.hypot(x - CUT[0], y - CUT[1])
    moon = (np.clip((MOON[2] - d_outer) / (2 * f) + 0.5, 0, 1)
            * np.clip((d_inner - CUT[2]) / (2 * f) + 0.5, 0, 1))
    glow = np.zeros((n, n), dtype=np.float64)
    for cx, cy, r, _, strength in GLOWS:
        glow += np.exp(-(((x - cx) ** 2 + (y - cy) ** 2) / (2 * (r * 0.72) ** 2))) * strength
    glow = np.clip(glow, 0, 1)
    rgb = np.zeros((n, n, 3), dtype=np.float64)
    rgb = rgb * (1 - glow[..., None]) + np.array(GLOWS[0][3]) * glow[..., None]
    a = np.clip(glow + moon * (1 - glow), 0, 1)
    mt = np.clip((y - MOON[1] + MOON[2]) / (2 * MOON[2]), 0, 1)[..., None]
    moon_rgb = np.array(MOON_TOP) * (1 - mt) + np.array(MOON_BOTTOM) * mt
    rgb = rgb * (1 - moon[..., None]) + moon_rgb * moon[..., None]
    fade = np.clip((x - 0.12) / 0.14, 0, 1) * np.clip((0.88 - x) / 0.14, 0, 1)
    for base, amp, ph, col, alpha in HILLS:
        wy = base + amp * np.sin(x / 0.17 + ph) + 0.018 * np.sin(x / 0.06 + ph * 2)
        m = np.clip((y - wy) * n / 1.5 + 0.5, 0, 1) * np.clip((base + 0.08 - y) / 0.05, 0, 1) * alpha * fade
        rgb = rgb * (1 - m[..., None]) + np.array(col) * m[..., None]
        a = np.clip(a + m * (1 - a), 0, 1)
    for sx, sy, sr, alpha in STARS:
        m = np.clip((sr - np.hypot(x - sx, y - sy)) * n / 1.2 + 0.5, 0, 1) * alpha
        rgb = rgb * (1 - m[..., None]) + np.array((255.0, 246.0, 224.0)) * m[..., None]
        a = np.clip(a + m * (1 - a), 0, 1)
    out = np.dstack((np.clip(np.rint(rgb), 0, 255).astype(np.uint8),
                     np.clip(np.rint(a * 255), 0, 255).astype(np.uint8)))
    return Image.fromarray(out, "RGBA").resize((size, size), Image.LANCZOS)


def render_full(size: int) -> Image.Image:
    """背景 + 前景合成，供旧设备方形/圆形启动器图标与网页 PWA 图标使用。"""
    n = size * 2
    y = np.linspace(0, 1, n)[:, None, None]
    bg = np.array(BG_TOP) * (1 - y) + np.array(BG_BOTTOM) * y
    bg = np.broadcast_to(bg, (n, n, 3)).copy()
    fg = np.asarray(render_rgba(n), dtype=np.float64)
    alpha = fg[..., 3:4] / 255.0
    comp = fg[..., :3] * alpha + bg * (1 - alpha)
    return Image.fromarray(np.clip(np.rint(comp), 0, 255).astype(np.uint8), "RGB").resize(
        (size, size), Image.LANCZOS)
