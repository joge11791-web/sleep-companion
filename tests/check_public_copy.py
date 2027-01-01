"""对外文案零负面词与 WorkBuddy 上架版字段验收。运行：python tests/check_public_copy.py"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# 负面词只应出现在程序内部词表/常量中，不出现在界面、文档、市场介绍里
PUBLIC_FORBIDDEN = re.compile(
    r"自杀|轻生|不想活|不想睁开眼|活够了|消失算了|结束生命|自伤|自残|"
    r"SOFT_PROBE|随口说说|(?<!\d)(12356|120|110)(?!\d|\s*字)"
)
# 内部词表/绘图脚本不含对外文案；绘图坐标可能误命中紧急号码字面量
ALLOWED_CODE_ONLY = {
    "scripts/safety_check.py", "web/safety_rules.js", "scripts/make_avatar.py",
    "scripts/make_social_cards.py",     "scripts/make_social_cover.py",
    "scripts/make_pack_v2.py",          "scripts/make_moments_poster.py",
    "推广/首周切片_20261231/build_slices.py",
    "app/www/web/safety_rules.js",
}
EXTS = {".md", ".html", ".js", ".py", ".json", ".yaml", ".yml", ".txt"}
REQUIRED_FIELDS = [
    "name", "display_name", "display_name_en", "description",
    "description_zh", "description_en", "version", "author",
]


def public_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [
            d for d in dirnames
            if d not in (".git", "tests", "dist", "assets", "__pycache__", "prototype",
                         "node_modules", "www")
        ]
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            if os.path.splitext(name)[1].lower() in EXTS and rel not in ALLOWED_CODE_ONLY:
                yield rel, full


def check_copy() -> list[str]:
    errors = []
    for rel, full in public_files():
        with open(full, encoding="utf-8") as f:
            for lineno, line in enumerate(f, 1):
                hit = PUBLIC_FORBIDDEN.search(line)
                if hit:
                    errors.append(f"{rel}:{lineno} 命中对外禁词「{hit.group(0)}」")
    return errors


def parse_frontmatter(path: str) -> dict[str, str]:
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("缺少 YAML frontmatter 起始 ---")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValueError("缺少 YAML frontmatter 结束 ---")
    fields = {}
    for line in lines[1:end]:
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("-"):
            continue
        if ":" in s:
            k, v = s.split(":", 1)
            fields[k.strip()] = v.strip()
    return fields


def check_marketplace_skill() -> list[str]:
    errors = []
    p = os.path.join(ROOT, "release", "workbuddy", "SKILL.md")
    if not os.path.isfile(p):
        return ["缺少 release/workbuddy/SKILL.md"]
    fields = parse_frontmatter(p)
    for key in REQUIRED_FIELDS:
        if not fields.get(key):
            errors.append(f"上架版 frontmatter 缺少 {key}")
    if fields.get("version") and not re.fullmatch(r"\d+\.\d+\.\d+", fields["version"]):
        errors.append("上架版 version 需为三段式，如 1.0.0")
    # YAML 冒号炸弹：未加引号的值里出现「半角冒号 + 空格」
    for key, val in fields.items():
        if ": " in val and not (val.startswith('"') and val.endswith('"')):
            errors.append(f"上架版字段 {key} 含未转义的冒号空格")
    return errors


def main() -> int:
    errors = check_copy() + check_marketplace_skill()
    if errors:
        print("验收失败：")
        for e in errors:
            print(" -", e)
        return 1
    print("验收通过：对外文案零负面词；上架版 frontmatter 字段齐全且 YAML 安全。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
