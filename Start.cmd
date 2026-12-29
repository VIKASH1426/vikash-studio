@echo off
setlocal
cd /d "%~dp0"
python.exe -I -c "import sys;assert sys.version_info >= (3,11)" >nul 2>&1
if errorlevel 1 (
 uv run --offline --no-config --no-project --python ">=3.12" python -E -s studio.py
) else (
 python.exe -E -s studio.py
)
if errorlevel 1 pause
