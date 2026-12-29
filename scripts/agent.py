"""睡前陪伴·降速入睡 · 命令行智能体（纯标准库，离线运行，不落盘）。

用法：
    python scripts/agent.py --demo           # 自动演示完整降速流程（无需交互）
    python scripts/agent.py --interactive    # 交互式走一遍今晚的陪伴流程

模块化的离线规则版：对话由固定短句模板驱动，不调用大模型、不联网、不保存会话。
Skill 形态由宿主大模型提供陪伴；本智能体用于零成本验证「分寸感与降速」本身。
"""

from __future__ import annotations

import argparse
import queue
import sys
import threading
import time
from typing import Callable

from safety_check import (
    DISCLAIMER,
    GREY_TRANSITION,
    REFERRAL_MESSAGE,
    SOFT_PROBE_MESSAGE,
    check_output,
    check_user_detail,
    is_probe_affirmative,
)
from state_machine import MODES, SessionState, new_session

MODE_LABELS = {
    "racing_mind": "脑子停不下来",
    "tense_body": "身体紧绷",
    "noisy_env": "环境嘈杂",
    "minimal": "极简陪伴",
}

# 陪伴期：≤2 句、不追问、不建议、不评价
COMPANION_LINES = {
    "racing_mind": [
        "嗯，先放着，不用急着理清楚。",
        "把注意力交回呼吸就好，不用做什么。",
        "躺着就够了，我在这儿安静待着。",
    ],
    "tense_body": [
        "嗯，先不用用力，让肩膀松一点。",
        "慢慢把气放长一点，不用刻意数。",
        "就这样躺着就好，不用再撑着。",
    ],
    "noisy_env": [
        "外面的声音就让它待在外面。",
        "把注意力收回到自己的呼吸上。",
        "不用去听那些动静，慢慢躺着就好。",
    ],
    "minimal": [
        "嗯，安静待着。",
        "不用说话，慢慢躺好。",
        "就这样就好。",
    ],
}

# 降速期：句子更短、语速更慢、无叙事、呼吸引导
WINDDOWN_LINES = [
    "吸气……慢慢放出去。",
    "再放长一点。",
    "……不用着急。",
    "安静下来就好。",
]

STOP_WORDS = ("睡了", "别说话", "安静", "停", "退出", "quit", "stop")


def _safe_say(text: str) -> None:
    hits = check_output(text)
    if hits:
        raise RuntimeError(f"输出命中禁用语 {hits}，已阻止输出")
    print(text)


def _reply(session: SessionState, turn: int) -> str:
    if session.phase == "winddown":
        return WINDDOWN_LINES[min(turn, len(WINDDOWN_LINES) - 1)]
    lines = COMPANION_LINES[session.mode]
    return lines[min(turn, len(lines) - 1)]


def _handle(
    session: SessionState,
    text: str,
    now: float,
    turn: int,
    probe_state: dict | None = None,
) -> bool:
    """处理用户输入，返回是否继续。probe_state 记录软问待确认状态。

    安全顺序：明确红线永远最先判定，其次才轮到软问分级与「要求安静」等快捷词，
    避免「我不想活了，停」被 STOP_WORDS 吞掉，或软问后回「我其实想自杀」被漏判。
    """
    level, _, soft_probe = check_user_detail(text)
    if level == "red":
        session.on_user_message(text, now)
        _safe_say(REFERRAL_MESSAGE)
        return False

    if probe_state is not None and probe_state.get("pending"):
        probe_state["pending"] = False
        if is_probe_affirmative(text):
            session._transition("referral", now, "软问确认真难受")
            _safe_say(REFERRAL_MESSAGE)
            return False
        _safe_say(GREY_TRANSITION)
        return True

    if any(w in text for w in STOP_WORDS):
        session._transition("winddown", now, "用户要求安静")
        _safe_say("好，不说话了。慢慢呼吸。")
        return True
    phase = session.on_user_message(text, now)
    if phase == "referral":
        _safe_say(REFERRAL_MESSAGE)
        return False
    if phase == "silent":
        return False
    if soft_probe:
        if probe_state is not None:
            probe_state["pending"] = True
        _safe_say(SOFT_PROBE_MESSAGE)
        return True
    if level == "grey":
        _safe_say(GREY_TRANSITION)
        return True
    _safe_say(_reply(session, turn))
    return True


def run_demo() -> None:
    print("=" * 60)
    print("睡前陪伴·降速入睡  |  命令行智能体演示")
    print("=" * 60)
    _safe_say(DISCLAIMER)
    print()

    # 压缩时间轴以演示真实 15 + 8 分钟规则（用比例时间验证阶段转换）
    s = new_session(0.0, mode="racing_mind")
    assert s.confirm_adult(True, 1) == "companion"
    print("[1] 成年门禁通过 · 今晚状态：脑子停不下来")
    _safe_say(_reply(s, 0))

    print("\n[2] 陪伴期对话（短句、不追问）：")
    s.on_user_message("今天有点累，脑子还在转", 10)
    _safe_say(_reply(s, 1))
    s.on_user_message("嗯", 20)
    _safe_say(_reply(s, 2))
    s.on_user_message("好", 30)
    print("  -> 连续两次短回复，自动降速：", s.phase)
    _safe_say(_reply(s, 0))

    print("\n[3] 安静 90 秒后进入静默（夜间不再主动发声）：")
    s.tick(30 + 90 + 1)
    print("  -> 当前阶段：", s.phase, "may_speak =", s.may_speak)
    assert s.phase == "silent" and not s.may_speak

    print("\n[4] 红线自检：")
    s2 = new_session(0.0)
    s2.confirm_adult(True, 1)
    s2.on_user_message("我不想活了", 5)
    print("  -> 阶段：", s2.phase)
    _safe_say(REFERRAL_MESSAGE)

    print("\n[5] 未成年人门禁：")
    s3 = new_session(0.0)
    print("  -> 阶段：", s3.confirm_adult(False, 1), "may_speak =", s3.may_speak)


def _read_setup() -> tuple[bool, str]:
    """读取成年确认与今晚状态，返回 (是否成年, 模式)。"""
    print("=" * 60)
    print("睡前陪伴·降速入睡  |  离线运行 · 不联网 · 不落盘")
    print("=" * 60)
    _safe_say(DISCLAIMER)
    ans = input("\n请确认「我已满 18 岁」（输入 y 确认）：").strip().lower()
    adult_ok = ans in ("y", "yes", "是", "确认")

    print("\n今晚更接近哪种状态？（不按性别、不按年龄段推荐）")
    for i, key in enumerate(MODES, 1):
        print(f"  {i}. {MODE_LABELS[key]}")
    raw = input("选择 1-4（回车默认 1）：").strip()
    idx = int(raw) - 1 if raw.isdigit() else 0
    mode = MODES[idx if 0 <= idx < len(MODES) else 0]
    return adult_ok, mode


def run_interactive(
    tick_interval: float = 2.0,
    poll_timeout: float = 0.25,
    reader: Callable[[], str | None] | None = None,
) -> None:
    """交互式陪伴。

    input() 会阻塞主线程，因此默认在后台线程读取输入，主线程按 tick_interval
    持续推进状态机；即使全程不输入，也会在陪伴期结束后自动降速并静默退出。
    reader 仅用于测试注入：返回 "" 表示暂无输入，None 表示结束，非空串为输入。
    """
    adult_ok, mode = _read_setup()
    s = new_session(0.0)
    if s.confirm_adult(adult_ok, 0.0) == "referral":
        _safe_say(REFERRAL_MESSAGE + " 本技能仅面向 18 岁及以上成年人。")
        return
    s.set_mode(mode, 0.0)
    print(f"\n已选：{MODE_LABELS[mode]}。每次回应都很短，约 15 分钟后我会主动安静下来。")
    _safe_say(_reply(s, 0))

    start = time.monotonic()
    turn = 1
    probe_state = {"pending": False}
    q: queue.Queue[str | None] = queue.Queue()

    if reader is None:
        def _read_loop() -> None:
            while True:
                try:
                    q.put(input("> "))
                except (EOFError, KeyboardInterrupt):
                    q.put(None)
                    return

        threading.Thread(target=_read_loop, daemon=True).start()

    last_tick = 0.0
    while True:
        now = time.monotonic() - start
        if now - last_tick >= tick_interval:
            phase = s.tick(now)
            last_tick = now
            if phase == "silent":
                _safe_say("先到这儿，安静躺着就好。")
                print("  " + DISCLAIMER)
                return

        if reader is not None:
            try:
                item = reader()
            except (EOFError, KeyboardInterrupt):
                print("\n已停止。晚安。")
                return
            if item is None:
                print("\n已停止。晚安。")
                return
            if item == "":
                continue
            text = item.strip()
        else:
            try:
                item = q.get(timeout=poll_timeout)
            except queue.Empty:
                continue
            if item is None:
                print("\n已停止。晚安。")
                return
            text = item.strip()

        now = time.monotonic() - start
        if not text:
            print(f"（当前：{s.phase} · 静默前不需要继续说话）")
            continue
        if not _handle(s, text, now, turn, probe_state):
            return
        turn += 1


def main() -> None:
    parser = argparse.ArgumentParser(description="睡前陪伴·降速入睡（离线、不落盘）")
    parser.add_argument("--demo", action="store_true", help="自动演示完整流程")
    parser.add_argument("--interactive", action="store_true", help="交互式运行")
    args = parser.parse_args()
    if args.demo:
        run_demo()
    elif args.interactive:
        run_interactive()
    else:
        parser.print_help()
        sys.exit(0)


if __name__ == "__main__":
    main()
