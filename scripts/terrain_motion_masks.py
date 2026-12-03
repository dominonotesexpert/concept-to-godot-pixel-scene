#!/usr/bin/env python3
"""Unified Disjoint Terrain Motion-Domain Partitioner & Tall-Foliage Clump Peeler.

Prevents the classic 2D pixel-art "whack-a-mole" failure loop where:
  - water masks overlap bank stones/reeds -> stones/reeds flicker like water
  - terrain foliage masks overlap cobblestones/boulders -> stones wobble like grass
  - swaying tall-grass/reed sprites sit over un-erased static copies -> double-image flickering
  - tight-cropped tall-grass sprites clip tips when swaying -> truncated blades

Two subcommands:
  1. `partition`:
     Partitions opaque pixels of any terrain plate into strictly mutually-exclusive domains:
       - HARD_LOCKED (stones, paths, retaining walls, boulders, structures) -> dilated guard (`0 px` motion!)
       - OPEN_WATER (refined water mask minus hard guard)
       - GROUND_FOLIAGE (living meadow grass, bushes, treetops + enclosed wildflowers strictly
         outside dilated hard_guard and dilated water_mask)
     Emits binary masks + a 3-color QA ownership overlay + hard mathematical overlap assertions.

  2. `peel-clump`:
     Peels a complete tall-grass / reed / bush clump from a terrain plate into a horizontally-padded
     transparent sprite (`+pad_x px` on left/right so `reactive_tall_grass.gdshader` tips bend freely
     without UV clipping!) AND deterministically heals the background behind the peeled clump
     (horizontal scanline water/meadow/ground fill from clean unmasked neighbors on the same row)
     so ZERO static ghost duplicate remains on the terrain plate underneath!
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import dilate_mask, load_binary_mask  # noqa: E402


def _connected_components(mask: Sequence[bool], w: int, h: int) -> List[List[int]]:
    seen = [False] * (w * h)
    comps: List[List[int]] = []
    for y in range(h):
        off = y * w
        for x in range(w):
            i = off + x
            if not mask[i] or seen[i]:
                continue
            comp: List[int] = []
            dq: deque[Tuple[int, int]] = deque([(x, y)])
            seen[i] = True
            while dq:
                cx, cy = dq.popleft()
                comp.append(cy * w + cx)
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        ni = ny * w + nx
                        if mask[ni] and not seen[ni]:
                            seen[ni] = True
                            dq.append((nx, ny))
            comps.append(comp)
    return comps


def _default_is_living_foliage(r: int, g: int, b: int) -> bool:
    """Generic pixel-art classifier for green / olive / sunlit-chartreuse living vegetation."""
    # Rich green / olive / deep shaded forest foliage
    if g >= b + 12 and g >= r - 26 and (r - g) <= 26:
        if r > g + 12 and b > 95:
            return False  # Warm sunlit stone / cream highlight
        if max(r, g, b) < 44 and (g - b) < 14:
            return False  # Dark mortar / deep stone crack
        return True
    # Sunlit yellow-green / golden meadow grass highlights
    if g >= 115 and g >= b + 34 and r <= g + 26:
        return True
    return False


def _default_is_hard_surface(r: int, g: int, b: int) -> bool:
    """Generic pixel-art classifier for masonry, cobblestones, stone walls, and boulders."""
    # Bright ivory/white/yellow flower blossoms (very high luminance warm highlights) should not
    # be locked as stone boulders unless they belong to a large explicit structure mask!
    if r >= 210 and g >= 190 and b >= 145:
        return False
    if g <= b + 7:
        return True
    if r >= g + 8 and b >= g - 26 and (g - b) <= 18:
        return True
    return False


def _save_mask(mask: Sequence[bool], w: int, h: int, path: Path) -> None:
    im = Image.new("L", (w, h), 0)
    im.putdata([255 if v else 0 for v in mask])
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="PNG")


def partition_terrain_domains(
    plate_path: Path,
    out_foliage_mask: Path,
    out_hard_mask: Path,
    water_mask_path: Optional[Path] = None,
    structure_masks: Optional[Sequence[Path]] = None,
    hard_exclude_masks: Optional[Sequence[Path]] = None,
    foliage_min_y: int = 0,
    foliage_max_y: Optional[int] = None,
    hard_min_area: int = 20,
    hard_guard_px: int = 1,
    water_guard_px: int = 1,
    flower_hole_max_px: int = 28,
    foliage_min_area: int = 12,
    qa_overlay_out: Optional[Path] = None,
) -> dict:
    """Partition terrain plate into strictly disjoint HARD_LOCKED, OPEN_WATER, and GROUND_FOLIAGE."""
    plate = Image.open(plate_path).convert("RGBA")
    w, h = plate.size
    px = list(plate.getdata())
    n = w * h

    water = [False] * n
    if water_mask_path is not None:
        wm, ww, wh = load_binary_mask(str(water_mask_path))
        if (ww, wh) != (w, h):
            raise ValueError(f"Water mask size {(ww, wh)} != plate {(w, h)}")
        water = [bool(v) for v in wm]

    explicit_hard = [False] * n
    for path_list in (structure_masks or [], hard_exclude_masks or []):
        for mp in path_list:
            m, mw, mh = load_binary_mask(str(mp))
            if (mw, mh) != (w, h):
                raise ValueError(f"Mask {mp} size {(mw, mh)} != plate {(w, h)}")
            for i in range(n):
                if m[i]:
                    explicit_hard[i] = True

    veg_raw = [False] * n
    hard_raw = [False] * n
    for i in range(n):
        r, g, b, a = px[i]
        if a < 128 or water[i] or explicit_hard[i]:
            hard_raw[i] = True
            continue
        if _default_is_living_foliage(r, g, b):
            veg_raw[i] = True
        elif _default_is_hard_surface(r, g, b):
            hard_raw[i] = True

    # Keep only substantial hard-surface components (>= hard_min_area) so tiny 2-4px wildflowers
    # sitting inside a meadow are NOT mistaken for boulders!
    hard_solid = [False] * n
    for comp in _connected_components(hard_raw, w, h):
        if len(comp) >= hard_min_area:
            for ci in comp:
                hard_solid[ci] = True
    # Always preserve explicit hard masks (structures, water, transparent)
    for i in range(n):
        if explicit_hard[i] or px[i][3] < 128:
            hard_solid[i] = True

    # Dilate hard_solid AND water to build an impenetrable anti-bleed safety moat!
    hard_only = [hard_solid[i] and not water[i] for i in range(n)]
    hard_guard = [bool(v) for v in dilate_mask(hard_only, w, h, radius=hard_guard_px)] if hard_guard_px > 0 else list(hard_only)
    water_guard = [bool(v) for v in dilate_mask(water, w, h, radius=water_guard_px)] if water_guard_px > 0 else list(water)
    forbidden = [hard_guard[i] or water_guard[i] or px[i][3] < 128 for i in range(n)]

    fol = [veg_raw[i] and not forbidden[i] for i in range(n)]

    # Fill tiny enclosed flower/blossom pockets (<= flower_hole_max_px) strictly inside foliage
    # that do NOT touch any forbidden stone/water guard or image edge!
    if flower_hole_max_px > 0:
        seen = [False] * n
        for y in range(h):
            for x in range(w):
                i = y * w + x
                if fol[i] or forbidden[i] or seen[i]:
                    continue
                comp: List[int] = []
                touches_forbidden = False
                dq: deque[Tuple[int, int]] = deque([(x, y)])
                seen[i] = True
                while dq:
                    cx, cy = dq.popleft()
                    comp.append(cy * w + cx)
                    if cx == 0 or cx == w - 1 or cy == 0 or cy == h - 1:
                        touches_forbidden = True
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h:
                            ni = ny * w + nx
                            if forbidden[ni]:
                                touches_forbidden = True
                            elif not fol[ni] and not seen[ni]:
                                seen[ni] = True
                                dq.append((nx, ny))
                if not touches_forbidden and len(comp) <= flower_hole_max_px:
                    for ci in comp:
                        fol[ci] = True

    # Enforce optional vertical band (e.g., exclude distant mountains/horizon y < foliage_min_y)
    max_y = h if foliage_max_y is None else min(h, foliage_max_y)
    for y in range(h):
        if y < foliage_min_y or y >= max_y:
            off = y * w
            for x in range(w):
                fol[off + x] = False

    # Strip tiny isolated moss specks (< foliage_min_area) on stone seams
    fol_final = [False] * n
    for comp in _connected_components(fol, w, h):
        if len(comp) >= foliage_min_area:
            for ci in comp:
                fol_final[ci] = True

    # Final mathematical disjointness checks!
    hard_final = [hard_only[i] and px[i][3] >= 128 for i in range(n)]
    overlap_fol_hard = sum(1 for i in range(n) if fol_final[i] and hard_guard[i])
    overlap_fol_water = sum(1 for i in range(n) if fol_final[i] and water_guard[i])
    if overlap_fol_hard != 0 or overlap_fol_water != 0:
        raise AssertionError(
            f"Disjoint invariant failed: fol_hard={overlap_fol_hard}, fol_water={overlap_fol_water}"
        )

    _save_mask(fol_final, w, h, out_foliage_mask)
    _save_mask(hard_final, w, h, out_hard_mask)

    if qa_overlay_out is not None:
        vis: List[Tuple[int, int, int]] = []
        for i in range(n):
            r, g, b, a = px[i]
            if a < 128:
                vis.append((18, 20, 26))
            elif fol_final[i]:
                vis.append((int(r * 0.45 + 30 * 0.55), int(g * 0.45 + 255 * 0.55), int(b * 0.45 + 75 * 0.55)))
            elif water[i]:
                vis.append((int(r * 0.55), int(g * 0.55 + 190 * 0.45), int(b * 0.55 + 255 * 0.45)))
            elif hard_final[i]:
                vis.append((int(r * 0.65 + 255 * 0.35), int(g * 0.65 + 50 * 0.35), int(b * 0.65 + 85 * 0.35)))
            else:
                vis.append((r, g, b))
        ov = Image.new("RGB", (w, h))
        ov.putdata(vis)
        qa_overlay_out.parent.mkdir(parents=True, exist_ok=True)
        ov.save(qa_overlay_out, format="PNG")

    return {
        "status": "OK",
        "size": [w, h],
        "foliage_pixels": sum(fol_final),
        "hard_locked_pixels": sum(hard_final),
        "water_pixels": sum(water),
        "overlap_foliage_hard_guard": overlap_fol_hard,
        "overlap_foliage_water_guard": overlap_fol_water,
        "out_foliage_mask": str(out_foliage_mask),
        "out_hard_mask": str(out_hard_mask),
    }


def peel_foliage_clump(
    plate_path: Path,
    clump_mask_path: Path,
    out_sprite_path: Path,
    out_healed_plate_path: Optional[Path] = None,
    heal_background_mask_path: Optional[Path] = None,
    pad_x: int = 4,
    pad_top: int = 2,
    pad_bottom: int = 0,
    heal_dilate: int = 1,
    fill_clump_holes_px: int = 16,
    heal_mode: str = "horizontal_scanline",
) -> dict:
    """Peel a tall grass/reed clump with horizontal sway padding AND heal plate underneath.

    Eliminates BOTH:
      1. Static ghost duplicate underneath swaying sprites (by healing the clump footprint on the plate),
      2. UV-edge tip clipping during wind bend (by padding the sprite by +pad_x px left & right!).

    `heal_mode`:
      - "horizontal_scanline": Ideal for reeds/grass projecting over horizontal water ripples or flat meadow.
        Fills each peeled pixel on row y from the nearest clean background pixel on the same row y
        (preferring pixels inside `heal_background_mask_path` if supplied, else any unmasked opaque pixel).
      - "nearest_neighbor": Multi-source BFS fill from surrounding clean pixels (works over curved dirt/grass).
    """
    plate = Image.open(plate_path).convert("RGBA")
    w, h = plate.size
    px = list(plate.getdata())
    cm_raw, cw, ch = load_binary_mask(str(clump_mask_path))
    if (cw, ch) != (w, h):
        raise ValueError(f"Clump mask size {(cw, ch)} != plate {(w, h)}")
    clump = [bool(v) and px[i][3] >= 128 for i, v in enumerate(cm_raw)]

    # Fill tiny enclosed interior shadow/outline pinholes inside the clump (<= fill_clump_holes_px)
    # so dark stem outlines come WITH the reed sprite instead of staying behind as speckles!
    if fill_clump_holes_px > 0:
        h_seen = [False] * (w * h)
        for y in range(h):
            for x in range(w):
                i = y * w + x
                if clump[i] or px[i][3] < 128 or h_seen[i]:
                    continue
                comp: List[int] = []
                touches_edge = False
                dq_h: deque[Tuple[int, int]] = deque([(x, y)])
                h_seen[i] = True
                while dq_h:
                    cx, cy = dq_h.popleft()
                    comp.append(cy * w + cx)
                    if cx == 0 or cx == w - 1 or cy == 0 or cy == h - 1:
                        touches_edge = True
                    for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                        if 0 <= nx < w and 0 <= ny < h:
                            ni = ny * w + nx
                            if not clump[ni] and not h_seen[ni]:
                                h_seen[ni] = True
                                dq_h.append((nx, ny))
                if not touches_edge and len(comp) <= fill_clump_holes_px:
                    for ci in comp:
                        clump[ci] = True

    xs = [i % w for i, v in enumerate(clump) if v]
    ys = [i // w for i, v in enumerate(clump) if v]
    if not xs:
        raise RuntimeError(f"Clump mask has 0 opaque pixels: {clump_mask_path}")

    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    raw_w = x1 - x0 + 1
    raw_h = y1 - y0 + 1

    # Output sprite dimensions WITH transparent horizontal/top sway padding!
    spr_w = raw_w + 2 * pad_x
    spr_h = raw_h + pad_top + pad_bottom
    spr = Image.new("RGBA", (spr_w, spr_h), (0, 0, 0, 0))
    spx = spr.load()
    for y in range(y0, y1 + 1):
        off = y * w
        for x in range(x0, x1 + 1):
            if clump[off + x]:
                spx[x - x0 + pad_x, y - y0 + pad_top] = px[off + x]

    out_sprite_path.parent.mkdir(parents=True, exist_ok=True)
    spr.save(out_sprite_path, format="PNG")

    # Exact world crop_rect corresponding to the padded sprite top-left (allows 0-px rest parity!)
    crop_x = x0 - pad_x
    crop_y = y0 - pad_top
    foot_x_px = round(spr_w * 0.5)
    foot_y_px = spr_h - pad_bottom - 1
    foot_anchor = [round(foot_x_px / spr_w, 4), round(foot_y_px / spr_h, 4)]

    healed_px_count = 0
    if out_healed_plate_path is not None:
        healed = list(px)
        bg_pref: Optional[List[bool]] = None
        if heal_background_mask_path is not None:
            bm, bw, bh = load_binary_mask(str(heal_background_mask_path))
            if (bw, bh) != (w, h):
                raise ValueError(f"Heal bg mask size {(bw, bh)} != plate {(w, h)}")
            bg_pref = [bool(v) for v in bm]

        # Build clean donor mask & heal target (optionally dilating heal footprint by heal_dilate
        # strictly within the sprite's bbox + 1px so dark 1px fringe flecks are cleanly erased!)
        heal_target = [bool(v) for v in dilate_mask(clump, w, h, radius=heal_dilate)] if heal_dilate > 0 else list(clump)
        # Keep heal_target restricted to opaque pixels (and exclude pixels far from clump)
        heal_target = [heal_target[i] and px[i][3] >= 128 for i in range(w * h)]
        # Never erase bright non-green stones outside the original clump when dilating by 1px:
        if heal_dilate > 0:
            for i in range(w * h):
                if heal_target[i] and not clump[i]:
                    r, g, b, _ = px[i]
                    # Only dilate-heal dark shadow/outline pixels or green fringe pixels (NOT sunlit stones/water!)
                    is_dark_fringe = max(r, g, b) < 88
                    is_green_fringe = g >= b + 8 and g >= r - 20
                    if not (is_dark_fringe or is_green_fringe):
                        heal_target[i] = False
        clump_dil = [bool(v) for v in dilate_mask(heal_target, w, h, radius=1)]
        donor_strict = [
            (not clump_dil[i]) and px[i][3] >= 128 and (bg_pref[i] if bg_pref is not None else True)
            for i in range(w * h)
        ]
        donor_fallback = [(not clump_dil[i]) and px[i][3] >= 128 for i in range(w * h)]

        hy0, hy1 = max(0, y0 - heal_dilate), min(h - 1, y1 + heal_dilate)
        hx0, hx1 = max(0, x0 - heal_dilate), min(w - 1, x1 + heal_dilate)

        if heal_mode == "horizontal_scanline":
            # For each row y, locate nearest clean donor to left & right; pick nearest (preserves crisp pixel colors!)
            for y in range(hy0, hy1 + 1):
                off = y * w
                for x in range(hx0, hx1 + 1):
                    i = off + x
                    if not heal_target[i]:
                        continue
                    chosen = None
                    for use_strict in (True, False):
                        dmask = donor_strict if use_strict else donor_fallback
                        for dist in range(1, max(w, 64)):
                            lx = x - dist
                            rx = x + dist
                            l_ok = lx >= 0 and dmask[off + lx]
                            r_ok = rx < w and dmask[off + rx]
                            if l_ok and r_ok:
                                # Pick left on even rows, right on odd rows? Better: pick closest consistent side (left-preferred for water on left, else right)
                                chosen = px[off + lx] if (x - x0) <= (x1 - x) else px[off + rx]
                                break
                            elif l_ok:
                                chosen = px[off + lx]
                                break
                            elif r_ok:
                                chosen = px[off + rx]
                                break
                        if chosen is not None:
                            break
                    if chosen is None:
                        # Vertical fallback if an entire scanline was masked
                        for dy in range(1, h):
                            for ny in (y - dy, y + dy):
                                if 0 <= ny < h and donor_fallback[ny * w + x]:
                                    chosen = px[ny * w + x]
                                    break
                            if chosen is not None:
                                break
                    if chosen is not None:
                        healed[i] = chosen
                        healed_px_count += 1
        else:
            # Multi-source BFS nearest-neighbor fill from surrounding clean pixels
            dist_map = [-1] * (w * h)
            color_map: List[Optional[Tuple[int, int, int, int]]] = [None] * (w * h)
            dq: deque[Tuple[int, int]] = deque()
            for y in range(max(0, y0 - 6), min(h, y1 + 7)):
                off = y * w
                for x in range(max(0, x0 - 6), min(w, x1 + 7)):
                    i = off + x
                    if donor_strict[i]:
                        dist_map[i] = 0
                        color_map[i] = px[i]
                        dq.append((x, y))
            if not dq:
                for y in range(max(0, y0 - 6), min(h, y1 + 7)):
                    off = y * w
                    for x in range(max(0, x0 - 6), min(w, x1 + 7)):
                        i = off + x
                        if donor_fallback[i]:
                            dist_map[i] = 0
                            color_map[i] = px[i]
                            dq.append((x, y))
            while dq:
                cx, cy = dq.popleft()
                ci = cy * w + cx
                for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                    if max(0, x0 - 6) <= nx < min(w, x1 + 7) and max(0, y0 - 6) <= ny < min(h, y1 + 7):
                        ni = ny * w + nx
                        if dist_map[ni] < 0:
                            dist_map[ni] = dist_map[ci] + 1
                            color_map[ni] = color_map[ci]
                            dq.append((nx, ny))
            for y in range(hy0, hy1 + 1):
                off = y * w
                for x in range(hx0, hx1 + 1):
                    i = off + x
                    if heal_target[i] and color_map[i] is not None:
                        healed[i] = color_map[i]  # type: ignore[assignment]
                        healed_px_count += 1

        out_im = Image.new("RGBA", (w, h))
        out_im.putdata(healed)
        out_healed_plate_path.parent.mkdir(parents=True, exist_ok=True)
        out_im.save(out_healed_plate_path, format="PNG")

    return {
        "status": "OK",
        "sprite_out": str(out_sprite_path),
        "healed_plate_out": str(out_healed_plate_path) if out_healed_plate_path else None,
        "clump_pixels": len(xs),
        "healed_pixels": healed_px_count,
        "crop_rect": [crop_x, crop_y, spr_w, spr_h],
        "pad_x": pad_x,
        "pad_top": pad_top,
        "foot_anchor": foot_anchor,
        "world_foot_pos": [crop_x + foot_x_px, crop_y + foot_y_px],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Disjoint terrain motion-domain partitioner & tall-foliage clump peeler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_part = sub.add_parser("partition", help="Partition terrain plate into disjoint hard/water/foliage masks")
    p_part.add_argument("--plate", type=Path, required=True)
    p_part.add_argument("--water-mask", type=Path, default=None)
    p_part.add_argument("--structure-mask", type=Path, action="append", default=[])
    p_part.add_argument("--hard-exclude-mask", type=Path, action="append", default=[])
    p_part.add_argument("--foliage-min-y", type=int, default=0)
    p_part.add_argument("--foliage-max-y", type=int, default=None)
    p_part.add_argument("--hard-min-area", type=int, default=20)
    p_part.add_argument("--hard-guard-px", type=int, default=1)
    p_part.add_argument("--water-guard-px", type=int, default=1)
    p_part.add_argument("--flower-hole-max-px", type=int, default=28)
    p_part.add_argument("--foliage-min-area", type=int, default=12)
    p_part.add_argument("--out-foliage", type=Path, required=True)
    p_part.add_argument("--out-hard", type=Path, required=True)
    p_part.add_argument("--qa-overlay", type=Path, default=None)

    p_peel = sub.add_parser("peel-clump", help="Peel padded tall-grass/reed clump & heal terrain plate underneath")
    p_peel.add_argument("--plate", type=Path, required=True)
    p_peel.add_argument("--clump-mask", type=Path, required=True)
    p_peel.add_argument("--out-sprite", type=Path, required=True)
    p_peel.add_argument("--out-healed-plate", type=Path, default=None)
    p_peel.add_argument("--heal-bg-mask", type=Path, default=None)
    p_peel.add_argument("--pad-x", type=int, default=4)
    p_peel.add_argument("--pad-top", type=int, default=2)
    p_peel.add_argument("--pad-bottom", type=int, default=0)
    p_peel.add_argument("--heal-dilate", type=int, default=1)
    p_peel.add_argument("--fill-clump-holes-px", type=int, default=16)
    p_peel.add_argument("--heal-mode", choices=["horizontal_scanline", "nearest_neighbor"], default="horizontal_scanline")

    args = parser.parse_args(argv)
    if args.cmd == "partition":
        res = partition_terrain_domains(
            args.plate,
            args.out_foliage,
            args.out_hard,
            water_mask_path=args.water_mask,
            structure_masks=args.structure_mask,
            hard_exclude_masks=args.hard_exclude_mask,
            foliage_min_y=args.foliage_min_y,
            foliage_max_y=args.foliage_max_y,
            hard_min_area=args.hard_min_area,
            hard_guard_px=args.hard_guard_px,
            water_guard_px=args.water_guard_px,
            flower_hole_max_px=args.flower_hole_max_px,
            foliage_min_area=args.foliage_min_area,
            qa_overlay_out=args.qa_overlay,
        )
    else:
        res = peel_foliage_clump(
            args.plate,
            args.clump_mask,
            args.out_sprite,
            out_healed_plate_path=args.out_healed_plate,
            heal_background_mask_path=args.heal_bg_mask,
            pad_x=args.pad_x,
            pad_top=args.pad_top,
            pad_bottom=args.pad_bottom,
            heal_dilate=args.heal_dilate,
            fill_clump_holes_px=args.fill_clump_holes_px,
            heal_mode=args.heal_mode,
        )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
