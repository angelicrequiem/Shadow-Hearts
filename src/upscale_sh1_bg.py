#!/usr/bin/env python3
"""
Shadow Hearts (2001, SLUS-20347) — Seam-Free Field Background AI Upscaler

Extracts complete, un-sliced pre-rendered field backgrounds directly from
`games/sh1/disc_files/layer0/MPS.PKB` (MFID -> MBID raw PS2 RGBA32 16x8 tiles +
MSID/MLID layer placement tables), composites ALL layers into a single complete
aspect-corrected room painting (zero black borders between base & overlay layers!),
upscales it on your GPU via `realesrgan-ncnn-vulkan.exe`, and slices it back into
Nocturne-compatible `<hash_tex_bytes>_0000000000000000_16x16.png` overrides.

Occluded tiles (e.g., behind a foreground pillar) are placed in minimal extra
pass(es) backed by the full room RGB so they also upscale with zero halos.

Each replacement PNG is `(16*scale) x (16*scale)`:
  - Top half `(16*scale) x (8*scale)` = seamlessly upscaled 16x8 tile
  - Bottom half = edge-clamped copy of last row (prevents bilinear bleed)
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFilter

NOCTURNE_ROOT = Path(r"C:\Recomp Library\shadow-hearts-nocturne")
DISC_LAYER0 = NOCTURNE_ROOT / "games" / "sh1" / "disc_files" / "layer0"
MPS_PATH = DISC_LAYER0 / "MPS.PKB"
DUMPS_UI2D = NOCTURNE_ROOT / "games" / "sh1" / "dumps" / "textures" / "ui_2d"
DEFAULT_OUT = NOCTURNE_ROOT / "games" / "sh1" / "texture_packs" / "SH1_HD_BG"
ESRGAN_EXE = NOCTURNE_ROOT / "tools" / "realesrgan" / "realesrgan-ncnn-vulkan.exe"
ESRGAN_MODELS = NOCTURNE_ROOT / "tools" / "realesrgan" / "models"

sys.path.insert(0, str(NOCTURNE_ROOT / "scripts"))
import sh1_extract_pkb as sh1_pkb  # noqa: E402


def hash_tex_bytes(b: bytes) -> int:
    """Exact mirror of runtime/src/gs/gpu/tex_pack.cpp::hash_tex_bytes()."""
    n = len(b)
    if n == 0:
        return 0
    M = 0xFFFFFFFFFFFFFFFF
    h = (n * 0x9E3779B97F4A7C15) & M
    step = max(8, (n // 256) & ~7)
    i = 0
    while i + 8 <= n:
        v = struct.unpack_from("<Q", b, i)[0]
        h = (h ^ ((v + 0x9E3779B97F4A7C15 + ((h << 6) & M) + (h >> 2)) & M)) & M
        h = (h * 0xBF58476D1CE4E5B9) & M
        i += step
    tail = min(n, 8)
    v = int.from_bytes(b[n - tail:], "little")
    h = (h ^ ((v + 0x9E3779B97F4A7C15 + ((h << 6) & M) + (h >> 2)) & M)) & M
    h = (h * 0xBF58476D1CE4E5B9) & M
    return h if h else 2


def ps2_tile_to_image(raw512: bytes, tw: int = 16, th: int = 8) -> Tuple[Image.Image, bool, bool]:
    """Convert raw PS2 RGBA32 bytes (alpha 0..128) to PIL RGBA image (alpha 0..255)."""
    buf = bytearray(raw512)
    any_vis = False
    all_opaque = True
    for i in range(3, len(buf), 4):
        v = buf[i]
        a = 255 if v >= 128 else min(255, v * 2)
        buf[i] = a
        if a > 0:
            any_vis = True
        if a < 255:
            all_opaque = False
    return Image.frombytes("RGBA", (tw, th), bytes(buf)), any_vis, all_opaque


def parse_mps_entry(blob: bytes) -> Optional[dict]:
    if len(blob) < 0x54 or blob[:4] != b"MFID" or blob[0x40:0x44] != b"MBID":
        return None
    hdr = struct.unpack_from("<16I", blob, 0)
    wt, ht, tw_th, w, h, hdr_sz, n_tiles = struct.unpack_from("<7H", blob, 0x44)
    tw, th = tw_th & 0xFF, tw_th >> 8
    if tw != 16 or th != 8 or wt == 0 or ht == 0 or n_tiles == 0:
        return None
    tile_base = 0x40 + hdr_sz
    tile_bytes = tw * th * 4

    msid_off = hdr[3]
    layers: List[Tuple[int, List[Tuple[int, int, int, float]]]] = []
    if 0x40 < msid_off < len(blob) and blob[msid_off:msid_off + 4] == b"MSID":
        end_candidates = [x for x in hdr[1:] if msid_off < x <= len(blob)]
        end_msid = min(end_candidates) if end_candidates else len(blob)
        msid = blob[msid_off:end_msid]
        n_layers = struct.unpack_from("<I", msid, 4)[0]
        pos = 16
        for _ in range(n_layers):
            if pos + 16 > len(msid) or msid[pos:pos + 4] != b"MLID":
                break
            cnt, flags, blk_len = struct.unpack_from("<HHI", msid, pos + 4)
            if blk_len < 16 or pos + blk_len > len(msid):
                break
            recs: List[Tuple[int, int, int, float]] = []
            for r in range(cnt):
                ti, tx, ty, z = struct.unpack_from("<HBBf", msid, pos + 16 + r * 8)
                if ti < n_tiles and tx < wt and ty < ht:
                    recs.append((ti, tx, ty, z))
            layers.append((flags, recs))
            pos += blk_len

    return {
        "wt": wt,
        "ht": ht,
        "tw": tw,
        "th": th,
        "n_tiles": n_tiles,
        "tile_base": tile_base,
        "tile_bytes": tile_bytes,
        "layers": layers,
    }


def run_esrgan_dir(in_dir: Path, out_dir: Path, model: str, gpu_id: str) -> None:
    cmd = [
        str(ESRGAN_EXE),
        "-i", str(in_dir),
        "-o", str(out_dir),
        "-n", model,
        "-s", "4",
        "-m", str(ESRGAN_MODELS),
        "-f", "png",
        "-j", "2:2:2",
    ]
    if gpu_id != "auto":
        cmd.extend(["-g", gpu_id])
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
    if res.returncode != 0:
        raise RuntimeError(f"realesrgan-ncnn-vulkan failed (rc={res.returncode}): {res.stderr.strip()}")


def pack_tile_png(up_tile: Image.Image, scale: int, out_path: Path) -> None:
    """Save `(16*scale)x(8*scale)` tile into `(16*scale)x(16*scale)` PNG with clamped bottom edge."""
    w = 16 * scale
    h_half = 8 * scale
    h_full = 16 * scale
    canvas = Image.new("RGBA", (w, h_full), (0, 0, 0, 0))
    canvas.paste(up_tile, (0, 0))
    last_row = up_tile.crop((0, h_half - 1, w, h_half)).resize((w, h_full - h_half), Image.NEAREST)
    canvas.paste(last_row, (0, h_half))
    canvas.save(out_path, optimize=False, compress_level=1)


def process_map(
    mps_idx: int,
    blob: bytes,
    out_ui2d: Path,
    scale: int,
    model: str,
    gpu_id: str,
    existing_hashes: set[int],
    work_dir: Path,
    preview_dir: Optional[Path] = None,
    only_hashes: Optional[set[int]] = None,
) -> Tuple[int, int, int]:
    """Returns (written_tiles, skipped_tiles, num_passes)."""
    info = parse_mps_entry(blob)
    if not info:
        return (0, 0, 0)
    wt, ht, tw, th = info["wt"], info["ht"], info["tw"], info["th"]
    tbase, tbytes = info["tile_base"], info["tile_bytes"]
    layers = info["layers"]
    if not layers:
        return (0, 0, 0)

    canvas_w, canvas_h = wt * tw, ht * th
    tile_meta: Dict[int, Tuple[int, Image.Image, bool, bool]] = {}

    def load_tile(ti: int) -> Tuple[int, Image.Image, bool, bool]:
        if ti in tile_meta:
            return tile_meta[ti]
        raw = blob[tbase + ti * tbytes : tbase + (ti + 1) * tbytes]
        thash = hash_tex_bytes(raw)
        tim, any_vis, all_opq = ps2_tile_to_image(raw, tw, th)
        tile_meta[ti] = (thash, tim, any_vis, all_opq)
        return tile_meta[ti]

    # Flatten all MLID placements in painter's order (base flags==0 first, then overlay flags!=0 sorted back-to-front by -z)
    flat: List[Tuple[int, float, int, int, int, int]] = []
    for li, (flags, recs) in enumerate(layers):
        for ti, tx, ty, z in recs:
            flat.append((flags, z, li, ti, tx, ty))
    flat.sort(key=lambda x: (x[0], -x[1], x[2]))

    # 1. Build the single complete composite RGBA canvas (zero black borders between layers!)
    comp_rgba = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    cell_stack: Dict[Tuple[int, int], List[int]] = {}  # (tx, ty) -> list of tile indices bottom-to-top
    needed_ti: Dict[int, Tuple[int, int, int]] = {}  # ti -> (hash, best_tx, best_ty)

    for flags, _z, _li, ti, tx, ty in flat:
        thash, tim, any_vis, _all_opq = load_tile(ti)
        if not any_vis:
            continue
        if flags == 0:
            comp_rgba.paste(tim, (tx * tw, ty * th))
        else:
            comp_rgba.alpha_composite(tim, (tx * tw, ty * th))
        cell_stack.setdefault((tx, ty), []).append(ti)
        if only_hashes is not None and thash not in only_hashes:
            continue
        if thash in existing_hashes:
            continue
        # Remember the placement for this tile
        needed_ti[ti] = (thash, tx, ty)

    if not needed_ti and preview_dir is None:
        return (0, 0, 0)

    # Dilate edges softly for any remaining border transparency in full composite
    comp_rgb = comp_rgba.convert("RGB")
    comp_alpha = comp_rgba.getchannel("A")
    bg_blur = comp_rgb.filter(ImageFilter.GaussianBlur(radius=6))
    bg_blur.paste(comp_rgb, (0, 0), comp_alpha)
    comp_rgb_filled = bg_blur

    # 2. Assign every needed tile to a minimal upscale pass:
    #    - Pass 0 = full composite (handles every top-most / single-layer tile — typically 85-100% of all tiles!)
    #    - Pass 1+ = occluded tiles pasted onto full composite backing (zero halos!)
    pass_rgb: List[Image.Image] = [comp_rgb_filled]
    pass_tiles: List[Dict[int, Tuple[int, int, int]]] = [{}]  # pass_idx -> {ti: (tx, ty, thash)}
    pass_used: List[set[Tuple[int, int]]] = [set()]

    # Which tiles sit on top of their cell?
    top_tiles = {stack[-1] for stack in cell_stack.values() if stack}

    # First place all top-most tiles directly into Pass 0 (zero extra GPU work!)
    for ti, (thash, tx, ty) in needed_ti.items():
        if ti in top_tiles and (tx, ty) not in pass_used[0]:
            pass_tiles[0][ti] = (tx, ty, thash)
            pass_used[0].add((tx, ty))

    # Next place remaining (occluded) tiles into minimal extra passes backed by comp_rgb_filled
    for ti, (thash, tx, ty) in needed_ti.items():
        if ti in pass_tiles[0]:
            continue
        # Check if this tile was already assigned
        _, tim, _, _ = load_tile(ti)
        placed = False
        for pi in range(1, len(pass_rgb)):
            if (tx, ty) not in pass_used[pi]:
                pass_rgb[pi].paste(tim, (tx * tw, ty * th), tim.getchannel("A"))
                pass_tiles[pi][ti] = (tx, ty, thash)
                pass_used[pi].add((tx, ty))
                placed = True
                break
        if not placed:
            nc = comp_rgb_filled.copy()
            nc.paste(tim, (tx * tw, ty * th), tim.getchannel("A"))
            pass_rgb.append(nc)
            pass_tiles.append({ti: (tx, ty, thash)})
            pass_used.append({(tx, ty)})

    # 3. Upscale all passes in a single GPU batch (aspect-corrected doubled height!)
    in_dir = work_dir / f"in_{mps_idx:03d}"
    out_dir = work_dir / f"out_{mps_idx:03d}"
    shutil.rmtree(in_dir, ignore_errors=True)
    shutil.rmtree(out_dir, ignore_errors=True)
    in_dir.mkdir(parents=True)
    out_dir.mkdir(parents=True)

    disp_w, disp_h = canvas_w, canvas_h * 2
    for pi, prgb in enumerate(pass_rgb):
        prgb.resize((disp_w, disp_h), Image.BICUBIC).save(in_dir / f"P{pi:02d}.png")

    run_esrgan_dir(in_dir, out_dir, model=model, gpu_id=gpu_id)

    target_w = wt * 16 * scale
    target_h = ht * 8 * scale
    tile_w = 16 * scale
    tile_h = 8 * scale

    save_jobs: List[Tuple[Image.Image, Path]] = []
    skipped = 0

    for pi, ptiles in enumerate(pass_tiles):
        up_path = out_dir / f"P{pi:02d}.png"
        if not up_path.is_file():
            continue
        up_rgb = Image.open(up_path).convert("RGB")

        # Save full-room side-by-side preview of Pass 0 (complete composited room!)
        if preview_dir is not None and pi == 0:
            preview_dir.mkdir(parents=True, exist_ok=True)
            prev_w, prev_h = disp_w * scale, disp_h * scale
            orig_up = comp_rgb.resize((prev_w, prev_h), Image.NEAREST)
            new_up = up_rgb.resize((prev_w, prev_h), Image.LANCZOS)
            comp = Image.new("RGB", (prev_w, prev_h))
            half = prev_w // 2
            comp.paste(orig_up.crop((0, 0, half, prev_h)), (0, 0))
            comp.paste(new_up.crop((half, 0, prev_w, prev_h)), (half, 0))
            draw = ImageDraw.Draw(comp)
            draw.line([(half, 0), (half, prev_h)], fill=(255, 215, 0), width=4)
            draw.rectangle([(12, 12), (290, 44)], fill=(0, 0, 0))
            draw.text((20, 20), f"MPS[{mps_idx}] Original ({disp_w}x{disp_h})", fill=(255, 255, 255))
            draw.rectangle([(half + 12, 12), (half + 320, 44)], fill=(0, 0, 0))
            draw.text((half + 20, 20), f"Seamless {scale}x x4plus ({prev_w}x{prev_h})", fill=(255, 215, 0))
            comp.save(preview_dir / f"compare_mps_{mps_idx:03d}_{scale}x.png")

        if not ptiles:
            continue

        up_rgb_s = up_rgb.resize((target_w, target_h), Image.LANCZOS)

        for ti, (tx, ty, thash) in ptiles.items():
            if thash in existing_hashes:
                skipped += 1
                continue
            existing_hashes.add(thash)
            _, orig_tim, _, all_opq = load_tile(ti)
            x0, y0 = tx * tile_w, ty * tile_h
            tile_rgb = up_rgb_s.crop((x0, y0, x0 + tile_w, y0 + tile_h))
            tile_rgba = tile_rgb.convert("RGBA")
            if not all_opq:
                # Preserve exact cutout alpha mask (upscaled smoothly)
                tile_a = orig_tim.getchannel("A").resize((tile_w, tile_h), Image.BILINEAR)
                tile_rgba.putalpha(tile_a)
            dst = out_ui2d / f"{thash:016x}_0000000000000000_16x16.png"
            save_jobs.append((tile_rgba, dst))

    if save_jobs:
        with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 4)) as pool:
            list(pool.map(lambda job: pack_tile_png(job[0], scale, job[1]), save_jobs))

    shutil.rmtree(in_dir, ignore_errors=True)
    shutil.rmtree(out_dir, ignore_errors=True)
    return (len(save_jobs), skipped, len(pass_rgb))


def main() -> int:
    ap = argparse.ArgumentParser(description="SH1 Seam-Free MPS.PKB Background Upscaler")
    ap.add_argument("--maps", default="", help="Comma-separated MPS indices (e.g. 8,25,0)")
    ap.add_argument("--visited-only", action="store_true", help="Select maps matching dumped tiles in dumps/textures/ui_2d/")
    ap.add_argument("--full-rooms", action="store_true", help="With --visited-only, emit ALL tiles of each selected room (no sharp/blurry corners)")
    ap.add_argument("--min-hits", type=int, default=100, help="With --visited-only, process maps with >= N dumped tile hits")
    ap.add_argument("--all", action="store_true", help="Process all 450 MPS maps")
    ap.add_argument("--scale", type=int, default=2, choices=(2, 4))
    ap.add_argument("--model", default="realesrgan-x4plus")
    ap.add_argument("--output", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--gpu-id", default="auto")
    ap.add_argument("--preview-dir", type=Path, default=None)
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    out_ui2d = args.output / "ui_2d"
    out_ui2d.mkdir(parents=True, exist_ok=True)
    done_file = args.output / ".done_maps.json"
    done_maps: set[int] = set()
    if done_file.is_file() and not args.overwrite:
        try:
            done_maps = set(json.loads(done_file.read_text(encoding="utf-8")))
        except Exception:
            done_maps = set()

    existing_hashes: set[int] = set()
    if not args.overwrite:
        for p in out_ui2d.glob("*_16x16.png"):
            try:
                existing_hashes.add(int(p.name.split("_")[0], 16))
            except ValueError:
                pass

    pk = sh1_pkb.parse_sh1_pkfinfo(DISC_LAYER0)["MPS.PKB"]
    only_hashes: Optional[set[int]] = None
    target_indices: List[int] = []

    if args.maps:
        target_indices = [int(x.strip()) for x in args.maps.split(",") if x.strip()]
    elif args.visited_only:
        only_hashes = {int(p.name.split("_")[0], 16) for p in DUMPS_UI2D.glob("*_16x16.png")}
        print(f"[sh1-bg] Matching {len(only_hashes):,} dumped tiles against {len(pk)} MPS maps...", flush=True)
        hits_list: List[Tuple[int, int]] = []
        with open(MPS_PATH, "rb") as f:
            for i, (off, sz) in enumerate(pk):
                f.seek(off)
                b = f.read(sz)
                info = parse_mps_entry(b)
                if not info:
                    continue
                tbase, tbytes, n_tiles = info["tile_base"], info["tile_bytes"], info["n_tiles"]
                hits = 0
                for ti in range(n_tiles):
                    raw = b[tbase + ti * tbytes : tbase + (ti + 1) * tbytes]
                    if len(raw) == tbytes and hash_tex_bytes(raw) in only_hashes:
                        hits += 1
                if hits >= args.min_hits:
                    hits_list.append((hits, i))
        hits_list.sort(reverse=True)
        target_indices = [i for _h, i in hits_list]
        print(f"[sh1-bg] Selected {len(target_indices)} visited map(s) with >= {args.min_hits} dumped hits.", flush=True)
        if args.full_rooms:
            only_hashes = None
    elif args.all:
        target_indices = list(range(len(pk)))
    else:
        print("Specify --maps, --visited-only, or --all")
        return 1

    todo = [i for i in target_indices if args.overwrite or i not in done_maps]
    print(
        f"[sh1-bg] Processing {len(todo)}/{len(target_indices)} map(s) at {args.scale}x "
        f"(model={args.model}, already_indexed={len(existing_hashes):,}) -> {out_ui2d}",
        flush=True,
    )
    if not todo:
        return 0

    t0 = time.perf_counter()
    total_written = 0
    with tempfile.TemporaryDirectory(prefix="sh1_bg_ai_") as td:
        work_dir = Path(td)
        with open(MPS_PATH, "rb") as f:
            for k, mps_idx in enumerate(todo, start=1):
                off, sz = pk[mps_idx]
                f.seek(off)
                blob = f.read(sz)
                tm0 = time.perf_counter()
                w_cnt, s_cnt, n_pass = process_map(
                    mps_idx=mps_idx,
                    blob=blob,
                    out_ui2d=out_ui2d,
                    scale=args.scale,
                    model=args.model,
                    gpu_id=args.gpu_id,
                    existing_hashes=existing_hashes,
                    work_dir=work_dir,
                    preview_dir=args.preview_dir,
                    only_hashes=only_hashes,
                )
                total_written += w_cnt
                done_maps.add(mps_idx)
                done_file.write_text(json.dumps(sorted(done_maps)), encoding="utf-8")
                dt = time.perf_counter() - tm0
                print(
                    f"  [{k:3d}/{len(todo)}] MPS[{mps_idx:3d}]: +{w_cnt:4d} tiles ({n_pass} pass, "
                    f"skip={s_cnt:3d}, total_new={total_written:,}, {dt:.1f}s)",
                    flush=True,
                )

    dt_min = (time.perf_counter() - t0) / 60.0
    print(f"[sh1-bg] Done! Wrote {total_written:,} seamless {args.scale}x background tiles in {dt_min:.1f} min.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
