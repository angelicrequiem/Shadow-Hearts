"""Backup non-dialogue ui_2d (100% x4plus-anime), run realesrgan-x4plus on them, and save 60/40 blend."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

NOCTURNE_DIR = Path(r"C:\Recomp Library\shadow-hearts-nocturne")
DUMPS_UI = NOCTURNE_DIR / "games" / "sh1" / "dumps" / "textures" / "ui_2d"
PACK_UI = NOCTURNE_DIR / "games" / "sh1" / "texture_packs" / "SH1_HD_Pack" / "ui_2d"
BACKUP_UI = NOCTURNE_DIR / "games" / "sh1" / "texture_packs" / "SH1_HD_Pack_ui2d_anime_backup"
REALESRGAN_EXE = NOCTURNE_DIR / "tools" / "realesrgan" / "realesrgan-ncnn-vulkan.exe"
MODELS_DIR = NOCTURNE_DIR / "tools" / "realesrgan" / "models"

SIZE_RE = re.compile(r"_(\d+)x(\d+)\.png$")


def parse_dims(name: str) -> tuple[int, int]:
    m = SIZE_RE.search(name)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def blend_one(anime_p: Path, x4p_p: Path, dst_p: Path) -> bool:
    if not anime_p.is_file() or not x4p_p.is_file():
        return False
    im_a = Image.open(anime_p).convert("RGBA")
    im_x = Image.open(x4p_p).convert("RGBA")
    if im_x.size != im_a.size:
        im_x = im_x.resize(im_a.size, Image.Resampling.LANCZOS)
    # 60% realesrgan-x4plus + 40% realesrgan-x4plus-anime
    out = Image.blend(im_a, im_x, 0.60)
    tmp = dst_p.with_suffix(".tmp.png")
    out.save(tmp, format="PNG", optimize=True)
    tmp.replace(dst_p)
    return True


def main() -> int:
    BACKUP_UI.mkdir(parents=True, exist_ok=True)
    # Collect all non-256x64 ui_2d files currently in SH1_HD_Pack that have matching dump sources
    targets: list[str] = []
    for p in sorted(PACK_UI.glob("*.png")):
        w, h = parse_dims(p.name)
        if (w, h) == (256, 64):
            continue  # Keep 100% x4plus-anime on pure dialogue-box text
        if (DUMPS_UI / p.name).is_file():
            targets.append(p.name)
            # Backup original 100% anime version if not already backed up
            bak_p = BACKUP_UI / p.name
            if not bak_p.is_file():
                shutil.copy2(p, bak_p)

    print(f"[blend] Backed up {len(targets)} non-dialogue ui_2d textures -> {BACKUP_UI}", flush=True)

    with tempfile.TemporaryDirectory(prefix="sh1_ui_x4plus_") as tmp_str:
        tmp_root = Path(tmp_str)
        chunk_size = 150
        blended_total = 0
        for start in range(0, len(targets), chunk_size):
            batch = targets[start : start + chunk_size]
            in_dir = tmp_root / "in"
            out_dir = tmp_root / "out"
            shutil.rmtree(in_dir, ignore_errors=True)
            shutil.rmtree(out_dir, ignore_errors=True)
            in_dir.mkdir(parents=True, exist_ok=True)
            out_dir.mkdir(parents=True, exist_ok=True)

            for nm in batch:
                shutil.copy2(DUMPS_UI / nm, in_dir / nm)

            proc = subprocess.run(
                [
                    str(REALESRGAN_EXE),
                    "-i", str(in_dir),
                    "-o", str(out_dir),
                    "-n", "realesrgan-x4plus",
                    "-s", "4",
                    "-m", str(MODELS_DIR),
                    "-j", "2:2:2",
                    "-f", "png",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            with ThreadPoolExecutor(max_workers=8) as pool:
                futs = [
                    pool.submit(blend_one, BACKUP_UI / nm, out_dir / nm, PACK_UI / nm)
                    for nm in batch
                ]
                ok = sum(1 for f in futs if f.result())
            blended_total += ok
            print(
                f"  [blend] batch {start // chunk_size + 1}/{(len(targets) + chunk_size - 1) // chunk_size}: "
                f"{ok}/{len(batch)} blended (total={blended_total}/{len(targets)}, esrgan_rc={proc.returncode})",
                flush=True,
            )

    print(f"[blend] Done! Blended {blended_total} ui_2d textures (60% x4plus / 40% anime). Backup preserved at {BACKUP_UI}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
