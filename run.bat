@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
  echo 找不到项目虚拟环境，请按 README 安装。
  pause
  exit /b 1
)
if "%~1"=="" (
  ".venv\Scripts\python.exe" -m src --interactive
) else (
  ".venv\Scripts\python.exe" -m src %*
)
set "rc=%errorlevel%"
popd
if "%~1"=="" pause
exit /b %rc%
