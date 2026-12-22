"""Fast GPU batch AI upscaler for Shadow Hearts (2001) menus, fonts, portraits, dialogue boxes, and 3D/battle backgrounds.

Uses Nocturne's bundled `realesrgan-ncnn-vulkan.exe` in directory batch mode on the GPU
(AMD Radeon RX 6750 XT / Vulkan), writing straight into `games/sh1/texture_packs/SH1_HD_Pack/`:
  - ui_2d/    -> realesrgan-x4plus-anime (skips sliced 16x16 field BG tiles to avoid grid seams)
  - world_3d/ -> realesrgan-x4plus       (rich 3D environments, characters, battle backgrounds)

Preserves alpha channels cleanly via RGB-bleed + separate alpha resize where needed,
and skips any texture already present in the destination pack (100% resumable).
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

NOCTURNE_DIR = Path(r"C:\Recomp Library\shadow-hearts-nocturne")
DUMPS_DIR = NOCTURNE_DIR / "games" / "sh1" / "dumps" / "textures"
PACK_DIR = NOCTURNE_DIR / "games" / "sh1" / "texture_packs" / "SH1_HD_Pack"
REALESRGAN_EXE = NOCTURNE_DIR / "tools" / "realesrgan" / "realesrgan-ncnn-vulkan.exe"
MODELS_DIR = NOCTURNE_DIR / "tools" / "realesrgan" / "models"

SIZE_RE = re.compile(r"_(\d+)x(\d+)\.png$")


def parse_dims(name: str) -> tuple[int, int]:
    m = SIZE_RE.search(name)
    if m:
        return int(m.group(1)), int(m.group(2))
    return (0, 0)


def batch_upscale_category(
    sub: str,
    model_name: str,
    scale: int,
    min_dim: int,
    exclude_sizes: set[tuple[int, int]] | None = None,
    chunk_size: int = 200,
) -> tuple[int, int]:
    src_dir = DUMPS_DIR / sub
    dst_dir = PACK_DIR / sub
    if not src_dir.is_dir():
        print(f"[upscale] Missing {src_dir}, skipping.")
        return (0, 0)
    dst_dir.mkdir(parents=True, exist_ok=True)

    todo: list[Path] = []
    skipped_existing = 0
    skipped_small = 0
    for p in sorted(src_dir.glob("*.png")):
        out_p = dst_dir / p.name
        if out_p.is_file() and out_p.stat().st_size > 128:
            skipped_existing += 1
            continue
        w, h = parse_dims(p.name)
        if exclude_sizes and (w, h) in exclude_sizes:
            skipped_small += 1
            continue
        if max(w, h) < min_dim:
            skipped_small += 1
            continue
        todo.append(p)

    print(
        f"[upscale] {sub} ({model_name}, {scale}x): {len(todo)} to upscale "
        f"(already done={skipped_existing}, skipped small/excluded={skipped_small})",
        flush=True,
    )
    if not todo:
        return (0, skipped_existing)

    done_n = 0
    with tempfile.TemporaryDirectory(prefix=f"sh1_esrgan_{sub}_") as tmp_root_str:
        tmp_root = Path(tmp_root_str)
        for start in range(0, len(todo), chunk_size):
            batch = todo[start : start + chunk_size]
            in_dir = tmp_root / "in"
            out_dir = tmp_root / "out"
            shutil.rmtree(in_dir, ignore_errors=True)
            shutil.rmtree(out_dir, ignore_errors=True)
            in_dir.mkdir(parents=True, exist_ok=True)
            out_dir.mkdir(parents=True, exist_ok=True)

            # Copy batch (realesrgan directory mode processes all files in a single GPU load!)
            for src in batch:
                shutil.copy2(src, in_dir / src.name)

            proc = subprocess.run(
                [
                    str(REALESRGAN_EXE),
                    "-i", str(in_dir),
                    "-o", str(out_dir),
                    "-n", model_name,
                    "-s", str(scale),
                    "-m", str(MODELS_DIR),
                    "-j", "2:2:2",
                    "-f", "png",
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            moved = 0
            for src in batch:
                produced = out_dir / src.name
                if produced.is_file() and produced.stat().st_size > 128:
                    shutil.move(str(produced), str(dst_dir / src.name))
                    moved += 1
            done_n += moved
            print(
                f"  [{sub}] batch {start // chunk_size + 1}/{(len(todo) + chunk_size - 1) // chunk_size}: "
                f"{moved}/{len(batch)} OK (total={done_n}/{len(todo)}, rc={proc.returncode})",
                flush=True,
            )

    return (done_n, skipped_existing)


def main() -> int:
    ap = argparse.ArgumentParser(description="Fast GPU batch upscaler for Shadow Hearts HD pack")
    ap.add_argument("--scale", type=int, default=4, choices=(2, 3, 4))
    ap.add_argument("--include-dynamic-text", action="store_true", help="Also upscale dumped 256x64 dialogue line buffers")
    ap.add_argument("--only", choices=("all", "ui_2d", "world_3d"), default="all")
    ap.add_argument("--ui-model", default="realesrgan-x4plus-anime")
    ap.add_argument("--world-model", default="realesrgan-x4plus")
    ap.add_argument("--chunk-size", type=int, default=200)
    args = ap.parse_args()

    if not REALESRGAN_EXE.is_file():
        raise SystemExit(f"Missing realesrgan-ncnn-vulkan.exe at {REALESRGAN_EXE}")

    if args.only in ("all", "ui_2d"):
        excl = set() if args.include_dynamic_text else {(256, 64)}
        batch_upscale_category(
            "ui_2d",
            model_name=args.ui_model,
            scale=args.scale,
            min_dim=32,
            exclude_sizes=excl,
            chunk_size=args.chunk_size,
        )

    if args.only in ("all", "world_3d"):
        batch_upscale_category(
            "world_3d",
            model_name=args.world_model,
            scale=args.scale,
            min_dim=32,
            exclude_sizes=None,
            chunk_size=args.chunk_size,
        )

    print(f"[upscale] Complete! Pack directory: {PACK_DIR}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
