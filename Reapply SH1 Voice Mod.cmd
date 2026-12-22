@echo off
echo Re-applying Shadow Hearts (2001) AI Voice Mod to Shadow Hearts: Nocturne...
"C:\Users\angel\.gemini\antigravity\scratch\opencross-voice-pack\.venv\Scripts\python.exe" "%~dp0src\reapply_engine_mod.py"
if errorlevel 1 (
    echo.
    echo [ERROR] Re-apply failed. Press any key to close.
    pause >nul
    exit /b 1
)
echo.
echo Done! Shadow Hearts AI Voice Mod is active again.
pause
