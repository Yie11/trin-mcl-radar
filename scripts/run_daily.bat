@echo off
REM Daily update. Keep this file pure ASCII: cmd.exe reads .bat in the OEM
REM codepage, and UTF-8 Chinese text here breaks the parser (it once ran
REM "time" with garbage arguments and hung waiting for input).
cd /d "%~dp0.."
if not exist logs mkdir logs
echo [%date% %time%] start >> logs\daily.log
python -u scripts\update_all.py --push >> logs\daily.log 2>&1
echo [%date% %time%] done rc=%ERRORLEVEL% >> logs\daily.log
