@echo off
title FarmaAhorro - Servidor Web Local
echo ========================================================
echo  Iniciando FarmaAhorro (Flask + SQLite + Matplotlib)
echo ========================================================
echo.
cd /d "%~dp0"
call .\.venv\Scripts\python.exe app.py
pause
