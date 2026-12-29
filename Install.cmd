@echo off
setlocal
python.exe -I "%~dp0register.py" %*
exit /b %errorlevel%
