@echo off
cd /d "%~dp0"
py -3.9 web\web_app.py
if errorlevel 1 pause
