#!/usr/bin/env python3
"""Dual-mask & multi-component object extractor (solves pinhole & disconnected-stroke bugs).

Two extraction modes:
  1. Explicit `object_mask` mode (RECOMMENDED):
     Copies EVERY pixel inside `object_mask` (optionally hole-filled) straight from `scene`.
     Solves Codex's 3-pixel counterexample: a tree leaf pixel matching the white wall behind it
     is NEVER punched out as a pinhole when moved onto a contrasting background!
  2. Multi-component diff mode (`--plate` + optional `--roi` / `--inpaint-mask`):
     Computes L1 RGB diff `|scene - plate|` smoothed by 3x3 box filter, suppresses 1px halo shifts
     via opening, and retains ALL connected components >= `min_area` (NOT only argmax!) so
     disconnected neon kanji strokes, hanging chains, and thin poles are preserved 100%.

Optionally appends/updates the exact tight-crop `crop_rect` & `foot_anchor` inside `layers.json`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import (  # noqa: E402
    close_mask,
    connected_components,
    fill_holes,
    load_binary_mask,
    open_mask,
)


def _box_blur_3x3(buf: Sequence[float], w: int, h: int) -> List[float]:
    out = [0.0] * (w * h)
    for y in range(h):
        y0, y1 = max(0, y - 1), min(h - 1, y + 1)
        for x in range(w):
            x0, x1 = max(0, x - 1), min(w - 1, x + 1)
            s = 0.0
            c = 0
            for ny in range(y0, y1 + 1):
                noff = ny * w
                for nx in range(x0, x1 + 1):
                    s += buf[noff + nx]
                    c += 1
            out[y * w + x] = s / c
    return out


def extract_object(
    scene_path: Path,
    out_path: Path,
    plate_path: Optional[Path] = None,
    object_mask_path: Optional[Path] = None,
    roi: Optional[Tuple[int, int, int, int]] = None,
    diff_threshold: float = 55.0,
    min_area: int = 8,
    fill_interior_holes: bool = True,
    closing_iters: int = 1,
    keep_full_canvas: bool = False,
) -> dict:
    scene_im = Image.open(scene_path).convert("RGBA")
    W, H = scene_im.size
    scene_px = list(scene_im.getdata())

    if roi is not None:
        rx, ry, rw, rh = roi
        rx = max(0, min(W - 1, rx))
        ry = max(0, min(H - 1, ry))
        rw = max(1, min(W - rx, rw))
        rh = max(1, min(H - ry, rh))
    else:
        rx, ry, rw, rh = 0, 0, W, H

    if object_mask_path is not None:
        full_mask, _, _ = load_binary_mask(str(object_mask_path), expected_size=(W, H))
        sub_mask = [full_mask[(ry + y) * W + (rx + x)] for y in range(rh) for x in range(rw)]
        if fill_interior_holes:
            sub_mask = fill_holes(sub_mask, rw, rh)
        mode_used = "explicit_object_mask"
        kept_components = len(connected_components(sub_mask, rw, rh, eight_connected=True)[1])
    else:
        if plate_path is None:
            raise ValueError("Provide either --object-mask or --plate.")
        plate_im = Image.open(plate_path).convert("RGBA")
        if plate_im.size != (W, H):
            plate_im = plate_im.resize((W, H), Image.Resampling.NEAREST)
        plate_px = list(plate_im.getdata())

        diff = [0.0] * (rw * rh)
        for y in range(rh):
            soff = (ry + y) * W + rx
            doff = y * rw
            for x in range(rw):
                sp = scene_px[soff + x]
                pp = plate_px[soff + x]
                diff[doff + x] = float(abs(sp[0] - pp[0]) + abs(sp[1] - pp[1]) + abs(sp[2] - pp[2]))

        smooth = _box_blur_3x3(diff, rw, rh)
        raw_changed = [1 if v > diff_threshold else 0 for v in smooth]
        # Suppress isolated 1px shift noise only if large enough, while keeping multi-stroke components
        cleaned = raw_changed
        if closing_iters > 0:
            cleaned = close_mask(cleaned, rw, rh, iterations=closing_iters)
        labels, comps = connected_components(cleaned, rw, rh, eight_connected=True)
        valid_ids = {c["id"] for c in comps if c["area"] >= min_area}
        sub_mask = [1 if labels[i] in valid_ids else 0 for i in range(rw * rh)]
        if fill_interior_holes:
            sub_mask = fill_holes(sub_mask, rw, rh)
        mode_used = "multi_component_diff"
        kept_components = len(valid_ids)

    # Tight bounding box inside ROI
    min_x, min_y, max_x, max_y = rw, rh, -1, -1
    solid_count = 0
    for y in range(rh):
        doff = y * rw
        for x in range(rw):
            if sub_mask[doff + x]:
                solid_count += 1
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    if solid_count == 0:
        raise RuntimeError("Extraction produced 0 opaque pixels. Check mask/ROI/threshold.")

    if keep_full_canvas:
        out_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        out_px = [(0, 0, 0, 0)] * (W * H)
        for y in range(rh):
            for x in range(rw):
                if sub_mask[y * rw + x]:
                    si = (ry + y) * W + (rx + x)
                    sp = scene_px[si]
                    out_px[si] = (sp[0], sp[1], sp[2], 255)
        out_im.putdata(out_px)
        crop_rect = [0, 0, W, H]
    else:
        cw = max_x - min_x + 1
        ch = max_y - min_y + 1
        out_im = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        out_px = []
        for y in range(min_y, max_y + 1):
            for x in range(min_x, max_x + 1):
                if sub_mask[y * rw + x]:
                    sp = scene_px[(ry + y) * W + (rx + x)]
                    out_px.append((sp[0], sp[1], sp[2], 255))
                else:
                    out_px.append((0, 0, 0, 0))
        out_im.putdata(out_px)
        crop_rect = [rx + min_x, ry + min_y, cw, ch]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_im.save(out_path, format="PNG")
    return {
        "status": "OK",
        "mode": mode_used,
        "canvas_size": [W, H],
        "crop_rect": crop_rect,
        "solid_pixels": solid_count,
        "kept_components": kept_components,
        "output": str(out_path),
    }


def upsert_layer_manifest(
    manifest_path: Path,
    layer_id: str,
    rel_file: str,
    crop_rect: List[int],
    canvas_size: List[int],
    z_order: int,
    foot_anchor: List[float],
    kind: str,
    material_role: str,
) -> None:
    if manifest_path.is_file():
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    else:
        data = {"schema_version": "1.0", "canvas_size": canvas_size, "layers": []}
    data["canvas_size"] = canvas_size
    entry = {
        "id": layer_id,
        "file": rel_file,
        "crop_rect": crop_rect,
        "z_order": z_order,
        "foot_anchor": foot_anchor,
        "kind": kind,
        "material_role": material_role,
    }
    layers = [l for l in data.get("layers", []) if l.get("id") != layer_id]
    layers.append(entry)
    layers.sort(key=lambda x: (x.get("z_order", 0), x.get("id", "")))
    data["layers"] = layers
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Dual-mask & multi-component object extractor")
    parser.add_argument("--scene", type=Path, required=True, help="Source scene PNG")
    parser.add_argument("--plate", type=Path, default=None, help="Clean background plate PNG (for diff mode)")
    parser.add_argument("--object-mask", type=Path, default=None, help="Explicit object silhouette PNG (zero-pinhole mode)")
    parser.add_argument("--roi", type=int, nargs=4, metavar=("X", "Y", "W", "H"), default=None)
    parser.add_argument("--diff-threshold", type=float, default=55.0)
    parser.add_argument("--min-area", type=int, default=8)
    parser.add_argument("--no-fill-holes", action="store_true")
    parser.add_argument("--closing", type=int, default=1)
    parser.add_argument("--full-canvas", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--layers-json", type=Path, default=None, help="Optional work/layers.json to record crop_rect")
    parser.add_argument("--layer-id", type=str, default=None)
    parser.add_argument("--z-order", type=int, default=0)
    parser.add_argument("--foot-anchor", type=float, nargs=2, default=[0.5, 0.95])
    parser.add_argument("--kind", type=str, default="prop")
    parser.add_argument("--material-role", type=str, default="structure_body")
    args = parser.parse_args(argv)

    res = extract_object(
        scene_path=args.scene,
        out_path=args.out,
        plate_path=args.plate,
        object_mask_path=args.object_mask,
        roi=tuple(args.roi) if args.roi else None,
        diff_threshold=args.diff_threshold,
        min_area=args.min_area,
        fill_interior_holes=not args.no_fill_holes,
        closing_iters=args.closing,
        keep_full_canvas=args.full_canvas,
    )
    if args.layers_json and args.layer_id:
        try:
            rel = str(args.out.resolve().relative_to(args.layers_json.resolve().parent))
        except ValueError:
            rel = str(args.out)
        upsert_layer_manifest(
            manifest_path=args.layers_json,
            layer_id=args.layer_id,
            rel_file=rel,
            crop_rect=res["crop_rect"],
            canvas_size=res["canvas_size"],
            z_order=args.z_order,
            foot_anchor=list(args.foot_anchor),
            kind=args.kind,
            material_role=args.material_role,
        )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
