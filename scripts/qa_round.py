#!/usr/bin/env python3
"""Iterative visual look-round engine & handover gate for concept-to-godot-pixel-scene v4.0.

Inspired by disciplined pixel-art visual iteration loops: prevents premature handover on a
flat, low-motion, or washed-out first build by measuring perceptual value structure,
multi-frame GPU motion coverage, hard-surface lock integrity, master fidelity, and generating
side-by-side 4x crop inspection sheets (`rNN/sheet.png`) + `rNN/vs-prev.png` comparisons.

Subcommands:
  - run      : Evaluate a rendered frame (+ optional master, motion sequence & hard mask),
               generate visual sheets, separate GATE vs ADVICE findings, update ROUND_LOG.md,
               and print a concise `== NEXT ==` block.
  - note     : Record 1..3 visual "problem -> change" notes under the latest round in ROUND_LOG.md.
  - handover : Hard handover gate (`HAND OVER: OK` exit 0 or `HAND OVER REFUSED` exit 2).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import load_binary_mask, rgb_to_oklab  # noqa: E402


def _oklab_dist(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def _luma(r: int, g: int, b: int) -> float:
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def _hsv_sat(r: int, g: int, b: int) -> float:
    mx = max(r, g, b)
    if mx == 0:
        return 0.0
    mn = min(r, g, b)
    return (mx - mn) / float(mx)


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round(q * (len(sorted_vals) - 1)))))
    return float(sorted_vals[idx])


def _region_label(cx: float, cy: float, w: int, h: int) -> str:
    row = "upper" if cy < h / 3.0 else ("middle" if cy < 2.0 * h / 3.0 else "lower")
    col = "left" if cx < w / 3.0 else ("center" if cx < 2.0 * w / 3.0 else "right")
    return f"{row}-{col}"


def analyze_value_structure(frame_path: Path) -> Dict[str, Any]:
    """Compute perceptual value structure, local contrast, flat/hot shares & speckle metrics."""
    with Image.open(frame_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        px = rgb.load()

    total = max(1, w * h)
    lumas: List[float] = []
    luma_grid = [[0.0] * w for _ in range(h)]
    dark_count = 0
    deep_dark_count = 0
    hot_count = 0
    unique_colors = set()
    isolated_count = 0

    for y in range(h):
        for x in range(w):
            r, g, b = px[x, y]
            unique_colors.add((r, g, b))
            lv = _luma(r, g, b)
            luma_grid[y][x] = lv
            lumas.append(lv)
            if lv < 0.135:
                dark_count += 1
            if lv < 0.045:
                deep_dark_count += 1
            if lv > 0.75 and _hsv_sat(r, g, b) > 0.50:
                hot_count += 1

    # 4-neighbor isolated pixel speckle %
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            same = False
            if x > 0 and px[x - 1, y] == c:
                same = True
            elif x + 1 < w and px[x + 1, y] == c:
                same = True
            elif y > 0 and px[x, y - 1] == c:
                same = True
            elif y + 1 < h and px[x, y + 1] == c:
                same = True
            if not same:
                isolated_count += 1

    lumas_sorted = sorted(lumas)
    p5 = _percentile(lumas_sorted, 0.05)
    p50 = _percentile(lumas_sorted, 0.50)
    p95 = _percentile(lumas_sorted, 0.95)

    # 9x9 strided local contrast + busiest/calmest crop boxes
    win = 9
    step = max(3, min(w, h) // 48)
    ranges: List[float] = []
    non_dark_windows = 0
    flat_windows = 0
    busiest = (-1.0, w // 2, h // 2)
    calmest = (999.0, w // 2, h // 2)
    hottest = (-1.0, w // 2, h // 2)

    for cy in range(win // 2, h - win // 2, step):
        for cx in range(win // 2, w - win // 2, step):
            mn = 1.0
            mx = 0.0
            s_lum = 0.0
            cnt = 0
            for yy in range(cy - 4, cy + 5, 2):
                row_l = luma_grid[yy]
                for xx in range(cx - 4, cx + 5, 2):
                    v = row_l[xx]
                    if v < mn:
                        mn = v
                    if v > mx:
                        mx = v
                    s_lum += v
                    cnt += 1
            rng = mx - mn
            mean_l = s_lum / max(1, cnt)
            ranges.append(rng)
            if mean_l >= 0.135:
                non_dark_windows += 1
                if rng < 0.04:
                    flat_windows += 1
                if rng < calmest[0]:
                    calmest = (rng, cx, cy)
            if rng > busiest[0]:
                busiest = (rng, cx, cy)
            if mean_l > hottest[0]:
                hottest = (mean_l, cx, cy)

    ranges_sorted = sorted(ranges)
    med_contrast = _percentile(ranges_sorted, 0.50)
    flat_share = (flat_windows / float(max(1, non_dark_windows))) * 100.0

    return {
        "size": [w, h],
        "palette_colors": len(unique_colors),
        "dark_share_pct": round((dark_count / total) * 100.0, 2),
        "deep_dark_share_pct": round((deep_dark_count / total) * 100.0, 2),
        "hot_share_pct": round((hot_count / total) * 100.0, 2),
        "isolated_px_pct": round((isolated_count / total) * 100.0, 2),
        "lum_p5": round(p5, 4),
        "lum_p50": round(p50, 4),
        "lum_p95": round(p95, 4),
        "dynamic_range": round(p95 - p5, 4),
        "local_contrast_9x9": round(med_contrast, 4),
        "flat_share_pct": round(flat_share, 2),
        "busiest_center": [int(busiest[1]), int(busiest[2])],
        "calmest_center": [int(calmest[1]), int(calmest[2])],
        "hottest_center": [int(hottest[1]), int(hottest[2])],
    }


def analyze_master_fidelity(frame_path: Path, master_path: Path) -> Dict[str, Any]:
    """Compare frame against approved_master.png (pixel diff + Oklab dE + worst 3x3 region)."""
    with Image.open(frame_path) as fa, Image.open(master_path) as fb:
        a = fa.convert("RGB")
        b = fb.convert("RGB")
        if a.size != b.size:
            b = b.resize(a.size, Image.Resampling.NEAREST)
        w, h = a.size
        pa = a.load()
        pb = b.load()

    total = max(1, w * h)
    diff_px = 0
    step = max(1, min(w, h) // 180)
    de_sum = 0.0
    de_cnt = 0
    region_de: Dict[str, List[float]] = {}
    worst_pt = (-1.0, w // 2, h // 2)

    for y in range(h):
        for x in range(w):
            ca = pa[x, y]
            cb = pb[x, y]
            if ca != cb:
                diff_px += 1
            if (x % step == 0) and (y % step == 0):
                d = _oklab_dist(rgb_to_oklab(ca), rgb_to_oklab(cb)) * 100.0
                de_sum += d
                de_cnt += 1
                lbl = _region_label(x, y, w, h)
                region_de.setdefault(lbl, []).append(d)
                if d > worst_pt[0]:
                    worst_pt = (d, x, y)

    region_means = {k: round(sum(v) / max(1, len(v)), 2) for k, v in region_de.items()}
    worst_region = max(region_means.items(), key=lambda kv: kv[1])[0] if region_means else "center"
    return {
        "diff_pixels": diff_px,
        "diff_pct": round((diff_px / total) * 100.0, 3),
        "mean_oklab_de": round(de_sum / max(1, de_cnt), 2),
        "worst_region": worst_region,
        "worst_region_de": region_means.get(worst_region, 0.0),
        "worst_center": [int(worst_pt[1]), int(worst_pt[2])],
    }


def analyze_motion_sequence(
    frame_paths: Sequence[Path],
    hard_mask_path: Optional[Path] = None,
) -> Tuple[Dict[str, Any], Optional[Image.Image]]:
    """Measure 16x9 tile motion coverage, active pixel %, static thirds & hard-locked stability."""
    if len(frame_paths) < 2:
        return {"frames": len(frame_paths), "measured": False}, None

    imgs: List[Image.Image] = []
    for p in frame_paths:
        with Image.open(p) as im:
            imgs.append(im.convert("RGB"))
    w, h = imgs[0].size
    base = imgs[0].load()
    others = [im.resize((w, h), Image.Resampling.NEAREST).load() for im in imgs[1:]]

    hard_mask: Optional[List[int]] = None
    if hard_mask_path is not None and hard_mask_path.is_file():
        hard_mask, _, _ = load_binary_mask(str(hard_mask_path), (w, h))

    changed = [[False] * w for _ in range(h)]
    active_px = 0
    hard_moving = 0
    motion_vis = Image.new("RGB", (w, h), (14, 18, 26))
    mv_px = motion_vis.load()

    for y in range(h):
        for x in range(w):
            b0 = base[x, y]
            moved = False
            for op in others:
                c = op[x, y]
                if abs(c[0] - b0[0]) + abs(c[1] - b0[1]) + abs(c[2] - b0[2]) >= 6:
                    moved = True
                    break
            if moved:
                changed[y][x] = True
                active_px += 1
                if hard_mask is not None and hard_mask[y * w + x]:
                    hard_moving += 1
                    mv_px[x, y] = (255, 50, 70)  # Red violation on hard-locked pixel!
                else:
                    mv_px[x, y] = (60, 235, 195)  # Cyan-green healthy motion
            else:
                mv_px[x, y] = (b0[0] // 4, b0[1] // 4, b0[2] // 4)

    cols, rows = 16, 9
    tw = max(1.0, w / float(cols))
    th = max(1.0, h / float(rows))
    active_tiles = 0
    band_active = [0, 0, 0]  # upper, middle, lower thirds (3 rows each)
    band_total = [0, 0, 0]

    for ry in range(rows):
        y0 = int(round(ry * th))
        y1 = min(h, int(round((ry + 1) * th)))
        bidx = min(2, ry // 3)
        for rx in range(cols):
            x0 = int(round(rx * tw))
            x1 = min(w, int(round((rx + 1) * tw)))
            band_total[bidx] += 1
            cnt = 0
            for yy in range(y0, y1):
                row_c = changed[yy]
                for xx in range(x0, x1):
                    if row_c[xx]:
                        cnt += 1
            if cnt >= 2:
                active_tiles += 1
                band_active[bidx] += 1

    tile_pct = (active_tiles / float(cols * rows)) * 100.0
    static_thirds = []
    for idx, name in enumerate(("upper-third", "middle-third", "lower-third")):
        pct = (band_active[idx] / float(max(1, band_total[idx]))) * 100.0
        if pct < 8.0:
            static_thirds.append(name)

    return {
        "measured": True,
        "frames": len(frame_paths),
        "tile_cover_pct": round(tile_pct, 2),
        "active_px_pct": round((active_px / float(max(1, w * h))) * 100.0, 2),
        "static_thirds": static_thirds,
        "hard_locked_checked": hard_mask is not None,
        "hard_locked_moving_px": hard_moving if hard_mask is not None else None,
    }, motion_vis


def _crop_4x(im: Image.Image, center: Sequence[int], box_px: int = 44) -> Image.Image:
    w, h = im.size
    cx, cy = int(center[0]), int(center[1])
    x0 = max(0, min(w - box_px, cx - box_px // 2))
    y0 = max(0, min(h - box_px, cy - box_px // 2))
    c = im.crop((x0, y0, min(w, x0 + box_px), min(h, y0 + box_px)))
    return c.resize((box_px * 4, box_px * 4), Image.Resampling.NEAREST)


def _build_round_sheet(
    frame_path: Path,
    out_sheet: Path,
    val: Dict[str, Any],
    master_path: Optional[Path] = None,
    fidelity: Optional[Dict[str, Any]] = None,
    motion_vis: Optional[Image.Image] = None,
) -> None:
    with Image.open(frame_path) as fi:
        cur = fi.convert("RGB")
    w, h = cur.size
    top_w = min(480, w)
    top_h = max(1, int(round(h * (top_w / float(w)))))
    cur_top = cur.resize((top_w, top_h), Image.Resampling.NEAREST)

    if master_path is not None and master_path.is_file():
        with Image.open(master_path) as mi:
            right_top = mi.convert("RGB").resize((top_w, top_h), Image.Resampling.NEAREST)
        right_lbl = "APPROVED MASTER"
    elif motion_vis is not None:
        right_top = motion_vis.resize((top_w, top_h), Image.Resampling.NEAREST)
        right_lbl = "MOTION COVER MAP"
    else:
        right_top = cur_top.copy()
        right_lbl = "CURRENT (1x)"

    crop_size = 176
    c_busy = _crop_4x(cur, val["busiest_center"], 44)
    c_calm = _crop_4x(cur, val["calmest_center"], 44)
    third_center = fidelity["worst_center"] if fidelity else val["hottest_center"]
    third_lbl = "4x WORST DIFF" if fidelity else "4x BRIGHTEST"
    c_third = _crop_4x(cur, third_center, 44)
    if motion_vis is not None:
        c_fourth = motion_vis.resize((crop_size, crop_size), Image.Resampling.NEAREST)
        fourth_lbl = "MOTION MAP"
    else:
        c_fourth = _crop_4x(cur, val["hottest_center"], 44)
        fourth_lbl = "4x HOTTEST"

    pad = 12
    lbl_h = 18
    sheet_w = max(top_w * 2 + pad * 3, crop_size * 4 + pad * 5)
    sheet_h = pad + lbl_h + top_h + pad + lbl_h + crop_size + pad
    sheet = Image.new("RGB", (sheet_w, sheet_h), (16, 18, 24))
    draw = ImageDraw.Draw(sheet)

    draw.text((pad, pad), f"CURRENT ({w}x{h})", fill=(220, 235, 250))
    sheet.paste(cur_top, (pad, pad + lbl_h))
    draw.text((pad * 2 + top_w, pad), right_lbl, fill=(220, 235, 250))
    sheet.paste(right_top, (pad * 2 + top_w, pad + lbl_h))

    y_crops = pad + lbl_h + top_h + pad
    crops = [
        ("4x BUSIEST", c_busy),
        ("4x CALMEST/FLAT", c_calm),
        (third_lbl, c_third),
        (fourth_lbl, c_fourth),
    ]
    for i, (title, cim) in enumerate(crops):
        x = pad + i * (crop_size + pad)
        draw.text((x, y_crops), title, fill=(195, 215, 235))
        sheet.paste(cim, (x, y_crops + lbl_h))

    out_sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_sheet, format="PNG")


def _build_vs_prev(prev_frame: Path, cur_frame: Path, out_path: Path, prev_id: int, cur_id: int) -> None:
    with Image.open(prev_frame) as pa, Image.open(cur_frame) as pb:
        a = pa.convert("RGB")
        b = pb.convert("RGB")
        if b.size != a.size:
            b = b.resize(a.size, Image.Resampling.NEAREST)
    w, h = a.size
    pad = 10
    lbl_h = 18
    out = Image.new("RGB", (w * 2 + pad * 3, h + lbl_h + pad * 2), (16, 18, 24))
    d = ImageDraw.Draw(out)
    d.text((pad, pad), f"PREV r{prev_id:02d}", fill=(190, 205, 225))
    d.text((pad * 2 + w, pad), f"NOW r{cur_id:02d}", fill=(120, 240, 195))
    out.paste(a, (pad, pad + lbl_h))
    out.paste(b, (pad * 2 + w, pad + lbl_h))
    out.save(out_path, format="PNG")


def evaluate_gates_and_advice(
    val: Dict[str, Any],
    mood: str,
    fidelity: Optional[Dict[str, Any]],
    motion: Optional[Dict[str, Any]],
    min_motion_cover_pct: float = 20.0,
) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
    """Separate hard GATE blockers from non-blocking ADVICE findings with ref_route pointers."""
    gates: List[Dict[str, str]] = []
    advice: List[Dict[str, str]] = []

    if val["palette_colors"] > 512:
        advice.append({
            "id": "palette_drift",
            "message": f"Captured frame has {val['palette_colors']} RGB colors (bloom/fx/smooth lighting may exceed 256-color base LUT).",
            "ref": "scripts/ref_route.py 04 1",
        })

    if val["dynamic_range"] < 0.24:
        gates.append({
            "id": "flat_dynamic_range",
            "message": f"Dynamic range p95-p5={val['dynamic_range']:.2f} (<0.24): frame looks washed-out/flat. Deepen shadow ink or strengthen key/lamps.",
            "ref": "scripts/ref_route.py 04 1",
        })

    if mood == "night" and val["dark_share_pct"] < 14.0:
        advice.append({
            "id": "night_too_bright",
            "message": f"Night frame has only {val['dark_share_pct']}% dark pixels (L<0.135); use --contrast-profile cinematic or cinematic_noir LUT so warm lights pop.",
            "ref": "scripts/ref_route.py 04 1",
        })

    if val["hot_share_pct"] > 8.0:
        gates.append({
            "id": "blown_highlights",
            "message": f"Saturated hot highlights cover {val['hot_share_pct']}% of frame (>8.0%): tone down emissive gain or bloom intensity.",
            "ref": "scripts/ref_route.py 04 1",
        })
    elif val["hot_share_pct"] > 2.5:
        advice.append({
            "id": "hot_highlights_high",
            "message": f"Hot highlight share is {val['hot_share_pct']}% (cinematic target <=1.5%-2.5% so glowing accents stay focal).",
            "ref": "scripts/ref_route.py 01 0",
        })

    if val["isolated_px_pct"] > 2.5:
        advice.append({
            "id": "speckle_isolated_px",
            "message": f"Isolated 1px speckle is {val['isolated_px_pct']}% (>2.5%): check rain/motes density or noisy texture grain.",
            "ref": "scripts/ref_route.py 03 2",
        })

    if val["flat_share_pct"] > 38.0:
        advice.append({
            "id": "large_flat_share",
            "message": f"Non-dark flat share is {val['flat_share_pct']}% (>38%): verify intentional calm zone vs untextured slab.",
            "ref": "scripts/ref_route.py 01 0",
        })

    if motion and motion.get("measured"):
        if motion.get("hard_locked_checked") and int(motion.get("hard_locked_moving_px") or 0) > 0:
            gates.append({
                "id": "hard_locked_wobble",
                "message": f"HARD_LOCKED surfaces moved on {motion['hard_locked_moving_px']} px (must be 0 px!).",
                "ref": "scripts/ref_route.py 04 2",
            })
        if float(motion.get("tile_cover_pct", 0.0)) < min_motion_cover_pct:
            gates.append({
                "id": "low_motion_cover",
                "message": (
                    f"Motion covers only {motion['tile_cover_pct']}% of 16x9 tiles (<{min_motion_cover_pct}%): "
                    "scene reads mostly frozen! Add living ecosystem kits (weather, steam, lanterns, critters, transit, reflections)."
                ),
                "ref": "scripts/ref_route.py 04 4",
            })
        if motion.get("static_thirds"):
            advice.append({
                "id": "static_screen_bands",
                "message": f"Static screen bands detected: {', '.join(motion['static_thirds'])}. Consider sky birds/clouds, transit mover, or foreground sway.",
                "ref": "scripts/ref_route.py 04 4",
            })

    if fidelity and fidelity["mean_oklab_de"] > 28.0:
        advice.append({
            "id": "high_master_divergence",
            "message": f"Mean Oklab dE vs master is {fidelity['mean_oklab_de']} (worst in {fidelity['worst_region']}: {fidelity['worst_region_de']}); expected if grading night vs daylight master, otherwise inspect!",
            "ref": "scripts/ref_route.py 03 2",
        })

    return gates, advice


def _existing_round_nums(rounds_dir: Path) -> List[int]:
    nums: List[int] = []
    if rounds_dir.is_dir():
        for p in rounds_dir.iterdir():
            m = re.fullmatch(r"r(\d+)", p.name)
            if m and (p / "round.json").is_file():
                nums.append(int(m.group(1)))
    return sorted(nums)


def run_look_round(
    frame_path: Path,
    rounds_dir: Path,
    master_path: Optional[Path] = None,
    motion_frame_paths: Optional[Sequence[Path]] = None,
    hard_mask_path: Optional[Path] = None,
    mood: str = "dusk",
    min_motion_cover_pct: float = 20.0,
) -> Dict[str, Any]:
    if not frame_path.is_file():
        raise FileNotFoundError(f"Frame not found: {frame_path}")

    rounds_dir.mkdir(parents=True, exist_ok=True)
    prev_nums = _existing_round_nums(rounds_dir)
    rnum = (prev_nums[-1] + 1) if prev_nums else 1
    rdir = rounds_dir / f"r{rnum:02d}"
    rdir.mkdir(parents=True, exist_ok=True)

    saved_frame = rdir / "frame.png"
    with Image.open(frame_path) as im:
        im.convert("RGB").save(saved_frame, format="PNG")

    val = analyze_value_structure(saved_frame)
    fidelity = analyze_master_fidelity(saved_frame, master_path) if (master_path and master_path.is_file()) else None
    motion, motion_vis = analyze_motion_sequence(motion_frame_paths or [], hard_mask_path) if motion_frame_paths else (None, None)

    sheet_path = rdir / "sheet.png"
    _build_round_sheet(saved_frame, sheet_path, val, master_path, fidelity, motion_vis)

    vs_prev_path: Optional[Path] = None
    if prev_nums:
        prev_id = prev_nums[-1]
        prev_frame = rounds_dir / f"r{prev_id:02d}" / "frame.png"
        if prev_frame.is_file():
            vs_prev_path = rdir / "vs-prev.png"
            _build_vs_prev(prev_frame, saved_frame, vs_prev_path, prev_id, rnum)

    gates, advice = evaluate_gates_and_advice(val, mood, fidelity, motion, min_motion_cover_pct=min_motion_cover_pct)
    verdict = "READY_FOR_HANDOVER" if not gates else "NOT_DONE"

    result: Dict[str, Any] = {
        "round": rnum,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mood": mood,
        "verdict": verdict,
        "frame": str(saved_frame),
        "sheet": str(sheet_path),
        "vs_prev": str(vs_prev_path) if vs_prev_path else None,
        "value_structure": val,
        "master_fidelity": fidelity,
        "motion_cover": motion,
        "gates_open": gates,
        "advice": advice,
        "next_block": {
            "LOOK": str(sheet_path) + (f" & {vs_prev_path}" if vs_prev_path else ""),
            "DO": gates[0]["message"] + f" ({gates[0]['ref']})" if gates else (advice[0]["message"] if advice else "Run qa_round.py handover when visually approved."),
            "OPEN_GATES": len(gates),
            "ADVICE_COUNT": len(advice),
        },
    }
    (rdir / "round.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Append stub to ROUND_LOG.md
    log_path = rounds_dir / "ROUND_LOG.md"
    header = (
        f"\n## round {rnum:02d} · mood={mood} · verdict={verdict} · "
        f"range={val['dynamic_range']} · dark={val['dark_share_pct']}%"
    )
    if motion and motion.get("measured"):
        header += f" · motion={motion['tile_cover_pct']}%"
    header += f"\n- sheet: `{sheet_path}`\n- r{rnum:02d}.1 ?\n- r{rnum:02d}.2 ?\n- r{rnum:02d}.3 ?\n"
    if not log_path.is_file():
        log_path.write_text("# Visual Look-Round Log\n" + header, encoding="utf-8")
    else:
        log_path.write_text(log_path.read_text(encoding="utf-8") + header, encoding="utf-8")
    return result


def record_round_notes(rounds_dir: Path, notes: Sequence[str]) -> Dict[str, Any]:
    nums = _existing_round_nums(rounds_dir)
    if not nums:
        raise RuntimeError(f"No rounds exist in {rounds_dir}; run `qa_round.py run` first.")
    rnum = nums[-1]
    clean_notes = [n.strip() for n in notes if n.strip()]
    if not clean_notes:
        raise ValueError("Provide at least one non-empty note ('problem -> change').")

    log_path = rounds_dir / "ROUND_LOG.md"
    txt = log_path.read_text(encoding="utf-8") if log_path.is_file() else "# Visual Look-Round Log\n"
    for idx in range(1, 4):
        placeholder = f"- r{rnum:02d}.{idx} ?"
        if idx <= len(clean_notes):
            txt = txt.replace(placeholder, f"- r{rnum:02d}.{idx} {clean_notes[idx - 1]}", 1)
        else:
            txt = txt.replace(placeholder + "\n", "", 1)
    log_path.write_text(txt, encoding="utf-8")

    rj_path = rounds_dir / f"r{rnum:02d}" / "round.json"
    rdata = json.loads(rj_path.read_text(encoding="utf-8"))
    rdata["notes"] = clean_notes
    rj_path.write_text(json.dumps(rdata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"status": "OK", "round": rnum, "notes": clean_notes, "log": str(log_path)}


def check_handover(rounds_dir: Path, early_reason: Optional[str] = None) -> Dict[str, Any]:
    nums = _existing_round_nums(rounds_dir)
    if not nums:
        return {
            "status": "HAND OVER REFUSED",
            "reasons": ["No visual look rounds recorded yet. Run `qa_round.py run` first."],
        }
    rnum = nums[-1]
    rdata = json.loads((rounds_dir / f"r{rnum:02d}" / "round.json").read_text(encoding="utf-8"))
    gates = rdata.get("gates_open") or []
    notes = rdata.get("notes") or []
    reasons: List[str] = []
    for g in gates:
        reasons.append(f"GATE [{g['id']}]: {g['message']} ({g.get('ref', '')})")
    if not notes and not early_reason:
        reasons.append(f"Latest round r{rnum:02d} has no visual inspection notes. Run `qa_round.py note \"problem -> change\"` or pass --early.")

    if reasons and not early_reason:
        return {
            "status": "HAND OVER REFUSED",
            "round": rnum,
            "reasons": reasons,
        }

    status = "HAND OVER: OK (EARLY)" if early_reason else "HAND OVER: OK"
    line = (
        f"{status} | rounds={len(nums)} | latest=r{rnum:02d} | open_gates={len(gates)} | "
        f"advice={len(rdata.get('advice') or [])}"
    )
    if early_reason:
        line += f" | early_reason={early_reason}"
    ho_file = rounds_dir / "HANDOVER.txt"
    ho_file.write_text(line + "\n", encoding="utf-8")
    return {
        "status": status,
        "round": rnum,
        "rounds_total": len(nums),
        "open_gates": gates,
        "handover_line": line,
        "handover_file": str(ho_file),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Iterative visual look-round engine & handover gate (v4.0)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run one look round on a captured GPU frame (+ optional motion frames)")
    p_run.add_argument("--frame", type=Path, required=True)
    p_run.add_argument("--dir", type=Path, required=True, help="Output directory for rounds (e.g. qa/rounds)")
    p_run.add_argument("--master", type=Path, default=None, help="Optional approved_master.png for fidelity comparison")
    p_run.add_argument("--motion-dir", type=Path, default=None, help="Optional directory containing qa_motion_*.png frames")
    p_run.add_argument("--motion-glob", type=str, default="qa_motion_*.png")
    p_run.add_argument("--hard-mask", type=Path, default=None, help="Optional HARD_LOCKED binary mask to verify 0 px wobble")
    p_run.add_argument("--mood", choices=["daylight", "dusk", "night"], default="dusk")
    p_run.add_argument("--min-motion-cover", type=float, default=20.0)

    p_note = sub.add_parser("note", help="Record 1..3 visual differences ('problem -> fix') under latest round")
    p_note.add_argument("--dir", type=Path, required=True)
    p_note.add_argument("notes", nargs="+")

    p_ho = sub.add_parser("handover", help="Hard handover gate before finalizing a scene")
    p_ho.add_argument("--dir", type=Path, required=True)
    p_ho.add_argument("--early", type=str, default=None, help="Explicit user-authorized reason for early handover")

    args = parser.parse_args(argv)
    if args.cmd == "run":
        mpaths: List[Path] = []
        if args.motion_dir and args.motion_dir.is_dir():
            mpaths = sorted(args.motion_dir.glob(args.motion_glob))
        res = run_look_round(
            frame_path=args.frame,
            rounds_dir=args.dir,
            master_path=args.master,
            motion_frame_paths=mpaths,
            hard_mask_path=args.hard_mask,
            mood=args.mood,
            min_motion_cover_pct=args.min_motion_cover,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "note":
        res = record_round_notes(args.dir, args.notes)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    res = check_handover(args.dir, args.early)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["status"].startswith("HAND OVER: OK") else 2


if __name__ == "__main__":
    raise SystemExit(main())
