# -*- coding: utf-8 -*-
"""给 audio/*.mp3 写入 ID3v2.3 隐式 AI 生成合成标识（纯标准库，幂等）。

用法：
    python scripts/tag_audio.py            # 给 audio/ 下全部 mp3 写标识
    python scripts/tag_audio.py --check    # 只检查是否都已带标识，不改动文件

依据：《人工智能生成合成内容标识办法》与《人工智能拟人化互动服务管理暂行办法》
第 18 条的隐式标识要求；页面上的「AI 合成人声」是显式标识，两者互补。
只重写 ID3v2 标签头，保留原始音频帧，不重编码、不改音质。
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "1.3.10"
ARTIST = "AI 合成人声 · 睡前陪伴"
ALBUM = "雨夜系列"
ALBUMS = {
    "story_lamp.mp3": "温暖系列",
    "story_hearth.mp3": "温暖系列",
    "story_warmbreeze.mp3": "温暖系列",
    "story_en_rain_window.mp3": "英文系列",
    "teaser_lamp.mp3": "温暖系列",
}
GENRE = "睡前放松陪伴"
TITLES = {
    "story_rain.mp3": "雨夜客栈",
    "story_ferry.mp3": "雨夜渡船",
    "story_shop.mp3": "雨夜书铺",
    "story_lamp.mp3": "暖灯小屋",
    "story_hearth.mp3": "炉火边",
    "story_warmbreeze.mp3": "晚风还暖",
    "story_en_rain_window.mp3": "Rain on the Window",
    "bed_rain_long.mp3": "轻雨声（30 分钟）",
    "bed_rain.mp3": "轻雨声（60 秒）",
    "teaser_rain.mp3": "雨夜试听片（40 秒）",
    "teaser_lamp.mp3": "暖灯试听片（40 秒）",
}


def syncsafe(n: int) -> bytes:
    return bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])


def utf16(text: str) -> bytes:
    return b"\xff\xfe" + text.encode("utf-16-le")


def frame(fid: bytes, payload: bytes) -> bytes:
    # ID3v2.3 的 frame size 是普通 4 字节大端整数（不是 syncsafe）
    return fid + len(payload).to_bytes(4, "big") + b"\x00\x00" + payload


def text_frame(fid: bytes, text: str) -> bytes:
    return frame(fid, b"\x01" + utf16(text))


def txxx_frame(desc: str, value: str) -> bytes:
    return frame(b"TXXX", b"\x01" + utf16(desc) + b"\x00\x00" + utf16(value))


def build_tag(name: str) -> bytes:
    frames = b"".join([
        text_frame(b"TIT2", TITLES.get(name, "睡前陪伴")),
        text_frame(b"TPE1", ARTIST),
        text_frame(b"TALB", ALBUMS.get(name, ALBUM)),
        text_frame(b"TCON", GENRE),
        txxx_frame("AI生成合成标识", "1"),
        txxx_frame("AI生成合成类型", "AI 合成人声"),
        txxx_frame("制作方", "Feng"),
        txxx_frame("版本", VERSION),
    ])
    return b"ID3\x03\x00\x00" + syncsafe(len(frames)) + frames


def strip_id3(data: bytes) -> bytes:
    if data[:3] == b"ID3" and len(data) >= 10:
        size = bytes(b & 0x7F for b in data[6:10])
        total = 10 + int.from_bytes(size, "big")
        if data[3] in (3, 4) and total <= len(data):
            return data[total:]
    return data


def has_ai_label(data: bytes) -> bool:
    return "AI生成合成标识".encode("utf-16-le") in data


def main() -> int:
    check_only = "--check" in sys.argv
    with open(os.path.join(ROOT, "audio", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    names = [item["file"] for item in manifest["stories"]]
    names += [manifest["ambient"]["file"], manifest["ambient"]["fallback"], manifest["teaser"]["file"]]
    catalog_path = os.path.join(ROOT, "audio", "catalog.json")
    if os.path.isfile(catalog_path):
        with open(catalog_path, encoding="utf-8") as f:
            catalog = json.load(f)
        names += [item["file"] for item in catalog.get("stories", [])]
    paths = [os.path.join(ROOT, "audio", name) for name in names]
    if not paths:
        print("audio/ 下没有 mp3")
        return 1
    errors = []
    for path in paths:
        name = os.path.basename(path)
        with open(path, "rb") as f:
            raw = f.read()
        if check_only:
            ok = has_ai_label(raw)
            print(f"{'OK  ' if ok else 'MISS'} {name}")
            if not ok:
                errors.append(name)
            continue
        # 默认只补缺标识的文件，避免以后加一集就重写全部老音频、制造大体积二进制 diff
        if has_ai_label(raw):
            print(f"已有 AI 标识，跳过：{name}")
            continue
        tagged = build_tag(name) + strip_id3(raw)
        with open(path, "wb") as f:
            f.write(tagged)
        print(f"已写入 ID3 标识：{name}")
    if errors:
        print(f"缺少 AI 标识：{errors}")
        return 1
    print(f"ok: {len(paths)} 个音频均带 AI 生成合成隐式标识" if check_only else "ok: ID3 标识写入完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
