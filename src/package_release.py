"""Build a self-contained release / backup zip archive of the Shadow Hearts (2001) AI Voice Mod."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    pack_cfg = json.loads((PROJECT_ROOT / "config" / "pack.json").read_text(encoding="utf-8"))
    manifest = json.loads((PROJECT_ROOT / "scripts" / "full_game.json").read_text(encoding="utf-8"))

    # Prefer mastered clips if available, otherwise fall back to build/voices
    mastered_root = PROJECT_ROOT / "build" / "voices_mastered"
    voices_root = mastered_root if (mastered_root / "voice_index.tsv").is_file() else (PROJECT_ROOT / "build" / "voices")

    dist_dir = PROJECT_ROOT / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    out_zip = dist_dir / "Shadow-Hearts-SH1-AI-Voice-Mod-v1.1-CustomMainCast.zip"

    by_canon = {}
    for e in manifest["lines"]:
        if not e.get("skip") and e["canonical_id"] not in by_canon:
            by_canon[e["canonical_id"]] = e

    print(f"[package] Building {out_zip} from {voices_root} ({len(by_canon)} MP3s)...", flush=True)

    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_STORED) as zf:
        # Documentation & 1-click engine patcher
        for rel in (
            "README.md",
            "Install SH1 Voice Mod.cmd",
            "Reapply SH1 Voice Mod.cmd",
            "Launch SH1 With Voice Log.cmd",
            "engine_patch/sh1_voice.hpp",
            "engine_patch/sh1_voice.cpp",
            "engine_patch/sh1_voice_pr.patch",
            "src/reapply_engine_mod.py",
            "src/upscale_sh1_hd.py",
            "config/main_characters.json",
            "config/cast.json",
            "config/pack.json",
        ):
            p = PROJECT_ROOT / rel
            if p.is_file():
                zf.write(p, arcname=rel, compress_type=zipfile.ZIP_DEFLATED)

        # Mastered voice pack (MP3s are already compressed -> ZIP_STORED is fast & compact)
        idx_path = voices_root / "voice_index.tsv"
        if idx_path.is_file():
            zf.write(idx_path, arcname="mods/voices/voice_index.tsv", compress_type=zipfile.ZIP_DEFLATED)

        added = 0
        for e in by_canon.values():
            mp3 = voices_root / e["rel_mp3"]
            if mp3.is_file():
                zf.write(mp3, arcname=f"mods/voices/{e['rel_mp3']}")
                added += 1

    size_mb = out_zip.stat().st_size / (1024 * 1024)
    print(f"[package] Created {out_zip} ({added} MP3s, {size_mb:.1f} MB)", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
