# Shadow Hearts (2001) — AI Voice Mod & HD Pack

A **portable, standalone** enhancement suite for **Shadow Hearts (2001, PS2, SLUS-20347)** powered by the Nocturne runtime.

> **Bring your own game:** No copyrighted Shadow Hearts disc images or ROMs are included or distributed here. You must supply your own legally dumped `Shadow Hearts (USA)` PS2 ISO/CHD.

---

## What's Included

- **AI Voice Mod (v1.1)**: **88 distinct voices** (8 custom Voice Design main cast personas + 80 period-appropriate NPCs), **10,469 active lines / 5,959 mastered MP3s** across the entire script including mid-battle boss lines (`EBATTLE.K2S`).
- **HD Textures (`SH1_HD_Pack`)**: 1,615 4× `world_3d` textures (`realesrgan-x4plus`) + 1,036 `ui_2d` textures (60/40 `x4plus`/`x4plus-anime` blend for menus/portraits, 100% `x4plus-anime` for dialogue text) + built-in **HD Crisp-AA (`sharp_2d = hd_crisp`)** GPU shader for razor-sharp diagonal-aware text across *every* dialogue line on first view + 4× extracted `FONT_18` / `FONT_24` font atlases from `COMMON.PKB`.
- **Seamless 2× Field Backgrounds (`SH1_HD_BG`)**: All **450 / 450 `MPS.PKB` maps** (~704,357 unique tiles) stitched into full room paintings before upscaling so there are zero grid seams or halos.
- **2× HD FMV Cutscenes (`SH1_HD_FMV`)**: All **18 / 18** FMV cutscenes upscaled locally with Real-ESRGAN (split into Part 1 & Part 2 to fit under GitHub's 2 GiB release asset limit).
- **Standalone Launcher, Installer & Uninstaller**: Custom 1913 gothic occult `.ico` and sidebar art, live `keys.ini` toggles, `SH1_VOICE_LOG=1` debug toggle, and built-in GitHub Releases auto-updater.

---

## Quick Install (3 Steps)

1. Download **`ShadowHearts_Setup.exe`** from the [Latest Release](https://github.com/angelicrequiem/Shadow-Hearts/releases/latest).
2. Run **`ShadowHearts_Setup.exe`**, choose your portable install folder (default `C:\Games\Shadow Hearts`), and select your own `Shadow Hearts (USA)` PS2 ISO/CHD.
3. Check the packs you want and click **INSTALL**. Setup downloads & extracts everything automatically, configures `keys.ini`, installs `ShadowHearts_Launcher.exe` + `ShadowHearts_Uninstall.exe`, and creates a Desktop shortcut.

The install is **100% portable** — zero registry entries and nothing written to `AppData` or `Program Files`.

---

## Release Assets

| Asset | Size | Description |
|---|---|---|
| `ShadowHearts_Setup.exe` | ~498 KB | Standalone installer with live download progress |
| `ShadowHearts_Launcher.exe` | ~499 KB | Launcher with live pack toggles & auto-updater |
| `ShadowHearts_Uninstall.exe` | ~489 KB | Uninstaller (always preserves saves & memory cards) |
| `ShadowHearts-Core.zip` | ~27 MiB | `nfg_ps2.exe`, `nfg_texconv.exe`, 6 runtime DLLs & `games/sh1/game.dll` |
| `Shadow-Hearts-SH1-AI-Voice-Mod-v1.1-CustomMainCast.zip` | ~411 MiB | Full AI Voice Mod (88 voices, 5,959 mastered MP3s) |
| `ShadowHearts-HD-Textures-UI2D.zip` | ~561 MiB | Menus, portraits & dialogue text |
| `ShadowHearts-HD-Textures-World3D.zip` | ~1.68 GiB | 3D world, character & monster textures |
| `ShadowHearts-HD-Backgrounds-2x.zip` | ~1.08 GiB | Seamless 2× field backgrounds (all 450 maps) |
| `ShadowHearts-HD-FMVs-Part1.zip` | ~1.20 GiB | 2× HD FMV cutscenes (6 largest) |
| `ShadowHearts-HD-FMVs-Part2.zip` | ~858 MiB | 2× HD FMV cutscenes (remaining 12) |

---

## Troubleshooting

- **`nfg_ps2.exe - System Error` / missing DLLs**: Make sure you have the latest `ShadowHearts-Core.zip` and `ShadowHearts_Launcher.exe` (all 6 required DLLs are bundled in `engine\`).
- **`missing compiled game module games\sh1\game.dll`**: Re-download the updated `ShadowHearts-Core.zip` which includes `games/sh1/game.dll`.
- **Slow first boot with `SH1_HD_BG`**: Nocturne scans the ~704K tile PNGs on startup. You can toggle `HD Field Backgrounds` off anytime in the launcher without touching other packs.
- **Voice debugging**: Check **Enable `SH1_VOICE_LOG=1` debug logging** in the launcher to log speaker/line lookups.

---

## Credits

- **Nocturne runtime**: [NfgOdin/Shadow-Hearts-Nocturne](https://github.com/NfgOdin/Shadow-Hearts-Nocturne)
- **Shadow Hearts** (2001) © Sacnoth / Aruze / Midway
