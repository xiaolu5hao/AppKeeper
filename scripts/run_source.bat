@echo off
chcp 65001 >nul
setlocal
set "ROOT=%~dp0.."
set "LOCAL_PYW=%ROOT%\.venv\Scripts\pythonw.exe"
set "VENV_PYW=%~dp0..\..\.venv\Scripts\pythonw.exe"

if exist "%LOCAL_PYW%" (
  start "" "%LOCAL_PYW%" -X utf8 "%ROOT%\main.pyw"
  exit /b 0
)

if exist "%VENV_PYW%" (
  start "" "%VENV_PYW%" -X utf8 "%ROOT%\main.pyw"
  exit /b 0
)

where pythonw >nul 2>nul
if not errorlevel 1 (
  start "" pythonw -X utf8 "%ROOT%\main.pyw"
  exit /b 0
)

echo 未找到 pythonw.exe，请先按 README 安装 Python 与依赖后重试。
pause
exit /b 1
