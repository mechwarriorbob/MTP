@echo off
REM ─────────────────────────────────────────────────────────────────────────────
REM  MTP Ignition Project – Environment Setup
REM  Run this once to install all dependencies into the local venv.
REM ─────────────────────────────────────────────────────────────────────────────

echo.
echo  MTP Ignition Project – Environment Setup
echo  ==========================================

REM ── 1. Find Python ───────────────────────────────────────────────────────────
REM  Try: venv Python (already present), py launcher, python on PATH,
REM  then common install locations.

SET PYTHON_EXE=

REM  A) Use venv's own Python if venv already exists AND actually works
IF EXIST "venv\Scripts\python.exe" (
    "venv\Scripts\python.exe" --version >nul 2>&1
    IF NOT ERRORLEVEL 1 (
        SET PYTHON_EXE=venv\Scripts\python.exe
        echo  [OK] Using existing venv Python.
        goto :install
    ) ELSE (
        echo  [WARN] Existing venv is broken ^(original Python was removed^).
        echo  [INFO] Deleting broken venv and rebuilding...
        rmdir /s /q venv
    )
)

REM  B) Windows py launcher (installed with Python even when not on PATH)
py --version >nul 2>&1
IF NOT ERRORLEVEL 1 (
    SET PYTHON_EXE=py
    goto :found_python
)

REM  C) python on PATH
python --version >nul 2>&1
IF NOT ERRORLEVEL 1 (
    SET PYTHON_EXE=python
    goto :found_python
)

REM  D) Search common install locations
FOR %%D IN (
    "%LOCALAPPDATA%\Programs\Python\Python314\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    "%LOCALAPPDATA%\Programs\Python\Python310\python.exe"
    "C:\Python314\python.exe"
    "C:\Python313\python.exe"
    "C:\Python312\python.exe"
    "C:\Python311\python.exe"
    "C:\Python310\python.exe"
    "%PROGRAMFILES%\Python314\python.exe"
    "%PROGRAMFILES%\Python313\python.exe"
    "%PROGRAMFILES%\Python312\python.exe"
) DO (
    IF EXIST %%D (
        SET PYTHON_EXE=%%D
        goto :found_python
    )
)

echo.
echo  [ERROR] Cannot find Python 3.10+.
echo  Download from: https://www.python.org/downloads/
echo  During install, tick "Add Python to PATH", then re-run this script.
pause
exit /b 1

:found_python
FOR /F "tokens=*" %%v IN ('"%PYTHON_EXE%" --version 2^>^&1') DO echo  Found: %%v

REM ── 2. Create venv if it doesn't exist ───────────────────────────────────────
IF NOT EXIST "venv\Scripts\activate.bat" (
    echo.
    echo  Creating virtual environment...
    "%PYTHON_EXE%" -m venv venv
    IF ERRORLEVEL 1 (
        echo  [ERROR] Failed to create venv.
        pause
        exit /b 1
    )
    echo  [OK] venv created.
) ELSE (
    echo  [OK] venv already exists.
)

SET PYTHON_EXE=venv\Scripts\python.exe

:install
REM ── 3. Activate venv and install requirements ─────────────────────────────────
echo.
echo  Activating venv...
call venv\Scripts\activate.bat

echo  Installing dependencies from requirements.txt...
"%PYTHON_EXE%" -m pip install --upgrade pip --quiet
"%PYTHON_EXE%" -m pip install -r requirements.txt

IF ERRORLEVEL 1 (
    echo.
    echo  [ERROR] Dependency installation failed.
    pause
    exit /b 1
)

echo.
echo  ==========================================
echo  [DONE] Environment ready.
echo.
echo  To run the module test:
echo    venv\Scripts\activate
echo    python scripts\run_module_test.py
echo.
pause
