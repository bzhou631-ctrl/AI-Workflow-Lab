# 项目技能使用指南

Skill 是一套可以重复使用的工作步骤。下表中的 `$` 写法用在 Codex 对话框中，PowerShell 无需执行。这里的例子只说明用法，尚未运行任何业务任务。

| 名称与来源 | 适用场景和作用 | 项目内位置 | 中文调用示例 |
| --- | --- | --- | --- |
| grill-me · Matt Pocock | 需求不明确时，按依赖顺序追问关键决定 | [grill-me](../.agents/skills/grill-me/SKILL.md) | `$grill-me 请分轮澄清重复订单的判断规则，先不编码。` |
| to-spec · Matt Pocock | 讨论结束后，把需求、边界和验收条件写成规格 | [to-spec](../.agents/skills/to-spec/SKILL.md) | `$to-spec 用已确认的结论写一份中文规格，未确定的内容单列。` |
| to-tickets · Matt Pocock | 计划落实前，拆出可独立验收的任务和前置条件 | [to-tickets](../.agents/skills/to-tickets/SKILL.md) | `$to-tickets 把这份规格按验收结果拆成任务，先展示顺序。` |
| tdd · Matt Pocock | 编写或修改功能时，用一个失败测试驱动一次改动 | [tdd](../.agents/skills/tdd/SKILL.md) | `$tdd 用 pytest 复现这个已确认的问题，再做最小修复。` |
| retro · Matt Pocock | 阶段结束时，根据实际变更和测试证据复盘 | [retro](../.agents/skills/retro/SKILL.md) | `$retro 复盘本次开发，只给出有证据的改进建议。` |
| in-your-own-words · pstack | 开工前复述目标，检查理解是否一致 | [in-your-own-words](../.agents/skills/in-your-own-words/SKILL.md) | `$in-your-own-words 用中文复述我想解决的问题，先不执行。` |
| sharpen · pstack | 提示词过于笼统时，补全方法和可验证结果 | [sharpen](../.agents/skills/sharpen/SKILL.md) | `$sharpen 优化这条提示词，保持原范围并说明怎样验证。` |

项目技能均位于 `.agents/skills/<名称>/`。除 tdd 外，六项沿用上游显式调用的意图。可在下一轮对话中输入 `$技能名`。若列表尚未刷新，重新打开项目或重启 Codex。详见 [Codex 技能文档](https://developers.openai.com/codex/skills/)。

## 内置工具

| 名称 | 来源与位置 | 适用场景及示例 |
| --- | --- | --- |
| skill-creator | OpenAI，`~/.codex/skills/.system/skill-creator/` | 重复流程稳定后使用 `$skill-creator 帮我把已验证的步骤整理成项目技能。` |
| skill-installer | OpenAI，`~/.codex/skills/.system/skill-installer/` | 筛选工具时使用 `$skill-installer 查看指定仓库中可用的技能，先列清单。` |

## 来源、许可与适配

以下是项目适配版。核对了来源文件、相关说明、依赖和授权范围，仅保留 Markdown、界面配置和许可证。无需安装整套插件、运行第三方脚本、连接工单系统或配置付费 API。

- [mattpocock/skills 固定版本](https://github.com/mattpocock/skills/tree/688f28b1fffc493a91d0d92f4a41ec1a8a853194/skills) 的 [MIT 许可与版权声明](../.agents/skills/LICENSE-mattpocock.txt) 适用于前五项。来源为 `productivity/grill-me`、`productivity/grilling` 及 `engineering/` 对应目录。
  - grill-me 在该版本是通向 grilling 的入口。本项目合并了分轮澄清的核心步骤，由当前助手查证事实，去掉专用工具和子代理依赖。
  - to-spec 和 to-tickets 使用中文本地文档，默认写到 `docs/requirements/`。省去外部工单发布、标签和插件初始化依赖。
  - retro 聚焦本项目和当前会话，省去 writing-for-agents 与全局日志检索。tdd 保留行为测试、模拟依赖示例，改用 pytest 和项目内验收约定，去掉其他技能调用依赖。示例中的 TypeScript 仅作阅读参考。
- 已核对 [poteto/plugins 快照](https://github.com/poteto/plugins/tree/74dd2291e8e37b12fd6dc49b2acbd655c6bdaf12/pstack/skills)。该快照有侧重缺陷回归的 tdd，未重复安装。其中没有 in-your-own-words 和 sharpen 目录。
- 后两项来自 [cursor/plugins 的 pstack](https://github.com/cursor/plugins/tree/3f7f415a493a0d5d42c8a178469f0146e8e7f6a1/pstack/skills)，保留 [MIT 许可与版权声明](../.agents/skills/LICENSE-cursor.txt)。正文只含文字步骤。将斜杠调用提示改为 Codex 的 `$` 写法，用 `agents/openai.yaml` 表示显式调用。

## 如何核验

初始化时先用内置 quick_validate.py 检查七个入口，再通过本机 Codex 的 `skills/list` 重新扫描项目。七项均显示为仓库级且启用，加载错误为零。这验证了格式和识别情况，业务效果留到对应阶段验证。
