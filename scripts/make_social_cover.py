# -*- coding: utf-8 -*-
"""补充：公众号头图（2.35:1）与转发方图（1:1，无码）。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_invite_poster as P
from PIL import Image, ImageDraw

S = P.S
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "推广", "多平台图文_20261231", "图"))
CREAM = (247, 241, 228)
BODY = (214, 196, 172)
MUTED = (176, 152, 126)
WARM = (230, 190, 140)


def gradient(w, h):
    return P.vertical_gradient(w * S, h * S, [
        (0.0, (24, 15, 9)), (0.35, (40, 25, 15)), (0.70, (52, 33, 20)),
        (0.88, (40, 26, 16)), (1.0, (18, 12, 8)),
    ]).convert("RGBA")


def save(img, w, h, name):
    p = os.path.join(OUT, name)
    img.convert("RGB").resize((w, h), Image.LANCZOS).save(p, optimize=True)
    print("saved", p, round(os.path.getsize(p) / 1024), "KB")


# 2.35:1 公众号头图 1800x766
w, h = 1800, 766
img = gradient(w, h)
P.add_glow(img, 1420, 240, 560, 300, (255, 198, 119), 40, 180)
P.add_glow(img, 300, 640, 420, 200, (186, 116, 62), 24, 130)
P.add_grain(img, 7)
d = ImageDraw.Draw(img)
P.draw_tracked(d, 90, 110, "睡前陪伴 · 第 4 集《暖灯小屋》", P.font(P.SANS, 26), (232, 196, 152, 235), tracking=4)
P.draw_tracked(d, 90, 330, "留一盏灯，", P.font(P.SERIF, 110), CREAM + (255,), tracking=4)
P.draw_tracked(d, 90, 470, "慢慢暖下来", P.font(P.SERIF, 110), CREAM + (255,), tracking=4)
P.draw_tracked(d, 90, 600, "20 分钟 · 点开就播 · 可以锁屏 · 播完自己停", P.font(P.SANS_LIGHT, 34), BODY + (255,), tracking=1)
P.draw_tracked(d, 90, 680, "18 岁以上 · 免费 · 放松陪伴，非医疗建议", P.font(P.SANS_LIGHT, 24), MUTED + (255,), tracking=0.5)
save(img, w, h, "07_公众号头图_2.35比1.png")

# 1:1 方图 1080x1080（无码）
w = h = 1080
img = gradient(w, h)
P.add_glow(img, 780, 260, 420, 260, (255, 198, 119), 38, 150)
P.add_glow(img, 200, 900, 360, 200, (186, 116, 62), 22, 110)
P.add_grain(img, 7)
d = ImageDraw.Draw(img)
P.draw_tracked(d, 80, 110, "睡前陪伴 · 今晚一集", P.font(P.SANS, 25), (232, 196, 152, 235), tracking=5)
P.draw_tracked(d, 80, 420, "留一盏灯，", P.font(P.SERIF, 104), CREAM + (255,), tracking=4)
P.draw_tracked(d, 80, 552, "慢慢暖下来", P.font(P.SERIF, 104), CREAM + (255,), tracking=4)
P.draw_tracked(d, 80, 650, "20 分钟 · 点开就播", P.font(P.SANS_LIGHT, 34), BODY + (255,), tracking=1)
P.draw_tracked(d, 80, 706, "可以锁屏 · 播完自己停", P.font(P.SANS_LIGHT, 34), BODY + (255,), tracking=1)
P.draw_tracked(d, 80, 1000, "18 岁以上 · 免费 · 放松陪伴，非医疗建议", P.font(P.SANS_LIGHT, 23), MUTED + (255,), tracking=0.5)
save(img, w, h, "08_方图_留一盏灯_无码.png")
