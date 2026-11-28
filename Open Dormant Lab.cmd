@echo off
title a6700 Dormant Lab - Verbose Research CMD Engine
echo ===========================================================================
echo   a6700-dormant-lab  ^|  Verbose CMD Research Console
echo   All GUI actions, checks, errors, and timestamps appear live below.
echo   Logs are automatically packaged and sent when you close the GUI.
echo ===========================================================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch_lab.ps1"
echo.
echo ===========================================================================
echo   Session finished. Review the verbose CMD output above before closing.
echo ===========================================================================
pause
