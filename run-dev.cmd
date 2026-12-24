@echo off
cd /d "%~dp0"
py -3.9 client.pyw
if errorlevel 1 pause
