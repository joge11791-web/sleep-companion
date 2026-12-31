# -*- coding: utf-8 -*-
"""生成市场头像与网页 PWA 图标源图（单一源，字节完全一致）。

用法：python scripts/make_avatar.py
输入：assets/app-icon.png（用户选定的定稿图标）
输出：
- release/workbuddy/icon-512.png（WorkBuddy 市场头像）
- web/icon-512.png（网页 favicon / apple-touch-icon / PWA 图标）
安卓自适应图标、启动器图标与启动图由 scripts/make_app_icons.py 从同一张定稿生成。
"""
from __future__ import annotations

import io
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "app-icon.png")
OUTS = (
    os.path.join(ROOT, "release", "workbuddy", "icon-512.png"),
    os.path.join(ROOT, "web", "icon-512.png"),
)
SIZE = 512


def render(size: int = SIZE) -> bytes:
    """从定稿图标缩放为 512×512 RGB PNG 字节。"""
    with Image.open(SRC) as im:
        out = im.convert("RGB").resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    out.save(buf, format="PNG", optimize=True)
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
