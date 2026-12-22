@echo off
setlocal
title Shadow Hearts (SH1) — Local GPU 2x HD FMV Upscaler
echo Upscaling Shadow Hearts (2001) FMVs locally on your GPU (resumable, zero API usage).
echo Output: C:\Recomp Library\shadow-hearts-nocturne\games\sh1\video_packs\SH1_HD_FMV
echo Safe to close anytime - re-running resumes where it left off.
echo.
"C:\Python314\python.exe" "%~dp0src\upscale_sh1_fmvs.py" --scale 2 --preset balanced %*
echo.
pause
