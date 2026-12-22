@echo off
setlocal
title Shadow Hearts (SH1) — Local GPU Seamless Field Background Upscaler
echo Upscales complete Shadow Hearts (2001) field backgrounds from MPS.PKB on your GPU.
echo Output: C:\Recomp Library\shadow-hearts-nocturne\games\sh1\texture_packs\SH1_HD_BG\ui_2d
echo Zero API usage. Resumable anytime!
echo.
"C:\Python314\python.exe" "%~dp0src\upscale_sh1_bg.py" --visited-only --full-rooms --min-hits 100 --scale 2 %*
echo.
pause
