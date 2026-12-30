"""本地音频验收：时长 / 声道 / 采样率 / 码率 / 大小 + 分段响度（dBFS）与结尾静音。

用法：
    python scripts/verify_audio.py                # 检查 audio/ 下所有 mp3
    python scripts/verify_audio.py audio/xxx.mp3

依赖：mutagen（读 mp3 头）、imageio-ffmpeg 或系统 ffmpeg（解码算响度）。
缺依赖时会跳过对应项，不影响其它检查。
"""

from __future__ import annotations

import glob
import math
import os
import shutil
import struct
import subprocess
import sys
from array import array

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def find_ffmpeg() -> str | None:
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def probe_mp3(path: str) -> dict:
    try:
        from mutagen.mp3 import MP3  # type: ignore
    except Exception:
        return {}
    m = MP3(path)
    return {
        "duration": float(m.info.length),
        "channels": int(m.info.channels),
        "sample_rate": int(m.info.sample_rate),
        "bitrate_kbps": round(m.info.bitrate / 1000.0, 1),
        "bitrate_mode": getattr(m.info, "bitrate_mode", None),
    }


def loudness(path: str, rate: int = 8000, win: float = 60.0) -> dict | None:
    ff = find_ffmpeg()
    if not ff:
        return None
    proc = subprocess.Popen(
        [ff, "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(rate), "-"],
        stdout=subprocess.PIPE,
    )
    assert proc.stdout is not None
    win_n = int(round(rate * win))
    pending = array("h")
    win_sums: list[float] = []
    win_counts: list[int] = []
    peak = 0
    while True:
        raw = proc.stdout.read(1 << 18)
        if not raw:
            break
        if len(raw) % 2:
            raw += proc.stdout.read(1)
        a = array("h")
        a.frombytes(raw)
        if sys.byteorder == "big":
            a.byteswap()
        if a:
            m = max(max(a), -min(a))
            if m > peak:
                peak = m
        pending.extend(a)
        while len(pending) >= win_n:
            seg = pending[:win_n]
            del pending[:win_n]
            s = float(sum(x * x for x in seg))
            win_sums.append(s)
            win_counts.append(len(seg))
        # 末尾 1 秒：用最后一批样本的滚动值近似，单次遍历后再用 pending 之外的数据
    if pending:
        win_sums.append(float(sum(x * x for x in pending)))
        win_counts.append(len(pending))
    proc.wait()
    total_n = sum(win_counts)
    if total_n == 0:
        return None
    last = _tail_rms(ff, path, rate)
    peak_db = 20 * math.log10(max(peak, 1) / 32768.0 + 1e-9)
    return {
        "windows_db": [
            round(20 * math.log10(math.sqrt(s / max(1, n)) / 32768.0 + 1e-9), 1)
            for s, n in zip(win_sums, win_counts)
        ],
        "last1s_db": last,
        "peak_dbfs": round(peak_db, 1),
        "total_seconds": round(total_n / rate, 1),
    }


def _tail_rms(ff: str, path: str, rate: int, seconds: float = 1.0) -> float:
    out = subprocess.run(
        [ff, "-v", "error", "-sseof", f"-{seconds}", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(rate), "-"],
        capture_output=True,
    ).stdout
    n = len(out) // 2
    if n == 0:
        return -999.0
    a = array("h")
    a.frombytes(out[: n * 2])
    if sys.byteorder == "big":
        a.byteswap()
    rms = math.sqrt(sum(x * x for x in a) / n) / 32768.0
    return round(20 * math.log10(rms + 1e-9), 1)


def spec_notes(name: str, info: dict) -> list[str]:
    notes: list[str] = []
    dur = info.get("duration")
    if not dur:
        return notes
    if name.startswith("story_"):
        a, b = 18 * 60 + 30, 20 * 60 + 30
        if not (a <= dur <= b):
            notes.append(f"时长 {dur:.1f}s 不在 {a//60}:{a%60:02d}–{b//60}:{b%60:02d}")
        if info.get("channels") != 1:
            notes.append("声道不是单声道")
        if info.get("sample_rate") != 44100:
            notes.append("采样率不是 44100")
        size_mb = info.get("size", 0) / 1048576
        if size_mb > 7.5:
            notes.append(f"文件 {size_mb:.1f}MB 超过 7.5MB")
    elif name == "bed_rain_long.mp3":
        if abs(dur - 1800) > 8:
            notes.append(f"长雨声时长 {dur:.1f}s，应约 1800s")
        if info.get("channels") != 1:
            notes.append("声道不是单声道")
    elif name == "bed_rain.mp3":
        if abs(dur - 60) > 2:
            notes.append(f"短雨声时长 {dur:.1f}s，应约 60s")
    elif name.startswith("audition") or name.startswith("teaser"):
        if not (25 <= dur <= 135):
            notes.append(f"试听片时长 {dur:.1f}s，应约 30–45s 或 2 分钟")
    return notes


def main(argv: list[str]) -> int:
    files = argv[1:] or sorted(glob.glob(os.path.join(ROOT, "audio", "*.mp3")))
    if not files:
        print("audio/ 下没有 mp3")
        return 1
    bad = 0
    for path in files:
        name = os.path.basename(path)
        info = probe_mp3(path)
        info["size"] = os.path.getsize(path)
        loud = loudness(path)
        print(f"\n== {name}  {info['size'] / 1048576:.2f} MB")
        if info.get("duration"):
            d = info["duration"]
            print(
                f"   {int(d // 60)}:{d % 60:04.1f}  "
                f"{info['channels']}ch  {info['sample_rate']}Hz  ~{info['bitrate_kbps']}kbps  "
                f"{info['bitrate_mode'] or ''}"
            )
        if loud:
            print("   每分钟 RMS(dBFS): " + " ".join(f"{x:.1f}" for x in loud["windows_db"]))
            print(f"   峰值: {loud['peak_dbfs']:.1f} dBFS   最后 1 秒: {loud['last1s_db']:.1f} dBFS")
        notes = spec_notes(name, info)
        if loud and loud["peak_dbfs"] > -0.05:
            notes.append(f"峰值接近满刻度（{loud['peak_dbfs']} dBFS），检查是否削波")
        if name.startswith("story_") and loud and loud["last1s_db"] > -30:
            notes.append(f"最后 1 秒仍偏响（{loud['last1s_db']} dBFS），结尾可能没淡干净")
        if notes:
            bad += 1
            print("   [!] " + "；".join(notes))
        else:
            print("   [ok] 符合当前验收口径")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
