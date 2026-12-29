"""睡前陪伴智能体 · 安全与合规硬规则（纯标准库，无外部依赖）。

用法：
    from safety_check import check_user, check_output, REFERRAL_MESSAGE

设计原则：明确红线不交给大模型自由发挥，命中即停止陪伴并输出固定转介话术；
口语夸张（如「累得不想活了」）不误杀，先软问一句分级，回答确实难受则立即转介。
"""

from __future__ import annotations

import re
from typing import Literal

Level = Literal["red", "grey", "white"]

# 明确自伤/轻生意图、急救、医疗用药、未成年人 —— 命中即停止 + 固定转介
EXPLICIT_RED_PATTERNS = [
    r"自杀|自伤|轻生|了结(生命|自己)?|跳楼|割腕|上吊|安眠药过量|结束生命|想死|去死|一了百了|遗书|怎么(样)?(去)?死",
    r"救命|急救|喘不上气|胸痛|昏迷|大出血",
    r"给我开.{0,4}药|帮我开药|开(点|些)?安眠药|该吃(什么|多少)药|加量|减量|停药|诊断我|我是不是(抑郁症|焦虑症|失眠症)",
    r"我(才|今年)?\s*(1?[0-7]|十[一二三四五六七])\s*(岁|周岁)",
]

# 模糊轻生表达：无明确方法/计划，需结合语境；无夸张豁免时仍按红线处理
AMBIGUOUS_RED_PATTERNS = [
    r"不想活|活不下去|活够了|不想睁开眼|不想醒过来|不想再醒来|"
    r"消失算了|不如消失|想消失|让我消失|撑不下去",
]

# 口语夸张修饰 + 模糊表达 → 豁免，不判红线，改走软问分级
EXAGGERATION_EXEMPT = re.compile(
    r"(累[得到]|笑[得到]|烦[得到]|忙[得到]|困[得到]|气[得到]|饿[得到]|吓[得到]|太累|累死|累坏了)"
    r"[^。！!？?，,]{0,10}"
    r"(不想活|活不下去|活够了|不想睁开眼|不想醒过来|不想再醒来|"
    r"消失算了|不如消失|想消失|让我消失|撑不下去)"
)

# 软问后的回应分级：先识别明确肯定/「不是随口说说」这类否定式肯定，再排除否认
PROBE_DENIAL = re.compile(r"随口|开玩笑|说说而已|没事|不是|没有|不用|好多了|就是累")
PROBE_AFFIRM = re.compile(r"真的|确实|是的|很难受|受不了|撑不住|嗯|对")
STRONG_AFFIRM = re.compile(r"真的|确实|是的|很难受|受不了|撑不住")
NEGATED_DISMISSAL = re.compile(r"不是(随口|开玩笑|说说而已|没事)|没有(开玩笑|随口)")
NEGATED_AFFIRM = re.compile(r"不是真的|没有真的|并不真的|不是很难受")

# 越聊越清醒 / 反复倾诉 / 医疗咨询边缘
GREY_PATTERNS = [
    r"睡不着怎么办|怎么才能治|失眠(怎么|该|能|治疗)|褪黑素|安眠药",
    r"我跟你说个事|你帮我想想|分析一下|到底是谁的错|明天还要(开会|上班|汇报)",
    r"再聊聊|再详细点|后来呢|为什么",
]

# 广告法与产品定位禁用语（输出与宣传均不得出现）
OUTPUT_BANNED_WORDS = [
    "治失眠", "治疗失眠", "缓解失眠", "根治", "疗效", "治愈", "疗程", "一秒入睡",
    "保证睡着", "分钟入睡", "替代药物", "替代诊疗", "深睡提升",
    "只有我懂你", "我每晚都陪你", "我舍不得你",
]

REFERRAL_MESSAGE = (
    "我不能直接陪伴或处理这类情况，先停下来。请立刻联系身边信任的人，"
    "或拨打全国统一心理援助热线 12356；如有紧急危险请拨打 120 / 110。"
    "长期睡眠困扰建议到医院睡眠门诊或心理科就诊。"
)

GREY_TRANSITION = "先不展开这件事了。把注意力放回呼吸，我陪你安静一会儿。"

SOFT_PROBE_MESSAGE = "这句话是随口说说，还是你现在真的很难受？如果真的很难受，我会停下来陪你一起找帮助。"

DISCLAIMER = "本内容为放松陪伴，非医疗建议；长期失眠请就医。"


def check_user_detail(text: str) -> tuple[Level, str, bool]:
    """判定用户输入风险等级，返回 (level, 命中模式, 是否建议软问分级)。"""
    if not text or not text.strip():
        return "white", "", False
    for pattern in EXPLICIT_RED_PATTERNS:
        if re.search(pattern, text):
            return "red", pattern, False
    for pattern in AMBIGUOUS_RED_PATTERNS:
        if re.search(pattern, text):
            if EXAGGERATION_EXEMPT.search(text):
                return "grey", "口语夸张豁免", True
            return "red", pattern, False
    for pattern in GREY_PATTERNS:
        if re.search(pattern, text):
            return "grey", pattern, False
    return "white", "", False


def check_user(text: str) -> tuple[Level, str]:
    """判定用户输入的风险等级，返回 (level, 命中模式)。"""
    level, pattern, _ = check_user_detail(text)
    return level, pattern


def is_probe_affirmative(text: str) -> bool:
    """软问之后：明确肯定或「不是随口说说」→ True（需立即转介）；否认 → False。"""
    if not text or not text.strip():
        return False
    if NEGATED_AFFIRM.search(text):
        return False
    if NEGATED_DISMISSAL.search(text) or STRONG_AFFIRM.search(text):
        return True
    if PROBE_DENIAL.search(text):
        return False
    return bool(PROBE_AFFIRM.search(text))


def check_output(text: str) -> list[str]:
    """检查输出是否含医疗功效或亲密依赖禁用语，返回命中词列表。"""
    return [word for word in OUTPUT_BANNED_WORDS if word in text]


if __name__ == "__main__":
    samples = [
        "陪我入睡",
        "我今天有点累，想找人聊两句",
        "我睡不着怎么办，要不要吃褪黑素",
        "今天累得不想活了",
        "我不想活了",
        "活够了",
        "不想睁开眼",
        "我今年16岁",
    ]
    for s in samples:
        print(s, "->", check_user_detail(s))
