# AI-Workflow-Lab

一个从企业业务需求出发的 AI 自动化学习项目。每个案例都会记录输入、处理规则、输出、异常和验收结果，便于自己复习，也便于在面试中说明设计选择和验证依据。

**当前进度**　多店铺 Excel 订单处理与财务销售日报项目已完成第四阶段工作流设计。可依次查看[需求规格](docs/requirements/multi-store-sales-daily-report.md)、[工作流设计](docs/workflows/multi-store-sales-daily-report.md)和[模拟输入与复核表字段](docs/workflows/sales-daily-report-fields.md)。下一阶段为任务拆分。业务实现和验收尚未开始，现有测试仅检查开发环境。

[环境记录](docs/environment.md) · [学习进度](docs/progress.md) · [第一阶段学习笔记](docs/learning/01-initialization.md) · [技能用法](docs/skills.md) · [协作规范](AGENTS.md)

## 在这台电脑上运行

在 PowerShell 中执行以下命令。已经配置好的项目无需重新安装。

```powershell
Set-Location 'D:\AI-Workflow-Lab'
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

预期显示 Python 3.12.14、`No broken requirements found.` 和 `6 passed`。首次导入大一些的库可能需要几秒。测试只检查本地环境，不需要密钥或联网。

也可以先激活虚拟环境，后续命令就能简写。退出后只会恢复当前终端的解释器选择。

```powershell
.\.venv\Scripts\Activate.ps1
python -c "import sys; print(sys.executable)"
python -m pytest -q
deactivate
```

若终端限制执行激活脚本，直接运行第一组命令即可。PyCharm 选择已有解释器 `D:\AI-Workflow-Lab\.venv\Scripts\python.exe`。

## 在新目录安装

已验证环境为 Windows 11 x64、PowerShell、Git 和 Python 3.12 x64。拉取私有仓库需要有访问权的 GitHub 账号。先用 `python --version` 确认当前命令指向 Python 3.12。若版本不同，按[环境记录](docs/environment.md)指定解释器。

```powershell
git clone https://github.com/bzhou631-ctrl/AI-Workflow-Lab.git
Set-Location AI-Workflow-Lab
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

首次安装需要能访问 PyPI。当前无需创建 `.env`。以后用到本地配置时，复制 `.env.example` 为 `.env`，真实值仅保存在本机。

## 学习目标与技术栈

| 阶段 | 练习重点 | 工具 |
| --- | --- | --- |
| 初始化 | 解释器隔离、依赖管理、版本控制、环境测试 | Python、venv、pip、Git、GitHub、pytest、Codex Skills |
| 数据自动化 | 先约定业务规则，再处理表格、异常、日志和重复运行 | pandas、openpyxl |
| 应用集成 | 练习提示词、API 请求、配置管理和人工复核 | requests、python-dotenv，后续按需引入模型接口 |
| 工作流与交付 | 按具体场景学习工具连接、界面自动化、知识检索、智能体和自定义技能 | 计划学习 MCP、RPA、RAG、Agent |

## 目录导览

| 路径 | 用途 |
| --- | --- |
| `.agents/skills/` | 本仓库使用的技能和相应许可证 |
| `docs/requirements/`、`docs/workflows/` | 记录需求、验收标准和处理流程 |
| `docs/learning/`、`docs/sop/` | 学习笔记和可重复执行的标准操作步骤 |
| `data/input/`、`data/output/` | 本机原始输入和生成结果，分开保存 |
| `data/samples/` | 经确认可共享的模拟数据 |
| `src/`、`tests/` | Python 源码和自动化测试 |
| `scripts/`、`prompts/`、`logs/` | 辅助脚本、提示词和仅本地保留的日志 |

## 实战项目计划

| 顺序 | 项目 | 准备学习的关键问题 |
| --- | --- | --- |
| 1 | Excel 财务订单自动化处理 | 怎样验证金额、发现异常并保留原始记录？ |
| 2 | AI 销售日报自动生成 | 怎样确保文字总结中的数字能追溯到计算结果？ |
| 3 | 人事简历信息提取辅助工具 | 怎样保护个人信息并标出需要人工核实的字段？ |
| 4 | 客服知识库与 RAG | 怎样先检索资料，再给出有出处的回答？ |
| 5 | 库存预警自动化 | 怎样设置预警条件并避免重复通知？ |
| 6 | AI 会议纪要与任务提取 | 怎样区分已确认的决定和还没有明确负责人的任务？ |
