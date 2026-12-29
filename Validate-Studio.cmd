@echo off
setlocal
cd /d "%~dp0"
set "VIKASH_INTELLIGENCE="
call "%~dp0vikash.cmd" selftest full
set "rc=%errorlevel%"
echo See validation72-full.json and .checkpoint for evidence.
exit /b %rc%
