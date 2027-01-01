# -*- coding: utf-8 -*-
"""增量语音包契约自检。以后只加 mp3 + catalog.json 条目时，先跑这条命令。

用法：python scripts/check_catalog.py
校验：字段完整、id/文件安全、不重复、背景复用白名单、音频存在且带 AI 隐式标识。
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import tag_audio  # noqa: E402

BGS = {"rain", "ferry", "shop", "lamp", "hearth", "warmbreeze"}
ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")
FILE_RE = re.compile(r"^story_[a-z0-9_]+\.mp3$")


def main() -> int:
    with open(os.path.join(ROOT, "audio", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    with open(os.path.join(ROOT, "audio", "catalog.json"), encoding="utf-8") as f:
        catalog = json.load(f)
    with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
        html = f.read()

    builtin = {item["id"] for item in manifest["stories"]}
    builtin_files = {item["file"] for item in manifest["stories"]}
    seen_ids = set(builtin)
    seen_files = set(builtin_files)
    errors = []
    stories = catalog.get("stories")
    if not isinstance(stories, list):
        print("catalog.json 缺少 stories 数组")
        return 1
    if not stories:
        print("ok: 当前无增量语音包（内置七集见 audio/manifest.json）")
        return 0
    for item in stories:
        sid = item.get("id", "")
        title = item.get("title", "")
        fname = item.get("file", "")
        bg = item.get("bg", "rain")
        dur = item.get("dur", 0)
        if not isinstance(sid, str) or not ID_RE.fullmatch(sid):
            errors.append(f"id 不合规：{sid}")
        elif sid in seen_ids:
            errors.append(f"id 重复：{sid}")
        seen_ids.add(sid)
        if not isinstance(title, str) or not (1 <= len(title.strip()) <= 60):
            errors.append(f"标题不合规：{title}")
        if not isinstance(fname, str) or not FILE_RE.fullmatch(fname):
            errors.append(f"文件名不合规：{fname}")
        elif fname in seen_files:
            errors.append(f"音频文件重复：{fname}")
        seen_files.add(fname)
        if bg not in BGS:
            errors.append(f"背景必须复用内置背景之一 {sorted(BGS)}，收到：{bg}")
        if not isinstance(dur, (int, float)) or dur <= 0:
            errors.append(f"时长缺失：{fname}")
        path = os.path.join(ROOT, "audio", fname)
        if not os.path.isfile(path):
            errors.append(f"音频不存在：audio/{fname}")
        else:
            with open(path, "rb") as f:
                if not tag_audio.has_ai_label(f.read()):
                    errors.append(f"缺少 AI 生成合成 ID3 标识：{fname}（运行 python scripts/tag_audio.py）")
        # 增量条目不得与页面内置 STORIES 重复（同一故事不应出现两集）
        stories_js = re.search(r"var STORIES = \[.*?\];", html, re.S).group(0)
        if f'"{fname}"' in stories_js:
            errors.append(f"增量条目与页面内置 STORIES 重复：{fname}")
        if f'"{sid}"' in stories_js:
            errors.append(f"增量 id 与页面内置 STORIES 重复：{sid}")

    if errors:
        for e in errors:
            print(" -", e)
        return 1
    print(f"ok: {len(stories)} 条增量语音包契约、背景复用与 AI 标识校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
