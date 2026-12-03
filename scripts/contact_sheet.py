#!/usr/bin/env python3
"""4x nearest-neighbor visual review contact-sheet generator for Agent QA.

Modes:
  - pinhole : Renders each extracted sprite at Nx zoom over BOTH magenta (#ff00ff) AND cyan (#00ffff)
              checkerboards so internal pinholes, halos, or broken edges glow immediately!
  - clumps  : Renders tree_split.py tight-atlas pieces color-tinted alongside rest-frame reconstruction.
  - compare : Side-by-side comparison of image A vs image B + amplified 4x pixel-diff heatmap.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw


def _checker(w: int, h: int, c1: Tuple[int, int, int], c2: Tuple[int, int, int], cell: int = 8) -> Image.Image:
    im = Image.new("RGBA", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            c = c1 if ((x // cell + y // cell) % 2 == 0) else c2
            px[x, y] = (c[0], c[1], c[2], 255)
    return im


def make_pinhole_sheet(sprite_paths: Sequence[Path], out_path: Path, scale: int = 4) -> dict:
    """Render each sprite over BOTH magenta and cyan high-contrast checkerboards."""
    loaded = [(p.stem, Image.open(p).convert("RGBA")) for p in sprite_paths]
    pad = 12
    label_h = 20
    row_heights = [im.size[1] * scale + label_h + pad * 2 for _, im in loaded]
    max_w = max(im.size[0] * scale for _, im in loaded)
    sheet_w = max_w * 2 + pad * 3
    sheet_h = sum(row_heights) + pad

    sheet = Image.new("RGBA", (sheet_w, sheet_h), (24, 26, 32, 255))
    draw = ImageDraw.Draw(sheet)
    y_cursor = pad

    for name, im in loaded:
        sw, sh = im.size[0] * scale, im.size[1] * scale
        up = im.resize((sw, sh), Image.Resampling.NEAREST)
        draw.text((pad, y_cursor), f"{name} ({im.size[0]}x{im.size[1]} @ {scale}x)  [Magenta / Cyan Pinhole Check]", fill=(235, 240, 248, 255))
        y_img = y_cursor + label_h

        bg_mag = _checker(sw, sh, (255, 0, 255), (210, 0, 210), cell=max(4, scale * 2))
        bg_mag.alpha_composite(up)
        sheet.paste(bg_mag, (pad, y_img))

        bg_cyn = _checker(sw, sh, (0, 255, 255), (0, 200, 200), cell=max(4, scale * 2))
        bg_cyn.alpha_composite(up)
        sheet.paste(bg_cyn, (pad * 2 + max_w, y_img))

        y_cursor += sh + label_h + pad * 2

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG")
    return {"status": "OK", "mode": "pinhole", "sprites": len(loaded), "output": str(out_path)}


def make_clumps_sheet(atlas_png: Path, atlas_json: Path, out_path: Path, scale: int = 3) -> dict:
    atlas = Image.open(atlas_png).convert("RGBA")
    meta = json.loads(atlas_json.read_text(encoding="utf-8"))
    ow, oh = meta["original_size"]

    # Panel 1: rest-frame reconstruction; Panel 2: false-color clumps; Panel 3: packed tight atlas
    recon = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    tinted = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    palette = [
        (255, 90, 90), (90, 220, 120), (80, 170, 255), (255, 210, 70),
        (230, 110, 255), (70, 235, 220), (255, 145, 70), (170, 255, 90),
    ]
    for p in meta["pieces"]:
        ax, ay, aw, ah = p["atlas_rect"]
        rx, ry = p["rest_pos"]
        crop = atlas.crop((ax, ay, ax + aw, ay + ah))
        recon.alpha_composite(crop, (rx, ry))
        if p["name"] == "inside":
            continue
        col = (140, 95, 65) if p["name"] == "trunk" else palette[p["id"] % len(palette)]
        cpx = [
            (
                int(r * 0.35 + col[0] * 0.65),
                int(g * 0.35 + col[1] * 0.65),
                int(b * 0.35 + col[2] * 0.65),
                255,
            )
            if a >= 128
            else (0, 0, 0, 0)
            for r, g, b, a in crop.getdata()
        ]
        tim = Image.new("RGBA", (aw, ah))
        tim.putdata(cpx)
        tinted.alpha_composite(tim, (rx, ry))

    pad = 16
    hdr = 26
    p1 = recon.resize((ow * scale, oh * scale), Image.Resampling.NEAREST)
    p2 = tinted.resize((ow * scale, oh * scale), Image.Resampling.NEAREST)
    aw, ah = atlas.size
    a_scale = max(1, min(scale, int((oh * scale) / max(1, ah))))
    p3 = atlas.resize((aw * a_scale, ah * a_scale), Image.Resampling.NEAREST)

    W = p1.size[0] + p2.size[0] + p3.size[0] + pad * 4
    H = max(p1.size[1], p3.size[1]) + hdr + pad * 2
    canvas = Image.new("RGBA", (W, H), (22, 24, 30, 255))
    draw = ImageDraw.Draw(canvas)

    bg1 = _checker(p1.size[0], p1.size[1], (42, 46, 56), (34, 38, 46))
    bg1.alpha_composite(p1)
    canvas.paste(bg1, (pad, hdr + pad))
    draw.text((pad, 6), f"Rest Frame (parity={meta['rest_frame_parity']})", fill=(240, 240, 240, 255))

    x2 = pad * 2 + p1.size[0]
    bg2 = _checker(p2.size[0], p2.size[1], (42, 46, 56), (34, 38, 46))
    bg2.alpha_composite(p2)
    canvas.paste(bg2, (x2, hdr + pad))
    draw.text((x2, 6), f"Clumps ({meta['clump_count']} clumps)", fill=(240, 240, 240, 255))

    x3 = x2 + p2.size[0] + pad
    bg3 = _checker(p3.size[0], p3.size[1], (42, 46, 56), (34, 38, 46))
    bg3.alpha_composite(p3)
    canvas.paste(bg3, (x3, hdr + pad))
    draw.text((x3, 6), f"Tight Atlas {aw}x{ah} (-{meta['empty_area_saved_pct']}% air)", fill=(240, 240, 240, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {"status": "OK", "mode": "clumps", "output": str(out_path)}


def make_compare_sheet(img_a: Path, img_b: Path, out_path: Path, label_a: str = "A", label_b: str = "B") -> dict:
    a = Image.open(img_a).convert("RGBA")
    b = Image.open(img_b).convert("RGBA")
    if b.size != a.size:
        b = b.resize(a.size, Image.Resampling.NEAREST)
    w, h = a.size
    apx = list(a.getdata())
    bpx = list(b.getdata())
    diff_px = []
    changed = 0
    for p1, p2 in zip(apx, bpx):
        d = abs(p1[0] - p2[0]) + abs(p1[1] - p2[1]) + abs(p1[2] - p2[2]) + abs(p1[3] - p2[3])
        if d > 0:
            changed += 1
        amp = min(255, d * 4)
        diff_px.append((amp, min(255, amp // 2), 40 if amp == 0 else 255 - amp // 2, 255))
    diff_im = Image.new("RGBA", (w, h))
    diff_im.putdata(diff_px)

    pad = 10
    hdr = 22
    canvas = Image.new("RGBA", (w * 3 + pad * 4, h + hdr + pad * 2), (20, 22, 28, 255))
    draw = ImageDraw.Draw(canvas)
    canvas.paste(a, (pad, hdr + pad))
    canvas.paste(b, (w + pad * 2, hdr + pad))
    canvas.paste(diff_im, (w * 2 + pad * 3, hdr + pad))
    draw.text((pad, 4), label_a, fill=(240, 240, 240, 255))
    draw.text((w + pad * 2, 4), label_b, fill=(240, 240, 240, 255))
    pct = (1.0 - changed / max(1, w * h)) * 100.0
    draw.text((w * 2 + pad * 3, 4), f"Diff 4x (exact match={pct:.2f}%, diff_px={changed})", fill=(255, 210, 120, 255))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG")
    return {"status": "OK", "mode": "compare", "diff_pixels": changed, "exact_match_pct": round(pct, 4), "output": str(out_path)}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="4x pixel/pinhole/clump/compare contact sheet generator")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pin = sub.add_parser("pinhole", help="Magenta & Cyan 4x pinhole check sheet")
    p_pin.add_argument("--sprite", type=Path, nargs="+", required=True)
    p_pin.add_argument("--out", type=Path, required=True)
    p_pin.add_argument("--scale", type=int, default=4)

    p_cl = sub.add_parser("clumps", help="Tree clumps + tight atlas visual sheet")
    p_cl.add_argument("--atlas-png", type=Path, required=True)
    p_cl.add_argument("--atlas-json", type=Path, required=True)
    p_cl.add_argument("--out", type=Path, required=True)
    p_cl.add_argument("--scale", type=int, default=3)

    p_cmp = sub.add_parser("compare", help="Side-by-side image A vs B + 4x diff heatmap")
    p_cmp.add_argument("--a", type=Path, required=True)
    p_cmp.add_argument("--b", type=Path, required=True)
    p_cmp.add_argument("--out", type=Path, required=True)
    p_cmp.add_argument("--label-a", type=str, default="Master")
    p_cmp.add_argument("--label-b", type=str, default="Composite")

    args = parser.parse_args(argv)
    if args.cmd == "pinhole":
        res = make_pinhole_sheet(args.sprite, args.out, args.scale)
    elif args.cmd == "clumps":
        res = make_clumps_sheet(args.atlas_png, args.atlas_json, args.out, args.scale)
    else:
        res = make_compare_sheet(args.a, args.b, args.out, args.label_a, args.label_b)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
