# -*- coding: utf-8 -*-
"""生成市场头像与网页 PWA 图标源图（单一源，字节完全一致）。

用法：python scripts/make_avatar.py
矢量单一源：scripts/app_icon_vector.py
输出：
- release/workbuddy/icon-512.png（WorkBuddy 市场头像）
- web/icon-512.png（网页 favicon / apple-touch-icon / PWA 图标）
安卓自适应图标、启动器图标与启动图由 scripts/make_app_icons.py 从同一矢量源生成。
"""
from __future__ import annotations

import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app_icon_vector import render_full

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTS = (
    os.path.join(ROOT, "release", "workbuddy", "icon-512.png"),
    os.path.join(ROOT, "web", "icon-512.png"),
)
SIZE = 512


def render(size: int = SIZE) -> bytes:
    """从纯矢量参数渲染为 512×512 RGB PNG 字节。"""
    buf = io.BytesIO()
    render_full(size).save(buf, format="PNG", optimize=True)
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
