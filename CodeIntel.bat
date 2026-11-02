@echo off
title CodeIntel Launcher
start "" pythonw "%~dp0CodeIntel.pyw"
if %ERRORLEVEL% NEQ 0 (
    echo Pythonw not found, trying python...
    start "" python "%~dp0desktop_app.py"
)
exit

