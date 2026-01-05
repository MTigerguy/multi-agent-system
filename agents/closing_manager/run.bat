@echo off
REM Closing Manager - Debug Launcher (shows console window)
REM Use run_hidden.vbs for normal use (no console)
REM Use this file when you need to see error messages

cd /d "%~dp0"
python main.py
pause
