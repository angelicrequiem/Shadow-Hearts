#!/usr/bin/env python3
"""
Extract Shadow Hearts (SLUS-20347) COMMON.PKB FONT_18.BIN (18x18) & FONT_24.BIN (24x24)
into full contact-sheet PNGs, upscale 4x locally via Real-ESRGAN (realesrgan-x4plus-anime),
and save the crisp HD font atlases to SH1_HD_Pack/fonts/.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image

NOCTURNE_ROOT = Path(r"C:\Recomp Library\shadow-hearts-nocturne")
DISC_LAYER0 = NOCTURNE_ROOT / "games" / "sh1" / "disc_files" / "layer0"
COMMON_PKB = DISC_LAYER0 / "COMMON.PKB"
ESRGAN_EXE = NOCTURNE_ROOT / "tools" / "realesrgan" / "realesrgan-ncnn-vulkan.exe"
ESRGAN_MODELS = NOCTURNE_ROOT / "tools" / "realesrgan" / "models"
OUT_FONTS = NOCTURNE_ROOT / "games" / "sh1" / "texture_packs" / "SH1_HD_Pack" / "fonts"
PREVIEW_DIR = Path(r"C:\Users\angel\.gemini\antigravity\scratch\shadow-hearts-voice-pack\build\hd_fonts")

sys.path.insert(0, str(NOCTURNE_ROOT / "scripts"))
import sh1_extract_pkb as sh1_pkb  # noqa: E402


def decode_font_sheet(blob: bytes, cols: int = 32) -> tuple[Image.Image, dict]:
    gw, gh = blob[0], blob[1]
    u16 = struct.unpack_from("<8H", blob, 0)
    # Header is 16 bytes; glyphs are 4bpp packed nibbles
    payload = blob[16:]
    # Check 4bpp glyph size: (gw * gh) // 2
    gbytes = (gw * gh + 1) // 2
    nglyphs = len(payload) // gbytes
    rows = (nglyphs + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * gw, rows * gh), (0, 0, 0, 0))
    px = sheet.load()
    for gi in range(nglyphs):
        gx0 = (gi % cols) * gw
        gy0 = (gi // cols) * gh
        gdata = payload[gi * gbytes : (gi + 1) * gbytes]
        for y in range(gh):
            for x in range(gw):
                bi = (y * gw + x) >> 1
                if bi >= len(gdata):
                    break
                b = gdata[bi]
                nib = (b >> 4) if ((y * gw + x) & 1) else (b & 0x0F)
                if nib > 0:
                    a = min(255, nib * 17)
                    px[gx0 + x, gy0 + y] = (255, 255, 255, a)
    meta = {"gw": gw, "gh": gh, "gbytes": gbytes, "nglyphs": nglyphs, "cols": cols, "rows": rows, "hdr_u16": u16}
    return sheet, meta


def main() -> int:
    OUT_FONTS.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    pk = sh1_pkb.parse_sh1_pkfinfo(DISC_LAYER0)["COMMON.PKB"]

    with tempfile.TemporaryDirectory(prefix="sh1_fonts_") as td:
        work = Path(td)
        in_dir = work / "in"
        out_dir = work / "out"
        in_dir.mkdir()
        out_dir.mkdir()

        with open(COMMON_PKB, "rb") as f:
            for idx, name in ((2, "FONT_18"), (3, "FONT_24")):
                off, sz = pk[idx]
                f.seek(off)
                blob = f.read(sz)
                sheet, meta = decode_font_sheet(blob, cols=32)
                print(f"[font] {name}: {meta['gw']}x{meta['gh']} px, {meta['nglyphs']} glyphs -> {sheet.size}, hdr={meta['hdr_u16']}")
                orig_path = PREVIEW_DIR / f"{name}_orig.png"
                sheet.save(orig_path)
                # Render white glyphs on black for clean Real-ESRGAN grayscale upscaling
                bg = Image.new("RGB", sheet.size, (0, 0, 0))
                bg.paste(sheet.convert("RGB"), (0, 0), sheet.getchannel("A"))
                bg.save(in_dir / f"{name}.png")

        cmd = [
            str(ESRGAN_EXE),
            "-i", str(in_dir),
            "-o", str(out_dir),
            "-n", "realesrgan-x4plus-anime",
            "-s", "4",
            "-m", str(ESRGAN_MODELS),
            "-f", "png",
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"Real-ESRGAN failed: {res.stderr.strip()}")

        for name in ("FONT_18", "FONT_24"):
            up_rgb = Image.open(out_dir / f"{name}.png").convert("L")
            # Re-pack as pure white RGB with upscaled luminance as alpha
            out_rgba = Image.new("RGBA", up_rgb.size, (255, 255, 255, 255))
            out_rgba.putalpha(up_rgb)
            dst_pack = OUT_FONTS / f"{name}_4x.png"
            dst_prev = PREVIEW_DIR / f"{name}_4x.png"
            out_rgba.save(dst_pack)
            out_rgba.save(dst_prev)
            print(f"[font] Saved {dst_pack} ({out_rgba.size})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
