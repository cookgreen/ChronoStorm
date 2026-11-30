@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt || exit /b 1
python -c "import pygame; from Crypto.Cipher import Blowfish; print('Dependencies OK')" || exit /b 1
echo Run python main.py --edition ra2
