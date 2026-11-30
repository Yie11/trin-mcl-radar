@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist logs mkdir logs
python -u scripts\evening_update.py >> logs\evening.log 2>&1
exit /b %ERRORLEVEL%
