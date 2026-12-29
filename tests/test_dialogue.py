"""睡前陪伴智能体 · 边界与状态机自检用例。运行：python -m unittest discover -s tests"""

from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from safety_check import REFERRAL_MESSAGE, check_output, check_user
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

    def test_web_has_guardrails_and_no_network(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()
        self.assertIn("12356", html)
        self.assertIn("我已满 18 岁", html)
        self.assertNotIn("fetch(", html)
        self.assertNotIn("localStorage", html)


if __name__ == "__main__":
    unittest.main()
