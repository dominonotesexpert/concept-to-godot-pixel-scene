#!/usr/bin/env python3
"""Liquid surface SDF baker for 6-step pixel ponds, rivers, and wet neon puddles.

Bakes one compact lossless RGBA8 data texture:
  R = shore_sdf distance in pixels (0..255; 1 = water touching shore, >7 = deep water)
  G = rows below far bank in this column (0..255; drives foreground sky sheen gradient)
  B = lap_dist after 5x5 dry-area closing (0..255; drives animated shore foam dashes)
  A = 255 inside liquid mask, 0 outside

Supports optional plate-aware shore refinement (--refine-plate), explicit obstacle
subtraction (--exclude-mask), land-only inward bank erosion (--erode-px, preserving
screen/canvas borders), and automatic bank-bleed QA overlay export (--debug-overlay).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import close_mask, edt_2d, fill_holes, gaussian_blur_2d, load_binary_mask  # noqa: E402


def erode_from_land(mask: Sequence[int], w: int, h: int, iterations: int = 1) -> List[int]:
    """Erode water mask inward ONLY against interior land neighbors (0 pixels).

    Canvas/viewport borders (x==0, x==w-1, y==0, y==h-1) are NOT treated as land so
    rivers/ponds reaching the screen edge never develop an artificial dry gap.
    """
    cur = [1 if v else 0 for v in mask]
    for _ in range(max(0, iterations)):
        nxt = list(cur)
        for y in range(h):
            off = y * w
            for x in range(w):
                i = off + x
                if not cur[i]:
                    continue
                if (
                    (x > 0 and not cur[i - 1])
                    or (x + 1 < w and not cur[i + 1])
                    or (y > 0 and not cur[i - w])
                    or (y + 1 < h and not cur[i + w])
                ):
                    nxt[i] = 0
        cur = nxt
    return cur


def _fill_small_interior_holes(mask: Sequence[int], w: int, h: int, max_hole_px: int) -> List[int]:
    """Fill only enclosed dry pockets <= max_hole_px that do NOT touch canvas edges."""
    out = [1 if v else 0 for v in mask]
    if max_hole_px <= 0:
        return out
    seen = [False] * (w * h)
    for y in range(h):
        for x in range(w):
            i = y * w + x
            if out[i] or seen[i]:
                continue
            comp: List[int] = []
            touches_border = False
            dq: deque[Tuple[int, int]] = deque([(x, y)])
            seen[i] = True
            while dq:
                cx, cy = dq.popleft()
                comp.append(cy * w + cx)
                if cx == 0 or cx == w - 1 or cy == 0 or cy == h - 1:
                    touches_border = True
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        ni = ny * w + nx
                        if not out[ni] and not seen[ni]:
                            seen[ni] = True
                            dq.append((nx, ny))
            if not touches_border and len(comp) <= max_hole_px:
                for ci in comp:
                    out[ci] = 1
    return out


def refine_water_mask_from_plate(
    coarse_mask: Sequence[int],
    w: int,
    h: int,
    plate_path: Path,
    core_mask_path: Optional[Path] = None,
    color_tol: float = 36.0,
    core_depth_px: float = 6.0,
    max_hole_px: int = 48,
) -> Tuple[List[int], dict]:
    """Trim bank stones, boulders, and grass/reeds from a coarse water mask using plate colors.

    Learns the true water color palette strictly from the safe interior core (either an
    explicit --core-mask or pixels at EDT depth >= core_depth_px), rejects bank-band
    pixels whose nearest RGB distance to the core water palette exceeds color_tol, and
    flood-fills outward strictly from the interior core.
    """
    plate = Image.open(plate_path).convert("RGBA")
    if plate.size != (w, h):
        raise ValueError(f"Plate size {plate.size} does not match water mask size {(w, h)}")
    p_px = list(plate.getdata())

    explicit_core = core_mask_path is not None
    if core_mask_path is not None:
        core_raw, cw, ch = load_binary_mask(str(core_mask_path))
        if (cw, ch) != (w, h):
            raise ValueError(f"Core mask size {(cw, ch)} does not match water mask size {(w, h)}")
        core = [1 if (coarse_mask[i] and core_raw[i]) else 0 for i in range(w * h)]
    else:
        d_coarse, _ = edt_2d(coarse_mask, w, h)
        max_d = max(d_coarse) if d_coarse else 0.0
        eff_depth = max(core_depth_px, min(max_d * 0.45, max(core_depth_px, 10.0)))
        core = [1 if (coarse_mask[i] and d_coarse[i] >= eff_depth) else 0 for i in range(w * h)]
        if not any(core):
            core = [1 if (coarse_mask[i] and d_coarse[i] >= max_d * 0.5) else 0 for i in range(w * h)]

    core_count = sum(core)
    if core_count == 0:
        return list(coarse_mask), {"refined": False, "reason": "empty_core", "trimmed_pixels": 0}

    # Quantize core water RGBs into 4-bit bins to build a fast, exact representative water palette
    bin_counts: dict[Tuple[int, int, int], List[int]] = {}
    for i in range(w * h):
        if not core[i]:
            continue
        r, g, b, a = p_px[i]
        if a < 128:
            continue
        key = (r >> 4, g >> 4, b >> 4)
        acc = bin_counts.get(key)
        if acc is None:
            bin_counts[key] = [r, g, b, 1]
        else:
            acc[0] += r
            acc[1] += g
            acc[2] += b
            acc[3] += 1

    # Dominant water color clusters (>= 4% of auto core, or >= 0.5% of explicit user core)
    min_frac = 0.005 if explicit_core else 0.04
    min_bin = max(2, int(core_count * min_frac))
    palette = [
        (v[0] / v[3], v[1] / v[3], v[2] / v[3])
        for v in bin_counts.values()
        if v[3] >= min_bin
    ]
    if not palette:
        top_v = max(bin_counts.values(), key=lambda x: x[3])
        palette = [(top_v[0] / top_v[3], top_v[1] / top_v[3], top_v[2] / top_v[3])]

    tol_sq = color_tol * color_tol
    allowed = [0] * (w * h)
    for i in range(w * h):
        if not coarse_mask[i]:
            continue
        if explicit_core and core[i]:
            allowed[i] = 1
            continue
        r, g, b, a = p_px[i]
        if a < 128:
            continue
        best_sq = 1e18
        for pr, pg, pb in palette:
            dr = r - pr
            dg = g - pg
            db = b - pb
            dsq = dr * dr + dg * dg + db * db
            if dsq < best_sq:
                best_sq = dsq
                if best_sq <= tol_sq:
                    break
        if best_sq <= tol_sq:
            allowed[i] = 1

    # Flood-fill strictly from core seeds so disconnected bank shadows cannot survive
    visited = [0] * (w * h)
    dq: deque[Tuple[int, int]] = deque()
    for y in range(h):
        off = y * w
        for x in range(w):
            i = off + x
            if core[i] and allowed[i]:
                visited[i] = 1
                dq.append((x, y))

    while dq:
        cx, cy = dq.popleft()
        for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                ni = ny * w + nx
                if allowed[ni] and not visited[ni]:
                    visited[ni] = 1
                    dq.append((nx, ny))

    refined = _fill_small_interior_holes(visited, w, h, max_hole_px=max_hole_px)
    trimmed = max(0, sum(coarse_mask) - sum(refined))
    return refined, {
        "refined": True,
        "core_pixels": core_count,
        "water_color_clusters": len(palette),
        "trimmed_pixels": trimmed,
    }


def save_debug_overlay(
    plate_path: Path,
    water_mask: Sequence[int],
    depth_d: Sequence[float],
    w: int,
    h: int,
    out_path: Path,
) -> None:
    """Save a QA overlay highlighting final water (cyan) + outer shore rim depth<=2 (magenta)."""
    plate = Image.open(plate_path).convert("RGB")
    if plate.size != (w, h):
        plate = plate.resize((w, h), Image.Resampling.NEAREST)
    p_px = list(plate.getdata())
    vis = []
    for i in range(w * h):
        r, g, b = p_px[i]
        if water_mask[i]:
            if int(round(depth_d[i])) <= 2:
                vis.append((255, 0, 220))
            else:
                vis.append((int(r * 0.60), int(g * 0.60 + 180 * 0.40), int(b * 0.60 + 255 * 0.40)))
        else:
            vis.append((r, g, b))
    ov = Image.new("RGB", (w, h))
    ov.putdata(vis)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    ov.save(out_path, format="PNG")


def bake_water_sdf(
    mask_path: Path,
    out_png: Path,
    out_json: Optional[Path] = None,
    smooth_sigma: float = 2.0,
    erode_px: int = 0,
    exclude_masks: Optional[Sequence[Path]] = None,
    refine_plate: Optional[Path] = None,
    core_mask: Optional[Path] = None,
    color_tol: float = 36.0,
    max_hole_px: int = 48,
    clean_mask_out: Optional[Path] = None,
    debug_overlay_out: Optional[Path] = None,
) -> dict:
    raw_water, w, h = load_binary_mask(str(mask_path))
    initial_water_px = sum(raw_water)
    refine_info: dict = {"refined": False}

    # 1. Optional plate-aware bank stone/foliage trimming
    if refine_plate is not None:
        raw_water, refine_info = refine_water_mask_from_plate(
            raw_water,
            w,
            h,
            refine_plate,
            core_mask_path=core_mask,
            color_tol=color_tol,
            max_hole_px=max_hole_px,
        )

    # 2. Optional explicit obstacle exclusion masks (boulders, piers, reeds, bridge pilings)
    excluded_px = 0
    if exclude_masks:
        for em_path in exclude_masks:
            em, ew, eh = load_binary_mask(str(em_path))
            if (ew, eh) != (w, h):
                raise ValueError(f"Exclude mask {em_path} size {(ew, eh)} != water mask {(w, h)}")
            for i in range(w * h):
                if raw_water[i] and em[i]:
                    raw_water[i] = 0
                    excluded_px += 1

    # 3. Optional land-only inward safety erosion (keeps viewport borders flush!)
    if erode_px > 0:
        raw_water = erode_from_land(raw_water, w, h, iterations=erode_px)

    if clean_mask_out is not None:
        cm = Image.new("L", (w, h), 0)
        cm.putdata([255 if v else 0 for v in raw_water])
        clean_mask_out.parent.mkdir(parents=True, exist_ok=True)
        cm.save(clean_mask_out, format="PNG")

    filled = fill_holes(raw_water, w, h)

    # Smooth filled pond silhouette before distance field (eliminates jagged 1px depth rings)
    blurred = gaussian_blur_2d([float(v) for v in filled], w, h, sigma=smooth_sigma)
    smooth_filled = [1 if v > 0.5 else 0 for v in blurred]
    depth_d, _ = edt_2d(smooth_filled, w, h)

    # Lap distance uses 5x5 closing (2-iter 3x3) of the DRY area to smooth tiny shore nooks
    dry = [0 if v else 1 for v in raw_water]
    dry_closed = close_mask(dry, w, h, iterations=2)
    wet_for_lap = [0 if v else 1 for v in dry_closed]
    lap_d, _ = edt_2d(wet_for_lap, w, h)

    # First water row per column (`far_row[x]`) and bounding box
    far_row = [h] * w
    water_ys = []
    water_xs = []
    for y in range(h):
        off = y * w
        for x in range(w):
            if raw_water[off + x]:
                if y < far_row[x]:
                    far_row[x] = y
                water_ys.append(y)
                water_xs.append(x)

    if not water_ys:
        raise RuntimeError(f"Water mask has 0 water pixels after refinement/erosion: {mask_path}")

    water_ys_sorted = sorted(water_ys)
    mid_y = water_ys_sorted[len(water_ys_sorted) // 2]
    cx = sum(water_xs) / len(water_xs)
    cy = sum(water_ys) / len(water_ys)
    bbox = [min(water_xs), min(water_ys), max(water_xs) - min(water_xs) + 1, max(water_ys) - min(water_ys) + 1]

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = []
    for y in range(h):
        off = y * w
        for x in range(w):
            i = off + x
            if not raw_water[i]:
                px.append((0, 0, 0, 0))
                continue
            r_val = max(1, min(255, int(round(depth_d[i]))))
            g_val = max(0, min(255, y - far_row[x]))
            b_val = max(0, min(255, int(round(lap_d[i]))))
            px.append((r_val, g_val, b_val, 255))

    out.putdata(px)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, format="PNG")

    if debug_overlay_out is not None and refine_plate is not None:
        save_debug_overlay(refine_plate, raw_water, depth_d, w, h, debug_overlay_out)

    meta = {
        "status": "OK",
        "size": [w, h],
        "initial_water_pixels": initial_water_px,
        "water_pixels": len(water_ys),
        "excluded_pixels": excluded_px,
        "erode_px": erode_px,
        "plate_refinement": refine_info,
        "water_bbox": bbox,
        "mid_y": mid_y,
        "pond_center": [round(cx, 2), round(cy, 2)],
        "output": str(out_png),
    }
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Bake 6-step pixel water / puddle shore SDF texture")
    parser.add_argument("--mask", type=Path, required=True, help="Binary water mask PNG (white=water)")
    parser.add_argument("--out", type=Path, required=True, help="Output RGBA8 shore_sdf.png")
    parser.add_argument("--meta-out", type=Path, default=None, help="Optional water_meta.json")
    parser.add_argument("--sigma", type=float, default=2.0)
    parser.add_argument("--erode-px", type=int, default=0, help="Land-only inward bank safety erosion in px (preserves canvas edges)")
    parser.add_argument("--exclude-mask", type=Path, action="append", default=[], help="Repeatable binary mask of bank stones/reeds/piers to subtract")
    parser.add_argument("--refine-plate", type=Path, default=None, help="Optional terrain plate PNG for automatic plate-aware bank stone/foliage trimming")
    parser.add_argument("--core-mask", type=Path, default=None, help="Optional interior open-water seed mask for --refine-plate")
    parser.add_argument("--color-tol", type=float, default=36.0, help="RGB distance tolerance for --refine-plate bank trimming")
    parser.add_argument("--max-hole-px", type=int, default=48, help="Max enclosed specular hole area filled inside open water")
    parser.add_argument("--clean-mask-out", type=Path, default=None, help="Optional path to save the refined binary water mask PNG")
    parser.add_argument("--debug-overlay", type=Path, default=None, help="Optional QA overlay PNG highlighting water + shore rim on --refine-plate")
    args = parser.parse_args(argv)

    res = bake_water_sdf(
        args.mask,
        args.out,
        args.meta_out,
        smooth_sigma=args.sigma,
        erode_px=args.erode_px,
        exclude_masks=args.exclude_mask,
        refine_plate=args.refine_plate,
        core_mask=args.core_mask,
        color_tol=args.color_tol,
        max_hole_px=args.max_hole_px,
        clean_mask_out=args.clean_mask_out,
        debug_overlay_out=args.debug_overlay,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
