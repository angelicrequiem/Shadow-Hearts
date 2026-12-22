# Shadow Hearts (2001) AI Voice Mod & Pack Builder

Turnkey AI voice acting pipeline and native runtime voice engine for **Shadow Hearts** (`SLUS-20347`) running in **Shadow Hearts: Nocturne** (`sh1` only — Koudelka, Covenant, and From the New World are untouched).

## Current Release Status

- **Full-game coverage**: **5,959 mastered MP3s** covering **10,469 active spoken lines** across all 370 active maps + `COMMON/EBATTLE.K2S` (from the Trans-Siberian Express through Neameto).
- **46,031 FNV-1a index keys** installed to `C:\Recomp Library\shadow-hearts-nocturne\games\sh1\mods\voices`.
- **88 distinct character voices** (0 narrator lines, 0 unassigned lines, 0 gender mismatches verified by automated tests).
- **2-pass whole-script direction** (`scripts/full_game_bible.json` + `scripts/full_game.json`): Gemini 4 Hydrogen reads the full chronological script first, then directs every spoken line with reactive conversational acting cues.
- **Studio mastering** (`src/master_audio.py`): Leading/trailing silence trimmed, clamped loudness normalization toward `-18.5 dB` mean, and `-1.5 dBFS` true-peak limiter (raw TTS originals preserved in `build/voices/`).

## What's Included

1. **Shadow Hearts Runtime Voice Engine** (`engine_patch/sh1_voice.hpp`, `engine_patch/sh1_voice.cpp` compiled into `engine\nfg_ps2.exe`):
   - Strictly gated to `Ps2GameProfile::Sh1` and verified against Shadow Hearts' ELF signature (`0x004CAE40`).
   - Hooks Shadow Hearts' live `CMPS::pUnique` (`0x004D6CE8`) map tracker and `ScriptObj::Ctrl` (`0x004D6D38`) dialogue queue (`Window 0`/`1` text paired with both `Window 2`/`3` speaker nameplates — covering both field cutscenes and `EBATTLE.K2S` mid-battle boss dialogue). **Zero `game.dll` recompile required.**
   - Decodes MP3/WAV asynchronously via Windows Media Foundation (`IMFSourceReader`) to 48 kHz stereo PCM and mixes directly into Nocturne's SDL2 audio stream with smooth **-4.7 dB BGM ducking** and click-free 35 ms fade-outs.
   - Stops player-dismissed dialogue lines (`op=92` wait-for-key) immediately when the box closes, while allowing non-interactive auto-closing cutscene lines to finish naturally.
   - Adds **Voice Mod (SH1)** (`On`/`Off`) and **Voice Mod Volume** (`25%`–`150%`) to **F1 → Settings → Audio** (persisted in `games\sh1\keys.ini`).
   - After any Nocturne Quick Update that overwrites `nfg_ps2.exe`, double-click **`Reapply SH1 Voice Mod.cmd`** to re-patch and rebuild automatically.
2. **88-Voice 1913 Shadow Hearts Cast Roster** (`config/cast.json`):
   - **6 Playable Characters** (`Yuri Hyuga`, `Alice Elliot`, `Li Zhuzhen`, `Margarete G. Zelle`, `Keith Valentine`, `Halley Brancket`) and **2 Key Villains/NPCs** (`Roger Bacon`, `Albert Simon`) following `config/main_characters.json` verbatim.
   - **51 Distinct Named NPCs & Villains** (no narrator).
   - **29 Distinct 1913 Regional & Role NPC Archetypes** across Manchuria/China, Imperial Japan, London, Continental Europe, and Calios Asylum.
3. **Exact `shscript1.03` Bytecode Extractor & Mastering Pipeline**:
   - `src/sh1_spec.py`: Parses `PKFINFO.TBL` (Radix-40 filenames), all 450 `.MPS` archives in `MPS.PKB`, and `COMMON/EBATTLE.K2S`.
   - `src/cast_director.py`: 2-pass chronological Script Bible + full-scene conversational direction.
   - `src/batch_tts.py`: Gemini Batch API synthesis (50% cost, bypasses synchronous RPD limits) with `line_cache.json`.
   - `src/master_audio.py`: FFmpeg silence trimming, clamped loudness normalization, and `-1.5 dBFS` peak limiting.
   - `src/package_release.py`: Builds a self-contained backup/release archive in `dist/`.

## Installing from a Backup Archive

1. Copy `mods/voices/` into `<Nocturne>\games\sh1\mods\voices\`.
2. Run `Reapply SH1 Voice Mod.cmd` (or `python src\reapply_engine_mod.py`) to patch & build `<Nocturne>\engine\nfg_ps2.exe`.
3. Launch Shadow Hearts and configure **F1 → Settings → Audio → Voice Mod (SH1)**.

## Rebuilding / Updating the Pack

```powershell
$PY = "C:\Users\angel\.gemini\antigravity\scratch\opencross-voice-pack\.venv\Scripts\python.exe"

# Run automated unit, gender-parity, no-narrator, and speaker-mapping tests
& $PY tests\test_pipeline.py

# Regenerate only changed lines via Batch API (hybrid = custom Voice Design for 8 main cast + prebuilt NPCs), master, install, and verify
& $PY src\batch_tts.py run --slice full_game --model gemini-3.8-flash-tts --voice-mode hybrid --poll-sec 15
& $PY src\master_audio.py --slice full_game --workers 12 --install
& $PY src\build_pack.py verify --slice full_game

# Audition custom Voice Design previews for the 8 main characters (output: build\previews\)
& $PY src\build_pack.py audition --cast main

# Create self-contained release/backup zip in dist\
& $PY src\package_release.py
```

## Debugging In-Game

Set `SH1_VOICE_LOG=1` before launching Shadow Hearts to log every triggered `(map, speaker, normalized_text)` lookup to `games\sh1\mods\sh1_voice.log`:

```powershell
$env:SH1_VOICE_LOG = "1"
& "C:\Recomp Library\shadow-hearts-nocturne\Shadow Hearts Nocturne.exe"
```
