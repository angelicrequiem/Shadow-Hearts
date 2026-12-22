@echo off
setlocal
title Shadow Hearts (2001) - Launch with Voice Mod Debug Log
set "SH1_VOICE_LOG=1"
echo Launching Shadow Hearts with SH1_VOICE_LOG=1...
echo Logs will be written to: C:\Recomp Library\shadow-hearts-nocturne\games\sh1\mods\sh1_voice.log
start "" "C:\Recomp Library\shadow-hearts-nocturne\Shadow Hearts Nocturne.exe" --play sh1
