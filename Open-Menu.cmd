@echo off
setlocal
set "MENU=%~dp0plugins\workshop-codex-for-marketing-2\skills\workshop-2\assets\gallery\menu.html"
if not exist "%MENU%" (
  echo Please extract the complete ZIP first.
  pause
  exit /b 1
)
start "" "%MENU%"
