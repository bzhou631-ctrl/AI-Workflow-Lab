# 第一阶段笔记 · 从解释器到首次提交

## 运行一条命令时发生了什么

在项目根目录执行 `.\.venv\Scripts\python.exe -m pytest -q`，可以按下面的顺序理解。

1. PowerShell 找到项目目录里的 `python.exe`。解释器负责执行 Python 代码，角色类似运行 Java 程序所需的运行环境。
2. `-m pytest` 让这个解释器在自己的环境中找到 pytest 并启动它。`-q` 只显示简洁的测试结果。
3. pytest 发现 [tests/test_environment.py](../../tests/test_environment.py)。第一个测试比较 `sys.prefix` 和 `sys.base_prefix`，检查当前解释器是否在虚拟环境中。
4. 第二个测试通过 `parametrize` 执行五次，每次导入一个包，并检查它在磁盘上的位置属于当前环境。五次导入加上一次环境检查，一共六项。

这解释了为什么即使 Anaconda 已经安装某些包，项目里仍需要安装和验证。若终端能运行而 IDE 提示缺少模块，先在两处查看 `sys.executable` 是否相同。

## 哪些东西需要保存

| 文件或目录 | 用途 | 随 Git 保存 |
| --- | --- | --- |
| `.venv/` | 本机实际运行的解释器入口和第三方包，内部会引用本机路径 | 否 |
| `requirements.txt` | 记录包名和版本，作用类似 Maven 依赖清单的一部分。通过 pip 重新安装 | 是 |
| `.env.example` | 展示可用配置项，只含空值或公开默认值 | 是 |
| `.env` | 将来需要的真实本地配置，目前无需创建 | 否 |
| `src/__init__.py` | 把源码目录标识为 Python 包，可以保持为空 | 是 |
| `.gitkeep` | 让 Git 通过一个普通空文件保留目录结构 | 是 |
| `AGENTS.md`、`.agents/skills/` | 前者说明长期协作规则，后者提供特定任务的可复用步骤 | 是 |
| `docs/` | 记录业务约定、环境、进度及验证依据 | 是 |

## Git 如何保护工作成果

在工作目录中编辑文件，使用 `git add` 选择本次要保存的改动。通过 `git diff --cached` 检查暂存区，确认没有本地密钥、真实数据和不相关的文件。测试通过后，`git commit` 会在本地创建一次带编号的快照，`git push` 再把提交同步到 GitHub。

`.gitignore` 帮你避免误选未跟踪的文件。它无法删除历史记录中已经提交的内容。即使远端仓库是私有的，也要在提交前检查实际文件。

以下命令只检查状态。两个提交编号相同时，当前本地版本和远端 main 一致。

```powershell
git status --short --branch
git log -1 --oneline
git rev-parse HEAD
git ls-remote origin refs/heads/main
```

## 面试中如何描述这段经历

可以用本次实际排查过程说明如何验证环境。默认解释器依赖 Anaconda 的路径，独立运行时缺少 HTTPS 所需模块。我改用已有的 Python 3.12 创建隔离环境，锁定依赖，再在第二个空白环境重新安装。两个环境各通过六项测试。我还验证了业务输入、报表和密钥不会被常规 Git 添加操作选中。

这段经历能说明隔离、可复现性和提交前检查。将来介绍业务效果时，需要另行提供业务用例和实际运行结果。
