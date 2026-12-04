@echo off
REM Saves the SMTP (email) account that journey videos are sent from, then sends a test email.
cd /d "%~dp0"
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not defined PY for /f "delims=" %%i in ('where python 2^>nul ^| findstr /v /i WindowsApps') do if not defined PY set "PY=%%i"
if not defined PY (
  echo Python was not found.
  pause & exit /b 1
)
"%PY%" engine\email_setup.py
echo.
pause
