@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist logs mkdir logs
python -u scripts\midday.py >> logs\midday.log 2>&1
exit /b 0
