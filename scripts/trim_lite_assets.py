"""为「轻量尝鲜版」APK 裁剪本地音频，只保留首集与兜底短音。

原理：播放器 web/index.html 的 srcChain() 本就按「本地 ../audio/ → 在线候选」依次尝试，
因此轻量包缺的音频会在首次收听时自动从 Pages 在线拉取，无需修改播放逻辑。

用法：
  python3 scripts/trim_lite_assets.py            # 裁剪 app/android 内嵌资源
  python3 scripts/trim_lite_assets.py --check    # 只检查，不删除（用于本地验收）
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
AUDIO_DIR = os.path.join(ROOT, "app", "android", "app", "src", "main", "assets", "public", "audio")

# 轻量包内置：默认第 1 集 + 60 秒兜底短雨声 + 邀请页两段 40 秒试听
KEEP = {
    "story_rain.mp3",
    "bed_rain.mp3",
    "teaser_rain.mp3",
    "teaser_lamp.mp3",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只检查并打印将要删除的文件，不改动")
    args = ap.parse_args()

    if not os.path.isdir(AUDIO_DIR):
        print(f"找不到音频目录：{AUDIO_DIR}", file=sys.stderr)
        return 1

    files = sorted(f for f in os.listdir(AUDIO_DIR) if f.lower().endswith(".mp3"))
    missing = sorted(KEEP - set(files))
    if missing:
        print(f"轻量包必需音频缺失，中止：{missing}", file=sys.stderr)
        return 1

    drop = [f for f in files if f not in KEEP]
    saved = sum(os.path.getsize(os.path.join(AUDIO_DIR, f)) for f in drop)
    print(f"轻量包保留 {len(KEEP)} 条：{', '.join(sorted(KEEP))}")
    print(f"{'将移除' if args.check else '已移除'} {len(drop)} 条，释放 {saved / 1024 / 1024:.1f} MB")
    for f in drop:
        p = os.path.join(AUDIO_DIR, f)
        print(f"  - {f} ({os.path.getsize(p) / 1024 / 1024:.1f} MB)")
        if not args.check:
            os.remove(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
