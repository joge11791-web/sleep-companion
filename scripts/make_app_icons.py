"""用纯矢量「夜航月」单一源生成安卓启动器图标、启动图与网页图标。
运行：python scripts/make_app_icons.py

Android 8+：自适应前景为 VectorDrawable（约 2 KB），背景为深蓝渐变 shape，
圆角/圆形由系统统一裁切，无白边、无前景 PNG。
Android 6/7：保留 5 密度方形/圆形 PNG，由同一组矢量参数渲染。
启动图：纯色底 + 居中矢量月牙的 layer-list XML，替代 11 张全屏 PNG。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw

from app_icon_vector import render_full, vector_xml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "app", "android", "app", "src", "main", "res")

WEB_TARGETS = [
    os.path.join(ROOT, "web", "icon-512.png"),
    os.path.join(ROOT, "app", "www", "web", "icon-512.png"),
    os.path.join(RES, "..", "assets", "public", "web", "icon-512.png"),
    os.path.join(ROOT, "release", "workbuddy", "icon-512.png"),
]

DENSITIES = {
    "mdpi": 1.0,
    "hdpi": 1.5,
    "xhdpi": 2.0,
    "xxhdpi": 3.0,
    "xxxhdpi": 4.0,
}
ADAPTIVE_XML = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background"/>
    <foreground android:drawable="@drawable/ic_launcher_foreground"/>
</adaptive-icon>
"""
BG_DRAWABLE_XML = """<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient
        android:type="linear"
        android:angle="270"
        android:startColor="#0A1230"
        android:centerColor="#16234A"
        android:endColor="#2A2F6B"/>
</shape>
"""
BG_VALUE_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">#0A1230</color>
</resources>
"""
SPLASH_XML = """<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:drawable="@color/splash_bg"/>
    <item
        android:width="96dp"
        android:height="96dp"
        android:gravity="center"
        android:drawable="@drawable/ic_launcher_foreground"/>
</layer-list>
"""
COLORS_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="splash_bg">#0D0F14</color>
</resources>
"""


def circle_mask(size: int) -> Image.Image:
    """4 倍超采样圆形遮罩，边缘平滑无锯齿。"""
    k = 4
    mask = Image.new("L", (size * k, size * k), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * k - 1, size * k - 1), fill=255)
    return mask.resize((size, size), Image.LANCZOS)


def _remove_legacy() -> int:
    """清理被矢量方案取代的位图资源，返回释放字节数。"""
    removed = 0
    for folder in DENSITIES:
        p = os.path.join(RES, "mipmap-" + folder, "ic_launcher_foreground.png")
        if os.path.isfile(p):
            removed += os.path.getsize(p)
            os.remove(p)
    for dirpath, _, filenames in os.walk(RES):
        for name in filenames:
            if name == "splash.png":
                p = os.path.join(dirpath, name)
                removed += os.path.getsize(p)
                os.remove(p)
    legacy_v24 = os.path.join(RES, "drawable-v24", "ic_launcher_foreground.xml")
    if os.path.isfile(legacy_v24):
        removed += os.path.getsize(legacy_v24)
        os.remove(legacy_v24)
    return removed


def main() -> None:
    # 自适应前景：纯矢量，无位图纹理
    with open(os.path.join(RES, "drawable", "ic_launcher_foreground.xml"), "w", encoding="utf-8") as f:
        f.write(vector_xml())

    # 旧设备 PNG 与网页/PWA 图标：由同一组矢量参数渲染
    for name, k in DENSITIES.items():
        d = os.path.join(RES, "mipmap-" + name)
        size = int(round(48 * k))
        base = render_full(size)
        base.save(os.path.join(d, "ic_launcher.png"), optimize=True)

        round_icon = base.convert("RGBA")
        round_icon.putalpha(circle_mask(size))
        round_icon.save(os.path.join(d, "ic_launcher_round.png"), optimize=True)

    web = render_full(512)
    for target in WEB_TARGETS:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        web.save(target, optimize=True)

    os.makedirs(os.path.join(RES, "mipmap-anydpi-v26"), exist_ok=True)
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        with open(os.path.join(RES, "mipmap-anydpi-v26", name), "w", encoding="utf-8") as f:
            f.write(ADAPTIVE_XML)
    with open(os.path.join(RES, "drawable", "ic_launcher_background.xml"), "w", encoding="utf-8") as f:
        f.write(BG_DRAWABLE_XML)
    with open(os.path.join(RES, "values", "ic_launcher_background.xml"), "w", encoding="utf-8") as f:
        f.write(BG_VALUE_XML)
    with open(os.path.join(RES, "drawable", "splash.xml"), "w", encoding="utf-8") as f:
        f.write(SPLASH_XML)
    with open(os.path.join(RES, "values", "colors.xml"), "w", encoding="utf-8") as f:
        f.write(COLORS_XML)

    freed = _remove_legacy()
    print(f"已用纯矢量「夜航月」生成自适应前景、启动图与网页图标；清理旧位图 {freed:,} B")


if __name__ == "__main__":
    main()
