@echo off
cd /d "%~dp0"
python main.py --menu %*
exit /b %errorlevel%
