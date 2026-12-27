# AI-Workflow-Lab

一个从企业业务需求出发的 AI 自动化学习项目。每个案例都会记录输入、处理规则、输出、异常和验收结果，便于自己复习，也便于在面试中说明设计选择和验证依据。

## 多店铺销售日报 · Windows 演示

**双击 [run.bat](run.bat)，按回车使用 2026-12-27。** 在本机 `data/output/2026-12-27/` 打开版本号最大的 Excel。若首次运行且默认输入目录不存在，交互入口会创建 20 店教学模拟数据。重跑生成新版，原始输入和已有输出不变。新电脑先按下文安装环境。

打开“经营日报”核对 20 家店铺、支付 1,231 元、退款 10 元、净销售额 1,221 元、基础商品毛利 778 元。在“异常记录明细”查看重复行及申请中的退款，再从“有效交易明细”反查原文件和行号。同目录的经营分析提示词可复制到 ChatGPT，不自动联网。

```powershell
# 在项目根目录执行，已生成的输入无需再次生成
.\.venv\Scripts\python.exe -m src --date 2026-12-27

# 换日期时，先生成对应模拟资料。生成器拒绝覆盖已有目录
.\.venv\Scripts\python.exe -m src.samples --date 2026-12-28
.\.venv\Scripts\python.exe -m src --date 2026-12-28
```

可选样本用 `--case check`（手算）或 `--case issues`（异常）。例如下列生成命令仅在对应目录不存在时执行。业务输入、日报与日志仅保留在本机。

```powershell
.\.venv\Scripts\python.exe -m src.samples --case check --dest data/input/check
.\.venv\Scripts\python.exe -m src --input data/input/check --output data/output/手算验证
.\.venv\Scripts\python.exe -m src.samples --case issues --dest data/input/issues
.\.venv\Scripts\python.exe -m src --input data/input/issues --output data/output/异常演示
```

**使用限制**　只接受本项目模拟格式。订单文件名以前五位店号开头，如 TB001.xlsx。缺报或未决争议时首页提示不完整，金额仅供核对。毛利缺依据显示待核算。修复输入后按相同日期重新运行。写出失败请检查目录权限、空间及硬链接支持，建议使用本地 NTFS。查看 `logs/sales.log` 定位失败步骤。

[测试与学习笔记](docs/learning/02-sales-mvp.md) · [MVP 范围](docs/requirements/multi-store-sales-daily-report/mvp.md) · [长期需求](docs/requirements/multi-store-sales-daily-report.md) · [工作流](docs/workflows/multi-store-sales-daily-report.md) · [模拟字段](docs/workflows/sales-daily-report-fields.md)

[环境记录](docs/environment.md) · [学习进度](docs/progress.md) · [第一阶段学习笔记](docs/learning/01-initialization.md) · [技能用法](docs/skills.md) · [协作规范](AGENTS.md)

## 面试演示 · 本地 RAG

RAG（检索增强生成）先找业务依据，再请模型解释。项目从 [10 条财务规则](prompts/finance_rules.json)中选择最多 3 条，连同编号、来源和脱敏汇总写入提示词。生成环节由人检查后手动复制到 ChatGPT，程序不联网。

在项目根目录运行以下 PowerShell 命令。首次生成异常样本，已有样本可直接复用。

```powershell
if (-not (Test-Path 'data/input/rag-issues')) {
    .\.venv\Scripts\python.exe -m src.samples --case issues --dest data/input/rag-issues
}
.\.venv\Scripts\python.exe -m src --input data/input/rag-issues --output data/output/RAG --question "商品成本缺失，能否按零处理？"
```

终端展示 `[F03]`，已核实的净销售额为 1,110 元，日报不完整，基础商品毛利待核算。删去 `--question` 和问题即可按实际异常检索，在 `data/output/RAG/2026-12-27/` 打开最新的 `_经营分析提示词.txt`。改问“订单的快递单号在哪里查询？”会提示依据不足。

仅用模拟问题，终端历史可能保留输入。只复制提示词文件内容，避免附带原表、终端明细或日志。参见[执行顺序、实测结果与面试回答](docs/learning/03-local-rag.md)。

## 在这台电脑上运行

在 PowerShell 中执行以下命令。已经配置好的项目无需重新安装。

```powershell
Set-Location 'D:\AI-Workflow-Lab'
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

本机 Python 3.12.14。回归测试包含环境、业务、Excel、Windows 双入口和本地 RAG，共 69 项通过。测试不需要密钥或联网。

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
| 工作流与交付 | 按具体场景学习知识检索、工具连接、界面自动化和智能体 | 已实践关键词 RAG，后续学习 MCP、RPA、Agent |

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
