@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe exit /b 1
.venv\Scripts\python.exe diagnosticar_voz.py %*
exit /b %errorlevel%
