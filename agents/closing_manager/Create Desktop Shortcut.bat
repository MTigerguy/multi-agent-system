@echo off
REM Create Desktop Shortcut for Closing Manager
REM Double-click this file to create the shortcut

echo.
echo ============================================
echo   Closing Manager - Create Desktop Shortcut
echo ============================================
echo.

powershell -ExecutionPolicy Bypass -File "%~dp0create_shortcut.ps1"

if errorlevel 1 (
    echo.
    echo ============================================
    echo   MANUAL SHORTCUT INSTRUCTIONS
    echo ============================================
    echo.
    echo If PowerShell failed, create the shortcut manually:
    echo.
    echo   1. Right-click on "run_hidden.vbs" in this folder
    echo   2. Select "Create shortcut"
    echo   3. Move the shortcut to your Desktop
    echo   4. Rename it to "Closing Manager"
    echo.
    pause
)
