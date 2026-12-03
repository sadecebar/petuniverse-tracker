@echo off
REM Runs the bot and restarts it if it ever stops (waits 15 s in between).
cd /d "%~dp0"
REM Python: a .venv in this folder if there is one, else the one in %LOCALAPPDATA%.
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%LOCALAPPDATA%\PetUniverseTracker\venv\Scripts\python.exe"
:loop
"%PY%" bot.py
if %errorlevel%==2 exit /b
timeout /t 15 /nobreak >nul
goto loop
