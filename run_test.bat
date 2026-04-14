@echo off
REM ─────────────────────────────────────────────────────────────────────────────
REM  MTP Ignition Project – Run Module Upload Test
REM  Activates the venv and runs run_module_test.py
REM ─────────────────────────────────────────────────────────────────────────────

IF NOT EXIST "venv\Scripts\python.exe" (
    echo  [ERROR] venv not found. Run setup_env.bat first.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat
python scripts\run_module_test.py
pause
