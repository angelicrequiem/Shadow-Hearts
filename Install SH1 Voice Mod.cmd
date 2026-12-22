@echo off
setlocal
title Install Shadow Hearts (2001) AI Voice Mod
cd /d "%~dp0"

set "NOCTURNE_DIR=C:\Recomp Library\shadow-hearts-nocturne"
if not "%~1"=="" set "NOCTURNE_DIR=%~1"
if not exist "%NOCTURNE_DIR%\engine\nfg_ps2.exe" (
    set /p "NOCTURNE_DIR=Enter path to Shadow Hearts Nocturne folder: "
)
if not exist "%NOCTURNE_DIR%\engine\nfg_ps2.exe" (
    echo [ERROR] Could not find engine\nfg_ps2.exe in "%NOCTURNE_DIR%"
    pause
    exit /b 1
)

echo [1/2] Installing Shadow Hearts (SH1) AI voice clips...
if not exist "%NOCTURNE_DIR%\games\sh1\mods\voices" mkdir "%NOCTURNE_DIR%\games\sh1\mods\voices"
xcopy /E /I /Y /Q "%~dp0mods\voices\*" "%NOCTURNE_DIR%\games\sh1\mods\voices\" >nul
if errorlevel 1 (
    echo [ERROR] Failed to copy mods\voices\
    pause
    exit /b 1
)

echo [2/2] Patching and rebuilding engine\nfg_ps2.exe (SH1 only)...
set "PY=python"
if exist "%NOCTURNE_DIR%\tools\portable\python\python.exe" set "PY=%NOCTURNE_DIR%\tools\portable\python\python.exe"
"%PY%" "%~dp0src\reapply_engine_mod.py"
if errorlevel 1 (
    echo [ERROR] Engine patch/rebuild failed.
    pause
    exit /b 1
)

echo.
echo [DONE] Shadow Hearts (2001) AI Voice Mod installed!
echo Open F1 ^-^> Settings ^-^> Audio ^-^> Voice Mod (SH1) in-game.
pause
