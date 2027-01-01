"""发版时同步同源下载页两个 APK 的版本号与 SHA256。

用法：python scripts/update_download_page.py <version> <full_sha256> <lite_sha256>
"""

from __future__ import annotations

import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PAGE = os.path.join(ROOT, "download", "index.html")


def main() -> int:
    if len(sys.argv) != 4:
        print("用法：python scripts/update_download_page.py <version> <full_sha256> <lite_sha256>", file=sys.stderr)
        return 2
    version, sha, lite_sha = (x.strip() for x in sys.argv[1:4])
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        print("版本号格式不对", file=sys.stderr)
        return 2
    for name, value in (("full", sha), ("lite", lite_sha)):
        if not re.fullmatch(r"[0-9a-f]{64}", value):
            print(f"{name} SHA256 格式不对", file=sys.stderr)
            return 2
    for rel in ("download/sleep-companion-android.apk", "download/sleep-companion-android-lite.apk"):
        if not os.path.isfile(os.path.join(ROOT, rel)):
            print(f"缺少 {rel}", file=sys.stderr)
            return 1

    with open(PAGE, encoding="utf-8") as f:
        html = f.read()
    # release 包不带调试信息，体积与 debug 包不同；按实际 APK 大小同步下载页标称体积
    full_mb = os.path.getsize(os.path.join(ROOT, "download/sleep-companion-android.apk")) / 1_000_000
    lite_mb = os.path.getsize(os.path.join(ROOT, "download/sleep-companion-android-lite.apk")) / 1_000_000
    for label, mb in (("下载完整离线版（", full_mb), ("下载轻量尝鲜版（", lite_mb)):
        html, count = re.subn(
            r"(" + re.escape(label) + r"约?\s*)[0-9.]+ MB",
            lambda m, value=mb: m.group(1) + f"{value:.2f} MB",
            html,
        )
        if count != 1:
            print(f"下载页未找到唯一的 {label} 体积标注", file=sys.stderr)
            return 1
    v = "v" + version
    for tag, ident, value in (
        ("span", "apkVersionBtn", v),
        ("span", "apkVersionText", v),
        ("code", "apkSha", sha),
        ("span", "liteApkVersion", v),
        ("code", "liteApkSha", lite_sha),
    ):
        pattern = r"(<%s id=\"%s\">)[^<]*(</%s>)" % (tag, ident, tag)
        html, count = re.subn(pattern, lambda m: m.group(1) + value + m.group(2), html)
        if count != 1:
            print(f"下载页未找到唯一的 {ident}", file=sys.stderr)
            return 1
    offline_url = "https://github.com/joge11791-web/sleep-companion/releases/tag/" + v + "-android"
    html, count = re.subn(
        r"(<a class=\"link\" id=\"offlineReleaseLink\" href=\")[^<]*?(\"[^>]*>离线完整包</a>)",
        lambda m: m.group(1) + offline_url + m.group(2),
        html,
    )
    if count != 1:
        print("下载页未找到唯一的 offlineReleaseLink", file=sys.stderr)
        return 1
    with open(PAGE, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"下载页已同步：{v} / full {sha[:12]}… / lite {lite_sha[:12]}…")
    return 0


if __name__ == "__main__":
    sys.exit(main())
