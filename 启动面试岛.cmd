@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0" || goto error
title 面试岛 · 关闭此窗口可停止服务
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto check
echo 正在创建面试岛的独立 Python 环境...
if exist "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" (
    "%LOCALAPPDATA%\Programs\Python\Python314\python.exe" -m venv .venv
) else (
    py -3 -m venv .venv || python -m venv .venv
)
if not exist "%PY%" goto error
:check
"%PY%" app.py --check
if errorlevel 2 goto error
if not errorlevel 1 goto start
echo 首次启动会安装依赖，请保持联网...
"%PY%" -m pip install --disable-pip-version-check --retries 3 --timeout 20 -r requirements.txt
if errorlevel 1 goto error
:start
if /i "%~1"=="--check" (
    "%PY%" app.py --check
    if errorlevel 1 goto error
    echo 环境已就绪。
    exit /b 0
)
echo 正在打开面试岛，启动后请保留此窗口...
"%PY%" app.py --open
if errorlevel 1 goto error
exit /b 0
:error
echo 启动失败。请检查 Python 3.11 以上版本和网络连接，详细信息请看上方提示。
pause
exit /b 1
