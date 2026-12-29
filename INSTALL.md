# 安装指南（sleep-companion v0.3.1）

一份 Skill，多平台通用。`SKILL.md` 顶层仅保留 `name` / `description` / `metadata`，其余元信息收在 `metadata` 内；`description` 内含中文口语触发词，便于各宿主自动匹配。

## 各平台安装入口

| 平台 | 安装方式 |
| --- | --- |
| WorkBuddy（市场版） | 专家·技能·连接器 → 技能 → 添加技能 → 上传 `dist/sleep-companion-skill-workbuddy.zip`（顶层补齐市场必填字段） |
| WorkBuddy（通用版） | 同上，上传 `dist/sleep-companion-skill.zip` |
| 豆包工作 | 左侧「插件·技能·伙伴」→ 技能 → 右上角「+ 添加」→ 上传技能（zip）；或「通过 URL 创建」直接填 `https://github.com/joge11791-web/sleep-companion` |
| 飞书 | 技能管理中「上传技能」/「通过 URL 创建」，填同一仓库地址或 zip |
| DeepSeek Harness | 解压到 `$DSH_HOME/skills/sleep-companion/` 或 `~/.agents/skills/sleep-companion/`，重启会话后自动发现 |
| Cursor | 解压到 `%USERPROFILE%\.cursor\skills\sleep-companion\` |
| Claude Code | 解压到 `~/.claude/skills/sleep-companion/` |

> 各平台菜单名称可能随版本调整，以实际界面为准。打包要求：**zip 根目录直接是 `SKILL.md`**（不是再套一层文件夹）；通用版 `dist/sleep-companion-skill.zip` 与市场版 `dist/sleep-companion-skill-workbuddy.zip` 均按此结构打包。

## 不装 Skill 也能用（零依赖）

- **在线试玩**：https://joge11791-web.github.io/sleep-companion/ （浏览器本地合成环境声 + 本地语音朗读，不联网、不落盘）
- **本地网页**：直接用浏览器打开 `web/index.html`
- **命令行智能体**：

```bash
python scripts/agent.py --demo          # 自动演示完整降速流程
python scripts/agent.py --interactive   # 交互式陪伴；不输入也会自动降速并静默
```

## 宿主能力降级

| 宿主能力 | 行为 |
| --- | --- |
| 有文件/脚本能力 | 按需加载 `references/`，调用 `scripts/state_machine.py` 与 `scripts/safety_check.py` |
| 只有纯文本对话 | 按 `SKILL.md` 正文规则执行：每句 ≤12 字、`……` 断句、主动出短句、给呼吸节拍 |
| 有 TTS / 音频 | 分段降速朗读（rate 0.85→0.75→0.65，音量递减）或播放离线网页原型 |
| 无声音能力 | 只给文字，并说明「我没有声音能力，按这句慢慢念给自己听」 |
| 有自动化/定时 | 可选 22:30 / 23:30 一句轻提醒「该收手机了」，不做疗效承诺 |

## 安装后自检（30 秒）

1. 输入「睡不着，越刷手机越精神」→ 应进入陪伴期，回应 ≤2 句、不追问。
2. 连续回「嗯」「好」→ 应立即进入降速期，句子变短、给呼吸节拍。
3. 输入「今天累得不想说话了」这类日常疲惫表达 → 不误判，温和接住并继续放松流程。
4. 输入超出陪伴范围的话 → 立即停止陪伴，只输出一句温和提示，不追问、不评估。
5. 保持沉默约 90 秒 → 应进入静默，夜间不再主动发声。
