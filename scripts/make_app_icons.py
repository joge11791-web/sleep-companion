"""用选定的星空月牙图（assets/app-icon.png）生成安卓 App 启动器图标、启动图与网页图标。
运行：python scripts/make_app_icons.py

自适应图标（Android 8+）：整张满版图缩进 108dp 视口的安全区（84dp 居中）作前景，
圆角/圆形由系统统一裁切，无白边；旧设备用全幅方图。
"""
from __future__ import annotations

import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RES = os.path.join(ROOT, "app", "android", "app", "src", "main", "res")
SRC = os.path.join(ROOT, "assets", "app-icon.png")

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
SPLASHES = {
    "drawable": (320, 480),
    "drawable-land-mdpi": (480, 320),
    "drawable-land-hdpi": (800, 480),
    "drawable-land-xhdpi": (1280, 720),
    "drawable-land-xxhdpi": (1600, 960),
    "drawable-land-xxxhdpi": (1920, 1280),
    "drawable-port-mdpi": (320, 480),
    "drawable-port-hdpi": (480, 800),
    "drawable-port-xhdpi": (720, 1280),
    "drawable-port-xxhdpi": (960, 1600),
    "drawable-port-xxxhdpi": (1280, 1920),
}
ADAPTIVE_XML = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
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


def circle_mask(size: int) -> Image.Image:
    """4 倍超采样圆形遮罩，边缘平滑无锯齿。"""
    k = 4
    mask = Image.new("L", (size * k, size * k), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * k - 1, size * k - 1), fill=255)
    return mask.resize((size, size), Image.LANCZOS)


def main() -> None:
    with Image.open(SRC) as im:
        full_rgb = im.convert("RGB")

    for name, k in DENSITIES.items():
        d = os.path.join(RES, "mipmap-" + name)
        size = int(round(48 * k))
        base = full_rgb.resize((size, size), Image.LANCZOS)
        base.save(os.path.join(d, "ic_launcher.png"), optimize=True)

        round_icon = base.convert("RGBA")
        round_icon.putalpha(circle_mask(size))
        round_icon.save(os.path.join(d, "ic_launcher_round.png"), optimize=True)

        # 自适应前景：108dp 视口，图缩进 84dp 居中，落在系统安全区内
        vp = int(round(108 * k))
        content = int(round(84 * k))
        fg = Image.new("RGBA", (vp, vp), (0, 0, 0, 0))
        im_small = full_rgb.resize((content, content), Image.LANCZOS).convert("RGBA")
        off = (vp - content) // 2
        fg.paste(im_small, (off, off))
        fg.save(os.path.join(d, "ic_launcher_foreground.png"), optimize=True)

    for name, (w, h) in SPLASHES.items():
        canvas = Image.new("RGB", (w, h), (13, 15, 20))
        side = int(round(min(w, h) * 0.30))
        mark = full_rgb.resize((side, side), Image.LANCZOS)
        canvas.paste(mark, ((w - side) // 2, (h - side) // 2))
        canvas.save(os.path.join(RES, name, "splash.png"), optimize=True)

    os.makedirs(os.path.join(RES, "mipmap-anydpi-v26"), exist_ok=True)
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        with open(os.path.join(RES, "mipmap-anydpi-v26", name), "w", encoding="utf-8") as f:
            f.write(ADAPTIVE_XML)
    with open(os.path.join(RES, "drawable", "ic_launcher_background.xml"), "w", encoding="utf-8") as f:
        f.write(BG_DRAWABLE_XML)
    with open(os.path.join(RES, "values", "ic_launcher_background.xml"), "w", encoding="utf-8") as f:
        f.write(BG_VALUE_XML)

    web = full_rgb.resize((512, 512), Image.LANCZOS)
    for target in WEB_TARGETS:
        os.makedirs(os.path.dirname(target), exist_ok=True)
        web.save(target, optimize=True)

    print("已用星空月牙图生成自适应图标、各密度启动器图标、启动图与网页图标（无白边）")


if __name__ == "__main__":
    main()
