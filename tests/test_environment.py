"""检查项目运行环境，无需网络、密钥或业务文件。"""

import importlib
from pathlib import Path
import sys

import pytest


def test_virtual_environment():
    assert sys.prefix != sys.base_prefix, "请使用虚拟环境的 Python 运行测试"


@pytest.mark.parametrize("module_name", ["pandas", "openpyxl", "requests", "dotenv", "pytest"])
def test_dependency_is_local(module_name):
    module = importlib.import_module(module_name)
    # 确认导入的包确实来自当前环境，避免全局安装掩盖缺失依赖。
    assert Path(module.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
