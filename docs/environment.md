# 开发环境记录

2026-12-26 在 `D:\AI-Workflow-Lab` 核验。初始化前项目为空，根目录和父目录均未受 Git 管理，也没有现成的项目规范。

## 本机工具

| 项目 | 实测版本或状态 | 使用说明 |
| --- | --- | --- |
| 系统 | Windows 11 专业版 64 位，10.0.26300 | PowerShell 7.7.0 |
| 默认 Python | Anaconda 3.8.8，pip 21.0.1 | `D:\anaconda\python.exe`，保留原配置 |
| 项目 Python | CPython 3.12.14 x64，OpenSSL 3.5.8 | `.venv\Scripts\python.exe`，不继承全局包 |
| 项目 pip | 25.0.1 | 用项目解释器执行 `-m pip` |
| Git | 2.53.0.windows.1 | 用户名与邮箱已配置，沿用已有设置 |
| GitHub CLI | 2.108.0 | 已通过浏览器授权。用户级安装，官方 Windows 压缩包已核对 SHA-256 |
| PyCharm Community | 2021.1.2，构建 211.7442.45 | 已定位程序，未在 IDE 内验证调试器 |
| Node.js / npm | 26.13.0 / 11.20.0 | 已存在。本项目未安装 Node 依赖 |
| Codex CLI | 0.180.0-alpha.5.1 | 已识别 7 个本仓库技能 |

### 为什么选这个解释器

本机默认的 Anaconda 解释器在移除 Anaconda 路径的独立终端测试中无法导入 `ssl`，会影响 HTTPS。观察到的两个其他 Conda 环境版本为 3.9.19 和 3.9.25，未修改它们。本项目复用 Codex 本机运行环境中已有的 Python 3.12.14。在去掉 Anaconda 路径的测试进程中，项目解释器仍能导入 `ssl`、激活环境并通过测试。

虚拟环境依赖创建它的基础解释器。Codex 更新或清理缓存后，如果虚拟环境无法启动，可以用常规 Python 3.12 x64 重建。先保留旧环境，在新的检出目录中执行。以下命令用于本机已有的基础解释器，另一台电脑应将 `$basePython` 换为实际的 Python 3.12 路径。

```powershell
$basePython = "$HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
& $basePython --version
& $basePython -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
```

### PyCharm 与 GitHub CLI

PyCharm 程序位于 `D:\PyCharm Community Edition 2021.1.2\bin\pycharm64.exe`。在项目的 Python Interpreter 设置中添加已有环境，选择 `D:\AI-Workflow-Lab\.venv\Scripts\python.exe`。可在 Python Console 运行 `import sys; print(sys.executable)` 核实。若旧版 IDE 无法识别或调试 Python 3.12，可以先使用 README 中的 PowerShell 命令。未变更 IDE 安装或全局解释器。

GitHub CLI 位于 `%LOCALAPPDATA%\Programs\GitHub CLI\gh.exe`，安装目录已加入当前用户的 PATH。旧终端若仍找不到 `gh`，可以直接执行 `& "$env:LOCALAPPDATA\Programs\GitHub CLI\gh.exe" --version`。仓库使用 HTTPS，凭据不存入项目文件。

## 依赖与验证

| 安装名称 | 导入名称 | 版本 | 用途 |
| --- | --- | --- | --- |
| pandas | pandas | 3.1.2 | 整理表格数据 |
| openpyxl | openpyxl | 3.1.5 | 读写 Excel 工作簿 |
| requests | requests | 2.34.2 | 发送 HTTP 请求 |
| python-dotenv | dotenv | 1.2.5 | 读取本地配置 |
| pytest | pytest | 9.2.0 | 运行自动化测试 |

首次安装使用 PyPI 发布的 Windows 或通用预编译包，逐个核对 18 个文件的 SHA-256，再通过 pip 安装。[requirements.txt](../requirements.txt) 固定了五个直接依赖和十三个间接依赖的实装版本。另用空白虚拟环境从已验证的本地安装包按该文件重装，版本完全一致，`pip check` 未发现冲突，两个环境各通过六项测试。

## Codex 工具范围

- 初始化前，本次桌面会话提供系统技能 imagegen、openai-docs、skill-creator 和 skill-installer。后两项已内置，无需再装。
- 桌面会话另列出 audiogen、cloud-environment、documents、hyperframes、pages、pdf、plugin-management、presentations、remotion、sites、spreadsheets、template-creator、video-tool、visualize、work-pets 提供的技能。它们涵盖文档、表格、演示、站点、音视频及其他辅助工具。
- 本机 CLI 扫描与桌面会话的清单范围不同。CLI 在安装后共列出 19 项，含 7 项项目技能、6 项系统技能和 6 项插件技能。项目清单及来源见 [技能文档](skills.md)。
- MCP 是让助手调用工具的一种连接方式。本机 CLI 的 `mcp list` 显示 `node_repl` 已启用、`cua_repl` 已禁用。桌面会话还提供应用连接器和文档会话工具。未新增 MCP 服务、收费模型、企业系统或后台任务。
