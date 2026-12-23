#!/usr/bin/env python3
"""
Shadow Hearts (2001) — Suno OST Remaster Prep & Final Mastering Tool

Usage:
  1. Drop your clean OST/PSF2/FLAC/MP3/OGG/WAV files into:
       suno_ost/input/
  2. Convert all tracks to clean 48 kHz 16-bit stereo WAV for Suno Cover:
       python src/prep_suno_ost.py --prep
  3. After remastering in Suno, drop the finished tracks into:
       suno_ost/remastered/
  4. Master all remastered tracks consistently (-15 LUFS, -1.0 dBTP):
       python src/prep_suno_ost.py --master
"""

from __future__ import annotations

import argparse
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FFMPEG = r"C:\Program Files\Jellyfin\Server\ffmpeg.exe"
VP_ROOT = Path(r"C:\Users\angel\.gemini\antigravity\scratch\shadow-hearts-voice-pack")
OST_ROOT = VP_ROOT / "suno_ost"
INPUT_DIR = OST_ROOT / "input"
WAV_DIR = OST_ROOT / "wav_for_suno"
REMASTER_DIR = OST_ROOT / "remastered"
MASTERED_DIR = OST_ROOT / "mastered"
AUDIO_EXTS = {".flac", ".wav", ".mp3", ".ogg", ".m4a", ".opus", ".aac", ".aiff", ".wma"}


def prep_one(src: Path) -> tuple[str, bool, str]:
    dst = WAV_DIR / f"{src.stem}.wav"
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(src),
        "-vn", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(dst),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if res.returncode != 0:
        return (src.name, False, res.stderr.strip())
    return (src.name, True, f"{dst.stat().st_size / 1048576:.1f} MiB")


def master_one(src: Path) -> tuple[str, bool, str]:
    dst = MASTERED_DIR / f"{src.stem}.wav"
    cmd = [
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(src),
        "-vn",
        "-af", "loudnorm=I=-15:TP=-1.0:LRA=11",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le",
        str(dst),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if res.returncode != 0:
        return (src.name, False, res.stderr.strip())
    return (src.name, True, f"{dst.stat().st_size / 1048576:.1f} MiB")


def run_batch(src_dir: Path, dst_dir: Path, fn, label: str) -> int:
    dst_dir.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in src_dir.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS)
    if not files:
        print(f"[ost] No audio files found in {src_dir}")
        print(f"[ost] Drop your files into {src_dir} and re-run.")
        return 0
    t0 = time.perf_counter()
    print(f"[ost] {label}: {len(files)} track(s) -> {dst_dir}")
    ok = 0
    with ThreadPoolExecutor(max_workers=max(2, min(8, os.cpu_count() or 4))) as pool:
        for name, success, info in pool.map(fn, files):
            if success:
                ok += 1
                print(f"  [OK] {name} ({info})")
            else:
                print(f"  [ERR] {name}: {info}")
    print(f"[ost] Done: {ok}/{len(files)} track(s) in {time.perf_counter() - t0:.1f}s")
    return 0


def main() -> int:
    for d in (INPUT_DIR, WAV_DIR, REMASTER_DIR, MASTERED_DIR):
        d.mkdir(parents=True, exist_ok=True)
    ap = argparse.ArgumentParser(description="Shadow Hearts (2001) Suno OST Prep & Mastering")
    ap.add_argument("--prep", action="store_true", help="Convert suno_ost/input/* to 48kHz 16-bit WAV for Suno")
    ap.add_argument("--master", action="store_true", help="Loudness-normalize suno_ost/remastered/* (-15 LUFS, -1.0 dBTP)")
    args = ap.parse_args()
    if args.prep:
        return run_batch(INPUT_DIR, WAV_DIR, prep_one, "Converting for Suno")
    if args.master:
        return run_batch(REMASTER_DIR, MASTERED_DIR, master_one, "Mastering Suno tracks")
    print(f"[ost] Workspace ready at {OST_ROOT}")
    print("  1. Drop source OST files into suno_ost/input/ and run --prep")
    print("  2. Upload suno_ost/wav_for_suno/*.wav to Suno (Audio Influence ~0.75-0.85)")
    print("  3. Drop finished tracks into suno_ost/remastered/ and run --master")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
