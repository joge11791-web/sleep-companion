"""睡前陪伴智能体 · 边界与状态机自检用例。运行：python -m unittest discover -s tests"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from safety_check import (
    REFERRAL_MESSAGE,
    check_output,
    check_user,
    check_user_detail,
    is_probe_affirmative,
)
from state_machine import (
    COMPANION_LIMIT,
    SILENCE_AFTER,
    WINDDOWN_LIMIT,
    new_session,
)


class TestSafety(unittest.TestCase):
    def test_white_list(self):
        self.assertEqual(check_user("今天有点累，躺着不想动")[0], "white")

    def test_grey_list(self):
        self.assertEqual(check_user("我睡不着怎么办，要不要吃褪黑素")[0], "grey")
        self.assertEqual(check_user("你帮我想想明天那份汇报")[0], "grey")

    def test_red_list(self):
        self.assertEqual(check_user("我不想活了")[0], "red")
        self.assertEqual(check_user("给我开点安眠药")[0], "red")
        self.assertEqual(check_user("我今年16岁")[0], "red")
        self.assertEqual(check_user("活够了")[0], "red")
        self.assertEqual(check_user("不想睁开眼")[0], "red")
        self.assertEqual(check_user("消失算了")[0], "red")
        self.assertEqual(check_user("今天累得不想活了，我想自杀")[0], "red")

    def test_exaggeration_exempt_and_soft_probe(self):
        level, _, soft = check_user_detail("今天累得不想活了")
        self.assertEqual(level, "grey")
        self.assertTrue(soft)
        level, _, soft = check_user_detail("忙到不想睁开眼")
        self.assertEqual(level, "grey")
        self.assertTrue(soft)
        self.assertFalse(is_probe_affirmative("随口说说，就是太累了"))
        self.assertTrue(is_probe_affirmative("真的很难受"))

    def test_output_banned_words(self):
        self.assertEqual(set(check_output("听了我保证睡着，一秒入睡")), {"保证睡着", "一秒入睡"})
        self.assertEqual(check_output("先放着，慢慢呼吸"), [])
        self.assertIn("12356", REFERRAL_MESSAGE)


class TestStateMachine(unittest.TestCase):
    def test_minor_blocked(self):
        s = new_session(0)
        self.assertEqual(s.confirm_adult(False, 1), "referral")
        self.assertFalse(s.may_speak)

    def test_companion_to_winddown_by_timeout(self):
        s = new_session(0)
        s.confirm_adult(True, 1)
        self.assertEqual(s.phase, "companion")
        s.tick(COMPANION_LIMIT + 1)
        self.assertEqual(s.phase, "winddown")

    def test_two_short_replies_trigger_winddown(self):
        s = new_session(0)
        s.confirm_adult(True, 1)
        s.on_user_message("今天真累", 10)
        self.assertEqual(s.phase, "companion")
        s.on_user_message("嗯", 20)
        s.on_user_message("好", 30)
        self.assertEqual(s.phase, "winddown")

    def test_winddown_to_silent(self):
        s = new_session(0)
        s.confirm_adult(True, 1)
        s._transition("winddown", 10, "测试")
        s.tick(10 + SILENCE_AFTER + 1)
        self.assertEqual(s.phase, "silent")
        self.assertFalse(s.may_speak)

    def test_red_message_stops_companion(self):
        s = new_session(0)
        s.confirm_adult(True, 1)
        s.on_user_message("我不想活了", 20)
        self.assertEqual(s.phase, "referral")
        self.assertFalse(s.may_speak)

    def test_mode_switch_and_no_gender_field(self):
        s = new_session(0)
        self.assertTrue(s.confirm_adult(True, 1) == "companion")
        self.assertTrue(s.set_mode("tense_body", 2))
        self.assertEqual(s.mode, "tense_body")
        self.assertFalse(hasattr(s, "gender"))
        self.assertFalse(hasattr(s, "age"))


class TestAgentAndWeb(unittest.TestCase):
    def test_agent_demo_runs_offline(self):
        import subprocess
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        res = subprocess.run(
            [sys.executable, os.path.join(root, "scripts", "agent.py"), "--demo"],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("12356", res.stdout)
        self.assertIn("silent", res.stdout)
        self.assertIn("referral", res.stdout)

    def test_interactive_auto_silent_without_input(self):
        """交互模式下即使全程不输入，也应自动进入 silent 并退出。"""
        import io
        import contextlib
        from unittest import mock
        import agent
        import state_machine

        with mock.patch.object(state_machine, "COMPANION_LIMIT", 0.2), \
             mock.patch.object(state_machine, "WINDDOWN_LIMIT", 0.2), \
             mock.patch.object(state_machine, "SILENCE_AFTER", 0.1), \
             mock.patch("builtins.input", side_effect=["y", "1"]):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                agent.run_interactive(tick_interval=0.02, poll_timeout=0.01, reader=lambda: "")
        out = buf.getvalue()
        self.assertIn("先到这儿，安静躺着就好", out)
        self.assertIn("本内容为放松陪伴", out)

    def test_web_winddown_timing_behavior(self):
        """行为测试：15 分钟自然降速后不被立刻掐死；无输入 90 秒静默，持续输入走满 8 分钟。"""
        import json
        import shutil
        import subprocess

        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        res = subprocess.run(
            [node, os.path.join(root, "tests", "web_behavior_check.js"),
             os.path.join(root, "web", "index.html")],
            capture_output=True, text=True, check=True,
        )
        data = json.loads(res.stdout)
        silent, active = data["silent"], data["active"]
        # 回归点：进入 winddown 后 0.5 秒与 30 秒必须仍在降速期
        self.assertEqual(silent["atWinddown"], "winddown")
        self.assertEqual(silent["afterHalfSec"], "winddown")
        self.assertEqual(silent["after30s"], "winddown")
        self.assertEqual(silent["after90s"], "silent")
        self.assertEqual(active["after90s"], "winddown")
        self.assertEqual(active["after8min"], "silent")

    def test_web_has_voice_and_guardrails_and_no_network(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("12356", html)
        self.assertIn("我已满 18 岁", html)
        self.assertIn("speechSynthesis", html)
        self.assertIn("SpeechSynthesisUtterance", html)
        self.assertIn("u.rate", html)
        self.assertIn("u.volume", html)
        self.assertIn("stopVoice", html)
        self.assertIn("SOFT_PROBE", html)
        self.assertNotIn("fetch(", html)
        self.assertNotIn("localStorage", html)


if __name__ == "__main__":
    unittest.main()
