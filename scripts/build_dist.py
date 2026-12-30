# -*- coding: utf-8 -*-
"""打三个分发 zip（不含大音频）。用法：python scripts/build_dist.py

- dist/sleep-companion-skill.zip              通用版，根目录直接是 SKILL.md
- dist/sleep-companion-skill-workbuddy.zip    WorkBuddy 上架版（SKILL.md 用 release/workbuddy/SKILL.md）
- dist/sleep-companion-skill-workbuddy-foldered.zip  同上，外层多一层 sleep-companion/
"""
from __future__ import annotations

import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")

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
    "tests/check_public_copy.py",
    "tests/test_dialogue.py",
    "tests/web_behavior_check.js",
    "web/index.html",
    "web/safety_rules.js",
    "web/icon-512.png",
    "web/manifest.webmanifest",
]
STAMP = (2026, 12, 30, 8, 50, 0)


def build(out_name: str, prefix: str, overrides: dict[str, str] | None = None) -> int:
    out = os.path.join(DIST, out_name)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in FILES:
            src = os.path.join(ROOT, (overrides or {}).get(rel, rel))
            arc = prefix + rel
            info = zipfile.ZipInfo(arc, STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(src, "rb") as f:
                zf.writestr(info, f.read())
    return os.path.getsize(out)


def main() -> None:
    os.makedirs(DIST, exist_ok=True)
    sizes = {
        "sleep-companion-skill.zip": build("sleep-companion-skill.zip", ""),
        "sleep-companion-skill-workbuddy.zip": build(
            "sleep-companion-skill-workbuddy.zip", "", {"SKILL.md": "release/workbuddy/SKILL.md"}),
        "sleep-companion-skill-workbuddy-foldered.zip": build(
            "sleep-companion-skill-workbuddy-foldered.zip", "sleep-companion/",
            {"SKILL.md": "release/workbuddy/SKILL.md"}),
    }
    for name, size in sizes.items():
        print(f"{name}: {size/1024:.0f} KB")
    with zipfile.ZipFile(os.path.join(DIST, "sleep-companion-skill.zip")) as zf:
        bad = [n for n in zf.namelist() if n.lower().endswith((".mp3", ".wav"))]
    assert not bad, f"zip 不应含大音频：{bad}"
    print("ok: 3 个 zip 已重打，均不含大音频")


if __name__ == "__main__":
    main()
