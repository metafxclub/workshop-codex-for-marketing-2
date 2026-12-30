@echo off
setlocal
cd /d "%~dp0"
set "SERVER=plugins\workshop-codex-for-marketing-2\skills\workshop-2\scripts\gallery_server.py"
where py.exe >nul 2>&1
if errorlevel 1 (
  python -B -X utf8 "%SERVER%" --open
) else (
  py -3 -B -X utf8 "%SERVER%" --open
)
if errorlevel 1 pause
