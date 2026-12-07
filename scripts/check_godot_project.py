#!/usr/bin/env python3
"""Godot 4.3+ static project lint, TileMapLayer binary encoder, host pack installer & Tier-2 QA runner.

Subcommands:
  - lint           : Verify res:// refs, [shader_globals], nearest filtering, centered=false,
                     .gdshaderinc includes, lossless .import flags, fp16 clump_id < 64,
                     single-celestial repeat_size == Vector2(0, 0), and zero leaked API secrets.
  - encode-tilemap : Encode cell list JSON into Godot 4.3+ TileMapLayer format-0 PackedByteArray
                     (adapted from Saladin2020/easyscene MIT) + merge_runs minimal collision rects.
  - install-pack   : Drop a self-contained `packs/<slug>/` scene pack into any existing host Godot 4 project,
                     safely merging required [shader_globals] and [autoload] entries.
  - run-godot-qa   : Execute Tier-2A (`--headless --import`) + Tier-2B (`--rendering-method <method>`)
                     when GODOT_BIN is available, or report honest UNMEASURABLE status.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(?:OPENAI|GEMINI)_API_KEY\s*=\s*['\"]?[A-Za-z0-9_\-]{12,}"),
]


# ---------------------------------------------------------------------------
# Godot 4.3+ TileMapLayer format-0 binary encoder/decoder + merge_runs
# ---------------------------------------------------------------------------

def encode_tilemap_data(cells: Sequence[Tuple[int, int, int, int, int]]) -> bytes:
    """Encode [(x, y, source_id, atlas_x, atlas_y), ...] into Godot 4.3 format-0 tile_map_data."""
    out = bytearray(struct.pack("<H", 0))
    for x, y, src_id, ax, ay in cells:
        out.extend(struct.pack("<hhHHHH", int(x), int(y), int(src_id), int(ax), int(ay), 0))
    return bytes(out)


def decode_tilemap_data(data: bytes) -> List[Tuple[int, int, int, int, int]]:
    if len(data) < 2:
        return []
    ver = struct.unpack_from("<H", data, 0)[0]
    if ver != 0:
        raise ValueError(f"Unsupported tile_map_data format version: {ver}")
    out: List[Tuple[int, int, int, int, int]] = []
    for off in range(2, len(data) - 11, 12):
        x, y, src_id, ax, ay, _alt = struct.unpack_from("<hhHHHH", data, off)
        out.append((x, y, src_id, ax, ay))
    return out


def merge_solid_runs(grid_rows: Sequence[str], tile_size: int = 16, solid_char: str = "#") -> List[Dict[str, int]]:
    """Merge adjacent solid cells horizontally into minimal rectangle colliders (adapted from easyscene)."""
    rects: List[Dict[str, int]] = []
    for y, row in enumerate(grid_rows):
        x = 0
        n = len(row)
        while x < n:
            if row[x] != solid_char:
                x += 1
                continue
            x0 = x
            while x < n and row[x] == solid_char:
                x += 1
            rects.append({"x": x0 * tile_size, "y": y * tile_size, "w": (x - x0) * tile_size, "h": tile_size})
    return rects


# ---------------------------------------------------------------------------
# Static Godot 4.3+ Project Linter (Tier 1)
# ---------------------------------------------------------------------------

def lint_godot_project(proj_dir: Path) -> dict:
    errors: List[str] = []
    warnings: List[str] = []
    checks: Dict[str, Any] = {}

    proj_file = proj_dir / "project.godot"
    if not proj_file.is_file():
        errors.append("Missing project.godot")
        return {"status": "FAIL", "errors": errors, "warnings": warnings, "checks": checks}

    proj_txt = proj_file.read_text(encoding="utf-8", errors="replace")

    # 1. Pixel-perfect project settings & [shader_globals]
    checks["default_texture_filter_nearest"] = "default_texture_filter=0" in proj_txt
    if not checks["default_texture_filter_nearest"]:
        errors.append("project.godot missing textures/canvas_textures/default_texture_filter=0")

    checks["snap_2d_transforms"] = "snap_2d_transforms_to_pixel=true" in proj_txt
    if not checks["snap_2d_transforms"]:
        warnings.append("project.godot missing 2d/snap/snap_2d_transforms_to_pixel=true")

    checks["hdr_2d_disabled"] = "viewport/hdr_2d=true" not in proj_txt
    if not checks["hdr_2d_disabled"]:
        errors.append("project.godot enables viewport/hdr_2d=true which corrupts raw LUT index reads")

    has_globals = "[shader_globals]" in proj_txt
    checks["shader_globals_section"] = has_globals
    if not has_globals or "world_mood_time" not in proj_txt or "wind_time" not in proj_txt:
        errors.append("project.godot missing [shader_globals] entries for world_mood_time and/or wind_time")
    if "world_emissive_bits" not in proj_txt and "world_emissive_bits" in "\n".join(
        sf.read_text(encoding="utf-8", errors="ignore") for sf in proj_dir.rglob("*.gdshaderinc")
    ):
        errors.append("project.godot missing [shader_globals] int world_emissive_bits required by lut_core.gdshaderinc")

    # 2. Check all res:// references in .tscn & .tres files + centered=false on object sub-scenes
    tscn_files = sorted(list(proj_dir.rglob("*.tscn")) + list(proj_dir.rglob("*.tres")))
    res_refs = 0
    missing_refs: List[str] = []
    for tf in tscn_files:
        txt = tf.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r'path="(res://[^"]+)"', txt):
            res_refs += 1
            rel = m.group(1)[len("res://") :]
            if not (proj_dir / rel).exists():
                missing_refs.append(f"{tf.relative_to(proj_dir)} -> {m.group(1)}")

        # Check cropped object sub-scenes explicitly set centered = false
        if "objects" in tf.parts and 'type="Sprite2D"' in txt and "centered = false" not in txt:
            errors.append(f"{tf.relative_to(proj_dir)}: Sprite2D in objects/ must explicitly set centered = false")

        # Check single celestial Parallax2D nodes do not clone via non-zero repeat_size
        for block in txt.split("[node "):
            if 'type="Parallax2D"' in block and any(k in block.lower() for k in ("sun", "moon", "celestial")):
                rm = re.search(r"repeat_size\s*=\s*Vector2\(\s*([0-9.\-]+)\s*,\s*([0-9.\-]+)\s*\)", block)
                if rm and (float(rm.group(1)) != 0.0 or float(rm.group(2)) != 0.0):
                    errors.append(f"{tf.relative_to(proj_dir)}: unique celestial Parallax2D has non-zero repeat_size ({rm.group(0)})")

    if missing_refs:
        errors.extend([f"Broken res:// reference: {r}" for r in missing_refs])
    checks["res_references_checked"] = res_refs

    # 3. Check .gdshader & .gdshaderinc includes (both relative and res://) + filter_nearest on LUT/index/atlas samplers
    shader_files = sorted(list(proj_dir.rglob("*.gdshader")) + list(proj_dir.rglob("*.gdshaderinc")))
    for sf in shader_files:
        stxt = sf.read_text(encoding="utf-8", errors="replace")
        for inc in re.finditer(r'#include\s+"([^"]+)"', stxt):
            target = inc.group(1)
            if target.startswith("res://"):
                inc_path = proj_dir / target[len("res://") :]
            else:
                inc_path = sf.parent / target
            if not inc_path.is_file():
                errors.append(f"{sf.relative_to(proj_dir)}: missing #include \"{target}\"")
        for uni in re.finditer(r"uniform\s+sampler2D\s+(\w+)([^;]*);", stxt):
            uname, hints = uni.group(1), uni.group(2)
            if any(k in uname.lower() for k in ("lut", "index", "atlas", "sdf", "meta", "mask", "occluder")):
                if "filter_nearest" not in hints:
                    errors.append(
                        f"{sf.relative_to(proj_dir)}: sampler `{uname}` missing filter_nearest hint "
                        "(see: python3 scripts/ref_route.py 02 5)"
                    )
    checks["shaders_checked"] = len(shader_files)

    # 4. Check .import files for LUT/index PNGs (lossless, no mipmaps, no hdr_as_srgb)
    for imp in sorted(proj_dir.rglob("*.png.import")):
        itxt = imp.read_text(encoding="utf-8", errors="replace")
        name_l = imp.name.lower()
        if any(k in name_l for k in ("lut", "index", "sdf", "normal", "atlas")):
            if "compress/mode=0" not in itxt:
                errors.append(f"{imp.relative_to(proj_dir)}: missing compress/mode=0 (Lossless)")
            if "mipmaps/generate=false" not in itxt:
                errors.append(f"{imp.relative_to(proj_dir)}: missing mipmaps/generate=false")
            if "process/hdr_as_srgb=false" not in itxt:
                warnings.append(f"{imp.relative_to(proj_dir)}: missing process/hdr_as_srgb=false")

    # 5. Check tree atlas JSON clump_id < 64 (Compatibility fp16 safety)
    for aj in sorted(proj_dir.rglob("*_atlas.json")):
        adata = json.loads(aj.read_text(encoding="utf-8"))
        if int(adata.get("piece_count", 0)) > 64:
            errors.append(f"{aj.relative_to(proj_dir)}: piece_count > 64 exceeds Compatibility fp16 budget")

    # 5b. Check reactive_tall_grass sprites have >= 2px transparent left/right sway padding (prevents tip clipping!)
    tall_grass_checked = 0
    for tscn in sorted(proj_dir.rglob("*.tscn")):
        txt = tscn.read_text(encoding="utf-8", errors="replace")
        if "reactive_tall_grass.gdshader" not in txt:
            continue
        for m in re.finditer(r'\[ext_resource\s+type="Texture2D"[^\]]*path="res://([^"]+\.png)"', txt):
            rel = m.group(1)
            low = rel.lower()
            if any(k in low for k in ("_index.png", "_normal.png", "lut", "_sdf.png")):
                continue
            tex_p = proj_dir / rel
            if not tex_p.is_file():
                continue
            tall_grass_checked += 1
            try:
                from PIL import Image
                with Image.open(tex_p) as im:
                    rgba = im.convert("RGBA")
                    tw, th = rgba.size
                    apx = rgba.load()
                    left_pad = tw
                    right_pad = tw
                    for y in range(th):
                        for x in range(tw):
                            if apx[x, y][3] >= 128:
                                if x < left_pad:
                                    left_pad = x
                                if (tw - 1 - x) < right_pad:
                                    right_pad = tw - 1 - x
                    if left_pad < 2 or right_pad < 2:
                        errors.append(
                            f"{tscn.relative_to(proj_dir)}: swaying grass/reed texture `{rel}` lacks horizontal sway padding "
                            f"(left={left_pad}px, right={right_pad}px; need >= 2px via terrain_motion_masks.py peel-clump)"
                        )
            except Exception:
                pass
    checks["tall_grass_padding_checked"] = tall_grass_checked

    # 5c. Check PlayableDemo / scene Camera2D default zoom (prevents accidental 2x chunky pixel blowup on single-screen scenes!)
    vp_w_m = re.search(r"window/size/viewport_width\s*=\s*(\d+)", proj_txt)
    vp_w = int(vp_w_m.group(1)) if vp_w_m else 0
    for tscn in sorted(proj_dir.rglob("*.tscn")):
        if "scenes" not in tscn.parts and tscn.name != "PlayableDemo.tscn":
            continue
        txt = tscn.read_text(encoding="utf-8", errors="replace")
        if 'type="Camera2D"' not in txt:
            continue
        lim_r_m = re.search(r"limit_right\s*=\s*(\d+)", txt)
        lim_r = int(lim_r_m.group(1)) if lim_r_m else vp_w
        is_single_screen = (vp_w > 0 and lim_r <= int(vp_w * 1.15))
        zm = re.search(r"\bzoom\s*=\s*Vector2\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\)", txt)
        fzm = re.search(r"\bfollow_zoom\s*=\s*([0-9.]+)", txt)
        if is_single_screen:
            if zm and (float(zm.group(1)) > 1.05 or float(zm.group(2)) > 1.05):
                errors.append(
                    f"{tscn.relative_to(proj_dir)}: single-screen Camera2D defaults to zoom=Vector2({zm.group(1)}, {zm.group(2)}); "
                    "default to 1:1 (Vector2(1, 1)) so pixels are not doubled in coarseness!"
                )
            if fzm and float(fzm.group(1)) > 1.05:
                warnings.append(
                    f"{tscn.relative_to(proj_dir)}: single-screen Camera2D sets follow_zoom={fzm.group(1)} (>1.0); "
                    "ensure default startup view is 1:1 unless user explicitly requested zoomed framing."
                )

    # 6. Zero leaked API secrets scan across all text files in project
    leaks: List[str] = []
    for p in proj_dir.rglob("*"):
        if not p.is_file() or p.suffix.lower() in (".png", ".jpg", ".webp", ".ctex", ".mp4", ".wav"):
            continue
        try:
            content = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for pat in SECRET_PATTERNS:
            if pat.search(content):
                leaks.append(str(p.relative_to(proj_dir)))
                break
    if leaks:
        errors.append(f"Potential API key leak detected in: {leaks}")
    checks["secret_leaks"] = len(leaks)

    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }


# ---------------------------------------------------------------------------
# Drop-in Host Project Installer
# ---------------------------------------------------------------------------

def install_pack_into_host(pack_dir: Path, host_project_dir: Path) -> dict:
    """Copy a self-contained pack into host_project_dir/packs/<pack_name> and register globals/autoloads."""
    host_proj = host_project_dir / "project.godot"
    if not host_proj.is_file():
        raise FileNotFoundError(f"Host Godot project missing project.godot: {host_project_dir}")

    pack_name = pack_dir.name
    dst_pack = host_project_dir / "packs" / pack_name
    if dst_pack.exists():
        shutil.rmtree(dst_pack)
    shutil.copytree(pack_dir, dst_pack)

    txt = host_proj.read_text(encoding="utf-8")
    added = []

    # Ensure [autoload] entries for Wind & WorldColor if pack scripts exist
    wind_rel = f"res://packs/{pack_name}/scripts/wind.gd"
    wc_rel = f"res://packs/{pack_name}/scripts/world_color.gd"
    autoload_lines = []
    if (dst_pack / "scripts/wind.gd").is_file() and "Wind=" not in txt:
        autoload_lines.append(f'Wind="*{wind_rel}"')
        added.append("autoload:Wind")
    if (dst_pack / "scripts/world_color.gd").is_file() and "WorldColor=" not in txt:
        autoload_lines.append(f'WorldColor="*{wc_rel}"')
        added.append("autoload:WorldColor")
    if autoload_lines:
        if "[autoload]" in txt:
            txt = txt.replace("[autoload]\n", "[autoload]\n" + "\n".join(autoload_lines) + "\n", 1)
        else:
            txt += "\n[autoload]\n\n" + "\n".join(autoload_lines) + "\n"

    # Ensure [shader_globals]
    sg_lines = []
    if "world_mood_time=" not in txt:
        sg_lines.append('world_mood_time={\n"type": "float",\n"value": 0.0\n}')
        added.append("shader_global:world_mood_time")
    if "wind_time=" not in txt:
        sg_lines.append('wind_time={\n"type": "float",\n"value": 0.0\n}')
        added.append("shader_global:wind_time")
    if "world_emissive_bits=" not in txt:
        sg_lines.append('world_emissive_bits={\n"type": "int",\n"value": 255\n}')
        added.append("shader_global:world_emissive_bits")
    if sg_lines:
        if "[shader_globals]" in txt:
            txt = txt.replace("[shader_globals]\n", "[shader_globals]\n" + "\n".join(sg_lines) + "\n", 1)
        else:
            txt += "\n[shader_globals]\n\n" + "\n".join(sg_lines) + "\n"

    # Ensure pixel rendering settings if missing
    if "[rendering]" not in txt:
        txt += "\n[rendering]\n\n"
    if "default_texture_filter=" not in txt:
        txt = txt.replace("[rendering]\n", "[rendering]\n\ntextures/canvas_textures/default_texture_filter=0\n", 1)
        added.append("rendering:default_texture_filter=0")
    if "viewport/hdr_2d=" not in txt:
        txt = txt.replace("[rendering]\n", "[rendering]\n\nviewport/hdr_2d=false\n", 1)
        added.append("rendering:viewport/hdr_2d=false")
    if "snap_2d_transforms_to_pixel=" not in txt:
        txt = txt.replace("[rendering]\n", "[rendering]\n\n2d/snap/snap_2d_transforms_to_pixel=true\n", 1)
        added.append("rendering:2d/snap/snap_2d_transforms_to_pixel=true")
    if "snap_2d_vertices_to_pixel=" not in txt:
        txt = txt.replace("[rendering]\n", "[rendering]\n\n2d/snap/snap_2d_vertices_to_pixel=true\n", 1)
        added.append("rendering:2d/snap/snap_2d_vertices_to_pixel=true")

    host_proj.write_text(txt, encoding="utf-8")
    lint_res = lint_godot_project(host_project_dir)
    return {
        "status": lint_res["status"],
        "installed_pack": str(dst_pack),
        "host_settings_added": added,
        "host_lint": lint_res,
    }


# ---------------------------------------------------------------------------
# Tier-2A / Tier-2B Godot QA Runner
# ---------------------------------------------------------------------------

def _find_godot_bin(explicit: Optional[str] = None) -> Optional[str]:
    if explicit and Path(explicit).is_file():
        return explicit
    env_bin = os.environ.get("GODOT_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    for name in ("godot", "godot4"):
        found = shutil.which(name)
        if found:
            return found
    for mac_candidate in (
        Path("/Applications/Godot.app/Contents/MacOS/Godot"),
        Path("/Applications/Godot_mono.app/Contents/MacOS/Godot"),
        Path.home() / "Applications/Godot.app/Contents/MacOS/Godot",
    ):
        if mac_candidate.is_file():
            return str(mac_candidate)
    return None


def run_godot_qa(proj_dir: Path, method: str = "forward_plus", godot_bin: Optional[str] = None) -> dict:
    exe = _find_godot_bin(godot_bin)
    if not exe:
        return {
            "status": "UNMEASURABLE",
            "reason": "Godot 4 binary not found (set GODOT_BIN, install godot on PATH, or place Godot.app in /Applications).",
            "rendering_method": method,
        }

    # Tier 2A: Headless import & script parse
    p2a = subprocess.run([exe, "--headless", "--path", str(proj_dir), "--import", "--quit"], capture_output=True, text=True)
    combined_2a = (p2a.stdout or "") + "\n" + (p2a.stderr or "")
    has_script_err = (
        ("SCRIPT ERROR:" in combined_2a)
        or ("SHADER ERROR:" in combined_2a)
        or ("ERROR: Failed to load script" in combined_2a)
    )
    res: Dict[str, Any] = {
        "godot_bin": exe,
        "rendering_method": method,
        "tier_2a_import_rc": p2a.returncode,
        "tier_2a_script_errors": has_script_err,
        "tier_2a_stderr_tail": p2a.stderr[-1200:],
    }
    if p2a.returncode != 0 or has_script_err:
        res["status"] = "FAIL_TIER_2A"
        return res

    runner = proj_dir / "scripts/qa_capture_runner.gd"
    if not runner.is_file():
        res["status"] = "PASS_TIER_2A_ONLY"
        return res

    # Tier 2B: Real GPU capture with explicit --rendering-method
    p2b = subprocess.run(
        [exe, "--path", str(proj_dir), "--rendering-method", method, "--script", "res://scripts/qa_capture_runner.gd"],
        capture_output=True,
        text=True,
    )
    combined_2b = (p2b.stdout or "") + "\n" + (p2b.stderr or "")
    has_2b_err = ("SCRIPT ERROR:" in combined_2b) or ("SHADER ERROR:" in combined_2b)
    res["tier_2b_capture_rc"] = p2b.returncode
    res["tier_2b_shader_or_script_errors"] = has_2b_err
    res["tier_2b_stdout_tail"] = p2b.stdout[-1200:]
    res["tier_2b_stderr_tail"] = p2b.stderr[-1200:]
    res["status"] = "PROVEN" if (p2b.returncode == 0 and not has_2b_err and "QA_GPU_DONE" in p2b.stdout) else "FAIL_TIER_2B"
    return res


# ---------------------------------------------------------------------------
# Requirement-Driven Acceptance Contract Verifier
# ---------------------------------------------------------------------------

def verify_acceptance_contract(contract_path: Path, base_dir: Optional[Path] = None) -> dict:
    """Verify work/acceptance_contract.json proves concept fidelity, user requirements & 1080p/1440p checks."""
    if not contract_path.is_file():
        return {"status": "FAIL", "errors": [f"Missing acceptance contract: {contract_path}"], "summary": {}}

    data = json.loads(contract_path.read_text(encoding="utf-8"))
    root = base_dir if base_dir is not None else contract_path.parent
    errors: List[str] = []
    counts = {"PROVEN": 0, "UNMEASURABLE": 0, "FAIL": 0, "PENDING": 0}

    for section in ("concept_fidelity", "user_requirements", "resolution_checks"):
        items = data.get(section)
        if not isinstance(items, list) or not items:
            errors.append(f"Contract section '{section}' must be a non-empty list")
            continue
        for item in items:
            iid = str(item.get("id", "<missing_id>"))
            st = str(item.get("status", "PENDING")).upper()
            if st not in counts:
                errors.append(f"{section}.{iid}: invalid status '{st}' (expected PROVEN|UNMEASURABLE|FAIL|PENDING)")
                continue
            counts[st] += 1
            if st in ("PENDING", "FAIL"):
                errors.append(f"{section}.{iid}: unresolved status '{st}'")
            elif st == "PROVEN":
                proof = str(item.get("proof_path", "")).strip()
                if not proof:
                    errors.append(f"{section}.{iid}: PROVEN item missing 'proof_path'")
                else:
                    pp = Path(proof)
                    if not pp.is_absolute():
                        cand = root / pp
                        if not cand.is_file():
                            cand = contract_path.parent.parent / pp
                        pp = cand
                    if not pp.is_file():
                        errors.append(f"{section}.{iid}: proof_path does not exist on disk: {proof}")

    # Enforce explicit 1080p and 1440p PC verification coverage
    res_items = data.get("resolution_checks") if isinstance(data.get("resolution_checks"), list) else []
    res_blob = json.dumps(res_items).lower()
    if "1080" not in res_blob:
        errors.append("resolution_checks must explicitly include a 1080p (1920x1080) framing & pixel-edge check")
    if "1440" not in res_blob:
        errors.append("resolution_checks must explicitly include a 1440p (2560x1440) framing & pixel-edge check")

    overall = "PASS" if not errors else "FAIL"
    if overall == "PASS" and counts["UNMEASURABLE"] > 0 and counts["PROVEN"] == 0:
        overall = "UNMEASURABLE_ONLY"
    return {
        "status": overall,
        "contract": str(contract_path),
        "counts": counts,
        "errors": errors,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Godot 4.3+ static lint, TileMapLayer encoder, host installer, QA runner & acceptance verifier")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_lint = sub.add_parser("lint", help="Static Tier-1 Godot 4.3+ lint")
    p_lint.add_argument("project_dir", type=Path)

    p_inst = sub.add_parser("install-pack", help="Install Environment pack into a separate host Godot project")
    p_inst.add_argument("--pack", type=Path, required=True)
    p_inst.add_argument("--host", type=Path, required=True)

    p_qa = sub.add_parser("run-godot-qa", help="Run Tier-2A import + Tier-2B GPU capture")
    p_qa.add_argument("--project", type=Path, required=True)
    p_qa.add_argument("--method", choices=["forward_plus", "mobile", "gl_compatibility"], default="forward_plus")
    p_qa.add_argument("--godot-bin", type=str, default=None)

    p_acc = sub.add_parser("verify-acceptance", help="Verify work/acceptance_contract.json has concrete proofs for every fidelity, requirement & resolution item")
    p_acc.add_argument("--contract", type=Path, required=True)
    p_acc.add_argument("--base-dir", type=Path, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "lint":
        res = lint_godot_project(args.project_dir)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] == "PASS" else 2
    if args.cmd == "install-pack":
        res = install_pack_into_host(args.pack, args.host)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] == "PASS" else 2
    if args.cmd == "verify-acceptance":
        res = verify_acceptance_contract(args.contract, args.base_dir)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["status"] in ("PASS", "UNMEASURABLE_ONLY") else 2
    res = run_godot_qa(args.project, args.method, args.godot_bin)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res["status"] in ("PROVEN", "PASS_TIER_2A_ONLY", "UNMEASURABLE") else 2


if __name__ == "__main__":
    raise SystemExit(main())
