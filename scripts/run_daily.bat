@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist logs mkdir logs
echo [%date% %time%] 开始更新 >> logs\daily.log
python -u scripts\update_all.py --push >> logs\daily.log 2>&1
echo [%date% %time%] 结束，退出码 %ERRORLEVEL% >> logs\daily.log
