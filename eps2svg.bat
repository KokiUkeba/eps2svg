@echo off
rem Double-click: open GUI.  Drag and drop EPS files/folders onto this file: convert directly.
cd /d "%~dp0"
if "%~1"=="" (
    start "" pythonw "%~dp0eps2svg.py"
) else (
    python "%~dp0eps2svg.py" %*
    pause
)
