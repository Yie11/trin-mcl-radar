@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist logs mkdir logs
echo Running backfill, please wait...
python -u scripts\backfill_sectors.py
echo.
echo Done. Press any key to close.
pause >nul
