#!/usr/bin/env python3
"""Outline-EDT normal map baker for pixel-art sprites (pure Python + Pillow).

Matches verified formula:
  1. Pad binary alpha mask with 1 transparent pixel on all 4 sides (so sprites touching
     the canvas border never lose their edge bevel!).
  2. Exact Felzenszwalb-Huttenlocher 2D EDT -> rounded bevel height
     h = top * sqrt(1 - (1 - clamp(d / bevel, 0, 1))^2) + detail * (lum - mean_lum)
  3. Zero height outside sprite -> Gaussian blur (sigma=0.7) -> central-difference normal
     n = normalize(-gx, gy, 1) -> encode to RGB8 (flat = 128, 128, 255).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Optional, Sequence

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import edt_2d, gaussian_blur_2d, luminance  # noqa: E402


def bake_outline_normal_map(
    src_path: Path,
    out_path: Path,
    bevel: float = 5.0,
    top: float = 12.0,
    detail: float = 1.5,
    blur_sigma: float = 0.7,
) -> dict:
    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    px = list(im.getdata())

    # 1px transparent padding on all 4 sides so edge-touching pixels still get a clean bevel
    pw, ph = w + 2, h + 2
    padded = [0] * (pw * ph)
    inside_lums = []
    for y in range(h):
        off = y * w
        poff = (y + 1) * pw + 1
        for x in range(w):
            r, g, b, a = px[off + x]
            if a >= 128:
                padded[poff + x] = 1
                inside_lums.append(luminance((r, g, b)) / 255.0)

    mean_lum = (sum(inside_lums) / len(inside_lums)) if inside_lums else 0.5
    dist_pad, _ = edt_2d(padded, pw, ph)

    # Unpad & build height field
    height = [0.0] * (w * h)
    for y in range(h):
        off = y * w
        poff = (y + 1) * pw + 1
        for x in range(w):
            if not padded[poff + x]:
                continue
            d = dist_pad[poff + x]
            r = min(1.0, max(0.0, d / max(0.1, bevel)))
            bevel_h = top * math.sqrt(max(0.0, 1.0 - (1.0 - r) ** 2))
            p = px[off + x]
            lum = luminance((p[0], p[1], p[2])) / 255.0
            height[off + x] = max(0.0, bevel_h + detail * (lum - mean_lum))

    smooth_h = gaussian_blur_2d(height, w, h, sigma=blur_sigma)

    out = Image.new("RGB", (w, h), (128, 128, 255))
    out_px = []
    for y in range(h):
        for x in range(w):
            if not padded[(y + 1) * pw + (x + 1)]:
                out_px.append((128, 128, 255))
                continue
            xl = max(0, x - 1)
            xr = min(w - 1, x + 1)
            yt = max(0, y - 1)
            yb = min(h - 1, y + 1)
            gx = (smooth_h[y * w + xr] - smooth_h[y * w + xl]) * (0.5 if xr > xl else 1.0)
            gy = (smooth_h[yb * w + x] - smooth_h[yt * w + x]) * (0.5 if yb > yt else 1.0)
            nx, ny, nz = -gx, gy, 1.0
            inv_len = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz)
            nx *= inv_len
            ny *= inv_len
            nz *= inv_len
            out_px.append(
                (
                    max(0, min(255, int(round((nx * 0.5 + 0.5) * 255.0)))),
                    max(0, min(255, int(round((ny * 0.5 + 0.5) * 255.0)))),
                    max(0, min(255, int(round((nz * 0.5 + 0.5) * 255.0)))),
                )
            )

    out.putdata(out_px)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path, format="PNG")
    return {
        "status": "OK",
        "size": [w, h],
        "bevel": bevel,
        "top": top,
        "detail": detail,
        "blur_sigma": blur_sigma,
        "output": str(out_path),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Outline-EDT normal map baker")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--bevel", type=float, default=5.0)
    parser.add_argument("--top", type=float, default=12.0)
    parser.add_argument("--detail", type=float, default=1.5)
    parser.add_argument("--blur", type=float, default=0.7)
    args = parser.parse_args(argv)

    res = bake_outline_normal_map(args.input, args.out, args.bevel, args.top, args.detail, args.blur)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
