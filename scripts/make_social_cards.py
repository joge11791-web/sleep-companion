# -*- coding: utf-8 -*-
"""多平台图文用的图卡（无二维码版）：小红书 6 图 + 无码竖版海报。
运行：python scripts/make_social_cards.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_invite_poster as P
from PIL import Image, ImageDraw

S = P.S
W, H = 1080, 1440
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "推广", "多平台图文_20261231", "图"))

CREAM = (247, 241, 228)
BODY = (214, 196, 172)
MUTED = (176, 152, 126)
WARM = (230, 190, 140)


def warm_bg(scene=False):
    w, h = W * S, H * S
    img = P.vertical_gradient(w, h, [
        (0.0, (24, 15, 9)),
        (0.30, (37, 23, 14)),
        (0.62, (50, 32, 19)),
        (0.84, (43, 28, 17)),
        (1.0, (18, 12, 8)),
    ]).convert("RGBA")
    P.add_glow(img, 800, 240, 520, 520, (255, 198, 119), 30, 190)
    P.add_glow(img, 220, 980, 480, 300, (186, 116, 62), 20, 120)
    if scene:
        layout = {"ground_y": 1342, "inn_left": 440, "inn_w": 224,
                  "inn_roof_h": 96, "inn_body_dy": -24, "win": (492, 1242, 58, 62)}
        P.draw_scene(img, layout)
        wx, wy, ww, wh = layout["win"]
        P.add_glow(img, wx + ww / 2, wy + wh / 2, ww * 4.2, wh * 3.6, (255, 186, 108), 72, ww * 0.9)
    P.bottom_scrim(img, 1120, 110)
    P.add_grain(img, 7)
    return img


def header(d, label="睡前陪伴 · 今晚一集"):
    P.draw_tracked(d, 84, 100, label, P.font(P.SANS, 26), (232, 196, 152, 235), tracking=5)
    d.line([(84 * S, 124 * S), (128 * S, 124 * S)], fill=(220, 203, 162, 220), width=max(1, int(2 * S)))


def footer(d, text="18 岁以上 · 免费 · 放松陪伴，非医疗建议"):
    P.draw_tracked(d, 84, 1404, text, P.font(P.SANS_LIGHT, 22), (140, 126, 108, 250), tracking=0.5)


def save(img, name):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    img.convert("RGB").resize((W, H), Image.LANCZOS).save(p, optimize=True)
    print("saved", p, round(os.path.getsize(p) / 1024), "KB")


# ---------- 01 封面：温暖竖版，无二维码 ----------
def card_cover():
    img = warm_bg(scene=True)
    d = ImageDraw.Draw(img)
    header(d, "睡前陪伴 · 温暖系列")
    P.draw_tracked(d, 84, 438, "邀 请 你 试 听 一 晚", P.font(P.SANS_LIGHT, 28), (222, 205, 164, 240), tracking=7)
    P.draw_tracked(d, 84, 578, "留一盏灯，", P.font(P.SERIF, 108), CREAM + (255,), tracking=4)
    P.draw_tracked(d, 84, 712, "慢慢暖下来", P.font(P.SERIF, 108), CREAM + (255,), tracking=4)
    P.draw_tracked(d, 84, 792, "一段 20 分钟的温暖故事，点开就播。", P.font(P.SANS_LIGHT, 34), BODY + (255,), tracking=1.2)
    P.draw_tracked(d, 84, 846, "可以锁屏，播完，它会自己停下来。", P.font(P.SANS_LIGHT, 34), BODY + (255,), tracking=1.2)
    P.draw_tracked(d, 84, 926, "不用注册　·　不保存你说的话　·　点开就播", P.font(P.SANS_LIGHT, 27), MUTED + (255,), tracking=1)
    P.draw_tracked(d, 84, 1118, "第 4 集", P.font(P.SANS_LIGHT, 25), WARM + (245,), tracking=5)
    P.draw_tracked(d, 84, 1182, "《暖灯小屋》", P.font(P.SERIF, 56), CREAM + (255,), tracking=2)
    P.draw_tracked(d, 84, 1236, "18 岁以上 · 免费试听", P.font(P.SANS_LIGHT, 25), MUTED + (255,), tracking=1)
    # 右下角无码 CTA
    P.draw_tracked(d, 996, 1180, "评论区第一条", P.font(P.SERIF, 46), (238, 212, 168, 250), tracking=2, anchor="right")
    P.draw_tracked(d, 996, 1236, "复制到浏览器打开", P.font(P.SANS_LIGHT, 26), MUTED + (255,), tracking=1, anchor="right")
    footer(d, "放松陪伴，非医疗建议 · 长期睡不好请就医")
    save(img, "01_封面_留一盏灯_无码.png")


# ---------- 02 它是什么 ----------
def card_what():
    img = warm_bg()
    d = ImageDraw.Draw(img)
    header(d)
    P.draw_tracked(d, 84, 400, "它 是 什 么", P.font(P.SANS_LIGHT, 28), (222, 205, 164, 240), tracking=6)
    P.draw_tracked(d, 84, 560, "一个声音入口，", P.font(P.SERIF, 96), CREAM + (255,), tracking=4)
    P.draw_tracked(d, 84, 690, "不是聊天 AI", P.font(P.SERIF, 96), CREAM + (255,), tracking=4)
    d.line([(84 * S, 780 * S), (996 * S, 780 * S)], fill=(120, 96, 70, 120), width=max(1, int(1.2 * S)))
    ys = [880, 968, 1056]
    lines = [
        "不选模式，不选音色，点一下就出声。",
        "不提问，不追问，不用你回应。",
        "一集约 20 分钟，播完它自己停。",
    ]
    for y, t in zip(ys, lines):
        P.draw_tracked(d, 84, y, t, P.font(P.SANS_LIGHT, 38), BODY + (255,), tracking=1)
    footer(d)
    save(img, "02_它是什么.png")


# ---------- 03 三个细节 ----------
def card_three():
    img = warm_bg()
    d = ImageDraw.Draw(img)
    header(d)
    P.draw_tracked(d, 84, 400, "三 个 小 细 节", P.font(P.SANS_LIGHT, 28), (222, 205, 164, 240), tracking=6)
    items = [
        ("01", "点开就播", "不用注册，不用选，点一下就开始。"),
        ("02", "可以锁屏", "熄屏后声音继续；被电话打断，点一下接上。"),
        ("03", "播完自己停", "不循环，不重播；听完就是晚安。"),
    ]
    y = 540
    for num, t, desc in items:
        P.draw_tracked(d, 84, y, num, P.font(P.SANS_LIGHT, 26), WARM + (245,), tracking=4)
        P.draw_tracked(d, 160, y, t, P.font(P.SERIF, 58), CREAM + (255,), tracking=3)
        P.draw_tracked(d, 160, y + 64, desc, P.font(P.SANS_LIGHT, 30), BODY + (255,), tracking=1)
        y += 220
    footer(d)
    save(img, "03_三个小细节.png")


# ---------- 04 不注册 ----------
def card_privacy():
    img = warm_bg()
    d = ImageDraw.Draw(img)
    header(d)
    P.draw_tracked(d, 84, 400, "关 于 隐 私", P.font(P.SANS_LIGHT, 28), (222, 205, 164, 240), tracking=6)
    P.draw_tracked(d, 84, 560, "不用注册，", P.font(P.SERIF, 96), CREAM + (255,), tracking=4)
    P.draw_tracked(d, 84, 690, "也不保存你说的话", P.font(P.SERIF, 96), CREAM + (255,), tracking=4)
    d.line([(84 * S, 780 * S), (996 * S, 780 * S)], fill=(120, 96, 70, 120), width=max(1, int(1.2 * S)))
    ys = [880, 968, 1056]
    lines = [
        "不建档案，不问你是谁。",
        "没有账号，没有记录，不打卡。",
        "只想听环境声也可以：30 分钟雨声，慢慢淡出。",
    ]
    for y, t in zip(ys, lines):
        P.draw_tracked(d, 84, y, t, P.font(P.SANS_LIGHT, 38), BODY + (255,), tracking=1)
    footer(d, "AI 合成人声 · 18 岁以上 · 放松陪伴，非医疗建议")
    save(img, "04_不用注册_不保存.png")


# ---------- 05 六集 ----------
def card_six():
    img = warm_bg()
    d = ImageDraw.Draw(img)
    header(d)
    P.draw_tracked(d, 84, 360, "今 晚 有 六 集", P.font(P.SANS_LIGHT, 28), (222, 205, 164, 240), tracking=6)
    P.draw_tracked(d, 84, 470, "雨夜系列", P.font(P.SANS_LIGHT, 30), WARM + (245,), tracking=3)
    for i, name in enumerate(["《雨夜客栈》", "《雨夜渡船》", "《雨夜书铺》"], start=1):
        P.draw_tracked(d, 84, 540 + (i - 1) * 82, "第 %d 集" % i, P.font(P.SANS_LIGHT, 26), MUTED + (255,), tracking=2)
        P.draw_tracked(d, 220, 540 + (i - 1) * 82, name, P.font(P.SERIF, 50), CREAM + (255,), tracking=2)
    P.draw_tracked(d, 84, 820, "温暖系列", P.font(P.SANS_LIGHT, 30), WARM + (245,), tracking=3)
    for i, name in enumerate(["《暖灯小屋》", "《炉火边》", "《晚风还暖》"], start=4):
        P.draw_tracked(d, 84, 890 + (i - 4) * 82, "第 %d 集" % i, P.font(P.SANS_LIGHT, 26), MUTED + (255,), tracking=2)
        P.draw_tracked(d, 220, 890 + (i - 4) * 82, name, P.font(P.SERIF, 50), CREAM + (255,), tracking=2)
    P.draw_tracked(d, 84, 1160, "默认第 1 集；底下点「换一集」就能切。", P.font(P.SANS_LIGHT, 30), BODY + (255,), tracking=1)
    P.draw_tracked(d, 84, 1220, "不想听故事，也可以只听 30 分钟雨声。", P.font(P.SANS_LIGHT, 30), BODY + (255,), tracking=1)
    footer(d)
    save(img, "05_今晚有六集.png")


# ---------- 06 怎么听 ----------
def card_how():
    img = warm_bg()
    d = ImageDraw.Draw(img)
    header(d)
    P.draw_tracked(d, 84, 400, "怎 么 听", P.font(P.SANS_LIGHT, 28), (222, 205, 164, 240), tracking=6)
    P.draw_tracked(d, 84, 580, "评论区第一条", P.font(P.SERIF, 108), CREAM + (255,), tracking=4)
    P.draw_tracked(d, 84, 700, "复制到浏览器打开就行", P.font(P.SANS_LIGHT, 40), BODY + (255,), tracking=1)
    P.draw_tracked(d, 84, 760, "（找不到就私信我）", P.font(P.SANS_LIGHT, 30), MUTED + (255,), tracking=1)
    d.line([(84 * S, 840 * S), (996 * S, 840 * S)], fill=(120, 96, 70, 120), width=max(1, int(1.2 * S)))
    P.draw_tracked(d, 84, 940, "免费 · 开源 · 无广告", P.font(P.SANS_LIGHT, 38), BODY + (255,), tracking=1)
    P.draw_tracked(d, 84, 1010, "AI 合成人声 · 18 岁以上", P.font(P.SANS_LIGHT, 38), BODY + (255,), tracking=1)
    P.draw_tracked(d, 84, 1080, "放松陪伴，非医疗建议", P.font(P.SANS_LIGHT, 38), BODY + (255,), tracking=1)
    footer(d, "长期睡不好，请去看医生")
    save(img, "06_怎么听.png")


if __name__ == "__main__":
    card_cover()
    card_what()
    card_three()
    card_privacy()
    card_six()
    card_how()
