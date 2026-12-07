#!/usr/bin/env python3
"""Deterministic pixel-grid recovery, Fail-Early drift gate, OKLab palette lock & hard alpha.

Key v3.1 Guarantees:
  - Optional external `Retro-Diffusion/pixel-art-fixer` adapter if installed on PATH/Python.
  - Built-in pure-Python 2-stage scanline gradient-profile grid pitch detector (<1s on 1024x1024).
  - Fail-Early `GRID_MISMATCH_REJECTED` when recovered logical size drifts >30% from expected size.
  - Zero silent palette crushing: preserves ALL exact colors up to 256 by default for approved
    pixel masters; only reduces color count if >256 or explicitly requested via --max-colors.
  - Hard binary alpha (0 or 255) eliminating muddy translucent edges.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import hex_to_rgb, luminance, rgb_to_hex, rgb_to_oklab  # noqa: E402


# ---------------------------------------------------------------------------
# Built-in 2-stage scanline gradient-profile pixel grid detector
# ---------------------------------------------------------------------------

def _estimate_axis_pitch(profiles: List[List[float]], length: int, min_p: int = 2, max_p: int = 24) -> Tuple[float, float, float]:
    """Estimate dominant periodic step pitch along 1 axis via gradient autocorrelation.

    Returns (best_pitch, best_phase_offset, confidence_ratio).
    """
    if length < min_p * 4:
        return (1.0, 0.0, 0.0)
    # Sum L1 differences across sampled scanlines
    grad = [0.0] * length
    for line in profiles:
        for i in range(1, length):
            grad[i] += abs(line[i] - line[i - 1])
    mean_g = sum(grad) / max(1, length)
    if mean_g <= 1e-6:
        return (1.0, 0.0, 0.0)

    # Score candidate pitches (half-integer steps allow non-integer AI scaling like 2.13px!)
    best_score = -1.0
    best_pitch = 1.0
    best_phase = 0.0
    all_scores: List[float] = []

    p = float(min_p)
    while p <= min(float(max_p), length / 6.0):
        # Test phase offsets in [0, p)
        steps = max(4, int(round(p * 2)))
        best_p_score = -1.0
        best_p_phase = 0.0
        for s in range(steps):
            phase = (s / steps) * p
            hit_sum = 0.0
            hit_cnt = 0
            nonzero_hits = 0
            pos = phase
            while pos < length - 1:
                idx = int(round(pos))
                if 1 <= idx < length:
                    gv = grad[idx]
                    hit_sum += gv
                    hit_cnt += 1
                    if gv > mean_g * 0.25:
                        nonzero_hits += 1
                pos += p
            # Require genuine periodic repetition across >= 20% of candidate grid lines
            # (prevents 2 sparse rectangle edges on a flat sky from triggering a fake pitch like 17px!)
            if hit_cnt > 0 and nonzero_hits >= max(4, int(hit_cnt * 0.20)):
                val = hit_sum / hit_cnt
                if val > best_p_score:
                    best_p_score = val
                    best_p_phase = phase
        ratio = best_p_score / mean_g
        all_scores.append(ratio)
        # Once a strong fundamental pitch is found (best_score >= 1.75), a larger candidate p
        # should ONLY replace it if it genuinely captures a much higher fraction of step energy
        # (e.g., p=4 doubling ratio from 2.0 -> 4.0 over sub-harmonic p=2), NEVER a brick/tile
        # harmonic multiple (e.g., p=18 nudging 3.0 -> 3.25 over true pixel pitch p=3)!
        if best_score >= 1.75 and p > best_pitch + 0.5:
            if ratio >= best_score * 1.40:
                best_score = ratio
                best_pitch = p
                best_phase = best_p_phase
        elif ratio > best_score + 0.08:
            best_score = ratio
            best_pitch = p
            best_phase = best_p_phase
        p += 0.5

    # If no strong periodic step peaks exist, image is already native 1px grid
    if best_score < 1.35:
        return (1.0, 0.0, best_score)
    return (best_pitch, best_phase, best_score)


def detect_pixel_grid(im: Image.Image) -> dict:
    rgb = im.convert("RGB")
    w, h = rgb.size
    px = rgb.load()

    # Sample up to 32 horizontal and 32 vertical scanlines for <0.2s speed even at 1024x1024
    y_step = max(1, h // 32)
    x_step = max(1, w // 32)
    h_lines = [[luminance(px[x, y]) for x in range(w)] for y in range(0, h, y_step)]
    v_lines = [[luminance(px[x, y]) for y in range(h)] for x in range(0, w, x_step)]

    px_pitch, px_phase, conf_x = _estimate_axis_pitch(h_lines, w)
    py_pitch, py_phase, conf_y = _estimate_axis_pitch(v_lines, h)
    # Pixel art uses square pixels: reject extreme non-square architectural harmonics
    # (e.g. horizontal brick mortar lines causing py=19.5 while px=1.0 -> bogus 1376x39!).
    if max(px_pitch, py_pitch) / max(1.0, min(px_pitch, py_pitch)) > 2.2:
        if px_pitch <= py_pitch and conf_y < 2.6:
            py_pitch, py_phase = px_pitch, px_phase
        elif py_pitch < px_pitch and conf_x < 2.6:
            px_pitch, px_phase = py_pitch, py_phase
    # Use consistent square pixel pitch when both axes agree closely
    if abs(px_pitch - py_pitch) <= 1.0 and px_pitch > 1.0 and py_pitch > 1.0:
        avg = round((px_pitch + py_pitch) * 0.5 * 2.0) / 2.0
        px_pitch = py_pitch = avg
    logical_w = max(1, int(round(w / px_pitch)))
    logical_h = max(1, int(round(h / py_pitch)))
    return {
        "source_size": [w, h],
        "detected_pitch": [px_pitch, py_pitch],
        "phase_offset": [px_phase, py_phase],
        "confidence": [round(conf_x, 3), round(conf_y, 3)],
        "logical_size": [logical_w, logical_h],
    }


def snap_to_grid(
    im: Image.Image,
    target_size: Tuple[int, int],
    phase_offset: Tuple[float, float] = (0.0, 0.0),
) -> Image.Image:
    """Resample image onto exact logical grid via center-patch mode/median sampling (zero bilinear blur)."""
    rgba = im.convert("RGBA")
    sw, sh = rgba.size
    tw, th = target_size
    if (sw, sh) == (tw, th):
        return rgba.copy()

    px = rgba.load()
    cell_w = sw / float(tw)
    cell_h = sh / float(th)
    out = Image.new("RGBA", (tw, th))
    out_px = out.load()

    for gy in range(th):
        cy0 = int(max(0, min(sh - 1, math.floor(phase_offset[1] + (gy + 0.25) * cell_h))))
        cy1 = int(max(cy0 + 1, min(sh, math.ceil(phase_offset[1] + (gy + 0.75) * cell_h))))
        for gx in range(tw):
            cx0 = int(max(0, min(sw - 1, math.floor(phase_offset[0] + (gx + 0.25) * cell_w))))
            cx1 = int(max(cx0 + 1, min(sw, math.ceil(phase_offset[0] + (gx + 0.75) * cell_w))))
            opaque_samples: List[Tuple[int, int, int]] = []
            total = 0
            for sy in range(cy0, cy1):
                for sx in range(cx0, cx1):
                    r, g, b, a = px[sx, sy]
                    total += 1
                    if a >= 128:
                        opaque_samples.append((r, g, b))
            if not opaque_samples or len(opaque_samples) * 2 < total:
                out_px[gx, gy] = (0, 0, 0, 0)
            else:
                # Pick exact pixel closest to sample median RGB (preserves crisp edges without creating blended colors)
                n = len(opaque_samples)
                mr = sorted(c[0] for c in opaque_samples)[n // 2]
                mg = sorted(c[1] for c in opaque_samples)[n // 2]
                mb = sorted(c[2] for c in opaque_samples)[n // 2]
                best = min(
                    opaque_samples,
                    key=lambda c: (c[0] - mr) ** 2 + (c[1] - mg) ** 2 + (c[2] - mb) ** 2,
                )
                out_px[gx, gy] = (best[0], best[1], best[2], 255)
    return out


# ---------------------------------------------------------------------------
# Palette extraction & OKLab quantization
# ---------------------------------------------------------------------------

def extract_palette(im: Image.Image, max_colors: int = 256) -> List[Tuple[int, int, int]]:
    """Extract clean palette preserving exact colors if <= max_colors (never silently crushes!)."""
    rgba = im.convert("RGBA")
    opaque = Counter(
        (r, g, b) for r, g, b, a in rgba.getdata() if a >= 128
    )
    if len(opaque) <= max_colors:
        # Sort stably by luminance then hue/RGB so LUT column order is deterministic
        return sorted(opaque.keys(), key=lambda c: (round(luminance(c), 2), c[0], c[1], c[2]))

    # Reduce only when strictly > max_colors (e.g., JPEG artifacts or user-requested budget)
    rgb = rgba.convert("RGB")
    q = rgb.quantize(colors=max_colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    pal_raw = q.getpalette() or []
    used = Counter(q.getdata())
    cols = []
    for idx in used.keys():
        cols.append((pal_raw[idx * 3], pal_raw[idx * 3 + 1], pal_raw[idx * 3 + 2]))
    cols = sorted(set(cols), key=lambda c: (round(luminance(c), 2), c[0], c[1], c[2]))
    return cols[:max_colors]


def map_to_palette_oklab(im: Image.Image, palette_rgb: Sequence[Tuple[int, int, int]]) -> Tuple[Image.Image, int]:
    """Map every opaque pixel to nearest color in palette_rgb using OKLab distance + hard binary alpha."""
    rgba = im.convert("RGBA")
    w, h = rgba.size
    pal_lab = [rgb_to_oklab(c) for c in palette_rgb]
    pal_set = set(palette_rgb)
    cache: Dict[Tuple[int, int, int], Tuple[int, int, int]] = {}
    remapped = 0

    src = list(rgba.getdata())
    dst = []
    for r, g, b, a in src:
        if a < 128:
            dst.append((0, 0, 0, 0))
            continue
        rgb = (r, g, b)
        if rgb in pal_set:
            dst.append((r, g, b, 255))
            continue
        mapped = cache.get(rgb)
        if mapped is None:
            lab = rgb_to_oklab(rgb)
            best_i = 0
            best_d = 1e30
            for i, pl in enumerate(pal_lab):
                d = (lab[0] - pl[0]) ** 2 + (lab[1] - pl[1]) ** 2 + (lab[2] - pl[2]) ** 2
                if d < best_d:
                    best_d = d
                    best_i = i
            mapped = palette_rgb[best_i]
            cache[rgb] = mapped
        remapped += 1
        dst.append((mapped[0], mapped[1], mapped[2], 255))

    out = Image.new("RGBA", (w, h))
    out.putdata(dst)
    return out, remapped


def try_external_pixel_art_fixer(
    src: Path,
    dst: Path,
    runner=subprocess.run,
) -> Tuple[bool, str]:
    """Invoke Retro-Diffusion/pixel-art-fixer (MIT) if installed.

    Supports official upstream CLI invocations:
      1. `pixelfixer <input> --extract <out>` (pip install -e pixel-art-fixer/python)
      2. `python -m pixelfixer.cli <input> --extract <out>`
    Returns (ok, fixer_backend_name).
    """
    dst.parent.mkdir(parents=True, exist_ok=True)
    exe = shutil.which("pixelfixer")
    candidates: List[Tuple[str, List[str]]] = []
    if exe:
        candidates.append(("retro_diffusion_pixelfixer", [exe, str(src), "--extract", str(dst)]))
    else:
        # Check if pixelfixer Python module is importable in the current interpreter
        try:
            import importlib.util
            if importlib.util.find_spec("pixelfixer.cli") is not None:
                candidates.append(
                    ("retro_diffusion_pixelfixer_module", [sys.executable, "-m", "pixelfixer.cli", str(src), "--extract", str(dst)])
                )
        except Exception:
            pass

    for backend_name, cmd in candidates:
        try:
            proc = runner(cmd, capture_output=True, text=True)
            if proc.returncode == 0 and dst.is_file():
                return (True, backend_name)
        except Exception:
            continue
    return (False, "none")


def clean_pixel_asset(
    src_path: Path,
    out_path: Path,
    target_size: Optional[Tuple[int, int]] = None,
    expected_size: Optional[Tuple[int, int]] = None,
    max_drift_ratio: float = 0.30,
    palette_path: Optional[Path] = None,
    extract_palette_out: Optional[Path] = None,
    max_colors: int = 256,
    use_external_fixer: bool = False,
) -> dict:
    working_path = src_path
    used_external = False
    if use_external_fixer:
        tmp_fix = out_path.with_suffix(".extfix.png")
        ok_ext, _ = try_external_pixel_art_fixer(src_path, tmp_fix)
        if ok_ext:
            working_path = tmp_fix
            used_external = True

    im = Image.open(working_path).convert("RGBA")
    grid_info = detect_pixel_grid(im)

    # Fail-Early grid density drift gate (prevents mushy double-wide sprites!)
    drift_ratio = 0.0
    if expected_size is not None:
        lw, lh = grid_info["logical_size"]
        ew, eh = expected_size
        drift_w = abs(lw - ew) / max(1.0, float(ew))
        drift_h = abs(lh - eh) / max(1.0, float(eh))
        drift_ratio = max(drift_w, drift_h)
        if drift_ratio > max_drift_ratio:
            return {
                "status": "GRID_MISMATCH_REJECTED",
                "detected_logical_size": [lw, lh],
                "expected_logical_size": [ew, eh],
                "drift_ratio": round(drift_ratio, 4),
                "max_drift_ratio": max_drift_ratio,
                "grid_info": grid_info,
            }

    if target_size is not None:
        snapped = snap_to_grid(im, target_size, phase_offset=tuple(grid_info["phase_offset"]))
    elif grid_info["detected_pitch"][0] > 1.0 or grid_info["detected_pitch"][1] > 1.0:
        snapped = snap_to_grid(im, tuple(grid_info["logical_size"]), phase_offset=tuple(grid_info["phase_offset"]))
    else:
        snapped = im.copy()

    # Palette step (preserves exact approved colors <= 256 unless palette_path or max_colors specified)
    remapped_px = 0
    if palette_path and palette_path.is_file():
        pdata = json.loads(palette_path.read_text(encoding="utf-8"))
        hex_list = pdata["colors_hex"] if isinstance(pdata, dict) else pdata
        pal_rgb = [hex_to_rgb(h) for h in hex_list]
        final_im, remapped_px = map_to_palette_oklab(snapped, pal_rgb)
    else:
        pal_rgb = extract_palette(snapped, max_colors=max_colors)
        final_im, remapped_px = map_to_palette_oklab(snapped, pal_rgb)

    if extract_palette_out:
        extract_palette_out.parent.mkdir(parents=True, exist_ok=True)
        extract_palette_out.write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "color_count": len(pal_rgb),
                    "colors_hex": [rgb_to_hex(c) for c in pal_rgb],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_im.save(out_path, format="PNG")
    if used_external and working_path != src_path and working_path.exists():
        working_path.unlink()

    unique_after = len({(r, g, b) for r, g, b, a in final_im.getdata() if a >= 128})
    return {
        "status": "PASS",
        "used_external_fixer": used_external,
        "output_size": list(final_im.size),
        "unique_colors": unique_after,
        "remapped_pixels": remapped_px,
        "drift_ratio": round(drift_ratio, 4),
        "grid_info": grid_info,
        "output": str(out_path),
    }


CONCEPT_TIERS: Dict[str, Tuple[int, int]] = {
    "480x270": (480, 270),
    "640x360": (640, 360),
    "960x540": (960, 540),
}

CONCEPT_PROMPT_TEMPLATES: Dict[str, Dict[str, str]] = {
    "universal_formula": {
        "zh_note": "把【】里的内容替换成你的场景即可；核心是靠「中远景广角 + 门/人物约占画高 1/10」锁死 640×360 级精细像素密度，不要只写分辨率数字。",
        "prompt": (
            "[Scene subject, architecture, terrain, and time-of-day mood], "
            "fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, "
            "wide establishing shot in clean 3/4 top-down orthographic camera (~30 deg pitch, NO fish-eye), "
            "small detailed scale where a doorway or villager is ~1/10 of frame height, "
            "intricate roof tiles, fine stonework, layered foliage clusters, "
            "5 clear depth layers (far sky/horizon, distant silhouettes, flat walkable mid ground/water, "
            "separable hero landmarks, subtle foreground corner framing), "
            "clear directional key light + 3 to 6 distinct glowing light sources (warm windows/lanterns/neon signs), "
            "crisp 1px pixel edges, clean limited palette (<= 160 colors), "
            "NO chunky 8-bit/16-bit blocks, NO blurry oil painting, NO painterly anti-aliasing, NO UI or text overlays."
        ),
    },
    "pastoral_village_or_mill": {
        "zh_note": "水车磨坊 / 江南古镇 / 田园村落范例",
        "prompt": (
            "A serene twilight pixel-art watermill village beside a clear winding stream with an arched stone bridge, "
            "wooden waterwheel, timber-and-plaster mill house, weeping willow and roadside reeds, warm amber glowing windows "
            "and lantern reflections on water, sunset-to-blue-hour sky over distant mountains; "
            "fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, "
            "wide establishing 3/4 top-down orthographic view (~30 deg pitch), small detailed scale (doorway ~1/10 of frame height), "
            "intricate roof tiles and stone paving, crisp 1px edges, NO chunky 8-bit blocks, NO painterly blur, NO fish-eye."
        ),
    },
    "cyberpunk_rainy_alley": {
        "zh_note": "赛博朋克霓虹雨夜小巷范例",
        "prompt": (
            "A moody nocturnal cyberpunk backstreet alley with wet asphalt puddles reflecting cyan and magenta neon signs, "
            "noodle stall, overhead pipes, fire escapes, and layered distant megastructure skyline; "
            "fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, "
            "wide establishing 3/4 orthographic side-angled view, small detailed scale (stall doorway ~1/10 of frame height), "
            "crisp pixel brickwork and legible neon strokes, dark ambient base with distinct emissive signage, "
            "NO chunky 8-bit blocks, NO soft airbrush bloom, NO 3D render blur, NO fish-eye."
        ),
    },
    "forest_shrine_or_dungeon": {
        "zh_note": "森林神社 / 遗迹地牢范例",
        "prompt": (
            "An ancient mossy forest shrine clearing with carved stone steps, torii gate, sunlit canopy trees, "
            "stone lanterns with warm firelight, and a shallow stepping-stone brook; "
            "fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, "
            "wide establishing 3/4 top-down orthographic view (~30 deg pitch), small detailed scale (gate pillar height ~1/5, character ~1/10 of frame), "
            "fine leaf clusters and stone carvings, crisp 1px pixel edges, NO chunky 8-bit blocks, NO painterly blur."
        ),
    },
}


def check_concept_intake(
    src_path: Path,
    target_tier: str = "640x360",
    allow_wide_scroll: bool = False,
    min_density_ratio: float = 0.90,
    auto_fix_out: Optional[Path] = None,
    use_external_fixer: bool = True,
    external_fixer_fn=None,
) -> dict:
    """Two-stage hard Phase-1 concept art quality & pixel-density intake gate.

    Stage 1: Inspects aspect ratio, raw resolution, effective pixel grid, and crispness.
    Stage 2 (when `auto_fix_out` is supplied and failure is potentially repairable — e.g.
             blurry/mixel grid drift on a >= target-sized 16:9 image):
      - Priority 1: Runs official `Retro-Diffusion/pixel-art-fixer` (`pixelfixer --extract`) if installed.
      - Priority 2: Built-in grid snap + OKLab palette lock when a crisp >= target pitch was detected.
      - Re-runs the exact same strict intake gate on the repaired image!
        - If repaired true grid meets `target_tier` -> returns `CONCEPT_PASS_AFTER_FIX`.
        - If repaired true grid is STILL coarser than `target_tier` -> HARD REJECTS
          (`CONCEPT_REJECTED`) with regeneration prompt templates (NEVER fake-upscales!).
    """
    if target_tier in CONCEPT_TIERS:
        tw, th = CONCEPT_TIERS[target_tier]
    elif "x" in target_tier.lower():
        parts = target_tier.lower().split("x", 1)
        tw, th = int(parts[0]), int(parts[1])
    else:
        raise ValueError(f"Unsupported target tier '{target_tier}'; use 640x360, 480x270, 960x540, or WxH")

    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    grid_info = detect_pixel_grid(im)
    lw, lh = grid_info["logical_size"]
    px_pitch, py_pitch = grid_info["detected_pitch"]
    conf_x, conf_y = grid_info["confidence"]

    # Sample up to 64x36 grid to measure color-entropy (distinguishes crisp pixel art vs smooth painterly/photo!)
    rgb = im.convert("RGB")
    px = rgb.load()
    sx_step = max(1, w // 64)
    sy_step = max(1, h // 36)
    samples: List[Tuple[int, int, int]] = []
    for yy in range(0, h, sy_step):
        for xx in range(0, w, sx_step):
            samples.append(px[xx, yy])
    unique_ratio = len(set(samples)) / max(1, len(samples))

    reasons: List[dict] = []
    aspect = w / max(1.0, float(h))
    target_aspect = tw / max(1.0, float(th))

    # 1. Aspect ratio check (16:9 expected unless wide scrolling banner explicitly allowed)
    if allow_wide_scroll:
        if aspect < target_aspect - 0.08:
            reasons.append({
                "code": "ASPECT_RATIO_TOO_NARROW",
                "detail": f"Image aspect {aspect:.3f} ({w}x{h}) is narrower than target {target_aspect:.3f} ({tw}x{th}).",
            })
    else:
        if abs(aspect - target_aspect) > 0.08:
            extra = ""
            if abs(aspect - 1.60) <= 0.05:
                extra = " (Detected 16:10 aspect such as Steam Deck 1280x800; keep separate from 16:9 or add explicit vertical framing.)"
            reasons.append({
                "code": "ASPECT_RATIO_MISMATCH",
                "detail": f"Image aspect {aspect:.3f} ({w}x{h}) does not match target {tw}x{th} ({target_aspect:.3f}).{extra}",
            })

    # 2. Raw pixel dimensions too small
    if w < int(tw * min_density_ratio) or h < int(th * min_density_ratio):
        reasons.append({
            "code": "SOURCE_RESOLUTION_TOO_SMALL",
            "detail": f"Source resolution {w}x{h} is smaller than target tier {tw}x{th}; cannot invent missing pixel detail.",
        })

    # 3. True effective logical pixel density check (prevents coarse 320x180 / 480x270 masquerading as 640x360!)
    if lw < int(tw * min_density_ratio) or lh < int(th * min_density_ratio):
        reasons.append({
            "code": "EFFECTIVE_PIXEL_DENSITY_TOO_COARSE",
            "detail": (
                f"Detected effective pixel grid is {lw}x{lh} (pitch {px_pitch}x{py_pitch}px from {w}x{h}), "
                f"which is coarser than target tier {tw}x{th}. Upscaling {lw}x{lh} to {tw}x{th} will NOT add "
                f"roof-tile or leaf detail — regenerate a finer hi-bit concept OR explicitly confirm native tier {lw}x{lh}."
            ),
        })

    # 4. Non-pixel continuous-tone painting / blurry high-res render check
    if (
        px_pitch <= 1.05
        and py_pitch <= 1.05
        and max(conf_x, conf_y) < 1.35
        and (w > int(tw * 1.4) or h > int(th * 1.4))
        and unique_ratio > 0.78
    ):
        reasons.append({
            "code": "NON_PIXEL_OR_BLURRY_RENDER",
            "detail": (
                f"Source {w}x{h} has no detectable pixel grid (pitch 1.0, conf {conf_x}/{conf_y}) and very high "
                f"color entropy ({unique_ratio:.2%} unique colors in grid sample), indicating a smooth painting/photo "
                f"or heavily compressed JPEG pseudo-pixel image."
            ),
        })

    # Stage 2: Optional 1-pass auto-fix attempt ONLY for repairable grid/blur issues (NOT wrong aspect or tiny source!)
    reason_codes = {r["code"] for r in reasons}
    unfixable_codes = {"ASPECT_RATIO_MISMATCH", "ASPECT_RATIO_TOO_NARROW", "SOURCE_RESOLUTION_TOO_SMALL"}
    fix_attempt: Optional[dict] = None

    if auto_fix_out is not None and not (reason_codes & unfixable_codes):
        # Attempt auto-fix if (a) rejected solely due to NON_PIXEL_OR_BLURRY_RENDER or coarse grid,
        # OR (b) already passed as an upscaled multi-px concept (pitch > 1.0) and caller wants cleaned master output!
        needs_fix = (not len(reasons) == 0) or (px_pitch > 1.05 or py_pitch > 1.05)
        if needs_fix:
            fixer_fn = external_fixer_fn if external_fixer_fn is not None else try_external_pixel_art_fixer
            used_backend = "none"
            fixed_ready = False
            tmp_raw = auto_fix_out.with_suffix(".autofix_raw.png")

            if use_external_fixer:
                ok_ext, bname = fixer_fn(src_path, tmp_raw)
                if ok_ext and tmp_raw.is_file():
                    used_backend = bname
                    fixed_ready = True

            # Built-in fallback ONLY when we already detected a clean grid >= target tier (never fake-upscale!)
            if not fixed_ready and not reasons and (px_pitch > 1.05 or py_pitch > 1.05):
                snapped = snap_to_grid(im, (lw, lh), phase_offset=(grid_info["phase_offset"][0], grid_info["phase_offset"][1]))
                tmp_raw.parent.mkdir(parents=True, exist_ok=True)
                snapped.save(tmp_raw, format="PNG")
                used_backend = "builtin_grid_snap"
                fixed_ready = True

            if fixed_ready:
                # Re-gate the repaired image strictly (NO recursion: auto_fix_out=None!)
                recheck = check_concept_intake(
                    tmp_raw,
                    target_tier=target_tier,
                    allow_wide_scroll=allow_wide_scroll,
                    min_density_ratio=min_density_ratio,
                    auto_fix_out=None,
                )
                fix_attempt = {
                    "attempted": True,
                    "backend": used_backend,
                    "recheck_status": recheck["status"],
                    "recheck_logical_size": recheck["detected_logical_size"],
                    "recheck_reasons": recheck["rejection_reasons"],
                }
                if recheck["status"] == "CONCEPT_PASS":
                    # Lock palette <=256 + hard binary alpha cleanly into auto_fix_out!
                    clean_res = clean_pixel_asset(tmp_raw, auto_fix_out, max_colors=256, use_external_fixer=False)
                    if tmp_raw.exists():
                        tmp_raw.unlink()
                    recheck["status"] = "CONCEPT_PASS_AFTER_FIX" if reasons else "CONCEPT_PASS"
                    recheck["action"] = "PROCEED_TO_PHASE_1_LOCK"
                    recheck["auto_fix"] = {
                        **fix_attempt,
                        "fixed_output": str(auto_fix_out),
                        "unique_colors": clean_res.get("unique_colors"),
                    }
                    return recheck
                else:
                    if tmp_raw.exists():
                        tmp_raw.unlink()
                    # Repair proved the underlying art is still too coarse or invalid -> keep strict rejection!
                    reasons = recheck["rejection_reasons"]
                    lw, lh = recheck["detected_logical_size"]
                    px_pitch, py_pitch = recheck["detected_pitch"]
            else:
                fix_attempt = {
                    "attempted": True,
                    "backend": "none",
                    "note": (
                        "Retro-Diffusion/pixel-art-fixer (`pixelfixer`) not installed on PATH; "
                        "install via `git clone https://github.com/Retro-Diffusion/pixel-art-fixer && "
                        "pip install -e pixel-art-fixer/python` or use https://www.retrodiffusion.ai/tools/pixel-art-fixer"
                    ),
                }

    passed = len(reasons) == 0
    result: dict = {
        "status": "CONCEPT_PASS" if passed else "CONCEPT_REJECTED",
        "action": "PROCEED_TO_PHASE_1_LOCK" if passed else "STOP_AND_ASK_USER_TO_REGENERATE",
        "source_file": str(src_path),
        "source_size": [w, h],
        "source_aspect": round(aspect, 4),
        "target_tier": f"{tw}x{th}",
        "detected_logical_size": [lw, lh],
        "detected_pitch": [px_pitch, py_pitch],
        "pitch_confidence": [conf_x, conf_y],
        "sampled_unique_color_ratio": round(unique_ratio, 4),
        "pc_integer_scales": {
            "1080p_1920x1080": (1920 // tw if (1920 % tw == 0 and 1080 % th == 0) else None),
            "1440p_2560x1440": (2560 // tw if (2560 % tw == 0 and 1440 % th == 0) else None),
            "4k_3840x2160": (3840 // tw if (3840 % tw == 0 and 2160 % th == 0) else None),
            "steam_deck_1280x800_note": (
                "640x360 x2 = 1280x720 (40px top/bottom letterbox to keep exact 16:9 composition; "
                "extra vertical art needed to fill 16:10)"
                if (tw, th) == (640, 360)
                else "16:10 display requires explicit vertical framing or integer letterboxing"
            ),
        },
        "auto_fix": fix_attempt,
        "rejection_reasons": reasons,
    }
    if not passed:
        result["user_message_zh"] = (
            f"概念图未通过 Phase 1 准入检查（目标档位 {tw}x{th}，实测有效像素网格 {lw}x{lh}）："
            + "；".join(r["code"] for r in reasons)
            + "。请中断后续剥离，向用户展示下方提示词样板范例，请用户重新生成达标概念图后再继续"
            + (f"（或经用户明确确认改按原生 {lw}x{lh} 制作）。" if lw >= 320 and lh >= 180 else "。")
        )
        result["optional_pixel_fixer_tools"] = {
            "pixel_art_fixer_repo": "https://github.com/Retro-Diffusion/pixel-art-fixer",
            "pixel_art_fixer_online": "https://www.retrodiffusion.ai/tools/pixel-art-fixer",
            "image_to_pixel_repo": "https://github.com/Tezumie/Image-to-Pixel",
        }
        result["regeneration_prompt_templates"] = CONCEPT_PROMPT_TEMPLATES
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Pixel grid recovery, 2-stage concept intake gate, drift gate, palette lock & hard alpha")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=None, help="Output cleaned PNG (required unless --check-concept)")
    parser.add_argument("--check-concept", action="store_true", help="Run 2-stage Phase-1 concept intake gate (exits 2 on reject with prompt templates)")
    parser.add_argument("--auto-fix-out", type=Path, default=None, help="Optional output path: attempt 1-pass auto-fix via Retro-Diffusion/pixel-art-fixer (or builtin snap) then re-gate before deciding PASS/REJECT")
    parser.add_argument("--no-external-fixer", action="store_true", help="Disable external pixelfixer lookup during --auto-fix-out")
    parser.add_argument("--target-tier", default="640x360", help="Target PC 16:9 pixel tier for --check-concept (default: 640x360; also 480x270, 960x540, or WxH)")
    parser.add_argument("--allow-wide-scroll", action="store_true", help="Allow wider-than-16:9 scrolling concept banners (e.g. 1280x360)")
    parser.add_argument("--min-density-ratio", type=float, default=0.90, help="Min detected/target logical pixel ratio before rejecting as too coarse")
    parser.add_argument("--target-size", type=int, nargs=2, metavar=("W", "H"), default=None)
    parser.add_argument("--expected-size", type=int, nargs=2, metavar=("W", "H"), default=None)
    parser.add_argument("--max-drift", type=float, default=0.30)
    parser.add_argument("--palette-json", type=Path, default=None, help="Map pixels onto existing approved palette")
    parser.add_argument("--extract-palette", type=Path, default=None, help="Save extracted palette JSON")
    parser.add_argument("--max-colors", type=int, default=256, help="Max palette colors (default 256, preserves <=256 exact)")
    parser.add_argument("--use-pixel-art-fixer", action="store_true")
    args = parser.parse_args(argv)

    if args.check_concept:
        res = check_concept_intake(
            src_path=args.input,
            target_tier=args.target_tier,
            allow_wide_scroll=args.allow_wide_scroll,
            min_density_ratio=args.min_density_ratio,
            auto_fix_out=args.auto_fix_out,
            use_external_fixer=not args.no_external_fixer,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] in ("CONCEPT_PASS", "CONCEPT_PASS_AFTER_FIX") else 2

    if args.out is None:
        parser.error("--out is required unless --check-concept is specified")

    res = clean_pixel_asset(
        src_path=args.input,
        out_path=args.out,
        target_size=tuple(args.target_size) if args.target_size else None,
        expected_size=tuple(args.expected_size) if args.expected_size else None,
        max_drift_ratio=args.max_drift,
        palette_path=args.palette_json,
        extract_palette_out=args.extract_palette,
        max_colors=args.max_colors,
        use_external_fixer=args.use_pixel_art_fixer,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
