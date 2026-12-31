"""发版时同步同源下载页的版本号与 SHA256。

用法：python scripts/update_download_page.py <version> <sha256>
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PAGE = os.path.join(ROOT, "download", "index.html")


def main() -> int:
    if len(sys.argv) != 3:
        print("用法：python scripts/update_download_page.py <version> <sha256>", file=sys.stderr)
        return 2
    version, sha = sys.argv[1].strip(), sys.argv[2].strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+", version) or not re.fullmatch(r"[0-9a-f]{64}", sha):
        print("版本号或 SHA256 格式不对", file=sys.stderr)
        return 2
    apk = os.path.join(ROOT, "download", "sleep-companion-android.apk")
    if not os.path.isfile(apk):
        print("缺少 download/sleep-companion-android.apk", file=sys.stderr)
        return 1

    with open(PAGE, encoding="utf-8") as f:
        html = f.read()
    v = "v" + version
    for tag, ident, value in (
        ("span", "apkVersionBtn", v),
        ("span", "apkVersionText", v),
        ("code", "apkSha", sha),
    ):
        pattern = r"(<%s id=\"%s\">)[^<]*(</%s>)" % (tag, ident, tag)
        html, count = re.subn(pattern, lambda m: m.group(1) + value + m.group(2), html)
        if count != 1:
            print(f"下载页未找到唯一的 {ident}", file=sys.stderr)
            return 1
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"下载页已同步：{v} / {sha[:12]}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
