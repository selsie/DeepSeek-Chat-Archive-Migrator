@echo off
title DeepSeek Chat Archive Migrator
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel% equ 0 (
    py -3 build_gemini_import.py
    goto :eof
)

where python >nul 2>nul
if %errorlevel% equ 0 (
    python build_gemini_import.py
    goto :eof
)

echo.
echo [!] Python 3.9+ was not found on this computer.
echo     Please install Python from https://www.python.org/downloads/
echo     (Make sure to check "Add Python to PATH" during installation.)
echo.
pause
