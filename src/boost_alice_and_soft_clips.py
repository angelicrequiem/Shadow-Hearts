#!/usr/bin/env python3
"""
Boost quiet Alice voice clips (target -16.5 dB mean) and any other soft clips
below -20.0 dB mean (target -17.5 dB mean) using local FFmpeg with a -1.0 dBFS
true-peak limiter. Updates build/voices_mastered/ and both installed game folders.
Never modifies raw originals in build/voices/.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FFMPEG = r"C:\Program Files\Jellyfin\Server\ffmpeg.exe"
VP_ROOT = Path(r"C:\Users\angel\.gemini\antigravity\scratch\shadow-hearts-voice-pack")
SCRIPT_JSON = VP_ROOT / "scripts" / "full_game.json"
MASTERED_ROOT = VP_ROOT / "build" / "voices_mastered"
INSTALL_ROOTS = [
    Path(r"F:\Games\Shadow Hearts\games\sh1\mods\voices"),
    Path(r"C:\Recomp Library\shadow-hearts-nocturne\games\sh1\mods\voices"),
]

MEAN_RE = re.compile(r"mean_volume:\s*([-\d.]+)")
MAX_RE = re.compile(r"max_volume:\s*([-\d.]+)")


def measure_vol(p: Path) -> tuple[float | None, float | None]:
    r = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(p), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace",
    ).stderr
    m1 = MEAN_RE.search(r)
    m2 = MAX_RE.search(r)
    return (float(m1.group(1)) if m1 else None, float(m2.group(1)) if m2 else None)


def process_one(item: tuple[str, bool]) -> tuple[str, float, float]:
    rel, is_alice = item
    src = MASTERED_ROOT / rel
    if not src.is_file():
        return ("missing", 0.0, 0.0)
    mean_db, _max_db = measure_vol(src)
    if mean_db is None:
        return ("skip", 0.0, 0.0)

    if is_alice:
        target = -16.5
        if mean_db >= -17.0:
            return ("ok", mean_db, 0.0)
    else:
        target = -17.5
        if mean_db >= -20.0:
            return ("ok", mean_db, 0.0)

    gain_db = max(0.5, min(10.0, target - mean_db))
    tmp = src.with_suffix(".boost.tmp.mp3")
    af = f"volume={gain_db:.2f}dB,alimiter=limit=0.891:attack=3:release=40"
    res = subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-af", af, "-c:a", "libmp3lame", "-q:a", "2", str(tmp)],
        capture_output=True, text=True, errors="replace",
    )
    if res.returncode != 0 or not tmp.is_file() or tmp.stat().st_size < 512:
        tmp.unlink(missing_ok=True)
        return ("error", mean_db, 0.0)

    tmp.replace(src)
    for root in INSTALL_ROOTS:
        dst = root / rel
        if dst.parent.is_dir():
            shutil.copy2(src, dst)
    return ("boosted", mean_db, gain_db)


def main() -> int:
    t0 = time.perf_counter()
    raw = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    lines = raw if isinstance(raw, list) else raw.get("lines", raw.get("entries", []))

    # Deduplicate by rel_mp3
    by_rel: dict[str, bool] = {}
    for ln in lines:
        if ln.get("skip"):
            continue
        rel = ln.get("rel_mp3") or ""
        if not rel:
            continue
        is_alice = (ln.get("cast_id") == "alice")
        by_rel[rel] = by_rel.get(rel, False) or is_alice

    items = sorted(by_rel.items())
    print(f"[boost] Scanning {len(items):,} unique clips ({sum(1 for _, a in items if a)} Alice)...", flush=True)

    boosted = 0
    alice_boosted = 0
    ok = 0
    err = 0
    gains: list[float] = []

    workers = max(4, min(12, os.cpu_count() or 6))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for (_, is_alice), (status, _m, g) in zip(items, pool.map(process_one, items)):
            if status == "boosted":
                boosted += 1
                gains.append(g)
                if is_alice:
                    alice_boosted += 1
            elif status == "ok":
                ok += 1
            elif status == "error":
                err += 1

    avg_g = (sum(gains) / len(gains)) if gains else 0.0
    print(
        f"[boost] Done in {time.perf_counter() - t0:.1f}s: boosted={boosted} (Alice={alice_boosted}), "
        f"already_ok={ok}, errors={err}, avg_gain=+{avg_g:.2f} dB",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
