#!/usr/bin/env python3
"""Sprite-sheet slicer & full-canvas external layer cropper.

Modes:
  - auto   : Slice packed RGBA sprite sheets by transparent connected components (with optional pad merge)
  - grid   : Slice uniform R x C sprite sheets and tight-crop each cell
  - layers : Tight-crop a list of full-canvas external PNG layers and emit exact `work/layers.json`
             preserving original canvas `crop_rect` [x, y, w, h] for Godot `Sprite2D.centered = false`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import bbox_of_alpha, connected_components, dilate_mask  # noqa: E402


def slice_auto(
    sheet_path: Path,
    out_dir: Path,
    prefix: str = "sprite",
    min_area: int = 16,
    merge_gap: int = 1,
) -> dict:
    im = Image.open(sheet_path).convert("RGBA")
    w, h = im.size
    alpha = [1 if a >= 128 else 0 for a in im.getchannel("A").getdata()]
    work = dilate_mask(alpha, w, h, radius=merge_gap) if merge_gap > 0 else alpha
    _, comps = connected_components(work, w, h, eight_connected=True)
    # Sort top-to-bottom bands then left-to-right
    comps = [c for c in comps if c["area"] >= min_area]
    comps.sort(key=lambda c: (c["bbox"][1] // 24, c["bbox"][0]))

    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for idx, comp in enumerate(comps):
        bx, by, bw, bh = comp["bbox"]
        crop = im.crop((bx, by, bx + bw, by + bh))
        tight = bbox_of_alpha(crop, alpha_thresh=128)
        if not tight:
            continue
        tx, ty, tw, th = tight
        final = crop.crop((tx, ty, tx + tw, ty + th))
        fname = f"{prefix}_{idx:02d}.png"
        fpath = out_dir / fname
        final.save(fpath, format="PNG")
        items.append(
            {
                "id": f"{prefix}_{idx:02d}",
                "file": str(fpath),
                "sheet_rect": [bx + tx, by + ty, tw, th],
                "size": [tw, th],
            }
        )
    return {"status": "OK", "mode": "auto", "count": len(items), "items": items}


def slice_grid(
    sheet_path: Path,
    out_dir: Path,
    cols: int,
    rows: int,
    prefix: str = "cell",
    tight_crop: bool = True,
) -> dict:
    im = Image.open(sheet_path).convert("RGBA")
    w, h = im.size
    cw = w // cols
    ch = h // rows
    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    idx = 0
    for r in range(rows):
        for c in range(cols):
            x0, y0 = c * cw, r * ch
            cell = im.crop((x0, y0, x0 + cw, y0 + ch))
            tight = bbox_of_alpha(cell, alpha_thresh=128)
            if not tight:
                continue
            if tight_crop:
                tx, ty, tw, th = tight
                cell = cell.crop((tx, ty, tx + tw, ty + th))
                rect = [x0 + tx, y0 + ty, tw, th]
            else:
                rect = [x0, y0, cw, ch]
            fname = f"{prefix}_{idx:02d}.png"
            fpath = out_dir / fname
            cell.save(fpath, format="PNG")
            items.append(
                {
                    "id": f"{prefix}_{idx:02d}",
                    "row": r,
                    "col": c,
                    "file": str(fpath),
                    "sheet_rect": rect,
                    "size": list(cell.size),
                }
            )
            idx += 1
    return {"status": "OK", "mode": "grid", "count": len(items), "items": items}


def crop_full_canvas_layers(
    layer_paths: Sequence[Path],
    out_dir: Path,
    manifest_out: Path,
    default_foot: Tuple[float, float] = (0.5, 0.95),
) -> dict:
    """Tight-crop full-canvas external PNG layers and emit exact work/layers.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    canvas_size: Optional[List[int]] = None
    entries = []
    for z_idx, lp in enumerate(layer_paths):
        im = Image.open(lp).convert("RGBA")
        if canvas_size is None:
            canvas_size = list(im.size)
        elif list(im.size) != canvas_size:
            raise ValueError(f"Layer {lp} size {list(im.size)} != canvas {canvas_size}")
        tight = bbox_of_alpha(im, alpha_thresh=1)
        if not tight:
            continue
        x, y, w, h = tight
        cropped = im.crop((x, y, x + w, y + h))
        out_file = out_dir / f"{lp.stem}.png"
        cropped.save(out_file, format="PNG")
        try:
            rel = str(out_file.resolve().relative_to(manifest_out.resolve().parent))
        except ValueError:
            rel = str(out_file)
        entries.append(
            {
                "id": lp.stem,
                "file": rel,
                "crop_rect": [x, y, w, h],
                "z_order": z_idx,
                "foot_anchor": [default_foot[0], default_foot[1]],
                "kind": "layer",
                "material_role": "structure_body",
            }
        )
    manifest = {
        "schema_version": "1.0",
        "canvas_size": canvas_size or [0, 0],
        "layers": entries,
    }
    manifest_out.parent.mkdir(parents=True, exist_ok=True)
    manifest_out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"status": "OK", "mode": "layers", "count": len(entries), "manifest": str(manifest_out)}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Sprite-sheet slicer & external layer cropper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_auto = sub.add_parser("auto", help="Slice by transparent connected components")
    p_auto.add_argument("--sheet", type=Path, required=True)
    p_auto.add_argument("--out-dir", type=Path, required=True)
    p_auto.add_argument("--prefix", type=str, default="sprite")
    p_auto.add_argument("--min-area", type=int, default=16)
    p_auto.add_argument("--merge-gap", type=int, default=1)

    p_grid = sub.add_parser("grid", help="Slice fixed cols x rows sheet")
    p_grid.add_argument("--sheet", type=Path, required=True)
    p_grid.add_argument("--out-dir", type=Path, required=True)
    p_grid.add_argument("--cols", type=int, required=True)
    p_grid.add_argument("--rows", type=int, required=True)
    p_grid.add_argument("--prefix", type=str, default="cell")
    p_grid.add_argument("--no-tight-crop", action="store_true")

    p_lay = sub.add_parser("layers", help="Tight-crop full-canvas external layers into layers.json")
    p_lay.add_argument("--input", type=Path, nargs="+", required=True)
    p_lay.add_argument("--out-dir", type=Path, required=True)
    p_lay.add_argument("--layers-json", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.cmd == "auto":
        res = slice_auto(args.sheet, args.out_dir, args.prefix, args.min_area, args.merge_gap)
    elif args.cmd == "grid":
        res = slice_grid(args.sheet, args.out_dir, args.cols, args.rows, args.prefix, not args.no_tight_crop)
    else:
        res = crop_full_canvas_layers(args.input, args.out_dir, args.layers_json)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
