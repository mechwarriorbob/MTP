@echo off
cd /d "%~dp0"
venv\Scripts\python.exe scripts\check_status.py
if errorlevel 1 python scripts\check_status.py
