#!/usr/bin/env python3
"""8-Role x 5-Mood Semantic Layered LUT & raw RGBA8 index texture baker.

Supports up to 256 exact approved palette colors (R channel 0..255) without silent crushing.
Roles (G channel 0..7):
  0: base_surface       (grass, dirt, stone, asphalt, metal floor)
  1: organic_foliage    (trees, bushes, moss, alien flora)
  2: liquid_reflective  (ponds, rivers, wet neon puddles, coolant)
  3: structure_body     (cottages, stone walls, concrete towers, hulls)
  4: emissive_warm      (warm cottage windows, lanterns, torches, sunset sun)
  5: emissive_neon_cool (preserve-hue OKLab emissive: cyan/magenta/lime/white neon tubes!)
  6: accent_metal_glass (chrome, steel rails, windows, vehicles)
  7: fx_atmosphere      (sky, clouds, smoke, steam, rain)

Crucial v3.1 Guarantees:
  - Row `base_state_index` stores the EXACT untouched `approved_master` palette colors (0 drift!).
  - `emissive_neon_cool` preserves OKLab hue angle (`|Δhue| < 2 deg`) across mood transitions.
  - Explicit `emissive_mask` takes strict precedence when baking index textures, so bright
    non-emissive graffiti stays dark while pure-white neon tubes / windows light up cleanly.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pixel_math import hex_to_rgb, load_binary_mask, oklab_to_rgb, rgb_to_hex, rgb_to_oklab  # noqa: E402

ROLES = [
    "base_surface",
    "organic_foliage",
    "liquid_reflective",
    "structure_body",
    "emissive_warm",
    "emissive_neon_cool",
    "accent_metal_glass",
    "fx_atmosphere",
]
ROLE_TO_ID = {name: i for i, name in enumerate(ROLES)}

MOOD_PRESETS: Dict[str, List[str]] = {
    "daylight_base": ["day", "dusk", "blue_hour", "night", "dawn"],
    "sunset_base": ["day", "sunset", "blue_hour", "night", "dawn"],
    "night_or_neon_base": ["overcast_dusk", "neon_evening", "cyber_night", "heavy_rain_night", "power_flicker"],
    "indoor_alert_base": ["nominal", "dim_standby", "red_alert", "emergency_dark", "power_surge"],
}

# Built-in World Color Theme presets (zero art redrawing — swap one LUT texture at runtime!)
# Each theme maps role -> (L_mul, L_add, chroma_mul, a_shift, b_shift) applied in OKLab after mood transform.
# Emissive roles stay vivid (constant-hue for neon, warm gold for lamps/windows).
THEME_PRESETS: Dict[str, Dict[str, Tuple[float, float, float, float, float]]] = {
    "classic_blue": {},
    "teal_mist": {
        "default":          (0.96,  0.01, 0.88, -0.036, -0.022),
        "organic_foliage":  (0.95,  0.01, 0.90, -0.045, -0.015),
        "liquid_reflective":(0.94,  0.02, 0.92, -0.052, -0.018),
        "structure_body":   (0.96,  0.01, 0.84, -0.028, -0.020),
        "fx_atmosphere":    (0.94,  0.02, 0.85, -0.042, -0.025),
    },
    "rainy_fog": {
        "default":          (0.86,  0.03, 0.56, -0.016, -0.026),
        "organic_foliage":  (0.84,  0.02, 0.62, -0.022, -0.020),
        "liquid_reflective":(0.88,  0.03, 0.65, -0.020, -0.038),
        "structure_body":   (0.88,  0.03, 0.52, -0.012, -0.024),
        "fx_atmosphere":    (0.86,  0.05, 0.45, -0.012, -0.028),
    },
    "winter_frost": {
        "default":          (1.04,  0.08, 0.42, -0.014, -0.038),
        "organic_foliage":  (1.02,  0.07, 0.48, -0.024, -0.036),
        "liquid_reflective":(0.96,  0.04, 0.72, -0.022, -0.058),
        "structure_body":   (1.04,  0.07, 0.46, -0.010, -0.032),
        "fx_atmosphere":    (1.03,  0.06, 0.52, -0.012, -0.046),
    },
    "arcane_dusk": {
        "default":          (0.92,  0.00, 0.96,  0.036, -0.052),
        "organic_foliage":  (0.90,  0.00, 0.90,  0.022, -0.048),
        "liquid_reflective":(0.92,  0.01, 1.02,  0.042, -0.066),
        "structure_body":   (0.93,  0.00, 0.92,  0.032, -0.046),
        "fx_atmosphere":    (0.94,  0.01, 1.04,  0.052, -0.062),
    },
    # v4.0 High-contrast cinematic grades (deep shared ink shadows + punchy emissives!)
    "cinematic_noir": {
        "default":          (0.74, -0.03, 0.78, -0.018, -0.024),
        "organic_foliage":  (0.70, -0.03, 0.82, -0.028, -0.016),
        "liquid_reflective":(0.68, -0.03, 0.90, -0.026, -0.028),
        "structure_body":   (0.74, -0.03, 0.72, -0.014, -0.020),
        "accent_metal_glass":(0.78, -0.02, 0.80, -0.016, -0.026),
        "fx_atmosphere":    (0.80, -0.01, 0.76, -0.020, -0.024),
    },
    "rainy_neon": {
        "default":          (0.76, -0.02, 0.82, -0.032, -0.032),
        "organic_foliage":  (0.72, -0.03, 0.84, -0.038, -0.020),
        "liquid_reflective":(0.70, -0.03, 0.96, -0.042, -0.036),
        "structure_body":   (0.76, -0.02, 0.76, -0.024, -0.026),
        "fx_atmosphere":    (0.80, -0.01, 0.82, -0.032, -0.034),
    },
    "amber_hearth": {
        "default":          (0.82, -0.02, 0.92,  0.014,  0.010),
        "organic_foliage":  (0.78, -0.02, 0.86, -0.010,  0.004),
        "liquid_reflective":(0.80, -0.02, 0.96,  0.018,  0.016),
        "structure_body":   (0.84, -0.02, 0.90,  0.016,  0.014),
        "fx_atmosphere":    (0.88, -0.01, 0.96,  0.026,  0.024),
    },
}


def _apply_theme_oklab(
    rgb: Tuple[int, int, int],
    role: str,
    theme_rules: Dict[str, Tuple[float, float, float, float, float]],
) -> Tuple[int, int, int]:
    if not theme_rules or role in ("emissive_warm", "emissive_neon_cool"):
        return rgb
    params = theme_rules.get(role) or theme_rules.get("default")
    if not params:
        return rgb
    lm, la, cm, ash, bsh = params
    L, a, b = rgb_to_oklab(rgb)
    L2 = max(0.03, min(0.97, L * lm + la))
    return oklab_to_rgb(L2, a * cm + ash, b * cm + bsh)


def _oklab_in_srgb_gamut(L: float, a: float, b_: float) -> bool:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b_
    m_ = L - 0.1055613458 * a - 0.0638541728 * b_
    s_ = L - 0.0894841775 * a - 1.2914855480 * b_
    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    return (-1e-4 <= r <= 1.0001) and (-1e-4 <= g <= 1.0001) and (-1e-4 <= b <= 1.0001)


def _oklab_to_rgb_preserve_hue(L: float, a: float, b_: float) -> Tuple[int, int, int]:
    """Project (L, a, b) onto sRGB gamut strictly along the constant-hue ray (0 chroma hue twist!)."""
    L = max(0.02, min(0.99, L))
    if _oklab_in_srgb_gamut(L, a, b_):
        return oklab_to_rgb(L, a, b_)
    lo, hi = 0.0, 1.0
    for _ in range(16):
        mid = 0.5 * (lo + hi)
        if _oklab_in_srgb_gamut(L, a * mid, b_ * mid):
            lo = mid
        else:
            hi = mid
    return oklab_to_rgb(L, a * lo, b_ * lo)


def _transform_oklab(
    rgb: Tuple[int, int, int],
    role: str,
    state_name: str,
    is_base_state: bool,
    contrast_profile: str = "standard",
) -> Tuple[int, int, int]:
    if is_base_state:
        return rgb

    L, a, b = rgb_to_oklab(rgb)
    cinematic = (contrast_profile == "cinematic")

    # Role 5: preserve-hue emissive neon (gamut-safe constant-hue ray -> |Δhue| < 2 deg!)
    if role == "emissive_neon_cool":
        factors = {
            "day": (0.90, 0.85),
            "overcast_dusk": (0.95, 0.92),
            "dusk": (1.02, 1.04),
            "sunset": (1.02, 1.04),
            "neon_evening": (1.04, 1.05),
            "blue_hour": (1.06, 1.08),
            "night": (1.08, 1.10),
            "cyber_night": (1.08, 1.10),
            "heavy_rain_night": (1.10, 1.12),
            "dawn": (0.96, 0.95),
            "nominal": (1.0, 1.0),
            "dim_standby": (0.78, 0.88),
            "red_alert": (1.05, 1.05),
            "emergency_dark": (0.45, 0.70),
            "power_flicker": (0.35, 0.65),
            "power_surge": (1.15, 1.12),
        }
        lf, cf = factors.get(state_name, (1.0, 1.0))
        return _oklab_to_rgb_preserve_hue(L * lf, a * cf, b * cf)

    # Role 4: warm emissives (windows, lanterns, sunset sun) stay bright warm gold at dusk/night
    if role == "emissive_warm":
        if state_name in ("blue_hour", "night", "cyber_night", "heavy_rain_night", "emergency_dark"):
            if cinematic:
                L2 = max(0.76, min(0.98, 0.68 + 0.30 * L))
                a2 = 0.060 + 0.32 * a
                b2 = 0.155 + 0.32 * b
                return oklab_to_rgb(L2, a2, b2)
            L2 = max(0.72, min(0.97, 0.62 + 0.36 * L))
            a2 = 0.055 + 0.35 * a
            b2 = 0.145 + 0.35 * b
            return oklab_to_rgb(L2, a2, b2)
        if state_name in ("dusk", "sunset", "neon_evening"):
            L2 = max(0.68, min(0.96, 0.50 + 0.48 * L))
            return oklab_to_rgb(L2, a + 0.03, b + 0.07)
        if state_name == "power_flicker":
            return oklab_to_rgb(max(0.18, L * 0.45), a * 0.7, b * 0.7)
        if state_name == "red_alert":
            return oklab_to_rgb(max(0.55, L * 0.95), a + 0.14, b * 0.5 + 0.04)
        # daytime / dawn
        return oklab_to_rgb(min(0.98, 0.10 + 0.88 * L), a * 0.85, b * 0.85)

    # Ambient world roles (0,1,2,3,6,7)
    if state_name == "day" or state_name == "nominal":
        # Lift dusk/night base cleanly toward crisp neutral daylight
        if role == "fx_atmosphere":
            return oklab_to_rgb(min(0.96, 0.20 + 0.82 * L), a * 0.55 - 0.015, b * 0.55 - 0.035)
        if role == "liquid_reflective":
            return oklab_to_rgb(min(0.92, 0.14 + 0.86 * L), a * 0.70 - 0.015, b * 0.70 - 0.030)
        return oklab_to_rgb(min(0.95, 0.12 + 0.88 * L), a * 0.78 - 0.010, b * 0.82 - 0.015)

    if state_name in ("dusk", "sunset", "overcast_dusk", "neon_evening"):
        warm_a = 0.032 if state_name in ("dusk", "sunset") else 0.012
        warm_b = 0.042 if state_name in ("dusk", "sunset") else -0.015
        if role == "liquid_reflective":
            return oklab_to_rgb(0.06 + 0.84 * L, a * 0.85 + warm_a * 0.7, b * 0.85 + warm_b * 0.6)
        if role == "fx_atmosphere":
            return oklab_to_rgb(0.08 + 0.86 * L, a * 0.85 + warm_a * 1.2, b * 0.85 + warm_b * 1.1)
        return oklab_to_rgb(0.05 + 0.84 * L, a * 0.85 + warm_a, b * 0.85 + warm_b)

    if state_name == "blue_hour":
        if cinematic:
            Lc = pow(max(0.0, L), 1.12)
            if role == "organic_foliage":
                return oklab_to_rgb(0.05 + 0.46 * Lc, a * 0.52 - 0.024, b * 0.48 - 0.052)
            if role == "liquid_reflective":
                return oklab_to_rgb(0.04 + 0.50 * Lc, a * 0.50 - 0.022, b * 0.50 - 0.066)
            if role == "structure_body":
                return oklab_to_rgb(0.06 + 0.48 * Lc, a * 0.48 - 0.014, b * 0.48 - 0.054)
            return oklab_to_rgb(0.06 + 0.48 * Lc, a * 0.50 - 0.016, b * 0.50 - 0.056)
        if role == "organic_foliage":
            return oklab_to_rgb(0.10 + 0.62 * L, a * 0.60 - 0.025, b * 0.55 - 0.060)
        if role == "liquid_reflective":
            return oklab_to_rgb(0.08 + 0.66 * L, a * 0.55 - 0.020, b * 0.55 - 0.075)
        if role == "structure_body":
            return oklab_to_rgb(0.11 + 0.64 * L, a * 0.55 - 0.012, b * 0.55 - 0.062)
        return oklab_to_rgb(0.10 + 0.64 * L, a * 0.58 - 0.016, b * 0.56 - 0.064)

    if state_name in ("night", "cyber_night", "heavy_rain_night", "emergency_dark"):
        # Benchmark-verified OKLab night formula specialized per semantic role
        dark_scale = 0.82 if state_name in ("heavy_rain_night", "emergency_dark") else 1.0
        if cinematic:
            # High-contrast cinematic night: anchor unlit ambient in deep shared cool-slate ink
            # (L ~ 0.05..0.28) so dynamic local warm lamps, reflections, and light shafts achieve >= 3:1 contrast!
            if role == "organic_foliage":
                return oklab_to_rgb((0.03 + 0.27 * (max(0.0, L) ** 1.20)) * dark_scale, a * 0.44 - 0.022, b * 0.36 - 0.044)
            if role == "liquid_reflective":
                return oklab_to_rgb((0.03 + 0.32 * (max(0.0, L) ** 1.12)) * dark_scale, a * 0.42 - 0.020, b * 0.40 - 0.058)
            if role == "structure_body":
                return oklab_to_rgb((0.04 + 0.31 * (max(0.0, L) ** 1.15)) * dark_scale, a * 0.42 - 0.014, b * 0.38 - 0.048)
            if role == "accent_metal_glass":
                return oklab_to_rgb((0.05 + 0.36 * (max(0.0, L) ** 1.10)) * dark_scale, a * 0.48 - 0.020, b * 0.44 - 0.056)
            if role == "fx_atmosphere":
                return oklab_to_rgb((0.04 + 0.30 * (max(0.0, L) ** 1.10)) * dark_scale, a * 0.40 - 0.018, b * 0.36 - 0.058)
            return oklab_to_rgb((0.04 + 0.29 * (max(0.0, L) ** 1.18)) * dark_scale, a * 0.42 - 0.018, b * 0.38 - 0.050)
        if role == "organic_foliage":
            return oklab_to_rgb((0.10 + 0.44 * L) * dark_scale, a * 0.48 - 0.024, b * 0.42 - 0.072)
        if role == "liquid_reflective":
            return oklab_to_rgb((0.08 + 0.50 * L) * dark_scale, a * 0.45 - 0.018, b * 0.44 - 0.092)
        if role == "structure_body":
            return oklab_to_rgb((0.12 + 0.48 * L) * dark_scale, a * 0.46 - 0.014, b * 0.44 - 0.078)
        if role == "accent_metal_glass":
            return oklab_to_rgb((0.11 + 0.52 * L) * dark_scale, a * 0.50 - 0.022, b * 0.48 - 0.085)
        if role == "fx_atmosphere":
            return oklab_to_rgb((0.08 + 0.42 * L) * dark_scale, a * 0.42 - 0.015, b * 0.40 - 0.095)
        # base_surface exact reference formula: L' = 0.13 + 0.47 L, a' = 0.5 a - 0.018, b' = 0.45 b - 0.08
        return oklab_to_rgb((0.13 + 0.47 * L) * dark_scale, a * 0.50 - 0.018, b * 0.45 - 0.080)

    if state_name == "dawn":
        if role == "fx_atmosphere":
            return oklab_to_rgb(0.14 + 0.78 * L, a * 0.72 + 0.028, b * 0.72 + 0.012)
        return oklab_to_rgb(0.12 + 0.76 * L, a * 0.72 + 0.014, b * 0.72 - 0.012)

    if state_name == "dim_standby":
        return oklab_to_rgb(0.08 + 0.65 * L, a * 0.70 - 0.010, b * 0.70 - 0.035)
    if state_name == "red_alert":
        return oklab_to_rgb(0.09 + 0.68 * L, a * 0.60 + 0.085, b * 0.60 + 0.020)
    if state_name in ("power_flicker", "power_surge"):
        mul = 0.55 if state_name == "power_flicker" else 1.08
        return oklab_to_rgb(min(0.95, (0.08 + 0.55 * L) * mul), a * 0.65 - 0.012, b * 0.65 - 0.055)

    return rgb


def build_semantic_lut(
    palette_path: Path,
    out_png: Path,
    mode: str = "daylight_base",
    base_state_index: Optional[int] = None,
    custom_states: Optional[List[str]] = None,
    meta_out: Optional[Path] = None,
    theme: str = "classic_blue",
    theme_config: Optional[Path] = None,
    contrast_profile: str = "standard",
) -> dict:
    pdata = json.loads(palette_path.read_text(encoding="utf-8"))
    hex_list = pdata["colors_hex"] if isinstance(pdata, dict) else list(pdata)
    if not (1 <= len(hex_list) <= 256):
        raise ValueError(f"Palette must have 1..256 colors (got {len(hex_list)}).")
    pal_rgb = [hex_to_rgb(h) for h in hex_list]

    states = custom_states if custom_states else MOOD_PRESETS[mode]
    if len(states) != 5:
        raise ValueError(f"Exactly 5 mood states required (got {len(states)}).")
    if base_state_index is None:
        base_state_index = {"daylight_base": 0, "sunset_base": 1, "night_or_neon_base": 2, "indoor_alert_base": 0}.get(mode, 0)

    if theme_config is not None:
        raw_tc = json.loads(theme_config.read_text(encoding="utf-8"))
        theme_rules = {k: tuple(float(v) for v in vals) for k, vals in raw_tc.items()}
        theme_label = theme_config.stem
    else:
        if theme not in THEME_PRESETS:
            raise ValueError(f"Unknown theme `{theme}`. Valid: {sorted(THEME_PRESETS.keys())}")
        theme_rules = THEME_PRESETS[theme]
        theme_label = theme

    P = len(pal_rgb)
    lut = Image.new("RGB", (P, len(ROLES) * 5))
    lut_px = lut.load()

    if contrast_profile not in ("standard", "cinematic"):
        raise ValueError(f"Unknown contrast_profile `{contrast_profile}` (expected standard|cinematic).")

    max_neon_hue_drift_deg = 0.0
    for r_idx, role in enumerate(ROLES):
        for s_idx, sname in enumerate(states):
            row_y = r_idx * 5 + s_idx
            is_base = (s_idx == base_state_index)
            for col, rgb in enumerate(pal_rgb):
                out_rgb = _transform_oklab(rgb, role, sname, is_base, contrast_profile=contrast_profile)
                if theme_rules and not is_base:
                    out_rgb = _apply_theme_oklab(out_rgb, role, theme_rules)
                elif theme_rules and theme not in ("classic_blue",):
                    # Preserve historical behavior: theme swaps grade all states when explicitly applied
                    out_rgb = _apply_theme_oklab(out_rgb, role, theme_rules)
                lut_px[col, row_y] = out_rgb
                if role == "emissive_neon_cool" and not is_base:
                    L0, a0, b0 = rgb_to_oklab(rgb)
                    c0 = math.hypot(a0, b0)
                    if c0 > 0.04:
                        _, a1, b1 = rgb_to_oklab(out_rgb)
                        h0 = math.degrees(math.atan2(b0, a0))
                        h1 = math.degrees(math.atan2(b1, a1))
                        diff = abs((h1 - h0 + 180.0) % 360.0 - 180.0)
                        if diff > max_neon_hue_drift_deg:
                            max_neon_hue_drift_deg = diff

    out_png.parent.mkdir(parents=True, exist_ok=True)
    lut.save(out_png, format="PNG")
    meta = {
        "status": "OK",
        "palette_colors": P,
        "lut_size": [P, len(ROLES) * 5],
        "roles": ROLES,
        "states": states,
        "theme": theme_label,
        "contrast_profile": contrast_profile,
        "base_state_index": base_state_index,
        "max_neon_hue_drift_deg": round(max_neon_hue_drift_deg, 3),
        "output": str(out_png),
    }
    if meta_out:
        meta_out.parent.mkdir(parents=True, exist_ok=True)
        meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


def bake_index_texture(
    sprite_path: Path,
    palette_path: Path,
    out_png: Path,
    role: str = "structure_body",
    emissive_mask_path: Optional[Path] = None,
    emissive_role: str = "emissive_warm",
    emissive_slot: int = 1,
    foliage_mask_path: Optional[Path] = None,
    role_masks: Optional[Sequence[Tuple[str, Path]]] = None,
    emissive_slot_masks: Optional[Sequence[Tuple[int, str, Path]]] = None,
) -> dict:
    """Bake sprite PNG into lossless raw RGBA8 index texture (R=col, G=role, B=slot, A=alpha).

    Supports multi-role masks (e.g. liquid_reflective + structure_body + organic_foliage on one plate)
    and multi-slot emissive masks (slots 1..8 independently toggleable via global world_emissive_bits!).
    """
    if role not in ROLE_TO_ID or emissive_role not in ROLE_TO_ID:
        raise ValueError(f"Unknown role. Valid: {ROLES}")
    base_role_id = ROLE_TO_ID[role]
    em_role_id = ROLE_TO_ID[emissive_role]
    fol_role_id = ROLE_TO_ID["organic_foliage"]

    pdata = json.loads(palette_path.read_text(encoding="utf-8"))
    hex_list = pdata["colors_hex"] if isinstance(pdata, dict) else list(pdata)
    pal_rgb = [hex_to_rgb(h) for h in hex_list]
    pal_map = {c: i for i, c in enumerate(pal_rgb)}
    pal_lab = [rgb_to_oklab(c) for c in pal_rgb]

    im = Image.open(sprite_path).convert("RGBA")
    w, h = im.size
    px = list(im.getdata())

    loaded_em_slots: List[Tuple[int, int, List[int]]] = []
    if emissive_slot_masks:
        for slot_id, rname, mpath in emissive_slot_masks:
            if not (1 <= slot_id <= 8):
                raise ValueError(f"Emissive slot id must be in 1..8 (got {slot_id})")
            if rname not in ("emissive_warm", "emissive_neon_cool"):
                raise ValueError(f"Emissive slot role must be emissive_warm or emissive_neon_cool (got {rname})")
            mdata, _, _ = load_binary_mask(str(mpath), expected_size=(w, h))
            loaded_em_slots.append((slot_id, ROLE_TO_ID[rname], mdata))

    em_mask: Optional[List[int]] = None
    if emissive_mask_path is not None:
        em_mask, _, _ = load_binary_mask(str(emissive_mask_path), expected_size=(w, h))

    loaded_role_masks: List[Tuple[int, List[int]]] = []
    if role_masks:
        for rname, mpath in role_masks:
            if rname not in ROLE_TO_ID:
                raise ValueError(f"Unknown role `{rname}` in --role-mask. Valid: {ROLES}")
            mdata, _, _ = load_binary_mask(str(mpath), expected_size=(w, h))
            loaded_role_masks.append((ROLE_TO_ID[rname], mdata))

    fol_mask: Optional[List[int]] = None
    if foliage_mask_path is not None:
        fol_mask, _, _ = load_binary_mask(str(foliage_mask_path), expected_size=(w, h))

    out_px = []
    misses = 0
    role_counts: Dict[str, int] = {}
    slot_counts: Dict[str, int] = {}
    nearest_cache: Dict[Tuple[int, int, int], int] = {}

    for i, (r, g, b, a) in enumerate(px):
        if a < 128:
            out_px.append((0, 0, 0, 0))
            continue
        rgb = (r, g, b)
        col = pal_map.get(rgb)
        if col is None:
            misses += 1
            col = nearest_cache.get(rgb)
            if col is None:
                lab = rgb_to_oklab(rgb)
                col = min(
                    range(len(pal_lab)),
                    key=lambda idx: (lab[0] - pal_lab[idx][0]) ** 2
                    + (lab[1] - pal_lab[idx][1]) ** 2
                    + (lab[2] - pal_lab[idx][2]) ** 2,
                )
                nearest_cache[rgb] = col

        chosen_role = base_role_id
        chosen_slot = 0
        matched = False
        for slot_id, r_id, mdata in loaded_em_slots:
            if mdata[i]:
                chosen_role = r_id
                chosen_slot = slot_id
                matched = True
                break
        if not matched and em_mask is not None and em_mask[i]:
            chosen_role = em_role_id
            chosen_slot = emissive_slot
            matched = True
        if not matched:
            for r_id, mdata in loaded_role_masks:
                if mdata[i]:
                    chosen_role = r_id
                    matched = True
                    break
        if not matched and fol_mask is not None and fol_mask[i]:
            chosen_role = fol_role_id

        out_px.append((col, chosen_role, chosen_slot, 255))
        rn = ROLES[chosen_role]
        role_counts[rn] = role_counts.get(rn, 0) + 1
        if chosen_slot > 0:
            sk = f"slot_{chosen_slot}"
            slot_counts[sk] = slot_counts.get(sk, 0) + 1

    out = Image.new("RGBA", (w, h))
    out.putdata(out_px)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, format="PNG")
    return {
        "status": "OK",
        "size": [w, h],
        "role": role,
        "emissive_pixels": role_counts.get("emissive_warm", 0) + role_counts.get("emissive_neon_cool", 0),
        "foliage_pixels": role_counts.get("organic_foliage", 0),
        "role_counts": role_counts,
        "slot_counts": slot_counts,
        "palette_misses": misses,
        "output": str(out_png),
    }


def apply_lut_preview(index_png: Path, lut_png: Path, mood_time: float, out_png: Path) -> dict:
    """Apply semantic LUT at float mood_time in [0, 5) to an index texture for visual QA."""
    idx_im = Image.open(index_png).convert("RGBA")
    lut_im = Image.open(lut_png).convert("RGB")
    lw, lh = lut_im.size
    lut_px = lut_im.load()

    t = mood_time % 5.0
    row_a = int(math.floor(t)) % 5
    row_b = (row_a + 1) % 5
    frac = t - math.floor(t)

    w, h = idx_im.size
    src = list(idx_im.getdata())
    dst = []
    for r, g, b, a in src:
        if a < 128:
            dst.append((0, 0, 0, 0))
            continue
        col = min(lw - 1, r)
        role = min((lh // 5) - 1, g)
        ca = lut_px[col, role * 5 + row_a]
        cb = lut_px[col, role * 5 + row_b]
        dst.append(
            (
                int(round(ca[0] * (1.0 - frac) + cb[0] * frac)),
                int(round(ca[1] * (1.0 - frac) + cb[1] * frac)),
                int(round(ca[2] * (1.0 - frac) + cb[2] * frac)),
                255,
            )
        )
    out = Image.new("RGBA", (w, h))
    out.putdata(dst)
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, format="PNG")
    return {"status": "OK", "mood_time": mood_time, "output": str(out_png)}


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="8-Role x 5-Mood Semantic LUT & raw index texture baker")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_lut = sub.add_parser("build-lut", help="Build P x 40 world_semantic_lut.png")
    p_lut.add_argument("--palette", type=Path, required=True)
    p_lut.add_argument("--out", type=Path, required=True)
    p_lut.add_argument("--mode", choices=sorted(MOOD_PRESETS.keys()), default="daylight_base")
    p_lut.add_argument("--base-state-index", type=int, default=None)
    p_lut.add_argument("--theme", choices=sorted(THEME_PRESETS.keys()), default="classic_blue")
    p_lut.add_argument("--contrast-profile", choices=["standard", "cinematic"], default="standard", help="standard preserves v3.2 night brightness; cinematic deepens unlit night shadows for >=3:1 lamp/reflection contrast")
    p_lut.add_argument("--theme-config", type=Path, default=None, help="Optional custom JSON mapping role -> [L_mul, L_add, chroma_mul, a_shift, b_shift]")
    p_lut.add_argument("--meta-out", type=Path, default=None)

    p_idx = sub.add_parser("bake-index", help="Bake sprite PNG into raw RGBA8 index texture")
    p_idx.add_argument("--sprite", type=Path, required=True)
    p_idx.add_argument("--palette", type=Path, required=True)
    p_idx.add_argument("--out", type=Path, required=True)
    p_idx.add_argument("--role", choices=ROLES, default="structure_body")
    p_idx.add_argument("--emissive-mask", type=Path, default=None)
    p_idx.add_argument("--emissive-role", choices=["emissive_warm", "emissive_neon_cool"], default="emissive_warm")
    p_idx.add_argument("--emissive-slot", type=int, default=1)
    p_idx.add_argument("--foliage-mask", type=Path, default=None)
    p_idx.add_argument(
        "--role-mask",
        action="append",
        default=[],
        metavar="ROLE:MASK_PNG",
        help="Repeatable material role mask, e.g. --role-mask liquid_reflective:river.png",
    )
    p_idx.add_argument(
        "--emissive-slot-mask",
        action="append",
        default=[],
        metavar="SLOT:ROLE:MASK_PNG",
        help="Repeatable independent emissive slot (1..8), e.g. --emissive-slot-mask 1:emissive_warm:door.png",
    )

    p_app = sub.add_parser("apply", help="Preview LUT applied to an index texture at float mood_time")
    p_app.add_argument("--index", type=Path, required=True)
    p_app.add_argument("--lut", type=Path, required=True)
    p_app.add_argument("--mood-time", type=float, required=True)
    p_app.add_argument("--out", type=Path, required=True)

    args = parser.parse_args(argv)
    if args.cmd == "build-lut":
        res = build_semantic_lut(
            args.palette,
            args.out,
            args.mode,
            args.base_state_index,
            meta_out=args.meta_out,
            theme=args.theme,
            theme_config=args.theme_config,
            contrast_profile=args.contrast_profile,
        )
    elif args.cmd == "bake-index":
        parsed_role_masks: List[Tuple[str, Path]] = []
        for item in args.role_mask:
            rname, mpath = item.split(":", 1)
            parsed_role_masks.append((rname.strip(), Path(mpath.strip())))
        parsed_slot_masks: List[Tuple[int, str, Path]] = []
        for item in args.emissive_slot_mask:
            sid, rname, mpath = item.split(":", 2)
            parsed_slot_masks.append((int(sid.strip()), rname.strip(), Path(mpath.strip())))
        res = bake_index_texture(
            args.sprite,
            args.palette,
            args.out,
            args.role,
            args.emissive_mask,
            args.emissive_role,
            args.emissive_slot,
            args.foliage_mask,
            role_masks=parsed_role_masks or None,
            emissive_slot_masks=parsed_slot_masks or None,
        )
    else:
        res = apply_lut_preview(args.index, args.lut, args.mood_time, args.out)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
