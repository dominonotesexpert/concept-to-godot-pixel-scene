#!/usr/bin/env python3
"""Deterministic tree canopy splitter & tight-cropped Texture Atlas packer (M2 architecture).

Features:
  - Broadleaf mode: Hybrid structural bottom-center trunk + configurable color profile
    (`green`, `autumn`, `sakura`, `alien`) so red/pink/alien foliage is NEVER misclassified as wood!
    Separable Gaussian blur (sigma=1.6) -> local maxima seeds -> priority-queue Meyer Watershed
    -> `add_outline` 2px EDT outline ownership repair -> `inside` dark backing (erode 2px, 0.55x).
  - Pine mode: Horizontal row-width valley slicing into bottom-to-top branch tiers + trunk.
  - Tight-cropped single Texture Atlas with 1px gutter padding (`clump_id` strictly < 64 for
    Godot 4.3 Compatibility fp16 `INSTANCE_CUSTOM` precision!).
  - Self-verifies 100.00% pixel-for-pixel rest-frame reconstruction against input sprite!
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import sys
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import edt_2d, erode_mask, gaussian_blur_2d, luminance, rgb_to_hsv_deg  # noqa: E402

MAX_COMPAT_CLUMPS = 62  # inside + trunk + <=62 clumps <= 64 exact fp16 IDs


def _is_wood_or_bark(rgb: Tuple[int, int, int], profile: str) -> Tuple[bool, bool]:
    h, s, v = rgb_to_hsv_deg(rgb)
    lum = luminance(rgb)
    bark = (s < 0.16) and (lum > 95.0)
    if profile == "green":
        wood = (5.0 <= h < 42.0) and (s > 0.20) and (lum < 135.0)
    elif profile == "autumn":
        # Restrict wood to darker low-value brown trunks so bright red/orange/gold leaves stay foliage!
        wood = (10.0 <= h < 38.0) and (s > 0.18) and (lum < 78.0)
    elif profile == "sakura":
        wood = (10.0 <= h < 45.0) and (s > 0.18) and (lum < 115.0)
    else:  # alien / custom
        wood = (s < 0.25) and (lum < 85.0)
    return wood, bark


def _meyer_watershed(
    smooth: Sequence[float],
    seeds: Sequence[Tuple[int, int]],
    leaves: Sequence[int],
    w: int,
    h: int,
) -> List[int]:
    """Priority-queue Meyer watershed on -smooth inside `leaves` mask."""
    labels = [0] * (w * h)
    heap: List[Tuple[float, int, int]] = []
    seq = 0
    for sid, (sx, sy) in enumerate(seeds, start=1):
        idx = sy * w + sx
        labels[idx] = sid
        heapq.heappush(heap, (-smooth[idx], seq, idx))
        seq += 1

    while heap:
        _, _, idx = heapq.heappop(heap)
        lbl = labels[idx]
        y, x = divmod(idx, w)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                ni = ny * w + nx
                if leaves[ni] and labels[ni] == 0:
                    labels[ni] = lbl
                    heapq.heappush(heap, (-smooth[ni], seq, ni))
                    seq += 1
    return labels


def _find_local_maxima(
    smooth: Sequence[float],
    leaves: Sequence[int],
    w: int,
    h: int,
    min_dist: int,
) -> List[Tuple[int, int]]:
    candidates: List[Tuple[float, int, int]] = []
    for y in range(h):
        off = y * w
        for x in range(w):
            idx = off + x
            if not leaves[idx]:
                continue
            v = smooth[idx]
            is_peak = True
            for ny in range(max(0, y - 1), min(h, y + 2)):
                noff = ny * w
                for nx in range(max(0, x - 1), min(w, x + 2)):
                    ni = noff + nx
                    if ni != idx and leaves[ni] and smooth[ni] > v:
                        is_peak = False
                        break
                if not is_peak:
                    break
            if is_peak:
                candidates.append((v, x, y))

    candidates.sort(reverse=True)
    chosen: List[Tuple[int, int]] = []
    md_sq = min_dist * min_dist
    for _, x, y in candidates:
        if all((x - cx) ** 2 + (y - cy) ** 2 >= md_sq for cx, cy in chosen):
            chosen.append((x, y))
            if len(chosen) >= MAX_COMPAT_CLUMPS:
                break
    return chosen


def _add_outline(
    solid: Sequence[int],
    clump: List[int],
    bark: Sequence[int],
    w: int,
    h: int,
    reach: int = 2,
) -> List[int]:
    """Reassign dark outline pixels within `reach` px of canopy edge to adjacent clump."""
    edge_d, _ = edt_2d(solid, w, h)
    not_clump = [1 if c == 0 else 0 for c in clump]
    clump_d, nearest_clump = edt_2d(not_clump, w, h)

    body = [
        1 if (solid[i] and clump[i] == 0 and (edge_d[i] > reach or bark[i])) else 0
        for i in range(w * h)
    ]
    if any(body):
        not_body = [0 if b else 1 for b in body]
        body_d, _ = edt_2d(not_body, w, h)
    else:
        body_d = [1e9] * (w * h)

    out = list(clump)
    for i in range(w * h):
        if solid[i] and clump[i] == 0:
            if edge_d[i] <= reach and clump_d[i] <= reach + 1 and clump_d[i] < body_d[i] and body_d[i] > 1.0:
                out[i] = clump[nearest_clump[i]]
    return out


def _pack_atlas(
    pieces: List[Tuple[str, Image.Image, Tuple[int, int], float]],
    gutter: int = 1,
) -> Tuple[Image.Image, List[dict]]:
    """Shelf-pack tightly cropped pieces into a single power/compact RGBA atlas with 1px gutter."""
    # Sort tallest first for tight shelf efficiency
    indexed = list(enumerate(pieces))
    indexed.sort(key=lambda t: (-t[1][1].size[1], -t[1][1].size[0]))

    total_area = sum((im.size[0] + gutter * 2) * (im.size[1] + gutter * 2) for _, (_, im, _, _) in indexed)
    max_w = max(im.size[0] + gutter * 2 for _, (_, im, _, _) in indexed)
    atlas_w = max(max_w, int(math.ceil(math.sqrt(total_area * 1.25))))
    # Snap atlas width to multiple of 16
    atlas_w = ((atlas_w + 15) // 16) * 16

    placements: Dict[int, Tuple[int, int]] = {}
    cur_x = gutter
    cur_y = gutter
    row_h = 0
    for orig_idx, (_, im, _, _) in indexed:
        pw, ph = im.size
        if cur_x + pw + gutter > atlas_w:
            cur_x = gutter
            cur_y += row_h + gutter * 2
            row_h = 0
        placements[orig_idx] = (cur_x, cur_y)
        cur_x += pw + gutter * 2
        if ph > row_h:
            row_h = ph

    atlas_h = cur_y + row_h + gutter
    atlas_h = ((atlas_h + 15) // 16) * 16
    atlas = Image.new("RGBA", (atlas_w, atlas_h), (0, 0, 0, 0))

    meta: List[dict] = []
    for orig_idx, (name, im, rest_pos, weight) in enumerate(pieces):
        ax, ay = placements[orig_idx]
        pw, ph = im.size
        atlas.paste(im, (ax, ay))
        meta.append(
            {
                "id": orig_idx,
                "name": name,
                "atlas_rect": [ax, ay, pw, ph],
                "rest_pos": [rest_pos[0], rest_pos[1]],
                "weight": round(weight, 4),
            }
        )
    return atlas, meta


def split_tree(
    src_path: Path,
    out_dir: Path,
    kind: str = "broadleaf",
    color_profile: str = "green",
    min_dist: int = 5,
    min_size: int = 25,
    trunk_part: float = 0.40,
    gutter: int = 1,
) -> dict:
    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    px = list(im.getdata())
    solid = [1 if p[3] >= 128 else 0 for p in px]

    rows_nonempty = [y for y in range(h) if any(solid[y * w + x] for x in range(w))]
    if not rows_nonempty:
        raise RuntimeError(f"Empty transparent sprite: {src_path}")
    top_y, bot_y = rows_nonempty[0], rows_nonempty[-1]
    span_h = max(1, bot_y - top_y)

    if kind == "pine":
        # Horizontal valley split into 6-8 branch tiers
        row_widths = [sum(solid[y * w + x] for x in range(w)) for y in range(h)]
        trunk_cut_y = int(bot_y - span_h * min(0.22, trunk_part))
        # Find local minima in row_widths between top_y+4 and trunk_cut_y-4
        cuts = [top_y]
        for y in range(top_y + 4, max(top_y + 5, trunk_cut_y - 3)):
            if row_widths[y] <= row_widths[y - 1] and row_widths[y] < row_widths[y + 1]:
                if y - cuts[-1] >= max(5, span_h // 10):
                    cuts.append(y)
        if trunk_cut_y - cuts[-1] >= 4:
            cuts.append(trunk_cut_y)
        else:
            cuts[-1] = trunk_cut_y
        # Limit to <= 8 tiers
        while len(cuts) > 9:
            cuts.pop(len(cuts) // 2)

        clump = [0] * (w * h)
        for ti in range(len(cuts) - 1):
            y0, y1 = cuts[ti], cuts[ti + 1]
            for y in range(y0, y1):
                for x in range(w):
                    if solid[y * w + x]:
                        clump[y * w + x] = ti + 1
    else:
        # Broadleaf / bush: hybrid color + structural bottom-center trunk + Watershed
        wood = [0] * (w * h)
        bark = [0] * (w * h)
        lum_buf = [0.0] * (w * h)
        above_roots_y = top_y + span_h * 0.78
        for y in range(h):
            off = y * w
            for x in range(w):
                i = off + x
                if not solid[i]:
                    continue
                rgb = (px[i][0], px[i][1], px[i][2])
                lum_buf[i] = luminance(rgb)
                iw, ib = _is_wood_or_bark(rgb, color_profile)
                wood[i] = 1 if iw else 0
                bark[i] = 1 if ib else 0

        # Structural bottom-center wood connectivity (prevents autumn/sakura mis-split)
        trunk_zone_y = bot_y - span_h * trunk_part
        leaves = [
            1 if (solid[i] and not wood[i] and not bark[i] and (i // w) < above_roots_y) else 0
            for i in range(w * h)
        ]

        smooth = gaussian_blur_2d(lum_buf, w, h, sigma=1.6)
        seeds = _find_local_maxima(smooth, leaves, w, h, min_dist=min_dist)
        if not seeds:
            # Fallback: single center seed if tiny bush
            ly_xs = [(i % w, i // w) for i, lv in enumerate(leaves) if lv]
            if ly_xs:
                seeds = [ly_xs[len(ly_xs) // 2]]
        clump = _meyer_watershed(smooth, seeds, leaves, w, h)

        # Drop tiny crumbs or clumps centered in bottom trunk_part
        counts: Dict[int, List[int]] = {}
        for i, c in enumerate(clump):
            if c > 0:
                counts.setdefault(c, []).append(i // w)
        for cid, ys in counts.items():
            if len(ys) < min_size or (sum(ys) / len(ys)) > trunk_zone_y:
                for i in range(w * h):
                    if clump[i] == cid:
                        clump[i] = 0

        clump = _add_outline(solid, clump, bark, w, h, reach=2)

    # Build tight-cropped layers: inside -> trunk -> clumps
    eroded_solid = erode_mask(solid, w, h, radius=2)
    inside_mask = [1 if (clump[i] > 0 and eroded_solid[i]) else 0 for i in range(w * h)]
    trunk_mask = [1 if (solid[i] and clump[i] == 0) else 0 for i in range(w * h)]
    clump_ids = sorted({c for c in clump if c > 0})

    # Compute canopy centroid & max radius for outer-loose / inner-stiff wind weight w in [0.35, 1.0]
    canopy_pts = [(i % w, i // w) for i, c in enumerate(clump) if c > 0]
    if canopy_pts:
        ccx = sum(p[0] for p in canopy_pts) / len(canopy_pts)
        ccy = sum(p[1] for p in canopy_pts) / len(canopy_pts)
        max_r = max(1.0, max(math.hypot(p[0] - ccx, p[1] - ccy) for p in canopy_pts))
    else:
        ccx, ccy, max_r = w * 0.5, h * 0.5, 1.0

    def make_tight(mask: Sequence[int], shade: float = 1.0) -> Optional[Tuple[Image.Image, Tuple[int, int], Tuple[float, float]]]:
        xs = []
        ys = []
        for i, m in enumerate(mask):
            if m:
                y, x = divmod(i, w)
                xs.append(x)
                ys.append(y)
        if not xs:
            return None
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        cw, ch = x1 - x0 + 1, y1 - y0 + 1
        layer = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        lpx = []
        for y in range(y0, y1 + 1):
            off = y * w
            for x in range(x0, x1 + 1):
                if mask[off + x]:
                    r, g, b, _ = px[off + x]
                    lpx.append((int(r * shade), int(g * shade), int(b * shade), 255))
                else:
                    lpx.append((0, 0, 0, 0))
        layer.putdata(lpx)
        return layer, (x0, y0), (sum(xs) / len(xs), sum(ys) / len(ys))

    pieces: List[Tuple[str, Image.Image, Tuple[int, int], float]] = []
    ins = make_tight(inside_mask, shade=0.55)
    if ins:
        pieces.append(("inside", ins[0], ins[1], 0.0))
    trk = make_tight(trunk_mask, shade=1.0)
    if trk:
        pieces.append(("trunk", trk[0], trk[1], 0.0))

    # For pines draw bottom-up; for broadleaf preserve deterministic clump order
    if kind == "pine":
        clump_ids = list(reversed(clump_ids))
    for n, cid in enumerate(clump_ids):
        cmask = [1 if clump[i] == cid else 0 for i in range(w * h)]
        item = make_tight(cmask, shade=1.0)
        if not item:
            continue
        lim, rpos, (mx, my) = item
        if kind == "pine":
            norm_h = max(0.0, min(1.0, (bot_y - my) / span_h))
            weight = 0.2 + 0.8 * norm_h
        else:
            d = min(1.0, math.hypot(mx - ccx, my - ccy) / max_r)
            weight = 0.35 + 0.65 * d
        pieces.append((f"clump_{n:02d}", lim, rpos, weight))

    if len(pieces) > 64:
        raise RuntimeError(f"Piece count {len(pieces)} exceeds Compatibility fp16 cap (64). Increase --min-dist.")

    # Self-verify 100.00% rest-frame reconstruction against input sprite!
    recon = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    for _, lim, (rx, ry), _ in pieces:
        recon.alpha_composite(lim, (rx, ry))
    recon_px = list(recon.getdata())
    mismatches = sum(
        1
        for i in range(w * h)
        if (solid[i] and recon_px[i][:3] != px[i][:3])
        or (solid[i] and recon_px[i][3] != 255)
        or ((not solid[i]) and recon_px[i][3] != 0)
    )
    rest_parity = 1.0 - (mismatches / float(w * h))

    atlas, meta = _pack_atlas(pieces, gutter=gutter)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = src_path.stem
    atlas_png = out_dir / f"{stem}_atlas.png"
    atlas_json = out_dir / f"{stem}_atlas.json"
    atlas.save(atlas_png, format="PNG")

    full_canvas_px = len(pieces) * w * h
    tight_area_px = sum(m["atlas_rect"][2] * m["atlas_rect"][3] for m in meta)
    area_saved_pct = (1.0 - tight_area_px / max(1, full_canvas_px)) * 100.0

    payload = {
        "schema_version": "1.0",
        "source": src_path.name,
        "kind": kind,
        "color_profile": color_profile,
        "original_size": [w, h],
        "atlas_size": list(atlas.size),
        "gutter_px": gutter,
        "piece_count": len(meta),
        "clump_count": len(clump_ids),
        "rest_frame_mismatches": mismatches,
        "rest_frame_parity": round(rest_parity, 6),
        "full_canvas_draw_px": full_canvas_px,
        "tight_draw_px": tight_area_px,
        "empty_area_saved_pct": round(area_saved_pct, 2),
        "pieces": meta,
    }
    atlas_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"status": "OK" if mismatches == 0 else "PARITY_FAIL", "atlas_png": str(atlas_png), "atlas_json": str(atlas_json), **payload}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Tree canopy watershed/tier splitter + tight Atlas packer")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--kind", choices=["broadleaf", "pine"], default="broadleaf")
    parser.add_argument("--color-profile", choices=["green", "autumn", "sakura", "alien"], default="green")
    parser.add_argument("--min-dist", type=int, default=5)
    parser.add_argument("--min-size", type=int, default=25)
    parser.add_argument("--trunk-part", type=float, default=0.40)
    parser.add_argument("--gutter", type=int, default=1)
    args = parser.parse_args(argv)

    res = split_tree(
        src_path=args.input,
        out_dir=args.out_dir,
        kind=args.kind,
        color_profile=args.color_profile,
        min_dist=args.min_dist,
        min_size=args.min_size,
        trunk_part=args.trunk_part,
        gutter=args.gutter,
    )
    print(json.dumps({k: v for k, v in res.items() if k != "pieces"}, indent=2, ensure_ascii=False))
    return 0 if res["rest_frame_mismatches"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
