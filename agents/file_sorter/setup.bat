@echo off
REM Academic File Sorter - Windows Setup Script
REM Version: 1.0.0

echo ========================================
echo Academic File Sorter - Setup
echo ========================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.11.9 from python.org
    pause
    exit /b 1
)

echo [1/5] Python found
python --version
echo.

REM Check Python version
for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo Python version: %PYVER%
echo.

REM Install dependencies
echo [2/5] Installing dependencies...
echo This may take a few minutes...
echo.

python -m pip install --upgrade pip
if %errorlevel% neq 0 (
    echo WARNING: Could not upgrade pip
)

pip install -r file_sorter_requirements.txt
if %errorlevel% neq 0 (
    echo ERROR: Failed to install dependencies
    echo.
    echo Try running manually:
    echo pip install -r file_sorter_requirements.txt
    pause
    exit /b 1
)

echo.
echo [3/5] Dependencies installed successfully
echo.

REM Create directories
echo [4/5] Creating directories...
if not exist "data" mkdir data
if not exist "data\logs" mkdir data\logs
if not exist "ui" mkdir ui
if not exist "tests" mkdir tests

echo Directories created
echo.

REM Check for config file
echo [5/5] Checking configuration...
if not exist "data\config.yaml" (
    echo Config file not found, using default configuration
    echo Please review data\config.yaml and update paths if needed
) else (
    echo Config file found: data\config.yaml
)

echo.
echo ========================================
echo Setup Complete!
echo ========================================
echo.
echo Next steps:
echo 1. Review configuration in: data\config.yaml
echo 2. Update course keywords if needed
echo 3. Run the application: python main.py
echo.
echo For detailed instructions, see QUICKSTART.md
echo.

REM Test import
echo Testing installation...
python -c "from core.file_classifier import FileClassifier; print('Core modules: OK')" 2>nul
if %errorlevel% equ 0 (
    echo [SUCCESS] Core modules are working
) else (
    echo [WARNING] Could not import core modules
    echo This may be normal if running from different directory
)

echo.
pause
