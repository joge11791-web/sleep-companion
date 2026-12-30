# -*- coding: utf-8 -*-
"""生成 512x512 月牙夜空图标（纯标准库，无文字、无第三方依赖）。

用法：python scripts/make_avatar.py
输出（单一源，字节完全一致，避免市场头像与网页 PWA 图标漂移）：
- release/workbuddy/icon-512.png（WorkBuddy 市场头像）
- web/icon-512.png（网页 favicon / apple-touch-icon / PWA 图标，邀请页共用）
"""
from __future__ import annotations

import math
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTS = (
    os.path.join(ROOT, "release", "workbuddy", "icon-512.png"),
    os.path.join(ROOT, "web", "icon-512.png"),
)
SIZE = 512


def clamp(v: float) -> int:
    return max(0, min(255, int(round(v))))


def mix(a: tuple[float, float, float], b: tuple[float, float, float], t: float):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3 - 2 * t)


def render() -> bytes:
    rows = bytearray()
    top = (14, 27, 56)
    bottom = (34, 62, 102)
    moon = (248, 236, 205)
    ripple = (143, 184, 224)
    # 星点（x, y, 半径, 亮度）
    stars = [
        (88, 108, 2.0, 0.85), (150, 78, 1.4, 0.55), (420, 96, 1.8, 0.75),
        (455, 180, 1.3, 0.50), (110, 250, 1.5, 0.55), (392, 322, 1.4, 0.45),
        (72, 340, 1.2, 0.40), (340, 72, 1.1, 0.45),
    ]
    # 弯月：主圆减去偏移圆，边缘柔化
    mx, my, mr = 286.0, 196.0, 82.0
    cx, cy, cr = 316.0, 174.0, 74.0
    for y in range(SIZE):
        row = bytearray([0])  # PNG filter type 0
        ny = y / (SIZE - 1)
        base = mix(top, bottom, ny)
        for x in range(SIZE):
            nx = x / (SIZE - 1)
            # 右下角柔和暖光晕
            glow = math.exp(-(((x - 420) ** 2 + (y - 400) ** 2) / (2 * 190 ** 2))) * 0.14
            c = mix(base, (98, 132, 178), glow)
            # 月牙（外圆内 且 不在内圆内）
            d_outer = math.hypot(x - mx, y - my)
            d_inner = math.hypot(x - cx, y - cy)
            m_alpha = smoothstep(mr + 1.2, mr - 1.2, d_outer) * smoothstep(cr - 2.0, cr + 2.0, d_inner)
            if m_alpha > 0:
                c = mix(c, moon, m_alpha * 0.96)
            # 三道轻雨涟漪（底部正弦细线）
            for k, (amp, phase, width, alpha) in enumerate([
                (10.0, 0.0, 1.8, 0.34), (14.0, 1.3, 1.4, 0.24), (8.0, 2.4, 1.1, 0.16)
            ]):
                yy = 360.0 + k * 26.0 + amp * math.sin(x / 74.0 + phase)
                line = smoothstep(width + 1.0, 0.0, abs(y - yy))
                fade = smoothstep(0.0, 90.0, x) * smoothstep(SIZE, SIZE - 90.0, x)
                if line * fade > 0:
                    c = mix(c, ripple, line * fade * alpha)
            # 星光
            for sx, sy, sr, sb in stars:
                d = math.hypot(x - sx, y - sy)
                st = smoothstep(sr + 2.2, 0.0, d) * sb
                if st > 0:
                    c = mix(c, (255, 246, 224), st)
            row.extend((clamp(c[0]), clamp(c[1]), clamp(c[2])))
        rows.extend(row)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(rows), 9))
    png += chunk(b"IEND", b"")
    return png


def main() -> None:
    data = render()
    assert len(data) <= 500 * 1024, "头像超过 500KB"
    for out in OUTS:
        with open(out, "wb") as f:
            f.write(data)
        print(f"ok: {os.path.relpath(out, ROOT)} 512x512 PNG, {len(data)/1024:.1f} KB")


if __name__ == "__main__":
    main()
