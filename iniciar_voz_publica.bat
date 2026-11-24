@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe exit /b 1
.venv\Scripts\python.exe iniciar_voz_publica.py %*
exit /b %errorlevel%
