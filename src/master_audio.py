"""Master all generated Shadow Hearts voice clips: trim excess silence + normalize loudness + true-peak limit.

Reads raw MP3s from `build/voices/`, writes mastered MP3s to `build/voices_mastered/`
(preserving raw TTS outputs untouched), and optionally installs to Nocturne.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import re
import shutil
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FFMPEG_CANDIDATES = [
    shutil.which("ffmpeg"),
    r"C:\Program Files\Jellyfin\Server\ffmpeg.exe",
    r"C:\Program Files\DVDStyler\bin\ffmpeg.exe",
]

MEAN_RE = re.compile(r"mean_volume:\s*([-\d.]+)\s*dB")
MAX_RE = re.compile(r"max_volume:\s*([-\d.]+)\s*dB")


def find_ffmpeg() -> str:
    for c in DEFAULT_FFMPEG_CANDIDATES:
        if c and Path(c).is_file():
            return c
    raise RuntimeError("ffmpeg not found. Install ffmpeg or pass --ffmpeg.")


def measure_levels(ffmpeg: str, src: Path) -> tuple[float, float]:
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostats", "-i", str(src), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    mm = MEAN_RE.search(proc.stderr)
    xm = MAX_RE.search(proc.stderr)
    mean_db = float(mm.group(1)) if mm else -19.5
    max_db = float(xm.group(1)) if xm else -1.5
    return mean_db, max_db


def compute_gain_db(mean_db: float, max_db: float, target_mean_db: float = -18.5) -> float:
    # Preserve ultra-quiet sighs/snores/whispers from over-amplifying noise floor
    if mean_db < -34.0:
        gain = 0.0
    else:
        gain = target_mean_db - mean_db
        gain = max(-6.0, min(8.0, gain))
    # Prevent excessive limiting (keep headroom <= -1.2 dB after limiter anyway)
    if max_db + gain > 4.0:
        gain = 4.0 - max_db
    return round(gain, 2)


def master_one(
    ffmpeg: str,
    src: Path,
    dst: Path,
    target_mean_db: float,
    bitrate: str,
    force: bool,
) -> tuple[str, float, float]:
    if not force and dst.is_file() and dst.stat().st_mtime >= src.stat().st_mtime and dst.stat().st_size > 256:
        return ("cached", 0.0, 0.0)

    mean_db, max_db = measure_levels(ffmpeg, src)
    gain_db = compute_gain_db(mean_db, max_db, target_mean_db=target_mean_db)

    af_chain = (
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.03,"
        "areverse,"
        "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.12,"
        "areverse,"
        f"volume={gain_db:.2f}dB,"
        "alimiter=limit=0.84:attack=5:release=50:level=false"
    )

    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(".tmp.mp3")
    proc = subprocess.run(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-af",
            af_chain,
            "-c:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            str(tmp),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0 or not tmp.is_file() or tmp.stat().st_size < 128:
        tmp.unlink(missing_ok=True)
        # Fallback: copy untouched if a degenerate ultra-short clip gets stripped empty
        shutil.copy2(src, dst)
        return ("fallback_copy", mean_db, gain_db)
    tmp.replace(dst)
    return ("ok", mean_db, gain_db)


def main() -> int:
    ap = argparse.ArgumentParser(description="Silence-trim and loudness-normalize SH1 voice pack MP3s.")
    ap.add_argument("--slice", default="full_game")
    ap.add_argument("--target-mean-db", type=float, default=-18.5)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--ffmpeg", default="")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--install", action="store_true")
    args = ap.parse_args()

    ffmpeg = args.ffmpeg or find_ffmpeg()
    pack_cfg = json.loads((PROJECT_ROOT / "config" / "pack.json").read_text(encoding="utf-8"))
    manifest = json.loads((PROJECT_ROOT / "scripts" / f"{args.slice}.json").read_text(encoding="utf-8"))
    bitrate = f"{int(pack_cfg['tts']['mp3_bitrate'])}k"
    src_root = PROJECT_ROOT / "build" / "voices"
    dst_root = PROJECT_ROOT / "build" / "voices_mastered"

    by_canon = {}
    for e in manifest["lines"]:
        if not e.get("skip") and e["canonical_id"] not in by_canon:
            by_canon[e["canonical_id"]] = e

    print(
        f"[master] Mastering {len(by_canon)} unique clips for '{args.slice}' "
        f"(target mean={args.target_mean_db} dB, limiter=-1.5 dBFS, bitrate={bitrate}, ffmpeg={ffmpeg})...",
        flush=True,
    )

    ok_n = 0
    cached_n = 0
    fb_n = 0
    gains = []
    items = [(src_root / e["rel_mp3"], dst_root / e["rel_mp3"]) for e in by_canon.values()]

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = [
            pool.submit(master_one, ffmpeg, src, dst, args.target_mean_db, bitrate, args.force)
            for src, dst in items
        ]
        for i, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            status, _mdb, gdb = fut.result()
            if status == "ok":
                ok_n += 1
                gains.append(gdb)
            elif status == "cached":
                cached_n += 1
            else:
                fb_n += 1
            if i % 1000 == 0 or i == len(items):
                print(f"  [master] {i}/{len(items)} (ok={ok_n}, cached={cached_n}, fallback={fb_n})", flush=True)

    if gains:
        gains.sort()
        print(
            f"[master] Gain applied: min={gains[0]:+.2f} dB, median={gains[len(gains)//2]:+.2f} dB, "
            f"max={gains[-1]:+.2f} dB",
            flush=True,
        )

    # Copy voice_index.tsv alongside mastered clips
    idx_src = src_root / "voice_index.tsv"
    if idx_src.is_file():
        dst_root.mkdir(parents=True, exist_ok=True)
        shutil.copy2(idx_src, dst_root / "voice_index.tsv")

    if args.install:
        inst_root = Path(pack_cfg["install_dir"])
        inst_root.mkdir(parents=True, exist_ok=True)
        copied = 0
        for e in by_canon.values():
            s = dst_root / e["rel_mp3"]
            d = inst_root / e["rel_mp3"]
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)
            copied += 1
        if (dst_root / "voice_index.tsv").is_file():
            shutil.copy2(dst_root / "voice_index.tsv", inst_root / "voice_index.tsv")
        print(f"[master] Installed {copied} mastered MP3s + voice_index.tsv -> {inst_root}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
