@echo off
setlocal
title Shadow Hearts (2001) — Suno OST Prep & Master
echo [1] Convert suno_ost\input\* to 48 kHz WAV for Suno
echo [2] Master suno_ost\remastered\* (-15 LUFS, -1.0 dBTP)
echo.
set /p choice="Choose 1 or 2: "
if "%choice%"=="1" "C:\Python314\python.exe" "%~dp0src\prep_suno_ost.py" --prep
if "%choice%"=="2" "C:\Python314\python.exe" "%~dp0src\prep_suno_ost.py" --master
echo.
pause
