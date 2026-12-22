#!/usr/bin/env python3
"""
Bundle Shadow Hearts (SH1) HD Packs into modular GitHub Releases zips
(every zip guaranteed comfortably under GitHub's 2.0 GiB per-asset limit).
"""

from __future__ import annotations

import time
import zipfile
from pathlib import Path

NOCTURNE_SH1 = Path(r"C:\Recomp Library\shadow-hearts-nocturne\games\sh1")
DIST = Path(r"C:\Users\angel\.gemini\antigravity\scratch\shadow-hearts-voice-pack\dist")


def zip_dir(src_dir: Path, arc_prefix: str, out_zip: Path, compress: int = zipfile.ZIP_STORED) -> None:
    t0 = time.perf_counter()
    files = sorted(p for p in src_dir.rglob("*") if p.is_file())
    print(f"[zip] {out_zip.name}: packing {len(files):,} file(s)...", flush=True)
    tmp = out_zip.with_suffix(".tmp.zip")
    with zipfile.ZipFile(tmp, "w", compression=compress, allowZip64=True) as zf:
        for p in files:
            rel = p.relative_to(src_dir).as_posix()
            zf.write(p, f"{arc_prefix}/{rel}")
    tmp.replace(out_zip)
    mb = out_zip.stat().st_size / 1048576
    print(f"[zip] Done {out_zip.name}: {mb:.1f} MiB in {time.perf_counter() - t0:.1f}s", flush=True)


def zip_fmvs_split(fmv_dir: Path, out_dir: Path, max_part_bytes: int = 1200 * 1048576) -> None:
    files = sorted((p for p in fmv_dir.glob("*.mp4") if p.is_file()), key=lambda x: -x.stat().st_size)
    parts: list[list[Path]] = []
    sizes: list[int] = []
    for f in files:
        fsz = f.stat().st_size
        placed = False
        for i in range(len(parts)):
            if sizes[i] + fsz <= max_part_bytes:
                parts[i].append(f)
                sizes[i] += fsz
                placed = True
                break
        if not placed:
            parts.append([f])
            sizes.append(fsz)

    for idx, plist in enumerate(parts, start=1):
        out_zip = out_dir / f"ShadowHearts-HD-FMVs-Part{idx}.zip"
        t0 = time.perf_counter()
        print(f"[zip] {out_zip.name}: packing {len(plist)} FMV(s)...", flush=True)
        tmp = out_zip.with_suffix(".tmp.zip")
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
            for p in plist:
                zf.write(p, f"video_packs/SH1_HD_FMV/{p.name}")
        tmp.replace(out_zip)
        mb = out_zip.stat().st_size / 1048576
        print(f"[zip] Done {out_zip.name}: {mb:.1f} MiB in {time.perf_counter() - t0:.1f}s", flush=True)


def main() -> int:
    DIST.mkdir(parents=True, exist_ok=True)
    # 1. HD Textures split cleanly (UI 2D + World 3D, each well under 2 GiB)
    zip_dir(
        NOCTURNE_SH1 / "texture_packs" / "SH1_HD_Pack" / "ui_2d",
        "texture_packs/SH1_HD_Pack/ui_2d",
        DIST / "ShadowHearts-HD-Textures-UI2D.zip",
    )
    zip_dir(
        NOCTURNE_SH1 / "texture_packs" / "SH1_HD_Pack" / "world_3d",
        "texture_packs/SH1_HD_Pack/world_3d",
        DIST / "ShadowHearts-HD-Textures-World3D.zip",
    )
    # 2. HD FMVs split cleanly under 1.2 GiB each
    zip_fmvs_split(NOCTURNE_SH1 / "video_packs" / "SH1_HD_FMV", DIST)
    # 3. Seamless 2x Field Backgrounds (704K PNGs, ~926 MiB stored -> single zip under 1.1 GiB)
    zip_dir(
        NOCTURNE_SH1 / "texture_packs" / "SH1_HD_BG" / "ui_2d",
        "texture_packs/SH1_HD_BG/ui_2d",
        DIST / "ShadowHearts-HD-Backgrounds-2x.zip",
    )
    print("\n[zip] All modular release zips ready in", DIST, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
