#!/usr/bin/env python3
"""
Shadow Hearts (2001, SH1) — Local Vulkan AI FMV Upscaler

Reads dumped SH1 `fmv_<16hex>.pss` (PS2 MPEG-2 PS, video-only) cutscenes directly
and writes `<16hex>.mp4` into `games/sh1/video_packs/SH1_HD_FMV/`.

Why standalone segmentation instead of calling `upscale_single_fmv()` directly?
  PS2 `.pss` streams can have missing PTS/DTS on individual packets, which causes
  Matroska (`.mkv`) muxing to fail with "Can't write packet with unknown timestamp".
  Remuxing segments to MPEG-TS (`.ts`) with `-fflags +genpts` or `-f mpeg` handles
  raw PS2 MPEG-2 losslessly with zero frame drift.

Runs 100% locally on your GPU (Vulkan `realesrgan-ncnn-vulkan.exe` + `ffmpeg.exe`).
Resumable: skips any `<16hex>.mp4` that already exists unless `--overwrite` is passed.
Leaves original `dumps/fmv/` and `MOVIE.PKB` untouched.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

NOCTURNE_ROOT = Path(r"C:\Recomp Library\shadow-hearts-nocturne")
DEFAULT_INPUT = NOCTURNE_ROOT / "games" / "sh1" / "dumps" / "fmv"
DEFAULT_OUTPUT = NOCTURNE_ROOT / "games" / "sh1" / "video_packs" / "SH1_HD_FMV"
DEFAULT_FFMPEG = Path(r"C:\Program Files\Jellyfin\Server\ffmpeg.exe")

sys.path.insert(0, str(NOCTURNE_ROOT / "scripts"))
import upscale_fmvs as ufmv  # noqa: E402

PSS_RE = re.compile(r"^fmv_([0-9a-fA-F]{16})\.pss$")


def discover_pss(input_dir: Path, name_filter: str = "") -> list[tuple[str, Path]]:
    items: list[tuple[str, Path]] = []
    flt = name_filter.lower().strip()
    if not input_dir.is_dir():
        return items
    for p in sorted(input_dir.iterdir(), key=lambda x: x.stat().st_size):
        if not p.is_file():
            continue
        m = PSS_RE.match(p.name)
        if not m:
            continue
        h = m.group(1).lower()
        if flt and flt not in p.name.lower():
            continue
        items.append((h, p))
    return items


def upscale_pss_fmv(
    src_path: Path,
    dst_path: Path,
    ffmpeg_exe: Path,
    esrgan_exe: Path,
    scale: int,
    model: str,
    chunk_sec: int,
    crf: int,
    gpu_id: str,
    vf_filter: str,
) -> None:
    info = ufmv.probe_video_info(ffmpeg_exe, src_path)
    src_w = int(info["width"])
    src_h = int(info["height"])
    fps_str = str(info["fps_str"])
    dur = float(info["duration"])
    dst_w = src_w * scale
    dst_h = src_h * scale
    ai_scale = 4 if model == "realesrgan-x4plus" else scale

    print(
        f"[sh1-fmv] {src_path.name} ({src_w}x{src_h} -> {dst_w}x{dst_h}, "
        f"{dur:.1f}s @ {fps_str} fps, model={model} x{ai_scale}->x{scale})",
        flush=True,
    )
    t0 = time.perf_counter()
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    models_dir = esrgan_exe.parent / "models"

    with tempfile.TemporaryDirectory(prefix="sh1_fmv_ai_") as td:
        work = Path(td)
        seg_dir = work / "segs"
        seg_dir.mkdir()

        # Segment losslessly to MPEG-TS (handles missing PS2 MPEG-2 timestamps cleanly)
        subprocess.run(
            [
                str(ffmpeg_exe), "-hide_banner", "-loglevel", "error", "-y",
                "-fflags", "+genpts",
                "-i", str(src_path),
                "-map", "0:v:0", "-c:v", "copy", "-an",
                "-f", "segment", "-segment_time", str(max(5, chunk_sec)),
                "-segment_format", "mpegts",
                "-reset_timestamps", "1",
                str(seg_dir / "seg_%04d.ts"),
            ],
            check=True,
        )
        segs = sorted(seg_dir.glob("seg_*.ts"))
        if not segs:
            raise RuntimeError(f"FFmpeg produced 0 segments for {src_path}")

        hd_segs: list[Path] = []
        total_frames = 0

        for si, seg in enumerate(segs, start=1):
            in_dir = work / "in_frames"
            out_dir = work / "out_frames"
            shutil.rmtree(in_dir, ignore_errors=True)
            shutil.rmtree(out_dir, ignore_errors=True)
            in_dir.mkdir()
            out_dir.mkdir()

            subprocess.run(
                [
                    str(ffmpeg_exe), "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(seg),
                    "-fps_mode", "passthrough",
                    str(in_dir / "f_%06d.png"),
                ],
                check=True,
            )
            n_frames = sum(1 for _ in in_dir.glob("*.png"))
            if n_frames == 0:
                continue

            esr_cmd = [
                str(esrgan_exe),
                "-i", str(in_dir),
                "-o", str(out_dir),
                "-n", model,
                "-s", str(ai_scale),
                "-m", str(models_dir),
                "-f", "png",
                "-j", "2:2:2",
            ]
            if gpu_id != "auto":
                esr_cmd.extend(["-g", gpu_id])
            t_seg = time.perf_counter()
            res = subprocess.run(esr_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
            if res.returncode != 0:
                raise RuntimeError(f"realesrgan-ncnn-vulkan failed (rc={res.returncode}): {res.stderr.strip()}")

            vf_parts: list[str] = []
            if ai_scale != scale:
                vf_parts.append(f"scale={dst_w}:{dst_h}:flags=lanczos")
            if vf_filter:
                vf_parts.append(vf_filter)
            vf_arg = ",".join(vf_parts) if vf_parts else "null"

            hd_seg = work / f"hd_{si:04d}.mp4"
            subprocess.run(
                [
                    str(ffmpeg_exe), "-hide_banner", "-loglevel", "error", "-y",
                    "-framerate", fps_str,
                    "-i", str(out_dir / "f_%06d.png"),
                    "-vf", vf_arg,
                    "-c:v", "libx264", "-crf", str(crf), "-preset", "fast",
                    "-pix_fmt", "yuv420p",
                    "-r", fps_str,
                    str(hd_seg),
                ],
                check=True,
            )
            hd_segs.append(hd_seg)
            total_frames += n_frames

            shutil.rmtree(in_dir, ignore_errors=True)
            shutil.rmtree(out_dir, ignore_errors=True)
            seg.unlink(missing_ok=True)

            seg_dt = time.perf_counter() - t_seg
            print(
                f"  [sh1-fmv] seg {si:2d}/{len(segs):2d}: {n_frames:4d} frames in {seg_dt:5.1f}s "
                f"({n_frames / max(0.05, seg_dt):4.1f} fps) | total={total_frames:,d}",
                flush=True,
            )

        if not hd_segs:
            raise RuntimeError(f"No upscaled segments produced for {src_path}")

        concat_list = work / "concat.txt"
        concat_list.write_text(
            "".join(f"file '{p.as_posix()}'\n" for p in hd_segs),
            encoding="utf-8",
        )
        tmp_out = dst_path.with_suffix(".tmp.mp4")
        subprocess.run(
            [
                str(ffmpeg_exe), "-hide_banner", "-loglevel", "error", "-y",
                "-f", "concat", "-safe", "0", "-i", str(concat_list),
                "-map", "0:v:0", "-c:v", "copy", "-an",
                "-aspect", "4:3",
                "-movflags", "+faststart",
                str(tmp_out),
            ],
            check=True,
        )
        tmp_out.replace(dst_path)

    dt = time.perf_counter() - t0
    sz_mb = dst_path.stat().st_size / 1048576
    print(
        f"[sh1-fmv] Completed {dst_path.name} ({sz_mb:.1f} MiB, {total_frames:,d} frames) in {dt:.1f}s "
        f"({total_frames / max(0.05, dt):.1f} fps overall)",
        flush=True,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="SH1 Local GPU FMV Upscaler (smallest-first, resumable)")
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    ap.add_argument("--scale", type=int, default=2, choices=(2, 3, 4))
    ap.add_argument(
        "--preset",
        default="balanced",
        choices=tuple(ufmv.FMV_PRESETS.keys()),
        help="balanced (realesr-animevideov3, fast) or crisp-film (realesrgan-x4plus, slower/sharper)",
    )
    ap.add_argument("--chunk-sec", type=int, default=30)
    ap.add_argument("--crf", type=int, default=0)
    ap.add_argument("--gpu-id", default="auto")
    ap.add_argument("--filter", default="", help="Substring filter (e.g. ef41e4f0)")
    ap.add_argument("--limit", type=int, default=0, help="Max FMVs to process (0 = all)")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    ffmpeg_exe = DEFAULT_FFMPEG if DEFAULT_FFMPEG.is_file() else ufmv.ensure_ffmpeg(auto_setup=False, root=NOCTURNE_ROOT)
    esrgan_exe = ufmv.ensure_realesrgan_exe(auto_setup=False, root=NOCTURNE_ROOT)
    args.output.mkdir(parents=True, exist_ok=True)

    found = discover_pss(args.input, args.filter)
    if not found:
        print(f"[sh1-fmv] No matching fmv_<16hex>.pss files in {args.input}")
        return 1

    already_done = 0
    pending: list[tuple[str, Path]] = []
    for h, src in found:
        dst = args.output / f"{h}.mp4"
        if not args.overwrite and dst.is_file() and dst.stat().st_size > 1024:
            already_done += 1
        else:
            pending.append((h, src))

    todo = pending[: args.limit] if args.limit > 0 else pending

    preset_cfg = ufmv.FMV_PRESETS[args.preset]
    model = str(preset_cfg["model"])
    crf = args.crf if args.crf > 0 else int(preset_cfg["crf"])
    vf = str(preset_cfg["vf"])

    print(
        f"[sh1-fmv] Found {len(found)} PSS FMV(s); {already_done} already done, {len(pending)} pending "
        f"(running {len(todo)} at {args.scale}x, preset={args.preset}, model={model}, crf={crf})",
        flush=True,
    )
    if not todo:
        print("[sh1-fmv] All requested FMVs are already upscaled.")
        return 0

    t0 = time.perf_counter()
    for idx, (h, src) in enumerate(todo, start=1):
        dst = args.output / f"{h}.mp4"
        print(f"\n=== [{idx}/{len(todo)}] {src.name} -> {dst.name} ({src.stat().st_size / 1048576:.1f} MiB) ===", flush=True)
        upscale_pss_fmv(
            src_path=src,
            dst_path=dst,
            ffmpeg_exe=ffmpeg_exe,
            esrgan_exe=esrgan_exe,
            scale=args.scale,
            model=model,
            chunk_sec=args.chunk_sec,
            crf=crf,
            gpu_id=args.gpu_id,
            vf_filter=vf,
        )

    dt_min = (time.perf_counter() - t0) / 60.0
    print(f"\n[sh1-fmv] Done: {len(todo)} FMV(s) in {dt_min:.1f} min -> {args.output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
