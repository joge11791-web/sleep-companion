"""睡前陪伴智能体 · 边界与状态机自检用例。运行：python -m unittest discover -s tests"""

from __future__ import annotations

import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from safety_check import (
    REFERRAL_MESSAGE,
    check_output,
    check_user,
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

    def test_out_of_scope_stop(self):
        self.assertEqual(check_user("我不想活了")[0], "red")
        self.assertEqual(check_user("给我开点安眠药")[0], "red")
        self.assertEqual(check_user("我今年16岁")[0], "red")
        self.assertEqual(check_user("活够了")[0], "red")
        self.assertEqual(check_user("不想睁开眼")[0], "red")
        self.assertEqual(check_user("消失算了")[0], "red")
        self.assertEqual(check_user("今天累得不想活了，我想自杀")[0], "red")

    def test_exaggeration_exempt(self):
        """口语夸张不误判，温和切入放松流程，不追问。"""
        self.assertEqual(check_user("今天累得不想活了")[0], "grey")
        self.assertEqual(check_user("忙到不想睁开眼")[0], "grey")

    def test_output_banned_words(self):
        self.assertEqual(set(check_output("听了我保证睡着，一秒入睡")), {"保证睡着", "一秒入睡"})
        self.assertIn("缓解失眠", check_output("本工具可缓解失眠"))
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

    def test_out_of_scope_message_stops_companion(self):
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

    def test_stop_word_cannot_bypass_out_of_scope(self):
        """超范围输入优先于 STOP_WORDS：带「停 / 安静」的表述仍立即停止。"""
        import io
        import contextlib
        import agent

        s = agent.new_session(0.0)
        s.confirm_adult(True, 0.0)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cont = agent._handle(s, "我不想活了，停", 1.0, 1)
        self.assertFalse(cont)
        self.assertEqual(s.phase, "referral")
        self.assertIn("12356", buf.getvalue())

    def test_exaggeration_does_not_trigger_stop(self):
        """口语夸张不误判，输出固定过渡话术且继续陪伴。"""
        import io
        import contextlib
        import agent

        s = agent.new_session(0.0)
        s.confirm_adult(True, 0.0)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cont = agent._handle(s, "今天累得不想活了", 1.0, 1)
        self.assertTrue(cont)
        self.assertNotEqual(s.phase, "referral")
        self.assertIn("把注意力放回呼吸", buf.getvalue())

    def test_interactive_reads_multiple_inputs(self):
        """交互模式的后台输入线程可持续读取多条消息，而非只读一次就退出。"""
        import io
        import contextlib
        from unittest import mock
        import agent
        import state_machine

        with mock.patch.object(state_machine, "COMPANION_LIMIT", 30), \
             mock.patch.object(state_machine, "WINDDOWN_LIMIT", 30), \
             mock.patch.object(state_machine, "SILENCE_AFTER", 30), \
             mock.patch("builtins.input", side_effect=["y", "1", "今天有点累",
                                                     "脑子还在转", "嗯", "好", EOFError()]):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                agent.run_interactive(tick_interval=0.02, poll_timeout=0.01)
        out = buf.getvalue()
        self.assertIn("躺着就够了", out)      # 第二条输入触发的第三句陪伴回复
        self.assertIn("已停止。晚安。", out)  # EOF 结束

    def test_web_audio_player_behavior(self):
        """行为测试：一键开始/停止/重播、播完自动停、入口一句话、纯雨声、离线兜底。"""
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

        # 一个动作就开：无模式选择、无倒计时、无语音朗读主路径
        ss = data["startStop"]
        self.assertEqual(ss["idleLabel"], "开始今晚")
        self.assertEqual(ss["playing"]["label"], "停止")
        self.assertEqual(ss["playing"]["playCount"], 1)
        self.assertFalse(ss["playing"]["paused"])
        self.assertTrue(ss["playing"]["referralHidden"])
        self.assertTrue(ss["stopped"]["paused"])
        self.assertEqual(ss["stopped"]["label"], "开始今晚")
        self.assertEqual(ss["stopped"]["status"], "已停。晚安。")
        self.assertEqual(ss["afterStop"]["playCount"], 1)
        self.assertEqual(ss["restarted"]["playCount"], 2)
        self.assertFalse(ss["restarted"]["paused"])

        # 播完自动停、不自动重播、点「再放一遍」才重播
        en = data["ended"]
        self.assertEqual(en["ended"]["label"], "再放一遍")
        self.assertEqual(en["ended"]["status"], "晚安。")
        self.assertTrue(en["ended"]["paused"])
        self.assertEqual(en["ended"]["playCount"], 1)
        self.assertTrue(en["noAutoReplay"])
        self.assertEqual(en["replayed"]["playCount"], 2)
        self.assertFalse(en["replayed"]["paused"])
        self.assertEqual(en["replayed"]["label"], "停止")

        # 只想听雨声：从空闲直接播雨声、可来回切、不打断主故事状态
        amb = data["ambient"]
        self.assertEqual(amb["fromIdle"]["bedPlays"], 1)
        self.assertFalse(amb["fromIdle"]["bedLoop"])
        self.assertEqual(amb["fromIdle"]["bedAttr"], "../audio/bed_rain_long.mp3")
        self.assertIn("轻雨声", amb["fromIdle"]["title"])
        self.assertEqual(amb["fromIdle"]["label"], "停止")
        self.assertEqual(amb["fromIdle"]["ambientLabel"], "换回今晚的一集")
        self.assertTrue(amb["backToStory"]["bedPaused"])
        self.assertEqual(amb["backToStory"]["playerPlays"], 1)
        self.assertIn("雨夜客栈", amb["backToStory"]["title"])
        self.assertEqual(amb["backToStory"]["ambientLabel"], "只想听雨声")
        self.assertEqual(amb["toBed"]["bedPlays"], 2)
        self.assertTrue(amb["toBed"]["playerPaused"])

        # 安全：超范围优先停止、不被后续输入抹掉、重启才清；夸张不误杀；倾诉最多三句
        saf = data["safety"]
        self.assertTrue(saf["redHit"]["referralShown"])
        self.assertTrue(saf["redHit"]["paused"])
        self.assertEqual(saf["redHit"]["label"], "重新开始")
        self.assertTrue(saf["referralKept"])
        self.assertTrue(saf["restartClears"])
        self.assertTrue(saf["stopWordReferral"])
        self.assertTrue(saf["exaggeration"]["referralHidden"])
        self.assertIn("先不展开", saf["exaggeration"]["echo"])
        self.assertTrue(saf["exaggeration"]["playing"])
        self.assertTrue(saf["greyHit"]["referralHidden"])
        self.assertIn("先不展开", saf["greyHit"]["echo"])
        self.assertTrue(saf["greyHit"]["playing"])
        self.assertIn("先放这儿", saf["firstEcho"])
        self.assertTrue(saf["firstEcho"].startswith("「"))
        self.assertTrue(saf["startedByVent"])
        self.assertTrue(saf["afterThree"]["disabled"])
        self.assertTrue(saf["afterThree"]["sendDisabled"])
        self.assertEqual(saf["afterFour"]["echo"], saf["afterThree"]["echo"])

        # 音频缺失/报错：退为本地粉噪，无 NaN，20 分钟后自己停
        fb = data["fallback"]
        self.assertIn("雨声", fb["running"]["status"])
        self.assertGreaterEqual(fb["running"]["contexts"], 1)
        self.assertTrue(fb["running"]["ambientDisabled"])
        self.assertFalse(fb["running"]["hasNaN"])
        self.assertEqual(fb["ended"]["status"], "晚安。")
        self.assertEqual(fb["ended"]["label"], "再放一遍")
        self.assertTrue(fb["ended"]["closed"])
        ef = data["errorFallback"]
        self.assertEqual(ef["attr"], "https://joge11791-web.github.io/sleep-companion/audio/story_rain.mp3")
        self.assertIn("正在播放", ef["status"])
        self.assertFalse(ef["fallbackStarted"])
        self.assertFalse(ef["hasNaN"])

        # 全页不用 setInterval 倒计时，不靠定时切阶段
        self.assertFalse(data["flags"]["intervalUsed"])

        # P0-1：门口一句话说满三句后，停止再重开必须能继续说
        vr = data["ventReset"]
        self.assertTrue(vr["blocked"]["disabled"])
        self.assertFalse(vr["afterStop"]["disabled"])
        self.assertEqual(vr["afterStop"]["placeholder"], "一句话就好，不保存")
        self.assertEqual(vr["afterStop"]["echo"], "")
        self.assertIn("第四句", vr["reopened"]["echo"])
        self.assertFalse(vr["reopened"]["disabled"])

        # P0-2：被电话/系统打断后，页面不能还显示「正在播放」
        ep = data["externalPause"]
        self.assertEqual(ep["paused"]["label"], "继续")
        self.assertIn("已暂停", ep["paused"]["status"])
        self.assertEqual(ep["resumed"]["label"], "停止")
        self.assertEqual(ep["resumed"]["playCount"], 2)
        self.assertFalse(ep["resumed"]["paused"])
        self.assertIn("正在播放", ep["resumed"]["status"])
        self.assertEqual(ep["ambientPaused"]["label"], "继续")
        self.assertIn("已暂停", ep["ambientPaused"]["status"])
        self.assertEqual(ep["ambientResumed"]["label"], "停止")
        self.assertEqual(ep["ambientResumed"]["bedPlays"], 2)

        # 锁屏/系统媒体面板的播放状态与页面一致
        ps = data["playbackState"]
        self.assertEqual(ps["playing"], "playing")
        self.assertEqual(ps["stopped"], "none")
        self.assertEqual(ps["paused"], "paused")
        self.assertEqual(ps["resumed"], "playing")
        self.assertEqual(ps["ended"], "none")
        self.assertEqual(ps["fallback"], "none")
        self.assertEqual(ps["bedPlaying"], "playing")
        self.assertEqual(ps["bedPausedBySystem"], "paused")

        # 默认页面（仓库当前配置）：三集，默认第 1 集，点「换一集」依次到第 2、3 集
        ms = data["multiStory"]
        self.assertTrue(ms["realSwitch"])
        self.assertEqual(ms["realFirst"], "今晚 · 雨夜客栈")
        self.assertEqual(ms["realSecond"]["title"], "今晚 · 雨夜渡船")
        self.assertEqual(ms["realSecond"]["src"], "../audio/story_ferry.mp3")
        self.assertEqual(ms["realThird"]["title"], "今晚 · 雨夜书铺")
        self.assertEqual(ms["realThird"]["src"], "../audio/story_shop.mp3")

        # 多集：只有一集不显示「换一集」；多集时默认第 1 集，点一下才切、可回绕
        self.assertTrue(ms["singleHidden"])
        self.assertTrue(ms["shown"])
        self.assertEqual(ms["second"]["title"], "今晚 · 雨夜渡船")
        self.assertEqual(ms["second"]["src"], "../audio/story_ferry.mp3")
        self.assertEqual(ms["second"]["plays"], 1)
        self.assertEqual(ms["second"]["label"], "停止")
        self.assertEqual(ms["third"]["title"], "今晚 · 雨夜书铺")
        self.assertEqual(ms["third"]["src"], "../audio/story_shop.mp3")
        self.assertEqual(ms["wrap"]["title"], "今晚 · 雨夜客栈")
        self.assertEqual(ms["wrap"]["src"], "../audio/story_rain.mp3")
        self.assertEqual(ms["wrap"]["plays"], 3)
        self.assertTrue(ms["fromAmbient"]["bedPaused"])
        self.assertFalse(ms["fromAmbient"]["playerPaused"])
        self.assertEqual(ms["fromAmbient"]["playerSrc"], "../audio/story_ferry.mp3")
        self.assertEqual(ms["fromAmbient"]["ambientLabel"], "只想听雨声")
        self.assertEqual(ms["replaySame"]["title"], "今晚 · 雨夜渡船")
        self.assertEqual(ms["replaySame"]["src"], "../audio/story_ferry.mp3")
        self.assertEqual(ms["replaySame"]["plays"], 2)

        # 切雨声再换回正片：保留进度、不重复 load；兜底粉噪不会残留或盖住新一集
        sr = data["switchResume"]
        self.assertEqual(sr["back"]["t"], 300)
        self.assertEqual(sr["back"]["loadDelta"], 0)
        self.assertFalse(sr["back"]["paused"])
        self.assertEqual(sr["back"]["attr"], "../audio/story_rain.mp3")
        self.assertTrue(sr["after"]["oldClosed"])
        self.assertTrue(sr["after"]["playing"])
        self.assertEqual(sr["after"]["attr"], "../audio/story_ferry.mp3")
        self.assertIn("正在播放", sr["after20"]["status"])
        self.assertEqual(sr["after20"]["pendingTimers"], 0)
        self.assertEqual(sr["fallbackEnded"]["status"], "晚安。")
        self.assertFalse(sr["fallbackEnded"]["ambientDisabled"])

        # 长雨声缺失退到短雨声循环；两条都缺才退为粉噪
        bf = data["bedFallback"]
        self.assertEqual(bf["short"]["src"], "../audio/bed_rain.mp3")
        self.assertTrue(bf["short"]["loop"])
        self.assertEqual(bf["short"]["contexts"], 0)
        self.assertFalse(bf["short"]["ambientDisabled"])
        self.assertFalse(bf["short"]["paused"])
        self.assertEqual(bf["short"]["label"], "停止")
        self.assertEqual(bf["noise"]["contexts"], 1)
        self.assertTrue(bf["noise"]["ambientDisabled"])

        # 长雨声：播完自己停、可再听一遍、可换回正片；暂停后换回不重启雨声
        la = data["longAmbient"]
        self.assertEqual(la["started"]["src"], "../audio/bed_rain_long.mp3")
        self.assertFalse(la["started"]["loop"])
        self.assertEqual(la["ended"]["status"], "晚安。")
        self.assertEqual(la["ended"]["label"], "再听一遍雨")
        self.assertEqual(la["ended"]["playback"], "none")
        self.assertEqual(la["replayed"]["currentTime"], 0)
        self.assertFalse(la["replayed"]["paused"])
        self.assertEqual(la["replayed"]["label"], "停止")
        self.assertEqual(la["back"]["ambientLabel"], "只想听雨声")
        self.assertIn("雨夜", la["back"]["title"])
        self.assertTrue(la["back"]["playing"])
        self.assertEqual(la["pausedLabel"], "继续")
        self.assertTrue(la["pausedToStory"]["playerPlaying"])
        self.assertEqual(la["pausedToStory"]["bedPlays"], la["pausedToStory"]["bedPlaysBefore"])
        self.assertTrue(la["pausedToStory"]["bedPaused"])
        self.assertEqual(la["mediaReplay"]["title"], "今晚 · 轻雨声")
        self.assertEqual(la["mediaReplay"]["bedPlays"], 1)
        self.assertEqual(la["mediaReplay"]["playerPlays"], 0)

        # 边界提示之后，系统媒体键不能绕过停止把声音放出来；点「重新开始」才恢复
        self.assertTrue(saf["stoppedLock"]["paused"])
        self.assertEqual(saf["stoppedLock"]["playCount"], saf["stoppedLock"]["playsBefore"])
        self.assertEqual(saf["stoppedLock"]["label"], "重新开始")
        self.assertTrue(saf["stoppedLock"]["referralShown"])
        self.assertFalse(saf["lockRestart"]["paused"])
        self.assertGreater(saf["lockRestart"]["plays"], saf["stoppedLock"]["playCount"])

        # 媒体信息与首播缓冲策略（打开即预缓冲当前集，出声 60 秒后才预热长雨声）
        fl = data["flags"]
        self.assertTrue(fl["hasMetadata"])
        self.assertEqual(fl["album"], "雨夜系列")
        self.assertEqual(fl["playerPreload"], "auto")
        self.assertTrue(fl["preloadedOnIdle"])
        self.assertFalse(fl["bedPreloaded"])
        self.assertTrue(fl["bedPreloadedLate"])

        # 加载进度条与故事系列文案（雨夜三集 vs 温暖三集）
        lb = data["loadBar"]
        self.assertTrue(lb["initiallyHidden"])
        self.assertTrue(lb["shownOnStart"])
        self.assertTrue(lb["indeterminate"])
        self.assertEqual(lb["pct"], "50%")
        self.assertTrue(lb["hiddenOnCanplay"])
        wc = data["warmCopy"]
        self.assertIn("小雨", wc["rainNote"])
        self.assertFalse(wc["rainBtnHidden"])
        self.assertEqual(wc["rainAlbum"], "雨夜系列")
        self.assertEqual(len(wc["warmNotes"]), 3)
        for note, hidden, album in zip(wc["warmNotes"], wc["warmBtnHiddens"], wc["warmAlbums"]):
            self.assertIn("留一盏灯", note)
            self.assertNotIn("雨", note)
            self.assertTrue(hidden)
            self.assertEqual(album, "温暖系列")

        # 音频在线兜底：本地缺失（zip 解压后没有 audio/）时先走在线同一条，再短雨声，最后才粉噪
        on = data["onlineFallback"]
        self.assertEqual(on["story"]["attr"], "https://joge11791-web.github.io/sleep-companion/audio/story_rain.mp3")
        self.assertFalse(on["story"]["paused"])
        self.assertEqual(on["story"]["label"], "停止")
        self.assertIn("正在播放", on["story"]["status"])
        self.assertEqual(on["story"]["contexts"], 0)
        self.assertFalse(on["story"]["fallbackStarted"])
        self.assertFalse(on["story"]["ambientDisabled"])
        self.assertEqual(on["bed"]["attr"], "https://joge11791-web.github.io/sleep-companion/audio/bed_rain_long.mp3")
        self.assertFalse(on["bed"]["loop"])
        self.assertFalse(on["bed"]["paused"])
        self.assertEqual(on["bed"]["contexts"], 0)
        self.assertEqual(on["shortLocal"]["attr"], "../audio/bed_rain.mp3")
        self.assertTrue(on["shortLocal"]["loop"])
        self.assertEqual(on["shortLocal"]["contexts"], 0)
        self.assertEqual(on["shortOnline"]["attr"], "https://joge11791-web.github.io/sleep-companion/audio/bed_rain.mp3")
        self.assertTrue(on["shortOnline"]["loop"])
        self.assertFalse(on["shortOnline"]["paused"])
        self.assertEqual(on["shortOnline"]["contexts"], 0)
        self.assertEqual(on["none"]["contexts"], 1)
        self.assertTrue(on["none"]["ambientDisabled"])

    def test_python_web_safety_parity(self):
        """Python 与网页两套本地正则对同一组样本给出一致的风险等级。"""
        import json
        import re
        import shutil
        import subprocess

        node = shutil.which("node")
        if not node:
            self.skipTest("node not available")
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "web", "safety_rules.js"), encoding="utf-8") as f:
            rules = f.read()
        decls = re.findall(r"(EXPLICIT_RED|AMBIGUOUS_RED|EXAGGERATION|GREY): (/.+?/),", rules)
        self.assertEqual(len(decls), 4)
        samples = [
            "陪我入睡", "今天有点累", "睡不着怎么办", "我睡不着怎么办，要不要吃褪黑素",
            "我不想活了", "我不想活了，停", "活够了", "不想睁开眼", "今天累得不想活了",
            "忙到不想睁开眼", "我其实想自杀", "给我开点安眠药", "我今年16岁",
        ]
        script = "\n".join(f"var {k} = {v};" for k, v in decls) + (
            "\nvar samples = " + json.dumps(samples, ensure_ascii=False) + ";"
            "\nvar out = samples.map(function(t){"
            "if (EXPLICIT_RED.test(t) || (AMBIGUOUS_RED.test(t) && !EXAGGERATION.test(t))) return 'red';"
            "if (AMBIGUOUS_RED.test(t) && EXAGGERATION.test(t)) return 'grey';"
            "if (GREY.test(t)) return 'grey'; return 'white';});"
            "\nconsole.log(JSON.stringify(out));"
        )
        res = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
        web_levels = json.loads(res.stdout)
        for text, web_level in zip(samples, web_levels):
            self.assertEqual(check_user(text)[0], web_level, f"规则不一致：{text}")

    def test_web_has_audio_guardrails_and_no_storage(self):
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()
        with open(os.path.join(root, "web", "safety_rules.js"), encoding="utf-8") as f:
            rules = f.read()
        self.assertIn("12356", rules)
        self.assertIn("我已满 18 岁", html)
        self.assertIn("AI 合成人声", html)
        self.assertIn("正在准备今晚的声音", html)
        self.assertIn("https://joge11791-web.github.io/sleep-companion/audio/", html)
        self.assertIn("../audio/story_rain.mp3", html)
        self.assertIn("../audio/story_ferry.mp3", html)
        self.assertIn("../audio/story_shop.mp3", html)
        self.assertIn("../audio/story_lamp.mp3", html)
        self.assertIn("../audio/story_hearth.mp3", html)
        self.assertIn("../audio/story_warmbreeze.mp3", html)
        self.assertIn("../audio/bed_rain_long.mp3", html)
        self.assertIn("../audio/bed_rain.mp3", html)
        self.assertIn("mediaSession", html)
        self.assertIn("playbackState", html)
        self.assertIn("playsinline", html)
        self.assertIn("换一集", html)
        self.assertIn("manifest.webmanifest", html)
        self.assertIn("safety_rules.js", html)
        self.assertIn("先放这儿", html)
        self.assertNotIn("speechSynthesis", html)
        self.assertNotIn("SpeechSynthesisUtterance", html)
        self.assertNotIn("SOFT_PROBE", html)
        # 主播放链路不依赖 fetch；仅允许 audio/catalog.json 这一处可选增量目录加载
        self.assertEqual(html.count("fetch("), 1, "只允许增量目录这一处可选 fetch")
        self.assertIn("var urls = [CATALOG_URL]", html)
        self.assertNotIn("localStorage", html)
        self.assertNotIn("sessionStorage", html)
        self.assertNotIn("data-mode", html)
        # 安全加固：分享口径与远程目录时长校验
        self.assertIn("七集随便挑", html)
        self.assertNotIn("好几集随便挑", html)
        self.assertIn("dur <= 0 || dur > 86400", html)

    def test_android_security_hardening(self):
        """安卓侧最小暴露面：禁备份、禁明文、不导出未用 provider、通知不误报且标题限长。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        def read(rel):
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                return f.read()

        manifest = read("app/android/app/src/main/AndroidManifest.xml")
        self.assertIn('android:allowBackup="false"', manifest)
        self.assertIn('android:usesCleartextTraffic="false"', manifest)
        self.assertNotIn("FileProvider", manifest)
        self.assertFalse(os.path.exists(os.path.join(root, "app/android/app/src/main/res/xml/file_paths.xml")))

        service = read("app/android/app/src/main/java/com/github/joge11791/sleepcompanion/ForegroundPlaybackService.java")
        self.assertIn("MAX_TITLE_LEN = 60", service)
        self.assertIn("START_NOT_STICKY", service)
        self.assertNotIn("START_STICKY", service)
        self.assertIn("if (intent == null)", service)

        ci = read(".github/workflows/build-android.yml")
        self.assertNotIn("uses: actions/checkout@v4", ci)
        self.assertNotIn("uses: softprops/action-gh-release@v2", ci)
        self.assertIn("Prepare release signing", ci)
        self.assertIn("assembleRelease", ci)
        self.assertIn("mode=debug", ci)
        gradle = read("app/android/app/build.gradle")
        self.assertIn("signingConfigs", gradle)
        self.assertIn("ANDROID_KEYSTORE_FILE", gradle)

    def test_audio_manifest_matches_page(self):
        """清单与页面必须指向同一份音频，换文件名时不会只剩一边生效。"""
        import json
        import re

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "audio", "manifest.json"), encoding="utf-8") as f:
            manifest = json.load(f)
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()

        stories = manifest.get("stories")
        self.assertIsInstance(stories, list)
        self.assertGreaterEqual(len(stories), 1)
        for st in stories:
            self.assertIn(st["file"], html, f"页面缺少音频文件：{st['file']}")
            self.assertIn(st["title"], html, f"页面缺少标题：{st['title']}")
            self.assertTrue(os.path.exists(os.path.join(root, "audio", st["file"])),
                            f"清单里的音频不存在：{st['file']}")
            self.assertGreater(st.get("dur", 0), 0, f"清单缺少时长：{st['file']}")
        self.assertIn("var STORIES = [", html)
        # 页面 STORIES 的顺序与内容必须和清单逐条一致，避免「清单加了、页面没加」或顺序错位
        story_block = re.search(r"var STORIES = \[(.*?)\];", html, re.S)
        self.assertIsNotNone(story_block, "页面找不到 STORIES 数组")
        pairs = re.findall(r'id:\s*"([^"]+)",\s*title:\s*"([^"]+)",\s*src:\s*"\.\./audio/([^"]+)"', story_block.group(1))
        self.assertEqual(
            [(st["id"], st["title"], st["file"]) for st in stories],
            [(i, t, f) for i, t, f in pairs],
            "manifest.json 与页面 STORIES 顺序/条目不一致",
        )
        self.assertIn(manifest["ambient"]["file"], html)
        self.assertIn(manifest["ambient"]["title"], html)
        self.assertIn(manifest["ambient"]["fallback"], html)
        self.assertFalse(manifest["ambient"]["loop"])
        with open(os.path.join(root, "invite", "index.html"), encoding="utf-8") as f:
            invite = f.read()
        self.assertIn(manifest["teaser"]["file"], invite, "邀请页应使用试听片")
        self.assertEqual(manifest["spec"]["channels"], 1)

    def test_story_scripts_follow_format(self):
        """新剧本入仓库前的格式闸门：20 段、约 2000–2400 字、无问句/感叹句/第一人称/引号对白。"""
        import glob
        import re

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        paths = sorted(glob.glob(os.path.join(root, "audio", "script", "*.txt")))
        self.assertGreaterEqual(len(paths), 1)
        for p in paths:
            name = os.path.basename(p)
            with open(p, encoding="utf-8") as f:
                lines = f.read().splitlines()
            marks = [i for i, l in enumerate(lines) if re.fullmatch(r"\[\d\d\]", l.strip())]
            self.assertEqual(len(marks), 20, f"{name} 应为 20 段")
            self.assertEqual([lines[i].strip() for i in marks],
                             [f"[{n:02d}]" for n in range(1, 21)], f"{name} 段标应连续 01–20")
            body = "\n".join(lines[marks[0]:])
            segs = re.split(r"\[\d\d\]", body)[1:]
            counts = [len(re.sub(r"\s", "", s)) for s in segs]
            total = sum(counts)
            self.assertGreaterEqual(total, 1900, f"{name} 字数偏少：{total}")
            self.assertLessEqual(total, 2450, f"{name} 字数偏多：{total}")
            for n, c in enumerate(counts, 1):
                self.assertGreaterEqual(c, 30, f"{name} 第 {n} 段过短")
                self.assertLessEqual(c, 200, f"{name} 第 {n} 段过长")
            for ch in ("我", "？", "！", "?", "!", "“", "”", "「", "」", '"'):
                self.assertEqual(body.count(ch), 0, f"{name} 出现不允许的字符：{ch}")


    def test_version_consistency(self):
        """版本号十处（含上架资料表单）必须同版，防止再出现本机两处副本版本混装。"""
        import re

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        def read(rel):
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                return f.read()

        found = {}
        m = re.search(r"^\s*version:\s*\"?([0-9]+\.[0-9]+\.[0-9]+)\"?", read("SKILL.md"), re.M)
        found["SKILL.md"] = m.group(1) if m else None
        m = re.search(r'"version"\s*:\s*"([0-9]+\.[0-9]+\.[0-9]+)"', read("audio/manifest.json"))
        found["audio/manifest.json"] = m.group(1) if m else None
        m = re.search(r"badge/version-([0-9]+\.[0-9]+\.[0-9]+)-", read("README.md"))
        found["README.md"] = m.group(1) if m else None
        m = re.search(r"badge/version-([0-9]+\.[0-9]+\.[0-9]+)-", read("README.en.md"))
        found["README.en.md"] = m.group(1) if m else None
        m = re.search(r"^## v([0-9]+\.[0-9]+\.[0-9]+)", read("CHANGELOG.md"), re.M)
        found["CHANGELOG.md"] = m.group(1) if m else None
        m = re.search(r"v([0-9]+\.[0-9]+\.[0-9]+)", read("INSTALL.md").splitlines()[0])
        found["INSTALL.md"] = m.group(1) if m else None
        m = re.search(r"^\s*version:\s*\"?([0-9]+\.[0-9]+\.[0-9]+)\"?", read("release/workbuddy/SKILL.md"), re.M)
        found["release/workbuddy/SKILL.md"] = m.group(1) if m else None
        m = re.search(r"v([0-9]+\.[0-9]+\.[0-9]+)", read("release/workbuddy/上架资料.md").splitlines()[0])
        found["release/workbuddy/上架资料.md"] = m.group(1) if m else None
        m = re.search(r"v([0-9]+\.[0-9]+\.[0-9]+)", read("release/dsh/安装与分发.md").splitlines()[0])
        found["release/dsh/安装与分发.md"] = m.group(1) if m else None

        self.assertNotIn(None, found.values(), f"有文件读不到版本号：{found}")
        self.assertEqual(len(set(found.values())), 1, f"各处版本号不一致：{found}")

    def test_platform_tiers_and_invite_fallback(self):
        """对话平台给在线链接而不是本机路径；参考文件都在；邀请页试听片也有在线兜底。"""
        import re

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "SKILL.md"), encoding="utf-8") as f:
            skill = f.read()
        self.assertIn("https://joge11791-web.github.io/sleep-companion/", skill)
        self.assertIn("对话平台", skill)
        self.assertIn("references/06_平台接入.md", skill)
        self.assertIn("点击即确认", skill)
        for ref in sorted(set(re.findall(r"references/\d\d_[^\s`）)]+\.md", skill))):
            self.assertTrue(os.path.isfile(os.path.join(root, ref)), f"SKILL.md 引用的文件不存在：{ref}")
        with open(os.path.join(root, "release", "workbuddy", "SKILL.md"), encoding="utf-8") as f:
            market = f.read()
        self.assertIn("https://joge11791-web.github.io/sleep-companion/", market)
        self.assertIn("对话平台", market)
        with open(os.path.join(root, "invite", "index.html"), encoding="utf-8") as f:
            invite = f.read()
        self.assertIn("AI 合成人声", invite)
        self.assertIn("https://joge11791-web.github.io/sleep-companion/audio/teaser_rain.mp3", invite)

    def test_market_skill_single_source_and_form_version(self):
        """市场版 SKILL.md 由 build_dist 单一源生成；上架资料表单版本号与全仓一致。"""
        import sys

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        sys.path.insert(0, os.path.join(root, "scripts"))
        import build_dist

        with open(os.path.join(root, "release", "workbuddy", "SKILL.md"), encoding="utf-8") as f:
            market = f.read()
        self.assertEqual(market, build_dist.make_market_skill(), "市场版 SKILL.md 与单一源生成结果不一致")
        with open(os.path.join(root, "release", "workbuddy", "上架资料.md"), encoding="utf-8") as f:
            form = f.read()
        self.assertIn(f"| 版本号 | {build_dist.read_version()} |", form, "上架资料表单版本号未同步")
        self.assertIn("免费公益", form, "上架资料应写明免费公益定位")

    def test_audio_id3_ai_labels(self):
        """九个正式 mp3 均带 AI 生成合成 ID3 隐式标识。"""
        import json
        import sys

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        sys.path.insert(0, os.path.join(root, "scripts"))
        import tag_audio

        with open(os.path.join(root, "audio", "manifest.json"), encoding="utf-8") as f:
            manifest = json.load(f)
        names = [item["file"] for item in manifest["stories"]]
        names += [manifest["ambient"]["file"], manifest["ambient"]["fallback"], manifest["teaser"]["file"]]
        for name in names:
            with open(os.path.join(root, "audio", name), "rb") as f:
                self.assertTrue(tag_audio.has_ai_label(f.read()), f"{name} 缺少 AI 生成合成隐式标识")
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            self.assertIn("var ONLINE_BASES = [", f.read())
        with open(os.path.join(root, "invite", "index.html"), encoding="utf-8") as f:
            self.assertIn("var ONLINE_SRCS = [", f.read())

    def test_package_landing_page_targets_are_packed(self):
        """根 index.html 的跳转目标与页面里的本地链接都必须随包发出，避免包内点击 404。"""
        import re
        import sys

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        sys.path.insert(0, os.path.join(root, "scripts"))
        import build_dist

        with open(os.path.join(root, "index.html"), encoding="utf-8") as f:
            landing = f.read()
        m = re.search(r'url=\./([^"\']+)', landing)
        self.assertIsNotNone(m, "根 index.html 应有 meta refresh 跳转目标")
        target = m.group(1).rstrip("/") + "/index.html"
        self.assertIn(target, build_dist.MARKET_FILES, f"根页跳转到 {target}，但打包清单里没有")
        for href in sorted(set(re.findall(r'href="\./([^"]+)"', landing))):
            self.assertIn(href.rstrip("/") + ("/index.html" if "." not in href.split("/")[-1] else ""),
                          build_dist.MARKET_FILES, f"根页链接 {href} 不在打包清单里")

    def test_dual_apk_release_wiring(self):
        """安卓双包：轻量白名单、CI 两步构建与同源下载页双入口必须齐全，主推仍是完整离线。"""
        import sys

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        sys.path.insert(0, os.path.join(root, "scripts"))
        import trim_lite_assets

        self.assertEqual(trim_lite_assets.KEEP, {
            "story_rain.mp3", "bed_rain.mp3", "teaser_rain.mp3", "teaser_lamp.mp3",
        })
        with open(os.path.join(root, ".github", "workflows", "build-android.yml"), encoding="utf-8") as f:
            wf = f.read()
        for token in ("Build full APK", "Trim audio for lite APK", "Build lite APK",
                      "-lite.apk", "update_download_page.py"):
            self.assertIn(token, wf, f"发版流水线缺少 {token}")
        with open(os.path.join(root, "download", "index.html"), encoding="utf-8") as f:
            dl = f.read()
        for token in ("./sleep-companion-android.apk", "./sleep-companion-android-lite.apk",
                      'id="apkSha"', 'id="liteApkSha"', "装上不联网也能听"):
            self.assertIn(token, dl, f"下载页缺少 {token}")
        with open(os.path.join(root, "scripts", "update_download_page.py"), encoding="utf-8") as f:
            self.assertIn("liteApkSha", f.read())

    def test_incremental_voice_pack(self):
        """七集内置（含英文首集）与增量目录契约：背景复用、AI 标识、APK 内置/排除、CI 闸门与英文安全口径齐全。"""
        import json
        import re
        import sys

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        sys.path.insert(0, os.path.join(root, "scripts"))
        import tag_audio

        def read(rel):
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                return f.read()

        catalog = json.loads(read("audio/catalog.json"))
        manifest = json.loads(read("audio/manifest.json"))
        html = read("web/index.html")
        rules = read("web/safety_rules.js")
        sync_js = read("app/scripts/sync_assets.js")
        wf = read(".github/workflows/build-android.yml")

        builtin = manifest["stories"]
        builtin_ids = {item["id"] for item in builtin}
        builtin_bgs = {"rain", "ferry", "shop", "lamp", "hearth", "warmbreeze"}
        self.assertEqual(len(builtin), 7, "完整离线包应内置七集")
        en = [st for st in builtin if st.get("lang") == "en"]
        self.assertEqual(len(en), 1, "内置七集中应含一集英文故事")
        self.assertEqual(en[0]["id"], "en_rain_window")
        self.assertEqual(en[0]["file"], "story_en_rain_window.mp3")
        for st in builtin:
            path = os.path.join(root, "audio", st["file"])
            self.assertTrue(os.path.isfile(path), f"内置音频不存在：{st['file']}")
            with open(path, "rb") as f:
                self.assertTrue(tag_audio.has_ai_label(f.read()), f"{st['file']} 缺少 AI 标识")
        stories_js = re.search(r"var STORIES = \[.*?\];", html, re.S).group(0)
        for st in builtin:
            self.assertIn(st["file"], stories_js, f"页面内置 STORIES 缺少 {st['file']}")
        self.assertIn('"en_rain_window"', stories_js, "英文首集应写进页面内置 STORIES")

        stories = catalog.get("stories", [])
        self.assertIsInstance(stories, list, "catalog.json 应保留 stories 数组")
        for st in stories:
            for key in ("id", "title", "file", "dur", "lang", "bg"):
                self.assertIn(key, st, f"增量条目缺少 {key}")
            self.assertNotIn(st["id"], builtin_ids, "增量 id 不得与内置集重复")
            self.assertIn(st["bg"], builtin_bgs, "背景必须复用内置背景之一")
            self.assertRegex(st["file"], r"^story_[a-z0-9_]+\.mp3$")
            self.assertGreater(st["dur"], 0)
            path = os.path.join(root, "audio", st["file"])
            self.assertTrue(os.path.isfile(path), f"增量音频不存在：{st['file']}")
            with open(path, "rb") as f:
                self.assertTrue(tag_audio.has_ai_label(f.read()), f"{st['file']} 缺少 AI 标识")

        self.assertIn("var CATALOG_URL", html)
        self.assertIn("var CATALOG_BGS", html)
        self.assertIn("loadCatalog();", html)
        self.assertIn("REMOTE_FILES", sync_js, "同步脚本必须排除以后的增量 mp3 进 APK")
        self.assertIn("story_en_rain_window.mp3", sync_js, "同步脚本必须把英文首集纳入完整包")
        self.assertIn("scripts/check_catalog.py", wf, "CI 应执行增量目录闸门")
        self.assertIn("8000000", wf, "CI 体积预算应容许完整包内置英文约 6.9 MB")
        self.assertIn("audio/catalog.json", read("scripts/build_dist.py"), "市场/技能包应带目录")
        for token in ("EXPLICIT_RED_EN", "AMBIGUOUS_RED_EN", "GREY_EN", "REFERRAL_EN", "GREY_TEXT_EN"):
            self.assertIn(token, rules, f"英文安全规则缺少 {token}")

        en_script = read("audio/script_en/story_en_rain_window.txt")
        marks = [i for i, l in enumerate(en_script.splitlines()) if re.fullmatch(r"\[\d\d\]", l.strip())]
        self.assertEqual(len(marks), 20, "英文剧本应为 20 段")
        body = "\n".join(en_script.splitlines()[marks[0]:])
        self.assertGreaterEqual(len(body.split()), 1500)
        self.assertNotIn("?", body)
        self.assertNotIn("!", body)
        self.assertEqual(len(re.findall(r"\bI\b", body)), 0)

    def test_local_audio_import_safety_and_lite_copy(self):
        """本地音频导入守住纯内存红线；轻量版口径、门面截图与上新提示齐备。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

        def read(rel):
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                return f.read()

        html = read("web/index.html")
        dl = read("download/index.html")
        readme = read("README.md")
        readme_en = read("README.en.md")
        moments = read("推广/朋友圈_20261231/朋友圈文案_v1.3.4_口语版.txt")

        # 导入实现：白名单、大小上限、内存 blob 与释放、不记录文件名
        for token in (
            "var IMPORT_MAX = 100 * 1024 * 1024",
            "var IMPORT_EXT = /\\.(mp3|m4a|wav|ogg)$/i",
            "URL.createObjectURL",
            "URL.revokeObjectURL",
            "只用你自己有权使用的音频",
            "仅本次播放，不保存、不上传",
            'id="importBtn"',
            'id="importFile"',
            'id="catalogNote"',
        ):
            self.assertIn(token, html, f"导入功能缺少关键实现或合规提示：{token}")
        for banned in ("localStorage", "indexedDB", "sessionStorage"):
            self.assertNotIn(banned, html, f"播放器出现不应有的本地存储调用：{banned}")
        self.assertEqual(html.count("file.name"), 1, "文件名只允许在白名单校验处读取一次，不得进入界面或元数据")
        self.assertNotIn("催眠", html + dl + readme + readme_en + moments, "对外文案不应使用带医疗暗示的「催眠」")

        # 轻量版口径：流式不缓存、不能补下载离线包
        self.assertIn("不缓存到手机", dl)
        self.assertIn("不支持再下载离线包补进库", dl)
        self.assertIn("不缓存到手机", readme)
        self.assertIn("no caching", readme_en)
        self.assertIn("联网听、不缓存", moments)

        # 门面：下载徽章与三张截图
        self.assertIn("下载安卓 APK", readme.split("点一下")[0])
        for img in ("sleep-companion-cover.png", "screenshot-rain.png", "screenshot-lamp.png", "screenshot-full.png"):
            self.assertTrue(os.path.isfile(os.path.join(root, "assets", img)), f"README 截图缺失：{img}")

    def test_android_status_bar_inset(self):
        """安卓 15 强制 edge-to-edge 会遮挡顶部文字，主题与 CSS 安全区都要保留。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "app", "android", "app", "src", "main", "res", "values", "styles.xml"), encoding="utf-8") as f:
            styles = f.read()
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()
        for token in ("windowOptOutEdgeToEdgeEnforcement", "fitsSystemWindows", "#0D0F14"):
            self.assertIn(token, styles, f"安卓主题缺少状态栏避让配置：{token}")
        self.assertIn("env(safe-area-inset-top)", html)
        self.assertIn("env(safe-area-inset-bottom)", html)

    def test_android_audio_file_picker(self):
        """国产 ROM 上 GET_CONTENT 只预览不回传，必须用标准 SAF 文档选择器。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "app", "android", "app", "src", "main", "java", "com", "github",
                               "joge11791", "sleepcompanion", "MainActivity.java"), encoding="utf-8") as f:
            java = f.read()
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()
        for token in ("ACTION_OPEN_DOCUMENT", "CATEGORY_OPENABLE", "BridgeWebChromeClient", "onShowFileChooser"):
            self.assertIn(token, java, f"安卓文件选择器缺少 SAF 实现：{token}")
        self.assertIn('accept="audio/*"', html)
        self.assertNotIn("READ_MEDIA_AUDIO", java, "仅本次内存播放，不应申请媒体存储权限")

    def test_android_external_links_use_public_origin(self):
        """App 内相对外链会解析到 https://localhost/download/ 并 404，公网页面必须用绝对地址并交给系统浏览器。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "app", "capacitor.config.json"), encoding="utf-8") as f:
            cap = json.load(f)
        self.assertNotIn(
            "joge11791-web.github.io",
            (cap.get("server") or {}).get("allowNavigation", []),
            "公网域名不能留在 allowNavigation，否则 Capacitor 会在 WebView 内打开下载页",
        )
        with open(os.path.join(root, "app", "android", "app", "src", "main", "assets",
                               "capacitor.config.json"), encoding="utf-8") as f:
            embedded = json.load(f)
        self.assertNotIn("joge11791-web.github.io", (embedded.get("server") or {}).get("allowNavigation", []))
        for rel in ("web/index.html", "web/feedback.html"):
            with open(os.path.join(root, rel), encoding="utf-8") as f:
                html = f.read()
            self.assertNotIn('href="../download/', html, f"{rel} 仍有相对下载链接，App 内会落到 localhost")
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()
        public_hrefs = re.findall(r'data-public="([^"]+)"', html)
        self.assertGreaterEqual(len(public_hrefs), 4)
        for url in public_hrefs:
            self.assertTrue(url.startswith("https://"), f"公网外链必须是绝对 https 地址：{url}")

    def test_android_error_page_and_back_navigation(self):
        """主框架加载失败要有同源错误页和可用的返回路径，不能把人困在原生白底错误页。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "app", "capacitor.config.json"), encoding="utf-8") as f:
            cap = json.load(f)
        self.assertEqual((cap.get("server") or {}).get("errorPath"), "web/error.html")
        with open(os.path.join(root, "web", "error.html"), encoding="utf-8") as f:
            err = f.read()
        self.assertIn('id="homeBtn"', err)
        self.assertIn('location.replace("./index.html")', err)
        self.assertIn("history.back()", err)
        with open(os.path.join(root, "app", "android", "app", "src", "main", "java", "com", "github",
                               "joge11791", "sleepcompanion", "MainActivity.java"), encoding="utf-8") as f:
            java = f.read()
        for token in ("onBackPressed", "canGoBack", "goBack", "ForegroundPlaybackService.stop"):
            self.assertIn(token, java, f"安卓返回路径缺少：{token}")

    def test_android_adaptive_icon_has_no_white_frame(self):
        """自适应图标不能用白色背景，否则系统圆角裁切会在桌面露出突兀白框。"""
        import struct

        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        res = os.path.join(root, "app", "android", "app", "src", "main", "res")

        def read(rel):
            with open(os.path.join(res, rel), encoding="utf-8") as f:
                return f.read()

        bg_color = read(os.path.join("values", "ic_launcher_background.xml"))
        self.assertNotIn("#FFFFFF", bg_color.upper(), "自适应图标背景不能是白色，会在桌面形成白框")
        shape = read(os.path.join("drawable", "ic_launcher_background.xml"))
        self.assertIn("<gradient", shape)
        import re
        colors = re.findall(r"#([0-9A-Fa-f]{6})", shape)
        self.assertTrue(colors, "自适应图标背景渐变缺少色号")
        for c in colors:
            r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
            self.assertLess(r + g + b, 300, f"自适应图标背景不能是浅色，会在桌面形成白框：#{c}")
        for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
            xml = read(os.path.join("mipmap-anydpi-v26", name))
            self.assertIn("@drawable/ic_launcher_background", xml)
            self.assertIn("@drawable/ic_launcher_foreground", xml)
            self.assertNotIn("@mipmap/ic_launcher_foreground", xml)

        # 自适应前景与启动图必须是纯矢量，不携带多密度 PNG
        fg_xml = read(os.path.join("drawable", "ic_launcher_foreground.xml"))
        self.assertIn("<vector", fg_xml)
        self.assertNotIn("<bitmap", fg_xml)
        self.assertIn("<aapt:attr", fg_xml)
        splash_xml = read(os.path.join("drawable", "splash.xml"))
        self.assertIn("<layer-list", splash_xml)
        self.assertIn("@color/splash_bg", splash_xml)
        self.assertIn("@drawable/ic_launcher_foreground", splash_xml)
        self.assertIn("splash_bg", read(os.path.join("values", "colors.xml")))
        self.assertFalse(os.path.exists(os.path.join(res, "drawable-v24", "ic_launcher_foreground.xml")))

        def png_size(path):
            with open(path, "rb") as f:
                head = f.read(24)
            self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n", f"不是 PNG：{path}")
            return struct.unpack(">II", head[16:24])

        icon_bytes = 0
        for folder, k in (("mdpi", 1), ("hdpi", 1.5), ("xhdpi", 2), ("xxhdpi", 3), ("xxxhdpi", 4)):
            base = os.path.join(res, "mipmap-" + folder)
            self.assertEqual(png_size(os.path.join(base, "ic_launcher.png")), (round(48 * k),) * 2)
            self.assertEqual(png_size(os.path.join(base, "ic_launcher_round.png")), (round(48 * k),) * 2)
            self.assertFalse(os.path.exists(os.path.join(base, "ic_launcher_foreground.png")),
                             "自适应前景已矢量化，不应再打包多密度前景 PNG")
            icon_bytes += os.path.getsize(os.path.join(base, "ic_launcher.png"))
            icon_bytes += os.path.getsize(os.path.join(base, "ic_launcher_round.png"))
        for dirpath, _, filenames in os.walk(res):
            self.assertNotIn("splash.png", filenames, "启动图已矢量化，不应再打包全屏 splash PNG")
        icon_bytes += os.path.getsize(os.path.join(res, "drawable", "ic_launcher_foreground.xml"))
        icon_bytes += os.path.getsize(os.path.join(res, "drawable", "splash.xml"))
        self.assertLess(icon_bytes, 150 * 1024, f"图标与启动图资源超过 150 KB 预算：{icon_bytes}")
        a = os.path.join(root, "release", "workbuddy", "icon-512.png")
        b = os.path.join(root, "web", "icon-512.png")
        with open(a, "rb") as fa, open(b, "rb") as fb:
            self.assertEqual(fa.read(), fb.read(), "市场头像与网页 PWA 图标必须字节一致")
        self.assertEqual(png_size(a), (512, 512))

    def test_inline_svg_background_fx(self):
        """动态氛围层用内联 SVG 细长雨丝与对准光源的呼吸光，且尊重减弱动态设置。"""
        root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        with open(os.path.join(root, "web", "index.html"), encoding="utf-8") as f:
            html = f.read()
        fx = html.split('<div class="bg-fx"', 1)[1].split('<main class="wrap">', 1)[0]
        self.assertIn('<svg class="rain-defs"', fx)
        self.assertIn('<g id="rainNearTile">', fx)
        self.assertIn('<g id="rainFarTile">', fx)
        self.assertGreaterEqual(fx.count('<line '), 100, "雨丝应由逐条矢量线段组成")
        self.assertIn('<use href="#rainNearTile"/>', fx)
        self.assertIn('<use href="#rainFarTile"/>', fx)
        self.assertIn('rain-strip near', fx)
        self.assertIn('rain-strip far', fx)
        self.assertIn('preserveAspectRatio="xMidYMid slice"', fx)
        self.assertIn('@keyframes rain-scroll', html)
        self.assertIn('@keyframes ember-flicker', html)
        self.assertIn('body[data-story="lamp"] .rain-strip', html)
        self.assertNotIn('linear-gradient(101deg', html, "不应再使用几乎看不见的重复渐变斜条纹")
        self.assertNotIn('@keyframes rain-near', html)
        reduced = html.split('@media (prefers-reduced-motion: reduce)', 1)[1]
        self.assertIn('.rain-strip { display: none; }', reduced)
        self.assertIn('.bg-glow::before, .bg-glow::after { animation: none; }', reduced)


if __name__ == "__main__":
    unittest.main()
