@echo off
REM Silent daily attempt: if eastmoney is reachable, refill 60-day sector history.
chcp 65001 >nul
cd /d "%~dp0.."
if not exist logs mkdir logs
python -u scripts\backfill_sectors.py >> logs\backfill.log 2>&1
exit /b %ERRORLEVEL%
