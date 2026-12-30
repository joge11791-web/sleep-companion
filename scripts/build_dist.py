# -*- coding: utf-8 -*-
"""打分发包（v1.2.2）。用法：python scripts/build_dist.py

- dist/sleep-companion-skill.zip                     通用版，根目录直接是 SKILL.md
- dist/sleep-companion-skill-workbuddy.zip            WorkBuddy 上架版（市场必填字段）
- dist/sleep-companion-skill-workbuddy-foldered.zip  同上，外层多一层 sleep-companion/
- dist/sleep-companion-offline-full.zip              完整离线包（含六个 mp3，约 32 MB，不进市场）
- dist/SHA256SUMS.txt                                四个包的 SHA-256 清单

市场版 SKILL.md 由仓库根目录 SKILL.md 的正文 + 市场必填 frontmatter 单一源生成，
写入 release/workbuddy/SKILL.md，避免两份手工维护漂移。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
MARKET_SKILL = os.path.join(ROOT, "release", "workbuddy", "SKILL.md")
STAMP = (2026, 12, 30, 10, 0, 0)

FILES = [
    "SKILL.md",
    ".gitignore",
    ".nojekyll",
    "CHANGELOG.md",
    "INSTALL.md",
    "LICENSE",
    "README.en.md",
    "README.md",
    "audio/README.md",
    "audio/manifest.json",
    "audio/script/story_rain.txt",
    "audio/script/story_ferry.txt",
    "audio/script/story_shop.txt",
    "index.html",
    "references/01_人群与今晚声音.md",
    "references/02_陪伴期.md",
    "references/03_降速期.md",
    "references/04_静默与结束.md",
    "references/05_安全与合规.md",
    "references/06_平台接入.md",
    "scripts/agent.py",
    "scripts/safety_check.py",
    "scripts/state_machine.py",
    "scripts/tag_audio.py",
    "tests/check_public_copy.py",
    "tests/test_dialogue.py",
    "tests/web_behavior_check.js",
    "web/index.html",
    "web/safety_rules.js",
    "web/icon-512.png",
    "web/manifest.webmanifest",
]

MARKET_FRONTMATTER = """---
name: sleep-companion
display_name: 睡前陪伴·今晚一集
display_name_en: Bedtime Companion
description: "睡前放松陪伴（非医疗器械，仅限18岁以上成年人）。用户说睡不着、不想睡、哄我睡、陪我躺会儿、脑子停不下来、越刷手机越精神、刷手机停不下来、睡前聊会儿、关灯了、该睡了但放不下手机、今晚安静点时使用，一个动作开始，约20分钟声音陪伴，播完自动停。"
description_zh: "点一下就开始的一集声音陪伴：约 20 分钟，人声很慢、雨声很轻，慢慢降速，播完自己停。已备纯雨声，可随时切；不追问、不打分、不保存对话。仅面向 18 岁以上成年人，非医疗器械。免费公益，不加广告、不收集数据。"
description_en: "A one-tap bedtime companion for adults 18+. One gentle 20-minute episode with soft rain, slowing down on its own and stopping when done. An ambient-only option is always there; no questions, no scores, no chat history kept. Free public welfare, no ads, no data collection. Not a medical device."
examples_zh:
- "睡不着，陪我一会儿"
- "越刷手机越精神"
- "哄我睡，别说话了"
examples_en:
- "Help me wind down"
- "I can't stop scrolling"
- "Just be quiet for a while"
version: {version}
author: Feng
---
"""


def read_version() -> str:
    with open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8") as f:
        text = f.read()
    m = re.search(r'^\s*version:\s*"([0-9]+\.[0-9]+\.[0-9]+)"', text, re.M)
    if not m:
        raise ValueError("SKILL.md 找不到三段式 version")
    return m.group(1)


def make_market_skill() -> str:
    version = read_version()
    with open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8") as f:
        text = f.read()
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip() != "":
        raise ValueError("SKILL.md frontmatter 格式异常")
    body = parts[2].lstrip("\n")
    return MARKET_FRONTMATTER.format(version=version) + "\n" + body


def build(out_name: str, prefix: str, overrides: dict[str, str] | None = None,
          extra_files: list[str] | None = None) -> int:
    out = os.path.join(DIST, out_name)
    files = list(FILES) + list(extra_files or [])
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            src = os.path.join(ROOT, (overrides or {}).get(rel, rel))
            arc = prefix + rel
            info = zipfile.ZipInfo(arc, STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(src, "rb") as f:
                zf.writestr(info, f.read())
    return os.path.getsize(out)


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    os.makedirs(DIST, exist_ok=True)
    with open(MARKET_SKILL, "w", encoding="utf-8", newline="\n") as f:
        f.write(make_market_skill())

    with open(os.path.join(ROOT, "audio", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    audio_files = [item["file"] for item in manifest["stories"]]
    audio_files += [manifest["ambient"]["file"], manifest["ambient"]["fallback"], manifest["teaser"]["file"]]
    offline_files = ["audio/" + name for name in audio_files]

    sizes = {
        "sleep-companion-skill.zip": build("sleep-companion-skill.zip", ""),
        "sleep-companion-skill-workbuddy.zip": build(
            "sleep-companion-skill-workbuddy.zip", "", {"SKILL.md": "release/workbuddy/SKILL.md"}),
        "sleep-companion-skill-workbuddy-foldered.zip": build(
            "sleep-companion-skill-workbuddy-foldered.zip", "sleep-companion/",
            {"SKILL.md": "release/workbuddy/SKILL.md"}),
        "sleep-companion-offline-full.zip": build(
            "sleep-companion-offline-full.zip", "", extra_files=offline_files),
    }
    for name, size in sizes.items():
        print(f"{name}: {size/1024:.0f} KB")

    for name in list(sizes)[:3]:
        with zipfile.ZipFile(os.path.join(DIST, name)) as zf:
            bad = [n for n in zf.namelist() if n.lower().endswith((".mp3", ".wav"))]
        assert not bad, f"市场包不应含大音频：{name} -> {bad}"
    with zipfile.ZipFile(os.path.join(DIST, "sleep-companion-offline-full.zip")) as zf:
        packed = [n for n in zf.namelist() if n.lower().endswith(".mp3")]
        assert sorted(packed) == sorted(offline_files), f"离线包音频不齐：{packed}"
    assert all(sizes[n] < 3 * 1024 * 1024 for n in list(sizes)[:3]), "市场包超过 3 MB 上限"

    with open(os.path.join(DIST, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as f:
        for name in sizes:
            f.write(f"{sha256(os.path.join(DIST, name))}  {name}\n")
    print("ok: 3 个市场轻量包（无音频）+ 1 个离线完整包 + SHA256SUMS.txt 已生成")


if __name__ == "__main__":
    main()
