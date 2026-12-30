"""用项目月牙图标生成安卓 App 启动器图标与启动图。运行：python scripts/make_app_icons.py"""

from __future__ import annotations

import os

from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "release", "workbuddy", "icon-512.png")
RES = os.path.join(ROOT, "app", "android", "app", "src", "main", "res")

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


def main() -> None:
    icon = Image.open(SRC).convert("RGBA")
    for name, k in DENSITIES.items():
        d = os.path.join(RES, "mipmap-" + name)
        size = int(round(48 * k))
        base = icon.resize((size, size), Image.LANCZOS)
        base.save(os.path.join(d, "ic_launcher.png"), optimize=True)

        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
        round_icon = base.copy()
        round_icon.putalpha(mask)
        round_icon.save(os.path.join(d, "ic_launcher_round.png"), optimize=True)

        # 自适应图标前景：108dp 视口内，内容占 66dp 居中
        vp = int(round(108 * k))
        fg = Image.new("RGBA", (vp, vp), (0, 0, 0, 0))
        inner = int(round(66 * k))
        fg.alpha_composite(icon.resize((inner, inner), Image.LANCZOS),
                           ((vp - inner) // 2, (vp - inner) // 2))
        fg.save(os.path.join(d, "ic_launcher_foreground.png"), optimize=True)

    for name, (w, h) in SPLASHES.items():
        canvas = Image.new("RGB", (w, h), (13, 15, 20))
        side = int(round(min(w, h) * 0.30))
        mark = icon.resize((side, side), Image.LANCZOS)
        canvas.paste(mark, ((w - side) // 2, (h - side) // 2), mark)
        canvas.save(os.path.join(RES, name, "splash.png"), optimize=True)

    print("已生成安卓启动器图标与启动图（月牙夜空）")


if __name__ == "__main__":
    main()
