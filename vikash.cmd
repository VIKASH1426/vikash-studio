@echo off
setlocal
where python.exe >nul 2>&1
if not errorlevel 1 (
 python.exe -I -c "import sys;assert sys.version_info >= (3,11)" >nul 2>&1
 if not errorlevel 1 goto normal
)
uv run --offline --no-config --no-project --python ">=3.12" python -E -s "%~dp0vikash.py" %*
exit /b %errorlevel%
:normal
python.exe -E -s "%~dp0vikash.py" %*
exit /b %errorlevel%
