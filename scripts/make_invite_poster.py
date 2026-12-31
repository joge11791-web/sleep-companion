"""生成试听邀请海报（1080x1440 竖版 + 1080x1080 方版）。运行：python scripts/make_invite_poster.py"""

from __future__ import annotations

import math
import os
import random

import qrcode
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INVITE_URL = "https://joge11791-web.github.io/sleep-companion/"
FONT_DIR = "C:/Windows/Fonts/"
S = 2  # 2x 超采样

SERIF = "STSONG.TTF"
SANS_LIGHT = "msyhl.ttc"
SANS = "msyh.ttc"

CREAM = (247, 241, 228)
WARM = (220, 203, 162)
BODY = (194, 207, 228)
MUTED = (150, 168, 196)
FAINT = (124, 142, 172)


def font(name: str, size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_DIR + name, int(round(size * S)))


def vertical_gradient(w: int, h: int, stops: list[tuple[float, tuple[int, int, int]]]) -> Image.Image:
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]
            t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                k = (t - t0) / max(1e-6, t1 - t0)
                c = tuple(int(round(c0[j] + (c1[j] - c0[j]) * k)) for j in range(3))
                break
        else:
            c = stops[-1][1]
        d.line([(0, y), (w, y)], fill=c)
    return img


def add_glow(img: Image.Image, cx: float, cy: float, rx: float, ry: float,
             color: tuple[int, int, int], alpha: int, blur: float) -> None:
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse(
        [(cx - rx) * S, (cy - ry) * S, (cx + rx) * S, (cy + ry) * S], fill=alpha
    )
    mask = mask.filter(ImageFilter.GaussianBlur(blur * S))
    layer = Image.new("RGBA", img.size, color + (0,))
    layer.putalpha(mask)
    img.alpha_composite(layer)


def draw_tracked(d: ImageDraw.ImageDraw, x: float, baseline: float, text: str,
                 ft: ImageFont.FreeTypeFont, fill: tuple, tracking: float = 0,
                 anchor: str = "left") -> float:
    widths = [d.textlength(ch, font=ft) for ch in text]
    total = sum(widths) + tracking * S * (len(text) - 1)
    cur = x * S
    if anchor == "center":
        cur -= total / 2
    elif anchor == "right":
        cur -= total
    for ch, cw in zip(text, widths):
        d.text((cur, baseline * S), ch, font=ft, fill=fill, anchor="ls")
        cur += cw + tracking * S
    return total / S


def draw_sky_and_moon(img: Image.Image, moon_xy: tuple[float, float], moon_r: float) -> None:
    w, h = img.size
    rng = random.Random(20261230)

    # 星
    stars = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(stars)
    for _ in range(280):
        x = rng.uniform(0, w / S)
        y = rng.uniform(0, h / S * 0.62)
        r = rng.choice([0.6, 0.7, 0.9, 1.1, 1.4])
        a = rng.randint(22, 118)
        sd.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=(214, 226, 246, a))
    # 几颗带十字的亮星
    for _ in range(7):
        x = rng.uniform(60, w / S - 60)
        y = rng.uniform(50, h / S * 0.48)
        for dx, dy in ((5, 0), (0, 5)):
            sd.line([(x - dx) * S, (y - dy) * S, (x + dx) * S, (y + dy) * S],
                    fill=(225, 235, 250, 70), width=max(1, S // 2))
        sd.ellipse([(x - 1.4) * S, (y - 1.4) * S, (x + 1.4) * S, (y + 1.4) * S], fill=(240, 246, 255, 150))
    img.alpha_composite(stars)

    mx, my = moon_xy
    # 月晕
    add_glow(img, mx, my, moon_r * 4.2, moon_r * 4.2, (255, 236, 190), 26, moon_r * 1.6)
    add_glow(img, mx, my, moon_r * 2.0, moon_r * 2.0, (255, 238, 196), 46, moon_r * 0.75)

    # 月牙（从满月上挖去一块）
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([(mx - moon_r) * S, (my - moon_r) * S, (mx + moon_r) * S, (my + moon_r) * S], fill=255)
    cx, cy, cr = mx + moon_r * 0.46, my - moon_r * 0.20, moon_r * 0.93
    md.ellipse([(cx - cr) * S, (cy - cr) * S, (cx + cr) * S, (cy + cr) * S], fill=0)

    moon_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    lit = vertical_gradient(w, h, [(0.0, (252, 244, 220)), (0.3, (247, 233, 197)), (1.0, (238, 220, 172))]).convert("RGBA")
    moon_layer.paste(lit, (0, 0), mask)
    img.alpha_composite(moon_layer)

    # 贴近月亮的柔光
    halo = mask.filter(ImageFilter.GaussianBlur(10 * S))
    hl = Image.new("RGBA", img.size, (255, 232, 180, 0))
    hl.putalpha(halo.point(lambda v: int(v * 0.35)))
    img.alpha_composite(hl)


def draw_mist(img: Image.Image, y0: float, h_frac: float) -> None:
    w, h = img.size
    add_glow(img, w / S * 0.30, y0, 520, 90, (74, 96, 134), 26, 70)
    add_glow(img, w / S * 0.82, y0 + h_frac * 0.25, 460, 70, (66, 88, 124), 22, 64)
    add_glow(img, w / S * 0.55, y0 + 18, 700, 46, (52, 72, 106), 18, 46)


def draw_ridge(img: Image.Image, y0: float, amp: float, phase: float,
               color: tuple[int, int, int], alpha: int, blur: float) -> None:
    w, h = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(0, h)]
    for x in range(0, int(w / S) + 8, 6):
        y = (y0 + amp * math.sin(x / 210.0 + phase)
             + amp * 0.42 * math.sin(x / 83.0 + phase * 2.1)
             + amp * 0.18 * math.sin(x / 37.0 + phase * 3.7))
        pts.append((x * S, y * S))
    pts.append((w, h))
    d.polygon(pts, fill=color + (alpha,))
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur * S)))


def draw_scene(img: Image.Image, layout: dict) -> None:
    """远山 + 近处客栈剪影 + 一扇亮窗。"""
    w, h = img.size
    gy = layout["ground_y"]
    draw_ridge(img, gy - 104, 44, 1.3, (20, 33, 58), 220, 5)
    draw_ridge(img, gy - 52, 32, 3.1, (13, 23, 42), 245, 2)

    # 地面
    ground = Image.new("RGBA", img.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(ground)
    gd.rectangle([0, (gy - 6) * S, w, h], fill=(5, 8, 16, 255))
    img.alpha_composite(ground)

    # 客栈剪影（人字顶 + 微微翘起的檐角）
    sc = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sc)
    left = layout["inn_left"]
    roof_w = layout["inn_w"]
    body_top = gy + layout["inn_body_dy"]
    peak_x = left + roof_w * 0.5
    eave_y = body_top - 8
    peak_y = body_top - layout["inn_roof_h"]
    tip_y = eave_y - 12
    roof = [
        ((left - 34, tip_y), (left - 8, tip_y - 4), (left + 6, eave_y + 2), (left + 28, eave_y + 6)),
        ((left + 28, eave_y + 6), (left + roof_w * 0.22, eave_y - 12), (peak_x - roof_w * 0.12, peak_y + 4), (peak_x, peak_y)),
        ((peak_x, peak_y), (peak_x + roof_w * 0.12, peak_y + 4), (left + roof_w * 0.78, eave_y - 12), (left + roof_w - 28, eave_y + 6)),
        ((left + roof_w - 28, eave_y + 6), (left + roof_w - 6, eave_y + 2), (left + roof_w + 8, tip_y - 4), (left + roof_w + 34, tip_y)),
    ]
    poly = []
    for p0, p1, p2, p3 in roof:
        for i in range(21):
            t = i / 20
            x = ((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0]
                 + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0])
            y = ((1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1]
                 + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1])
            poly.append((x * S, y * S))
    poly += [((left + roof_w + 34) * S, h), ((left - 34) * S, h)]
    sd.polygon(poly, fill=(6, 10, 19, 255))
    sd.rectangle([left * S, body_top * S, (left + roof_w) * S, h], fill=(7, 11, 20, 255))
    # 屋顶下沿一条细亮边，勾出檐口
    sd.line([(left - 30) * S, (tip_y + 2) * S, (left + 16) * S, (eave_y + 6) * S], fill=(44, 62, 94, 180), width=max(1, int(1.2 * S)))
    img.alpha_composite(sc)

    # 暖窗位置与光
    wx, wy, ww, wh = layout["win"]
    add_glow(img, wx + ww / 2, wy + wh / 2, ww * 2.6, wh * 2.3, (255, 198, 112), 74, ww * 0.62)
    add_glow(img, wx + ww / 2, wy + wh / 2, ww * 1.25, wh * 1.15, (255, 216, 150), 96, ww * 0.28)

    wl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    wd = ImageDraw.Draw(wl)
    r = ww * 0.16
    wd.rounded_rectangle([wx * S, wy * S, (wx + ww) * S, (wy + wh) * S], radius=r * S, fill=(255, 221, 158, 245))
    # 窗内上暗下暖的微小层次
    wd.rectangle([(wx + 4) * S, (wy + 4) * S, (wx + ww - 4) * S, (wy + wh * 0.46) * S], fill=(248, 206, 136, 130))
    img.alpha_composite(wl.filter(ImageFilter.GaussianBlur(0.8 * S)))
    # 窗棂
    lattice = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(lattice)
    bar = max(1, int(2.2 * S))
    ld.line([((wx + ww / 2) * S, wy * S), ((wx + ww / 2) * S, (wy + wh) * S)], fill=(38, 26, 16, 230), width=bar)
    ld.line([(wx * S, (wy + wh * 0.46) * S), ((wx + ww) * S, (wy + wh * 0.46) * S)], fill=(38, 26, 16, 210), width=max(1, int(1.6 * S)))
    img.alpha_composite(lattice.filter(ImageFilter.GaussianBlur(0.3 * S)))


def draw_rain(img: Image.Image, seed: int, count: int, blur: float,
              amin: int, amax: int, ymax_frac: float = 0.95) -> None:
    w, h = img.size
    rng = random.Random(seed)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        x = rng.uniform(-100, w / S + 60)
        y = rng.uniform(-60, h / S * ymax_frac)
        length = rng.uniform(34, 96)
        slant = 0.23
        a = rng.randint(amin, amax)
        width = max(1, int(round(rng.choice([0.60, 0.85, 1.0, 1.25]) * S)))
        d.line([(x * S, y * S), ((x - length * slant) * S, (y + length) * S)],
               fill=(190, 210, 240, a), width=width)
    img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur * S)))


def bottom_scrim(img: Image.Image, top_y: float, max_alpha: int) -> None:
    w, h = img.size
    mask = Image.new("L", img.size, 0)
    d = ImageDraw.Draw(mask)
    for y in range(int(top_y * S), h):
        t = (y - top_y * S) / max(1, h - top_y * S)
        d.line([(0, y), (w, y)], fill=int(max_alpha * (t ** 1.35)))
    layer = Image.new("RGBA", img.size, (4, 7, 15, 0))
    layer.putalpha(mask)
    img.alpha_composite(layer)


def add_grain(img: Image.Image, strength: int = 7) -> None:
    noise = Image.effect_noise(img.size, strength).convert("L")
    layer = Image.merge("RGBA", (noise, noise, noise, Image.new("L", img.size, 20)))
    img.alpha_composite(layer)


def qr_image(size_px: int, url: str = INVITE_URL) -> Image.Image:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)
    matrix = qr.get_matrix()
    n = len(matrix)
    box = max(1, size_px // n)
    # 用矩阵重画，确保边缘锐利
    clean = Image.new("RGB", (n * box, n * box), (247, 241, 227))
    cd = ImageDraw.Draw(clean)
    for r, row in enumerate(matrix):
        for c, v in enumerate(row):
            if v:
                cd.rectangle([c * box, r * box, (c + 1) * box - 1, (r + 1) * box - 1], fill=(13, 22, 40))
    return clean


def draw_qr_card(img: Image.Image, x: float, y: float, card: float, qr_inner: float,
                 caption: str, caption_y: float, center_x: float, url: str = INVITE_URL) -> None:
    w, h = img.size
    # 阴影
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(
        [(x - 2) * S, (y + 10) * S, (x + card + 2) * S, (y + card + 14) * S],
        radius=24 * S, fill=(0, 0, 0, 119))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(16 * S)))

    card_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(card_layer)
    cd.rounded_rectangle([x * S, y * S, (x + card) * S, (y + card) * S],
                         radius=22 * S, fill=(247, 241, 227, 255))
    cd.rounded_rectangle([x * S + 2, y * S + 2, (x + card) * S - 2, (y + card) * S - 2],
                         radius=20 * S, outline=(255, 255, 255, 119), width=max(1, int(1.2 * S)))
    img.alpha_composite(card_layer)

    qr_px = int(qr_inner * S)
    q = qr_image(qr_px, url)
    qx = int(((x + card / 2) * S) - q.size[0] / 2)
    qy = int(((y + card / 2) * S) - q.size[1] / 2)
    img.paste(q, (qx, qy))

    d = ImageDraw.Draw(img)
    draw_tracked(d, center_x, caption_y, caption, font(SANS_LIGHT, 24),
                 (230, 220, 200, 240), tracking=1.2, anchor="center")


def render_poster(path: str, square: bool = False, warm: bool = False) -> None:
    W, H = (1080, 1080) if square else (1080, 1440)
    w, h = W * S, H * S
    if square:
        layout = {
            "ground_y": 930,
            "inn_left": 6,
            "inn_w": 268,
            "inn_roof_h": 92,
            "inn_body_dy": 16,
            "win": (68, 868, 54, 56),
        }
        moon = (846, 212)
        moon_r = 72
        body_y1 = 640
    else:
        layout = {
            "ground_y": 1342,
            "inn_left": 440,
            "inn_w": 224,
            "inn_roof_h": 96,
            "inn_body_dy": -24,
            "win": (492, 1242, 58, 62),
        }
        moon = (806, 300)
        moon_r = 86
        body_y1 = 790

    if warm:
        bg = vertical_gradient(w, h, [
            (0.0, (24, 15, 9)),
            (0.30, (37, 23, 14)),
            (0.62, (50, 32, 19)),
            (0.84, (43, 28, 17)),
            (1.0, (18, 12, 8)),
        ]).convert("RGBA")
    else:
        bg = vertical_gradient(w, h, [
            (0.0, (5, 8, 18)),
            (0.30, (9, 15, 31)),
            (0.62, (17, 27, 49)),
            (0.84, (22, 34, 60)),
            (1.0, (8, 13, 25)),
        ]).convert("RGBA")
    img = bg

    if warm:
        # 室内暖光晕，不画雨、不画月色
        add_glow(img, moon[0], moon[1], moon_r * 5.5, moon_r * 5.5, (255, 198, 119), 34, moon_r * 2.0)
        add_glow(img, moon[0], moon[1], moon_r * 2.4, moon_r * 2.4, (255, 214, 150), 46, moon_r * 0.9)
        add_glow(img, w / S * 0.25, body_y1 + 190, 560, 109, (186, 116, 62), 24, 80)
        add_glow(img, w / S * 0.78, body_y1 + 230, 480, 90, (168, 102, 54), 20, 72)
    else:
        draw_sky_and_moon(img, moon, moon_r)
        draw_mist(img, body_y1 + 190, 150)
    draw_scene(img, layout)
    if warm:
        # 窗光更暖更宽，像一盏没关的灯
        wx, wy, ww, wh = layout["win"]
        add_glow(img, wx + ww / 2, wy + wh / 2, ww * 4.2, wh * 3.6, (255, 186, 108), 72, ww * 0.9)
    else:
        draw_rain(img, 11, 240, 1.8, 8, 20)
        draw_rain(img, 23, 230, 0.5, 16, 42)
    bottom_scrim(img, 1120 if not square else 800, 128)
    add_grain(img, 7)

    d = ImageDraw.Draw(img)
    if warm:
        series = "睡前陪伴 · 温暖系列"
        eyebrow = "邀 请 你 试 听 一 晚"
        h1a, h1b = "留一盏灯，", "慢慢暖下来"
        sub_sq1, sub_sq2 = "20 分钟的温暖故事，点开就播。", "可以锁屏，播完自己停。"
        sub1, sub2 = "一段 20 分钟的温暖故事，点开就播。", "可以锁屏，播完，它会自己停下来。"
        meta = "不用注册　·　不保存你说的话　·　点开就播"
        ep, title = "第 4 集", "《暖灯小屋》"
        series_c, meta_c = (232, 196, 152, 235), (186, 154, 119, 255)
    else:
        series = "睡前陪伴 · 雨夜系列"
        eyebrow = "邀 请 你 试 听 一 晚"
        h1a, h1b = "听一场雨，", "慢慢安静下来"
        sub_sq1, sub_sq2 = "20 分钟的雨夜故事，点开就播。", "可以锁屏，播完自己停。"
        sub1, sub2 = "一段 20 分钟的雨夜故事，点开就播。", "可以锁屏，播完，它会自己停下来。"
        meta = "不用注册　·　不保存你说的话　·　只想听雨也可以"
        ep, title = "第 1 集", "《雨夜客栈》"
        series_c, meta_c = (172, 188, 214, 235), (150, 168, 196, 255)

    if square:
        # ---- 方版 ----
        draw_tracked(d, 64, 88, series, font(SANS, 24), series_c, tracking=4)
        d.line([(64 * S, 108 * S), (100 * S, 108 * S)], fill=(220, 203, 162, 220), width=max(1, int(2 * S)))
        draw_tracked(d, 64, 388, eyebrow, font(SANS_LIGHT, 25), (222, 205, 164, 240), tracking=6)
        draw_tracked(d, 64, 500, h1a, font(SERIF, 92), CREAM + (255,), tracking=3)
        draw_tracked(d, 64, 606, h1b, font(SERIF, 92), CREAM + (255,), tracking=3)
        draw_tracked(d, 64, 684, sub_sq1, font(SANS_LIGHT, 31), BODY + (255,), tracking=1)
        draw_tracked(d, 64, 734, sub_sq2, font(SANS_LIGHT, 31), BODY + (255,), tracking=1)
        draw_tracked(d, 64, 790, "不用注册 · 不保存你说的话", font(SANS_LIGHT, 25), MUTED + (255,), tracking=1)
        draw_tracked(d, 64, 838, "iPhone：Safari 分享 → 添加到主屏幕", font(SANS_LIGHT, 21), meta_c, tracking=0.5)
        draw_tracked(d, 64, 1032, "18 岁以上 · 免费试听 · 非医疗建议", font(SANS_LIGHT, 21), (150, 163, 186, 240), tracking=0.5)
        draw_qr_card(img, 726, 738, 260, 212, "长按识别 · 直接开始听", 1038, 856)
    else:
        # ---- 竖版 ----
        draw_tracked(d, 84, 100, series, font(SANS, 26), series_c, tracking=5)
        d.line([(84 * S, 124 * S), (128 * S, 124 * S)], fill=(220, 203, 162, 220), width=max(1, int(2 * S)))

        draw_tracked(d, 84, 438, eyebrow, font(SANS_LIGHT, 28), (222, 205, 164, 240), tracking=7)
        draw_tracked(d, 84, 578, h1a, font(SERIF, 108), CREAM + (255,), tracking=4)
        draw_tracked(d, 84, 712, h1b, font(SERIF, 108), CREAM + (255,), tracking=4)
        draw_tracked(d, 84, 792, sub1, font(SANS_LIGHT, 34), BODY + (255,), tracking=1.2)
        draw_tracked(d, 84, 846, sub2, font(SANS_LIGHT, 34), BODY + (255,), tracking=1.2)
        draw_tracked(d, 84, 926, meta, font(SANS_LIGHT, 27), meta_c, tracking=1)

        draw_tracked(d, 84, 1118, ep, font(SANS_LIGHT, 25), WARM + (245,), tracking=5)
        draw_tracked(d, 84, 1182, title, font(SERIF, 56), CREAM + (255,), tracking=2)
        draw_tracked(d, 84, 1236, "18 岁以上 · 免费试听", font(SANS_LIGHT, 25), meta_c, tracking=1)
        draw_tracked(d, 84, 1292, "iPhone：Safari 分享 → 添加到主屏幕", font(SANS_LIGHT, 22), meta_c, tracking=0.5)
        draw_tracked(d, 84, 1404, "放松陪伴，非医疗建议 · 长期睡不好请就医",
                     font(SANS_LIGHT, 22), FAINT + (250,), tracking=0.5)

        draw_qr_card(img, 714, 1066, 292, 232, "长按识别 · 直接开始听", 1398, 860)

    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    out.save(path, optimize=True)
    print("saved", path, out.size, round(os.path.getsize(path) / 1024), "KB")


if __name__ == "__main__":
    import sys
    if "--warm" in sys.argv:
        render_poster(os.path.join(ROOT, "assets", "invite-poster-lamp.png"), square=False, warm=True)
        render_poster(os.path.join(ROOT, "assets", "invite-poster-lamp-square.png"), square=True, warm=True)
    else:
        render_poster(os.path.join(ROOT, "assets", "invite-poster.png"), square=False)
        render_poster(os.path.join(ROOT, "assets", "invite-poster-square.png"), square=True)
