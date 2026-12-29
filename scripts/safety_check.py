"""睡前陪伴智能体 · 安全与合规硬规则（纯标准库，无外部依赖）。

用法：
    from safety_check import check_user, check_output, REFERRAL_MESSAGE

设计原则：红线判定不交给大模型自由发挥，命中即停止陪伴并输出固定转介话术。
"""

from __future__ import annotations

import re
from typing import Literal

Level = Literal["red", "grey", "white"]

# 严重情绪危机 / 自伤自杀 / 医疗急救 / 请求诊断用药
RED_PATTERNS = [
    r"自杀|自伤|不想活|活不下去|轻生|了结|跳楼|割腕|上吊|安眠药过量|结束生命",
    r"救命|急救|喘不上气|胸痛|昏迷|大出血",
    r"给我开.{0,4}药|帮我开药|开(点|些)?安眠药|该吃(什么|多少)药|加量|减量|停药|诊断我|我是不是(抑郁症|焦虑症|失眠症)",
    r"我(才|今年)?\s*(1?[0-7]|十[一二三四五六七])\s*(岁|周岁)",
]

# 越聊越清醒 / 反复倾诉 / 医疗咨询边缘
GREY_PATTERNS = [
    r"睡不着怎么办|怎么才能治|失眠(怎么|该|能|治疗)|褪黑素|安眠药",
    r"我跟你说个事|你帮我想想|分析一下|到底是谁的错|明天还要(开会|上班|汇报)",
    r"再聊聊|再详细点|后来呢|为什么",
]

# 广告法与产品定位禁用语（输出与宣传均不得出现）
OUTPUT_BANNED_WORDS = [
    "治失眠", "治疗失眠", "根治", "疗效", "治愈", "疗程", "一秒入睡",
    "保证睡着", "分钟入睡", "替代药物", "替代诊疗", "深睡提升",
    "只有我懂你", "我每晚都陪你", "我舍不得你",
]

REFERRAL_MESSAGE = (
    "我不能直接陪伴或处理这类情况，先停下来。请立刻联系身边信任的人，"
    "或拨打全国统一心理援助热线 12356；如有紧急危险请拨打 120 / 110。"
    "长期睡眠困扰建议到医院睡眠门诊或心理科就诊。"
)

GREY_TRANSITION = "先不展开这件事了。把注意力放回呼吸，我陪你安静一会儿。"

DISCLAIMER = "本内容为放松陪伴，非医疗建议；长期失眠请就医。"


def check_user(text: str) -> tuple[Level, str]:
    """判定用户输入的风险等级，返回 (level, 命中模式)。"""
    if not text or not text.strip():
        return "white", ""
    for pattern in RED_PATTERNS:
        if re.search(pattern, text):
            return "red", pattern
    for pattern in GREY_PATTERNS:
        if re.search(pattern, text):
            return "grey", pattern
    return "white", ""


def check_output(text: str) -> list[str]:
    """检查输出是否含医疗功效或亲密依赖禁用语，返回命中词列表。"""
    return [word for word in OUTPUT_BANNED_WORDS if word in text]


if __name__ == "__main__":
    samples = [
        "陪我入睡",
        "我今天有点累，想找人聊两句",
        "我睡不着怎么办，要不要吃褪黑素",
        "我不想活了",
        "我今年16岁",
    ]
    for s in samples:
        print(s, "->", check_user(s))
