# -*- coding: utf-8 -*-
"""打分发包（v1.3.14，含七集内置音频说明）。用法：python scripts/build_dist.py

- dist/sleep-companion-skill.zip                     通用版，根目录直接是 SKILL.md
- dist/sleep-companion-skill-workbuddy.zip            WorkBuddy 上架版（市场必填字段）
- dist/sleep-companion-skill-workbuddy-foldered.zip  同上，外层多一层 sleep-companion/
- dist/sleep-companion-offline-full.zip              完整离线包（含全部内置音频，不进市场）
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

# 市场/导入包：只放运行所需，两级目录以内，剔除剧本、测试语料、构建工具与无扩展名文件
MARKET_FILES = [
    "SKILL.md",
    "CHANGELOG.md",
    "INSTALL.md",
    "README.en.md",
    "README.md",
    "audio/README.md",
    "audio/manifest.json",
    "audio/catalog.json",
    "index.html",
    "invite/index.html",
    "references/01_人群与今晚声音.md",
    "references/02_陪伴期.md",
    "references/03_降速期.md",
    "references/04_静默与结束.md",
    "references/05_安全与合规.md",
    "references/06_平台接入.md",
    "scripts/agent.py",
    "scripts/safety_check.py",
    "scripts/state_machine.py",
    "web/index.html",
    "web/feedback.html",
    "web/error.html",
    "web/safety_rules.js",
    "web/icon-512.png",
    "web/manifest.webmanifest",
    "web/bg-rain.webp",
    "web/bg-ferry.webp",
    "web/bg-shop.webp",
    "web/bg-lamp.webp",
    "web/bg-hearth.webp",
    "web/bg-warmbreeze.webp",
]

# 离线完整包 / 仓库交付：额外保留剧本、构建脚本、测试与元数据
FULL_FILES = MARKET_FILES + [
    ".gitignore",
    ".nojekyll",
    "LICENSE",
    "audio/script/story_rain.txt",
    "audio/script/story_ferry.txt",
    "audio/script/story_shop.txt",
    "scripts/tag_audio.py",
    "tests/check_public_copy.py",
    "tests/test_dialogue.py",
    "tests/web_behavior_check.js",
]

REQUIRED_FIELDS = (
    "name", "display_name", "display_name_en", "description",
    "description_zh", "description_en", "version", "author",
)
SECRET_RE = re.compile(
    r"sk-[A-Za-z0-9]{16,}|AKID[A-Za-z0-9]{12,}|gh[pousr]_[A-Za-z0-9]{20,}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", re.I
)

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
          extra_files: list[str] | None = None, files: list[str] | None = None) -> int:
    out = os.path.join(DIST, out_name)
    files = list(files if files is not None else FULL_FILES) + list(extra_files or [])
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


def preflight(name: str, prefix: str = "", market: bool = True) -> None:
    """按 WorkBuddy 开放平台实测规则做本地预检，避免上传后反复被打回。"""
    path = os.path.join(DIST, name)
    assert os.path.getsize(path) <= 3 * 1024 * 1024, f"{name} 超过 3 MB 上限"
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        assert not any("__MACOSX" in n or n.endswith(".DS_Store") for n in names), f"{name} 含系统元数据"
        assert not any(n.lower().endswith((".mp3", ".wav")) for n in names), f"{name} 含大音频"
        rels = [n[len(prefix):] if prefix and n.startswith(prefix) else n for n in names]
        deep = [r for r in rels if r.count("/") > 1]
        assert not deep, f"{name} 超过两级目录：{deep}"
        noext = [r for r in rels if not os.path.splitext(os.path.basename(r))[1]]
        assert not noext, f"{name} 含无扩展名文件：{noext}"
        landing = zf.read(prefix + "index.html").decode("utf-8")
        m = re.search(r'url=\./([^"\']+)', landing)
        if m:
            target = m.group(1).rstrip("/") + "/index.html"
            assert prefix + target in names, f"{name} 根 index.html 跳转到 {target}，但包内缺这个文件"
        skill = zf.read(prefix + "SKILL.md").decode("utf-8")
        fm = skill.split("---", 2)[1] if skill.startswith("---") else ""
        fields = {}
        for line in fm.splitlines():
            m = re.match(r"^\s*([a-z_]+):\s*(.*)$", line)
            if m:
                fields[m.group(1)] = m.group(2).strip()
        required = REQUIRED_FIELDS if market else ("name", "description")
        missing = [k for k in required if k not in fields]
        assert not missing, f"{name} 缺必填字段：{missing}"
        assert re.fullmatch(r"\"?\d+\.\d+\.\d+\"?", fields["version"]), f"{name} 版本非三段式"
        for key in ("examples_zh", "examples_en", "examples"):
            if key in fields:
                cnt = len(re.findall(r'"[^"]+"', fields[key])) if fields[key].startswith("[") else 0
                if cnt:
                    assert cnt <= 3, f"{name} {key} 超过 3 条"
        for line in fm.splitlines():
            if re.search(r'"[^"]*:\s+[^"]*"', line):
                assert False, f"{name} YAML 冒号炸弹风险：{line}"
        text = "\n".join(
            zf.read(n).decode("utf-8", "ignore")
            for n in names if n.lower().endswith((".md", ".py", ".js", ".html", ".json", ".txt", ".webmanifest"))
        )
        hit = SECRET_RE.search(text)
        assert not hit, f"{name} 疑似明文密钥：{hit.group(0)[:12]}..."


def main() -> None:
    os.makedirs(DIST, exist_ok=True)
    with open(MARKET_SKILL, "w", encoding="utf-8", newline="\n") as f:
        f.write(make_market_skill())

    with open(os.path.join(ROOT, "audio", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    audio_files = [item["file"] for item in manifest["stories"]]
    audio_files += [manifest["ambient"]["file"], manifest["ambient"]["fallback"], manifest["teaser"]["file"]]
    with open(os.path.join(ROOT, "audio", "catalog.json"), encoding="utf-8") as f:
        audio_files += [item["file"] for item in json.load(f).get("stories", [])]
    offline_files = ["audio/" + name for name in audio_files]

    sizes = {
        "sleep-companion-skill.zip": build("sleep-companion-skill.zip", "", files=MARKET_FILES),
        "sleep-companion-skill-workbuddy.zip": build(
            "sleep-companion-skill-workbuddy.zip", "", {"SKILL.md": "release/workbuddy/SKILL.md"},
            files=MARKET_FILES),
        "sleep-companion-skill-workbuddy-foldered.zip": build(
            "sleep-companion-skill-workbuddy-foldered.zip", "sleep-companion/",
            {"SKILL.md": "release/workbuddy/SKILL.md"}, files=MARKET_FILES),
        "sleep-companion-offline-full.zip": build(
            "sleep-companion-offline-full.zip", "", extra_files=offline_files),
    }
    for name, size in sizes.items():
        print(f"{name}: {size/1024:.0f} KB")

    for name in list(sizes)[:3]:
        preflight(name, "sleep-companion/" if "foldered" in name else "", market="workbuddy" in name)
    with zipfile.ZipFile(os.path.join(DIST, "sleep-companion-offline-full.zip")) as zf:
        packed = [n for n in zf.namelist() if n.lower().endswith(".mp3")]
        assert sorted(packed) == sorted(offline_files), f"离线包音频不齐：{packed}"

    with open(os.path.join(DIST, "SHA256SUMS.txt"), "w", encoding="utf-8", newline="\n") as f:
        for name in sizes:
            f.write(f"{sha256(os.path.join(DIST, name))}  {name}\n")
    print("ok: 3 个市场轻量包（预检通过）+ 1 个离线完整包 + SHA256SUMS.txt 已生成")


if __name__ == "__main__":
    main()
