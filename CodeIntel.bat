@echo off
title CodeIntel Standalone Desktop
where pythonw >nul 2>nul
if %ERRORLEVEL% EQU 0 (
    start "" pythonw "%~dp0CodeIntel.pyw" %*
) else (
    start "" python "%~dp0desktop_app.py" %*
)
exit
