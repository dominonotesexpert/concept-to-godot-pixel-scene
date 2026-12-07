#!/usr/bin/env python3
"""Offline unit test suite ($0 API spend) for concept-to-godot-pixel-scene v3.1 toolkit."""

from __future__ import annotations

import base64
import io
import json
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_godot_project as cgp  # noqa: E402
import contact_sheet as cs  # noqa: E402
import diff_extract as de  # noqa: E402
import edt_normal as en  # noqa: E402
import image_provider as ip  # noqa: E402
import lut_builder as lb  # noqa: E402
import pixel_clean as pc  # noqa: E402
import plate_stitch as ps  # noqa: E402
import qa_round as qr  # noqa: E402
import record_pixel_video as rpv  # noqa: E402
import ref_route as rr  # noqa: E402
import sheet_slicer as ss  # noqa: E402
import terrain_motion_masks as tmm  # noqa: E402
import tree_split as ts  # noqa: E402
import water_sdf as ws  # noqa: E402
from _pixel_math import quantize_qfixed_rgb  # noqa: E402


class _MockHTTPResponse:
    def __init__(self, payload: dict) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> "_MockHTTPResponse":
        return self

    def __exit__(self, *args) -> None:
        pass


class TestToolkit(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_01_byok_openai_and_gemini_mock_cache_budget_and_mask_polarity(self) -> None:
        # Prepare tiny base PNG + white removal mask
        base_png = self.d / "base.png"
        mask_png = self.d / "mask.png"
        Image.new("RGBA", (32, 32), (80, 120, 90, 255)).save(base_png)
        m_im = Image.new("RGB", (32, 32), (0, 0, 0))
        ImageDraw.Draw(m_im).rectangle([8, 8, 23, 23], fill=(255, 255, 255))
        m_im.save(mask_png)

        # Verify white(255) -> OpenAI alpha(0) polarity conversion
        oai_mask_bytes = ip.white_mask_to_openai_alpha_mask(mask_png, (32, 32))
        oai_mask_im = Image.open(io.BytesIO(oai_mask_bytes)).convert("RGBA")
        self.assertEqual(oai_mask_im.getpixel((12, 12))[3], 0)    # Inside edit zone = alpha 0
        self.assertEqual(oai_mask_im.getpixel((2, 2))[3], 255)    # Outside edit zone = alpha 255

        # Prepare fake returned images
        fake_oai_buf = io.BytesIO()
        Image.new("RGBA", (32, 32), (100, 150, 100, 255)).save(fake_oai_buf, format="PNG")
        fake_oai_b64 = base64.b64encode(fake_oai_buf.getvalue()).decode("ascii")

        fake_gem_im = Image.new("RGB", (32, 32), (255, 0, 255))  # Magenta chroma backdrop
        ImageDraw.Draw(fake_gem_im).rectangle([10, 10, 21, 21], fill=(40, 200, 180))
        fake_gem_buf = io.BytesIO()
        fake_gem_im.save(fake_gem_buf, format="PNG")
        fake_gem_b64 = base64.b64encode(fake_gem_buf.getvalue()).decode("ascii")

        seen_requests = []

        def mock_opener(req, timeout=30):
            seen_requests.append((req.full_url, dict(req.header_items()), req.data))
            if "openai.com" in req.full_url:
                return _MockHTTPResponse({"data": [{"b64_json": fake_oai_b64}]})
            return _MockHTTPResponse(
                {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": "image/png", "data": fake_gem_b64}}]}}]}
            )

        cfg = {
            "default_provider": "gemini_banana",
            "providers": {
                "openai_gpt_image": {
                    "type": "openai_gpt_image",
                    "api_key_env": "TEST_OAI_KEY",
                    "base_url": "https://api.openai.com/v1",
                    "model": "gpt-image-2.6-flare",
                },
                "gemini_banana": {
                    "type": "gemini_banana",
                    "api_key_env": "TEST_GEM_KEY",
                    "base_url": "https://generativelanguage.googleapis.com/v1beta",
                    "model": "gemini-3.1-flash-image-preview",
                },
            },
            "task_routing": {"edit": "openai_gpt_image", "sheet": "gemini_banana"},
            "guardrails": {"max_api_calls_per_run": 2, "cache_dir": str(self.d / "cache")},
        }
        os.environ["TEST_OAI_KEY"] = "sk-test-secret-0123456789abcdef"
        os.environ["TEST_GEM_KEY"] = "AIzaTestSecret0123456789abcdef"
        try:
            client = ip.UnifiedImageClient(cfg, http_opener=mock_opener, run_budget_file=self.d / "budget.json")

            # 1) OpenAI masked edit
            r1 = client.execute("edit", "Remove tree", self.d / "out_oai.png", image_paths=[base_png], mask_path=mask_png)
            self.assertEqual(r1["status"], "OK")
            self.assertEqual(r1["api_calls_used"], 1)
            self.assertIn("/images/edits", seen_requests[-1][0])
            self.assertIn(b'name="mask"', seen_requests[-1][2])

            # 2) Same request hits SHA-256 cache -> 0 API calls!
            r1_cached = client.execute("edit", "Remove tree", self.d / "out_oai2.png", image_paths=[base_png], mask_path=mask_png)
            self.assertEqual(r1_cached["status"], "CACHE_HIT")
            self.assertEqual(r1_cached["api_calls_used"], 0)
            self.assertEqual(len(seen_requests), 1)

            # 3) Gemini sheet -> auto chroma-key border removal to hard binary alpha!
            r2 = client.execute("sheet", "Sprite sheet", self.d / "out_gem.png", image_paths=[base_png], transparent_bg=True)
            self.assertEqual(r2["status"], "OK")
            self.assertIn(":generateContent", seen_requests[-1][0])
            gem_out = Image.open(self.d / "out_gem.png").convert("RGBA")
            self.assertEqual(gem_out.getpixel((0, 0))[3], 0)       # Magenta backdrop keyed to transparent
            self.assertEqual(gem_out.getpixel((15, 15))[3], 255)   # Interior sprite stays opaque

            # 4) Third uncached call hits max_api_calls_per_run=2 budget cap!
            with self.assertRaises(ip.BudgetExceededError):
                client.execute("edit", "Third different prompt", self.d / "out_fail.png", image_paths=[base_png])
        finally:
            os.environ.pop("TEST_OAI_KEY", None)
            os.environ.pop("TEST_GEM_KEY", None)

    def test_02_plate_stitch_zero_drift_and_codex_pinhole_multistroke_extract(self) -> None:
        # Scene with white wall + green tree containing a WHITE leaf pixel matching the wall (Codex 3-px counterexample!)
        scene = Image.new("RGBA", (64, 64), (240, 240, 240, 255))
        draw = ImageDraw.Draw(scene)
        draw.rectangle([16, 16, 36, 44], fill=(40, 140, 50, 255))
        scene.putpixel((24, 24), (240, 240, 240, 255))  # Exact same color as white wall behind!
        scene_p = self.d / "scene.png"
        scene.save(scene_p)

        # AI edited plate with subtle global +3 drift outside mask (simulates real diffusion drift!)
        raw_edit = Image.new("RGBA", (64, 64), (243, 238, 242, 255))
        raw_edit_p = self.d / "raw_edit.png"
        raw_edit.save(raw_edit_p)

        inpaint_mask = Image.new("RGB", (64, 64), (0, 0, 0))
        ImageDraw.Draw(inpaint_mask).rectangle([14, 14, 40, 48], fill=(255, 255, 255))
        inpaint_mask_p = self.d / "inpaint_mask.png"
        inpaint_mask.save(inpaint_mask_p)

        stitched_p = self.d / "stitched.png"
        st_res = ps.stitch_plate(scene_p, raw_edit_p, inpaint_mask_p, stitched_p, dilate_px=1)
        self.assertEqual(st_res["outside_drift_pixels"], 0)
        self.assertEqual(Image.open(stitched_p).getpixel((2, 2)), (240, 240, 240, 255))

        # Explicit object_mask keeps the same-color interior pixel (0 pinholes!)
        obj_mask = Image.new("RGB", (64, 64), (0, 0, 0))
        ImageDraw.Draw(obj_mask).rectangle([16, 16, 36, 44], fill=(255, 255, 255))
        obj_mask_p = self.d / "obj_mask.png"
        obj_mask.save(obj_mask_p)

        tree_out = self.d / "tree_clean.png"
        ex_res = de.extract_object(scene_p, tree_out, object_mask_path=obj_mask_p)
        self.assertEqual(ex_res["crop_rect"], [16, 16, 21, 29])
        tree_im = Image.open(tree_out).convert("RGBA")
        # Pixel (24-16, 24-16) = (8, 8) MUST be opaque (255), NOT a pinhole!
        self.assertEqual(tree_im.getpixel((8, 8))[3], 255)

        # Multi-stroke neon sign diff extraction retains ALL 3 disconnected strokes
        bg = Image.new("RGBA", (64, 32), (12, 16, 28, 255))
        fg = bg.copy()
        fd = ImageDraw.Draw(fg)
        fd.rectangle([4, 8, 12, 22], fill=(0, 240, 255, 255))
        fd.rectangle([24, 8, 32, 22], fill=(255, 42, 133, 255))
        fd.rectangle([44, 8, 52, 22], fill=(0, 240, 255, 255))
        bg.save(self.d / "neon_plate.png")
        fg.save(self.d / "neon_scene.png")
        n_res = de.extract_object(self.d / "neon_scene.png", self.d / "neon_out.png", plate_path=self.d / "neon_plate.png", min_area=12)
        self.assertEqual(n_res["kept_components"], 3)

    def test_03_pixel_clean_preserves_64_colors_and_rejects_grid_drift(self) -> None:
        # 64-color sunset ramp MUST survive intact without silent crushing!
        im64 = Image.new("RGBA", (64, 32))
        px = []
        for y in range(32):
            for x in range(64):
                px.append((min(255, x * 4), min(255, 80 + x * 2), min(255, 255 - x * 3), 255))
        im64.putdata(px)
        p64 = self.d / "sunset64.png"
        im64.save(p64)

        res64 = pc.clean_pixel_asset(p64, self.d / "sunset64_clean.png", extract_palette_out=self.d / "pal64.json", max_colors=256)
        self.assertEqual(res64["status"], "PASS")
        self.assertEqual(res64["unique_colors"], 64)

        # Fake 4x upscaled pixel grid (256x256 representing 64x64) -> detected cleanly; expected 128x128 rejected (>30% drift)
        small = Image.new("RGBA", (64, 64))
        spx = small.load()
        for y in range(64):
            for x in range(64):
                spx[x, y] = (30 + (x * 17) % 200, 40 + (y * 23) % 200, 90, 255)
        up4 = small.resize((256, 256), Image.Resampling.NEAREST)
        up4_p = self.d / "up4.png"
        up4.save(up4_p)
        rej = pc.clean_pixel_asset(up4_p, self.d / "up4_rej.png", expected_size=(128, 128), max_drift_ratio=0.30)
        self.assertEqual(rej["status"], "GRID_MISMATCH_REJECTED")

    def test_04_tree_split_100pct_rest_parity_and_fp16_cap(self) -> None:
        # Draw realistic synthetic broadleaf oak (64x80)
        oak = Image.new("RGBA", (64, 80), (0, 0, 0, 0))
        d = ImageDraw.Draw(oak)
        # Trunk
        d.rectangle([27, 44, 37, 75], fill=(92, 58, 36, 255))
        d.rectangle([22, 70, 42, 76], fill=(78, 48, 28, 255))
        # Multi-lobed canopy with bright clump centers & darker seams
        lobes = [(22, 28, 14), (42, 28, 14), (32, 18, 14), (18, 38, 11), (46, 38, 11), (32, 34, 13)]
        for cx, cy, r in lobes:
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(38, 92, 42, 255))
        for cx, cy, r in lobes:
            r2 = max(3, r - 4)
            d.ellipse([cx - r2, cy - r2, cx + r2, cy + r2], fill=(98, 178, 66, 255))
        oak_p = self.d / "oak.png"
        oak.save(oak_p)

        res = ts.split_tree(oak_p, self.d / "oak_out", kind="broadleaf", min_dist=6, min_size=20)
        self.assertEqual(res["status"], "OK")
        self.assertEqual(res["rest_frame_mismatches"], 0)
        self.assertEqual(res["rest_frame_parity"], 1.0)
        self.assertGreaterEqual(res["clump_count"], 4)
        self.assertLessEqual(res["piece_count"], 64)
        self.assertGreater(res["empty_area_saved_pct"], 50.0)

        # Clump contact sheet smoke test
        cs_res = cs.make_clumps_sheet(Path(res["atlas_png"]), Path(res["atlas_json"]), self.d / "clumps_qa.png")
        self.assertEqual(cs_res["status"], "OK")

    def test_05_edt_normal_symmetry_and_canvas_edge_padding(self) -> None:
        # Round pot touching canvas edge (verifies 1px padding!)
        pot = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        ImageDraw.Draw(pot).ellipse([0, 0, 31, 31], fill=(160, 120, 90, 255))
        pot_p = self.d / "pot.png"
        pot.save(pot_p)

        norm_p = self.d / "pot_normal.png"
        en.bake_outline_normal_map(pot_p, norm_p, bevel=5.0, top=12.0, detail=0.0, blur_sigma=0.7)
        nim = Image.open(norm_p).convert("RGB")
        self.assertLess(nim.getpixel((1, 16))[0], 100)       # Left inside edge red < 100
        self.assertGreater(nim.getpixel((30, 16))[0], 156)   # Right inside edge red > 156
        self.assertGreater(nim.getpixel((16, 1))[1], 156)    # Top inside edge green > 156
        self.assertEqual(nim.getpixel((0, 0)), (128, 128, 255))  # Outside stays flat

    def test_06_water_sdf_and_lut_neon_graffiti_pair(self) -> None:
        wmask = Image.new("RGB", (64, 48), (0, 0, 0))
        ImageDraw.Draw(wmask).ellipse([10, 8, 54, 40], fill=(255, 255, 255))
        wm_p = self.d / "wmask.png"
        wmask.save(wm_p)
        wres = ws.bake_water_sdf(wm_p, self.d / "shore_sdf.png", self.d / "water_meta.json")
        self.assertEqual(wres["status"], "OK")
        sdf_im = Image.open(self.d / "shore_sdf.png").convert("RGBA")
        self.assertGreater(sdf_im.getpixel((32, 24))[0], 10)  # Deep center
        self.assertEqual(sdf_im.getpixel((0, 0))[3], 0)       # Outside alpha 0

        # LUT test: sunset_base (base_state_index=1) + neon hue preservation + graffiti dark vs white tube lit!
        pal = {
            "colors_hex": [
                "#182032",  # dark wall
                "#ff5599",  # bright non-emissive graffiti pink
                "#ffffff",  # pure white neon tube
                "#00f0ff",  # cyan neon
                "#ff9c42",  # sunset warm gold
            ]
        }
        pal_p = self.d / "pal.json"
        pal_p.write_text(json.dumps(pal), encoding="utf-8")
        lut_p = self.d / "lut.png"
        lres = lb.build_semantic_lut(pal_p, lut_p, mode="sunset_base", base_state_index=1)
        self.assertLess(lres["max_neon_hue_drift_deg"], 2.0)

        # Sprite containing bright graffiti at (2,2) outside emissive_mask AND white tube at (10,2) inside emissive_mask
        spr = Image.new("RGBA", (16, 8), (24, 32, 50, 255))
        spr.putpixel((2, 2), (255, 85, 153, 255))   # graffiti (NOT in emissive mask)
        spr.putpixel((10, 2), (255, 255, 255, 255)) # neon tube (IN emissive mask)
        spr_p = self.d / "wall.png"
        spr.save(spr_p)

        emask = Image.new("RGB", (16, 8), (0, 0, 0))
        emask.putpixel((10, 2), (255, 255, 255))
        emask_p = self.d / "emask.png"
        emask.save(emask_p)

        idx_p = self.d / "wall_idx.png"
        ires = lb.bake_index_texture(spr_p, pal_p, idx_p, role="structure_body", emissive_mask_path=emask_p, emissive_role="emissive_neon_cool")
        self.assertEqual(ires["palette_misses"], 0)
        self.assertEqual(ires["emissive_pixels"], 1)

        # At base state (1.0 = sunset), sprite matches 100% identically!
        lb.apply_lut_preview(idx_p, lut_p, 1.0, self.d / "wall_base.png")
        self.assertEqual(list(Image.open(self.d / "wall_base.png").getdata()), list(spr.getdata()))

        # At deep night (3.0): bright graffiti darkens heavily while white neon tube stays bright!
        lb.apply_lut_preview(idx_p, lut_p, 3.0, self.d / "wall_night.png")
        wn = Image.open(self.d / "wall_night.png").convert("RGBA")
        graf_lum = sum(wn.getpixel((2, 2))[:3]) / 3.0
        tube_lum = sum(wn.getpixel((10, 2))[:3]) / 3.0
        self.assertLess(graf_lum, 110.0)
        self.assertGreater(tube_lum, 240.0)

    def test_07_qfixed_zero_guard_outer_ring_and_7_levels(self) -> None:
        # Zero-light guard -> exact (0,0,0), zero NaN
        z = quantize_qfixed_rgb((0.0, 0.0, 0.0), 1.0)
        self.assertEqual(z, (0.0, 0.0, 0.0))
        self.assertFalse(any(math.isnan(v) for v in z))

        # Outer-ring D1 gate (rawLit = 0.000635 -> 0.0, not 1/6!)
        edge = quantize_qfixed_rgb((0.000635, 0.0005, 0.0003), 1.0)
        self.assertEqual(edge, (0.0, 0.0, 0.0))

        # 3 overlapping colored lights: quantized max channel Vq has <= 7 discrete levels
        max_levels = set()
        for r in range(0, 40, 2):
            for g in range(0, 40, 2):
                for b in range(0, 40, 5):
                    q = quantize_qfixed_rgb((r * 0.1, g * 0.1, b * 0.1), 1.0)
                    max_levels.add(round(max(q), 4))
        self.assertLessEqual(len(max_levels), 7)

    def test_08_tilemap_binary_roundtrip_godot_lint_and_host_install(self) -> None:
        cells = [(0, 0, 0, 1, 2), (-3, 5, 0, 0, 4), (12, 7, 1, 3, 1)]
        encoded = cgp.encode_tilemap_data(cells)
        self.assertEqual(cgp.decode_tilemap_data(encoded), cells)

        runs = cgp.merge_solid_runs(["..###.##", "#...####"], tile_size=16)
        self.assertEqual(len(runs), 4)
        self.assertEqual(runs[0], {"x": 32, "y": 0, "w": 48, "h": 16})

        # Build minimal valid pack & verify install-pack into a clean host project passes lint!
        pack = self.d / "demo_pack"
        (pack / "scripts").mkdir(parents=True)
        (pack / "shaders/core").mkdir(parents=True)
        (pack / "objects").mkdir(parents=True)
        (pack / "assets").mkdir(parents=True)
        (pack / "scripts/wind.gd").write_text("extends Node\n", encoding="utf-8")
        (pack / "scripts/world_color.gd").write_text("extends Node\n", encoding="utf-8")
        (pack / "shaders/core/lut_core.gdshaderinc").write_text("uniform sampler2D lut_tex : filter_nearest, repeat_disable;\n", encoding="utf-8")
        (pack / "shaders/world.gdshader").write_text('#include "core/lut_core.gdshaderinc"\n', encoding="utf-8")
        Image.new("RGBA", (16, 16), (100, 120, 100, 255)).save(pack / "assets/obj.png")
        (pack / "objects/Obj.tscn").write_text(
            '[gd_scene load_steps=2 format=3]\n'
            '[ext_resource type="Texture2D" path="res://packs/demo_pack/assets/obj.png" id="1"]\n'
            '[node name="Obj" type="Node2D"]\n'
            '[node name="Sprite" type="Sprite2D" parent="."]\n'
            'centered = false\n'
            'texture = ExtResource("1")\n',
            encoding="utf-8",
        )
        (pack / "Environment.tscn").write_text(
            '[gd_scene format=3]\n'
            '[node name="Environment" type="Node2D"]\n'
            '[node name="SunParallax" type="Parallax2D" parent="."]\n'
            'repeat_size = Vector2(0, 0)\n',
            encoding="utf-8",
        )

        host = self.d / "host_game"
        host.mkdir()
        (host / "project.godot").write_text('config_version=5\n[application]\nconfig/name="Host"\n', encoding="utf-8")
        ires = cgp.install_pack_into_host(pack, host)
        self.assertEqual(ires["status"], "PASS", msg=str(ires))

        # Negative test: repeating Sun Parallax2D MUST fail lint!
        (host / "packs/demo_pack/Environment.tscn").write_text(
            '[gd_scene format=3]\n'
            '[node name="Environment" type="Node2D"]\n'
            '[node name="SunParallax" type="Parallax2D" parent="."]\n'
            'repeat_size = Vector2(480, 0)\n',
            encoding="utf-8",
        )
        bad_res = cgp.lint_godot_project(host)
        self.assertEqual(bad_res["status"], "FAIL")

    def test_09_world_color_multi_role_themes_and_independent_slots(self) -> None:
        pal = {
            "colors_hex": [
                "#4c72b0",  # same daytime blue used for BOTH sky and river!
                "#9e6a3b",  # same daytime brown used for BOTH door and window!
                "#5e9143",  # foliage green
                "#00f0ff",  # cyan neon
            ]
        }
        pal_p = self.d / "wpal.json"
        pal_p.write_text(json.dumps(pal), encoding="utf-8")

        # 1. Verify 4 built-in themes + custom JSON theme build cleanly with <2 deg neon hue drift
        luts = {}
        for tname in ("classic_blue", "teal_mist", "rainy_fog", "winter_frost"):
            lp = self.d / f"lut_{tname}.png"
            lres = lb.build_semantic_lut(pal_p, lp, mode="sunset_base", base_state_index=1, theme=tname)
            self.assertEqual(lres["status"], "OK")
            self.assertLess(lres["max_neon_hue_drift_deg"], 2.0)
            luts[tname] = Image.open(lp).convert("RGB")

        # Classic blue night vs teal_mist night vs winter_frost night produce distinct RGB palettes
        self.assertNotEqual(luts["classic_blue"].getpixel((0, 3)), luts["teal_mist"].getpixel((0, 3)))
        self.assertNotEqual(luts["classic_blue"].getpixel((2, 3)), luts["winter_frost"].getpixel((2, 3)))
        # Same daytime blue (#4c72b0) maps to DIFFERENT night colors for liquid_reflective (role 2) vs fx_atmosphere (role 7)!
        self.assertNotEqual(
            luts["classic_blue"].getpixel((0, 2 * 5 + 3)),
            luts["classic_blue"].getpixel((0, 7 * 5 + 3)),
        )

        # Custom JSON theme support
        ct_p = self.d / "custom_desert.json"
        ct_p.write_text(json.dumps({"default": [1.0, 0.02, 0.9, 0.03, 0.05]}), encoding="utf-8")
        cres = lb.build_semantic_lut(pal_p, self.d / "lut_desert.png", mode="daylight_base", theme_config=ct_p)
        self.assertEqual(cres["theme"], "custom_desert")

        # 2. Multi-role + multi-slot index baking: identical brown pixels assigned to slot 1 vs slot 2!
        spr = Image.new("RGBA", (8, 4), (76, 114, 176, 255))
        spr.putpixel((1, 1), (158, 106, 59, 255))  # door (slot 1)
        spr.putpixel((5, 1), (158, 106, 59, 255))  # window (slot 2)
        spr_p = self.d / "scene.png"
        spr.save(spr_p)

        m_river = Image.new("L", (8, 4), 0)
        m_river.putpixel((0, 3), 255)
        m_door = Image.new("L", (8, 4), 0)
        m_door.putpixel((1, 1), 255)
        m_win = Image.new("L", (8, 4), 0)
        m_win.putpixel((5, 1), 255)
        p_river, p_door, p_win = self.d / "mr.png", self.d / "md.png", self.d / "mw.png"
        m_river.save(p_river)
        m_door.save(p_door)
        m_win.save(p_win)

        idx_p = self.d / "scene_idx.png"
        ires = lb.bake_index_texture(
            spr_p,
            pal_p,
            idx_p,
            role="base_surface",
            role_masks=[("liquid_reflective", p_river)],
            emissive_slot_masks=[(1, "emissive_warm", p_door), (2, "emissive_warm", p_win)],
        )
        self.assertEqual(ires["role_counts"]["liquid_reflective"], 1)
        self.assertEqual(ires["slot_counts"]["slot_1"], 1)
        self.assertEqual(ires["slot_counts"]["slot_2"], 1)
        im_idx = Image.open(idx_p).convert("RGBA")
        self.assertEqual(im_idx.getpixel((0, 3))[1], lb.ROLE_TO_ID["liquid_reflective"])
        self.assertEqual(im_idx.getpixel((1, 1))[2], 1)  # Slot 1
        self.assertEqual(im_idx.getpixel((5, 1))[2], 2)  # Slot 2

    def test_10_water_sdf_plate_refinement_and_land_only_erosion(self) -> None:
        # Synthetic river touching bottom canvas edge (y=47) with a grey boulder + green reed clump
        # sticking into the coarse water polygon!
        w, h = 64, 48
        plate = Image.new("RGBA", (w, h), (130, 118, 102, 255))  # Warm stone bank background
        pd = ImageDraw.Draw(plate)
        # True open blue river reaching the bottom screen edge y=47
        pd.rectangle([16, 8, 48, 47], fill=(54, 92, 126, 255))
        # Protruding grey boulder on west bank inside coarse polygon
        pd.rectangle([16, 20, 23, 27], fill=(142, 134, 122, 255))
        # Protruding bright green reed clump on east bank inside coarse polygon
        pd.rectangle([41, 24, 48, 34], fill=(92, 148, 62, 255))
        plate_p = self.d / "river_plate.png"
        plate.save(plate_p)

        # Coarse straight-line polygon that accidentally swallows BOTH boulder and reeds!
        coarse = Image.new("L", (w, h), 0)
        ImageDraw.Draw(coarse).rectangle([14, 8, 50, 47], fill=255)
        coarse_p = self.d / "river_coarse.png"
        coarse.save(coarse_p)

        # Explicit extra pier exclude mask
        pier = Image.new("L", (w, h), 0)
        ImageDraw.Draw(pier).rectangle([28, 8, 34, 14], fill=255)
        pier_p = self.d / "pier_exclude.png"
        pier.save(pier_p)

        sdf_p = self.d / "river_sdf.png"
        ov_p = self.d / "river_overlay.png"
        res = ws.bake_water_sdf(
            coarse_p,
            sdf_p,
            self.d / "river_meta.json",
            erode_px=1,
            exclude_masks=[pier_p],
            refine_plate=plate_p,
            color_tol=32.0,
            debug_overlay_out=ov_p,
        )
        self.assertEqual(res["status"], "OK")
        self.assertTrue(res["plate_refinement"]["refined"])
        self.assertGreater(res["plate_refinement"]["trimmed_pixels"], 80)
        self.assertTrue(ov_p.exists())

        sdf = Image.open(sdf_p).convert("RGBA")
        # Protruding stone boulder MUST be 0 alpha (zero shimmer!)
        self.assertEqual(sdf.getpixel((19, 23))[3], 0)
        # Protruding green reed clump MUST be 0 alpha (zero shimmer!)
        self.assertEqual(sdf.getpixel((44, 29))[3], 0)
        # Excluded pier MUST be 0 alpha
        self.assertEqual(sdf.getpixel((31, 10))[3], 0)
        # Open river center MUST be opaque water
        self.assertEqual(sdf.getpixel((32, 30))[3], 255)
        # Bottom viewport edge y=47 MUST stay flush (NOT eroded away from screen border!)
        self.assertEqual(sdf.getpixel((32, 47))[3], 255)

    def test_11_disjoint_terrain_motion_domains_clump_peel_and_padding_lint(self) -> None:
        # 1. Synthetic terrain with blue river (left), grey cobblestone path (middle),
        #    green meadow + 4px white wildflower cluster + grey boulder (right)!
        w, h = 64, 48
        plate = Image.new("RGBA", (w, h), (78, 126, 52, 255))  # Green meadow base
        pd = ImageDraw.Draw(plate)
        pd.rectangle([0, 0, 18, 47], fill=(54, 92, 126, 255))       # Blue river on left
        pd.rectangle([20, 0, 32, 47], fill=(142, 134, 132, 255))    # Grey cobblestone path
        pd.rectangle([42, 30, 54, 42], fill=(132, 126, 120, 255))   # Grey boulder inside meadow
        pd.rectangle([46, 12, 48, 14], fill=(248, 240, 215, 255))   # 3x3 white wildflower cluster inside meadow!
        # Tall white-plumed reed clump projecting over the river edge (x=10..20, y=14..32)
        pd.rectangle([12, 20, 19, 32], fill=(82, 138, 48, 255))     # Green reed stalks
        pd.rectangle([10, 14, 17, 19], fill=(242, 224, 192, 255))   # White feathery plumes
        plate_p = self.d / "scene_plate.png"
        plate.save(plate_p)

        wmask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(wmask).rectangle([0, 0, 18, 47], fill=255)
        wmask_p = self.d / "river_m.png"
        wmask.save(wmask_p)

        # 2. Peel the complete reed clump with pad_x=4 AND heal the river water behind it!
        cmask = Image.new("L", (w, h), 0)
        cd = ImageDraw.Draw(cmask)
        cd.rectangle([12, 20, 19, 32], fill=255)
        cd.rectangle([10, 14, 17, 19], fill=255)
        cmask_p = self.d / "reed_m.png"
        cmask.save(cmask_p)

        reed_spr_p = self.d / "reed_padded.png"
        healed_plate_p = self.d / "scene_plate_healed.png"
        peel_res = tmm.peel_foliage_clump(
            plate_p,
            cmask_p,
            reed_spr_p,
            out_healed_plate_path=healed_plate_p,
            heal_background_mask_path=wmask_p,
            pad_x=4,
            pad_top=2,
            heal_mode="horizontal_scanline",
        )
        self.assertEqual(peel_res["status"], "OK")
        self.assertEqual(peel_res["pad_x"], 4)
        spr_im = Image.open(reed_spr_p).convert("RGBA")
        # Left 4 columns & right 4 columns MUST be transparent (sway headroom!)
        self.assertEqual(spr_im.getpixel((0, 10))[3], 0)
        self.assertEqual(spr_im.getpixel((3, 10))[3], 0)
        self.assertEqual(spr_im.getpixel((spr_im.width - 1, 10))[3], 0)
        # Healed terrain plate behind peeled reed plume MUST now be clean blue water (0 static ghost!)
        healed_im = Image.open(healed_plate_p).convert("RGBA")
        self.assertEqual(healed_im.getpixel((13, 16)), (54, 92, 126, 255))
        self.assertEqual(healed_im.getpixel((15, 25)), (54, 92, 126, 255))

        # 3. Disjoint terrain partition on the healed plate!
        fol_p = self.d / "fol_m.png"
        hard_p = self.d / "hard_m.png"
        ov_p = self.d / "domains_ov.png"
        part_res = tmm.partition_terrain_domains(
            healed_plate_p,
            fol_p,
            hard_p,
            water_mask_path=wmask_p,
            hard_guard_px=1,
            water_guard_px=1,
            qa_overlay_out=ov_p,
        )
        self.assertEqual(part_res["status"], "OK")
        self.assertEqual(part_res["overlap_foliage_hard_guard"], 0)
        self.assertEqual(part_res["overlap_foliage_water_guard"], 0)
        fol_im = Image.open(fol_p).convert("L")
        # Meadow grass AND enclosed white wildflower cluster MUST sway (255)
        self.assertEqual(fol_im.getpixel((47, 13)), 255)
        self.assertEqual(fol_im.getpixel((58, 10)), 255)
        # Cobblestone path, boulder, AND 1px border around boulder MUST stay 100% locked (0)!
        self.assertEqual(fol_im.getpixel((26, 20)), 0)
        self.assertEqual(fol_im.getpixel((48, 36)), 0)
        self.assertEqual(fol_im.getpixel((41, 36)), 0)  # 1px guard outside boulder!
        self.assertEqual(fol_im.getpixel((10, 20)), 0)  # River stays 0 in foliage mask!

        # 4. Lint gate MUST reject tight-cropped unpadded reactive_tall_grass sprite & pass padded one!
        proj = self.d / "pad_lint_proj"
        (proj / "shaders/core").mkdir(parents=True)
        (proj / "textures").mkdir(parents=True)
        (proj / "project.godot").write_text(
            'config_version=5\n[rendering]\ntextures/canvas_textures/default_texture_filter=0\n'
            '2d/snap/snap_2d_transforms_to_pixel=true\nviewport/hdr_2d=false\n'
            '[shader_globals]\nworld_mood_time={}\nwind_time={}\n',
            encoding="utf-8",
        )
        (proj / "shaders/reactive_tall_grass.gdshader").write_text("shader_type canvas_item;\n", encoding="utf-8")
        Image.new("RGBA", (12, 12), (40, 140, 50, 255)).save(proj / "textures/unpadded.png")
        spr_im.save(proj / "textures/padded.png")
        (proj / "Grass.tscn").write_text(
            '[gd_scene format=3]\n'
            '[ext_resource type="Shader" path="res://shaders/reactive_tall_grass.gdshader" id="1"]\n'
            '[ext_resource type="Texture2D" path="res://textures/unpadded.png" id="2"]\n',
            encoding="utf-8",
        )
        bad_lint = cgp.lint_godot_project(proj)
        self.assertEqual(bad_lint["status"], "FAIL")
        self.assertTrue(any("horizontal sway padding" in e for e in bad_lint["errors"]))
        (proj / "Grass.tscn").write_text(
            '[gd_scene format=3]\n'
            '[ext_resource type="Shader" path="res://shaders/reactive_tall_grass.gdshader" id="1"]\n'
            '[ext_resource type="Texture2D" path="res://textures/padded.png" id="2"]\n',
            encoding="utf-8",
        )
        good_lint = cgp.lint_godot_project(proj)
        self.assertEqual(good_lint["status"], "PASS", msg=str(good_lint))

    def test_12_concept_intake_gate_camera_zoom_and_acceptance_contract(self) -> None:
        # 1. Coarse 480x270 pixel art upscaled 3x to 1440x810 MUST be REJECTED on 640x360 tier (with prompt templates!)
        coarse_base = Image.new("RGB", (480, 270))
        cpx = coarse_base.load()
        for y in range(270):
            for x in range(480):
                cpx[x, y] = (30 + (x * 19) % 180, 45 + (y * 23) % 170, 80 + ((x + y) * 13) % 140)
        coarse_up = coarse_base.resize((1440, 810), Image.Resampling.NEAREST)
        coarse_p = self.d / "coarse_480_up3x.png"
        coarse_up.save(coarse_p)

        rej_coarse = pc.check_concept_intake(coarse_p, target_tier="640x360")
        self.assertEqual(rej_coarse["status"], "CONCEPT_REJECTED")
        codes = [r["code"] for r in rej_coarse["rejection_reasons"]]
        self.assertIn("EFFECTIVE_PIXEL_DENSITY_TOO_COARSE", codes)
        self.assertIn("universal_formula", rej_coarse["regeneration_prompt_templates"])
        self.assertIn("pastoral_village_or_mill", rej_coarse["regeneration_prompt_templates"])
        self.assertTrue(len(rej_coarse["user_message_zh"]) > 10)

        # Same image PASSES if user explicitly confirms native 480x270 tier!
        pass_480 = pc.check_concept_intake(coarse_p, target_tier="480x270")
        self.assertEqual(pass_480["status"], "CONCEPT_PASS", msg=str(pass_480))

        # 2. Wrong aspect ratio (1:1 square) MUST be rejected
        sq = Image.new("RGB", (640, 640), (40, 90, 120))
        sq_p = self.d / "square.png"
        sq.save(sq_p)
        rej_sq = pc.check_concept_intake(sq_p, target_tier="640x360")
        self.assertEqual(rej_sq["status"], "CONCEPT_REJECTED")
        self.assertIn("ASPECT_RATIO_MISMATCH", [r["code"] for r in rej_sq["rejection_reasons"]])

        # 3. Smooth continuous-tone non-pixel render (1280x720, non-periodic smooth shading + micro-grain)
        #    MUST be rejected as NON_PIXEL_OR_BLURRY_RENDER!
        smooth = Image.new("RGB", (1280, 720))
        spx = smooth.load()
        for y in range(720):
            for x in range(1280):
                # Continuous smooth shading with 1px organic luminance variation (no periodic pixel grid)
                r = int(127 + 90 * math.sin(x * 0.0041 + y * 0.0023) + ((x * 7 + y * 13) % 9))
                g = int(127 + 90 * math.cos(y * 0.0053 - x * 0.0019) + ((x * 11 + y * 5) % 9))
                b = int(127 + 80 * math.sin((x - y) * 0.0037) + ((x * 3 + y * 17) % 9))
                spx[x, y] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
        smooth_p = self.d / "smooth_painting.png"
        smooth.save(smooth_p)
        rej_smooth = pc.check_concept_intake(smooth_p, target_tier="640x360")
        self.assertEqual(rej_smooth["status"], "CONCEPT_REJECTED")
        self.assertIn("NON_PIXEL_OR_BLURRY_RENDER", [r["code"] for r in rej_smooth["rejection_reasons"]])

        # 4. Crisp 640x360 pixel art (upscaled 3x to 1920x1080) PASSES with exact 1080p/1440p/4K scales!
        hd_base = Image.new("RGB", (640, 360))
        hpx = hd_base.load()
        for y in range(360):
            for x in range(640):
                hpx[x, y] = (25 + (x * 17) % 190, 40 + (y * 29) % 180, 70 + ((x * 3 + y) * 11) % 150)
        hd_up = hd_base.resize((1920, 1080), Image.Resampling.NEAREST)
        hd_p = self.d / "crisp_640_up3x.png"
        hd_up.save(hd_p)
        pass_640 = pc.check_concept_intake(hd_p, target_tier="640x360")
        self.assertEqual(pass_640["status"], "CONCEPT_PASS", msg=str(pass_640))
        self.assertEqual(pass_640["pc_integer_scales"]["1080p_1920x1080"], 3)
        self.assertEqual(pass_640["pc_integer_scales"]["1440p_2560x1440"], 4)
        self.assertEqual(pass_640["pc_integer_scales"]["4k_3840x2160"], 6)

        # 5. Single-screen Camera2D default zoom=Vector2(2, 2) MUST fail lint; zoom=Vector2(1, 1) passes!
        zproj = self.d / "zoom_lint_proj"
        (zproj / "scenes").mkdir(parents=True)
        (zproj / "project.godot").write_text(
            'config_version=5\n[display]\nwindow/size/viewport_width=640\nwindow/size/viewport_height=360\n'
            '[rendering]\ntextures/canvas_textures/default_texture_filter=0\n'
            '2d/snap/snap_2d_transforms_to_pixel=true\nviewport/hdr_2d=false\n'
            '[shader_globals]\nworld_mood_time={}\nwind_time={}\n',
            encoding="utf-8",
        )
        (zproj / "scenes/PlayableDemo.tscn").write_text(
            '[gd_scene format=3]\n[node name="PlayableDemo" type="Node2D"]\n'
            '[node name="Camera2D" type="Camera2D" parent="."]\n'
            'zoom = Vector2(2, 2)\nlimit_right = 640\n',
            encoding="utf-8",
        )
        bad_z = cgp.lint_godot_project(zproj)
        self.assertEqual(bad_z["status"], "FAIL")
        self.assertTrue(any("Vector2(1, 1)" in e for e in bad_z["errors"]))

        (zproj / "scenes/PlayableDemo.tscn").write_text(
            '[gd_scene format=3]\n[node name="PlayableDemo" type="Node2D"]\n'
            '[node name="Camera2D" type="Camera2D" parent="."]\n'
            'zoom = Vector2(1, 1)\nlimit_right = 640\n',
            encoding="utf-8",
        )
        good_z = cgp.lint_godot_project(zproj)
        self.assertEqual(good_z["status"], "PASS", msg=str(good_z))

        # 6. Acceptance contract verification: rejects missing proof file / missing 1440p; passes complete!
        qa_dir = self.d / "qa"
        qa_dir.mkdir()
        p_rest = qa_dir / "rest.png"
        p_wheel = qa_dir / "wheel.png"
        p_1080 = qa_dir / "out_1080p.png"
        p_1440 = qa_dir / "out_1440p.png"
        for pp in (p_rest, p_wheel, p_1080, p_1440):
            Image.new("RGB", (8, 8), (10, 20, 30)).save(pp)

        bad_contract = self.d / "bad_contract.json"
        bad_contract.write_text(json.dumps({
            "concept_fidelity": [{"id": "f1", "description": "rest", "status": "PROVEN", "proof_path": "qa/missing.png"}],
            "user_requirements": [{"id": "u1", "description": "wheel", "status": "PENDING"}],
            "resolution_checks": [{"id": "r1", "description": "1080p check", "status": "PROVEN", "proof_path": "qa/out_1080p.png"}],
        }), encoding="utf-8")
        bres = cgp.verify_acceptance_contract(bad_contract, self.d)
        self.assertEqual(bres["status"], "FAIL")
        self.assertGreaterEqual(len(bres["errors"]), 3)

        good_contract = self.d / "good_contract.json"
        good_contract.write_text(json.dumps({
            "concept_fidelity": [{"id": "f1", "description": "rest", "status": "PROVEN", "proof_path": "qa/rest.png"}],
            "user_requirements": [{"id": "u1", "description": "wheel", "status": "PROVEN", "proof_path": "qa/wheel.png"}],
            "resolution_checks": [
                {"id": "r1", "description": "1920x1080 check", "status": "PROVEN", "proof_path": "qa/out_1080p.png"},
                {"id": "r2", "description": "2560x1440 check", "status": "PROVEN", "proof_path": "qa/out_1440p.png"},
            ],
        }), encoding="utf-8")
        gres = cgp.verify_acceptance_contract(good_contract, self.d)
        self.assertEqual(gres["status"], "PASS", msg=str(gres))
        self.assertEqual(gres["counts"]["PROVEN"], 4)

    def test_13_two_stage_autofix_pixelfixer_and_regate(self) -> None:
        # Prepare a blurry/high-entropy 1280x720 pseudo-pixel concept (fails Stage 1 as NON_PIXEL_OR_BLURRY_RENDER)
        blurry = Image.new("RGB", (1280, 720))
        bpx = blurry.load()
        for y in range(720):
            for x in range(1280):
                r = int(127 + 90 * math.sin(x * 0.0041 + y * 0.0023) + ((x * 7 + y * 13) % 9))
                g = int(127 + 90 * math.cos(y * 0.0053 - x * 0.0019) + ((x * 11 + y * 5) % 9))
                b = int(127 + 80 * math.sin((x - y) * 0.0037) + ((x * 3 + y * 17) % 9))
                bpx[x, y] = (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))
        blurry_p = self.d / "blurry_1280.png"
        blurry.save(blurry_p)

        # Case A: Mock Retro-Diffusion/pixel-art-fixer recovers a crisp 640x360 grid -> CONCEPT_PASS_AFTER_FIX!
        def mock_fixer_recovers_640(src: Path, dst: Path):
            im640 = Image.new("RGBA", (640, 360), (40, 80, 120, 255))
            ImageDraw.Draw(im640).rectangle([100, 80, 320, 260], fill=(180, 140, 90, 255))
            im640.save(dst)
            return (True, "retro_diffusion_pixelfixer")

        fixed_out_ok = self.d / "fixed_ok_640.png"
        res_ok = pc.check_concept_intake(
            blurry_p,
            target_tier="640x360",
            auto_fix_out=fixed_out_ok,
            external_fixer_fn=mock_fixer_recovers_640,
        )
        self.assertEqual(res_ok["status"], "CONCEPT_PASS_AFTER_FIX", msg=str(res_ok))
        self.assertEqual(res_ok["auto_fix"]["backend"], "retro_diffusion_pixelfixer")
        self.assertTrue(fixed_out_ok.is_file())
        self.assertEqual(Image.open(fixed_out_ok).size, (640, 360))

        # Case B: Mock fixer faithfully recovers ONLY a coarse 480x270 grid -> STILL REJECTED (never fake-upscales!)
        def mock_fixer_recovers_coarse_480(src: Path, dst: Path):
            im480 = Image.new("RGBA", (480, 270), (40, 80, 120, 255))
            im480.save(dst)
            return (True, "retro_diffusion_pixelfixer")

        fixed_out_bad = self.d / "fixed_bad_480.png"
        res_bad = pc.check_concept_intake(
            blurry_p,
            target_tier="640x360",
            auto_fix_out=fixed_out_bad,
            external_fixer_fn=mock_fixer_recovers_coarse_480,
        )
        self.assertEqual(res_bad["status"], "CONCEPT_REJECTED", msg=str(res_bad))
        self.assertIn("EFFECTIVE_PIXEL_DENSITY_TOO_COARSE", [r["code"] for r in res_bad["rejection_reasons"]])
        self.assertEqual(res_bad["detected_logical_size"], [480, 270])
        self.assertIn("universal_formula", res_bad["regeneration_prompt_templates"])
        self.assertFalse(fixed_out_bad.exists())

        # Case C: Unfixable 1:1 square aspect ratio MUST skip fixer immediately and reject!
        sq_p = self.d / "sq_skip.png"
        Image.new("RGB", (640, 640), (30, 60, 90)).save(sq_p)
        called = {"n": 0}
        def mock_fixer_should_not_run(src: Path, dst: Path):
            called["n"] += 1
            return (False, "none")
        res_sq = pc.check_concept_intake(
            sq_p,
            target_tier="640x360",
            auto_fix_out=self.d / "sq_out.png",
            external_fixer_fn=mock_fixer_should_not_run,
        )
        self.assertEqual(res_sq["status"], "CONCEPT_REJECTED")
        self.assertEqual(called["n"], 0)

    def test_14_host_native_zero_key_handoff_chroma_clean_and_aspect_stitch(self) -> None:
        # 1. host_native provider requires ZERO API keys, uses 0 API calls, and computes safe chroma key
        cfg = ip.load_provider_config(None)
        self.assertIn("host_native", cfg["providers"])
        client = ip.UnifiedImageClient(cfg, run_budget_file=self.d / "hn_budget.json")
        base_png = self.d / "master_64x36.png"
        Image.new("RGBA", (64, 36), (60, 100, 70, 255)).save(base_png)

        ho = client.execute(
            task="sheet",
            prompt="Generate pixel grass tufts",
            out_path=self.d / "sheet_out.png",
            image_paths=[base_png],
            provider_override="host_native",
            transparent_bg=True,
            palette_hex=["#ff00ff", "#3c6446"],
        )
        self.assertEqual(ho["status"], "HOST_NATIVE_HANDOFF")
        self.assertFalse(ho["requires_api_key"])
        self.assertEqual(ho["api_calls_used"], 0)
        self.assertIsNotNone(ho["chroma_key"])
        self.assertNotEqual(ho["chroma_key"].lower(), "#ff00ff")  # Avoided palette collision!
        self.assertFalse((self.d / "hn_budget.json").exists())    # Zero REST budget spent

        # 2a. chroma-clean strips solid magenta backdrop to hard binary alpha
        raw_sheet = Image.new("RGB", (32, 32), (255, 0, 255))
        ImageDraw.Draw(raw_sheet).rectangle([8, 8, 23, 23], fill=(50, 180, 90))
        raw_sheet_p = self.d / "raw_magenta_sheet.png"
        raw_sheet.save(raw_sheet_p)
        clean_p = self.d / "clean_sheet.png"
        cres = ip.clean_host_sheet_chroma(raw_sheet_p, clean_p)
        self.assertEqual(cres["status"], "OK")
        self.assertEqual(cres["api_calls_used"], 0)
        cim = Image.open(clean_p).convert("RGBA")
        self.assertEqual(cim.getpixel((0, 0))[3], 0)
        self.assertEqual(cim.getpixel((15, 15))[3], 255)

        # 2b. Already-transparent PNG with pure-black (0,0,0,255) sprite outline touching transparent edge
        #     MUST NOT have its black outline eaten!
        trans_sheet = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
        ImageDraw.Draw(trans_sheet).rectangle([6, 6, 25, 25], fill=(80, 160, 70, 255), outline=(0, 0, 0, 255))
        trans_sheet.putpixel((5, 15), (0, 0, 0, 64))  # Semi-transparent fringe -> snaps to 0
        trans_p = self.d / "trans_black_outline.png"
        trans_sheet.save(trans_p)
        trans_out = self.d / "trans_clean.png"
        ip.clean_host_sheet_chroma(trans_p, trans_out)
        tim = Image.open(trans_out).convert("RGBA")
        self.assertEqual(tim.getpixel((0, 0))[3], 0)          # Transparent corner stays 0
        self.assertEqual(tim.getpixel((5, 15))[3], 0)         # Low-alpha fringe snaps to 0
        self.assertEqual(tim.getpixel((6, 15)), (0, 0, 0, 255))  # Black outline preserved 100%!
        self.assertEqual(tim.getpixel((15, 15))[3], 255)      # Interior opaque

        # 3. plate_stitch handles higher-res 16:9 host-native output with 0 drift & no aspect warning,
        #    and emits aspect_warning on mismatched 3:2 edit while still locking 0 px drift outside mask
        mask_p = self.d / "mask_64x36.png"
        m = Image.new("L", (64, 36), 0)
        ImageDraw.Draw(m).rectangle([20, 10, 44, 26], fill=255)
        m.save(mask_p)

        edit_16x9 = self.d / "edit_128x72.png"
        Image.new("RGBA", (128, 72), (120, 140, 110, 255)).save(edit_16x9)
        ok_st = ps.stitch_plate(base_png, edit_16x9, mask_p, self.d / "stitched_16x9.png")
        self.assertEqual(ok_st["outside_drift_pixels"], 0)
        self.assertEqual(ok_st["edit_original_size"], [128, 72])
        self.assertNotIn("aspect_warning", ok_st)

        edit_3x2 = self.d / "edit_96x64.png"
        Image.new("RGBA", (96, 64), (120, 140, 110, 255)).save(edit_3x2)
        warn_st = ps.stitch_plate(base_png, edit_3x2, mask_p, self.d / "stitched_3x2.png")
        self.assertEqual(warn_st["outside_drift_pixels"], 0)
        self.assertIn("aspect_warning", warn_st)
        self.assertGreater(warn_st["aspect_ratio_delta"], 0.10)

    def test_15_cinematic_lut_contrast_and_zero_base_drift(self) -> None:
        pal_p = self.d / "pal.json"
        # Bright cobblestone (#b8a898), warm window (#ffbe55), cyan neon (#38f0ff), dark slate (#202834)
        pal_p.write_text(json.dumps({"colors_hex": ["#b8a898", "#ffbe55", "#38f0ff", "#202834"]}), encoding="utf-8")

        lut_std = self.d / "lut_std.png"
        lut_cin = self.d / "lut_cin.png"
        lut_noir = self.d / "lut_noir.png"

        m_std = lb.build_semantic_lut(pal_p, lut_std, mode="sunset_base", base_state_index=1, contrast_profile="standard")
        m_cin = lb.build_semantic_lut(pal_p, lut_cin, mode="sunset_base", base_state_index=1, contrast_profile="cinematic")
        m_noir = lb.build_semantic_lut(
            pal_p, lut_noir, mode="sunset_base", base_state_index=1, theme="cinematic_noir", contrast_profile="cinematic"
        )
        self.assertEqual(m_cin["contrast_profile"], "cinematic")
        self.assertLess(m_cin["max_neon_hue_drift_deg"], 2.0)
        self.assertEqual(m_noir["theme"], "cinematic_noir")

        with Image.open(lut_std) as im_std, Image.open(lut_cin) as im_cin:
            # Base state row (role=0 base_surface, state=1 sunset -> y=1) stays bit-for-bit untouched (#b8a898)
            self.assertEqual(im_cin.getpixel((0, 1)), (0xB8, 0xA8, 0x98))
            # Night state row (role=0 base_surface, state=3 night -> y=3): cinematic must be MUCH darker than standard!
            std_night = im_std.getpixel((0, 3))
            cin_night = im_cin.getpixel((0, 3))
            std_lum = 0.2126 * std_night[0] + 0.7152 * std_night[1] + 0.0722 * std_night[2]
            cin_lum = 0.2126 * cin_night[0] + 0.7152 * cin_night[1] + 0.0722 * cin_night[2]
            self.assertLess(cin_lum, std_lum - 30.0)
            # Warm emissive window (role=4, state=3 -> y=4*5+3=23) stays luminous so contrast >= 3:1!
            em_night = im_cin.getpixel((1, 23))
            em_lum = 0.2126 * em_night[0] + 0.7152 * em_night[1] + 0.0722 * em_night[2]
            self.assertGreater(em_lum / max(1.0, cin_lum), 2.8)

    def test_16_qa_round_value_motion_vsprev_and_handover_gate(self) -> None:
        rounds_dir = self.d / "rounds"
        master = self.d / "master.png"
        # Construct rich 160x90 dark-framed cinematic frame with warm focal glow
        f1 = Image.new("RGB", (160, 90), (24, 34, 48))
        d1 = ImageDraw.Draw(f1)
        d1.rectangle([0, 0, 20, 89], fill=(8, 10, 14))       # Dark foreground framing
        d1.rectangle([55, 32, 105, 62], fill=(185, 130, 70)) # Focal stall
        d1.rectangle([70, 40, 90, 52], fill=(248, 215, 135)) # Warm interior
        f1.save(master)

        # Round 1: hard-locked stone pixel moves + almost frozen scene -> MUST trigger GATE blockers & refuse handover!
        hard_mask = Image.new("L", (160, 90), 0)
        ImageDraw.Draw(hard_mask).rectangle([0, 0, 20, 89], fill=255)
        hard_mask_p = self.d / "hard_mask.png"
        hard_mask.save(hard_mask_p)

        m_bad_dir = self.d / "motion_bad"
        m_bad_dir.mkdir()
        f1.save(m_bad_dir / "qa_motion_00.png")
        f1_bad = f1.copy()
        ImageDraw.Draw(f1_bad).rectangle([4, 4, 10, 10], fill=(120, 120, 140))  # Moves inside HARD_LOCKED!
        f1_bad.save(m_bad_dir / "qa_motion_01.png")

        r1 = qr.run_look_round(
            frame_path=master,
            rounds_dir=rounds_dir,
            master_path=master,
            motion_frame_paths=sorted(m_bad_dir.glob("qa_motion_*.png")),
            hard_mask_path=hard_mask_p,
            mood="night",
        )
        self.assertEqual(r1["round"], 1)
        self.assertEqual(r1["verdict"], "NOT_DONE")
        gate_ids = {g["id"] for g in r1["gates_open"]}
        self.assertIn("hard_locked_wobble", gate_ids)
        self.assertIn("low_motion_cover", gate_ids)
        self.assertTrue(Path(r1["sheet"]).is_file())

        ho_refused = qr.check_handover(rounds_dir)
        self.assertEqual(ho_refused["status"], "HAND OVER REFUSED")

        # Round 2: 0 px hard-locked movement + broad rain/puddle/steam motion across screen -> vs-prev + HAND OVER: OK!
        m_good_dir = self.d / "motion_good"
        m_good_dir.mkdir()
        f1.save(m_good_dir / "qa_motion_00.png")
        f2 = f1.copy()
        d2 = ImageDraw.Draw(f2)
        for rx in range(26, 156, 14):
            for ry in range(6, 84, 12):
                d2.rectangle([rx, ry, rx + 2, ry + 5], fill=(130, 170, 195))
        f2.save(m_good_dir / "qa_motion_01.png")

        r2 = qr.run_look_round(
            frame_path=m_good_dir / "qa_motion_01.png",
            rounds_dir=rounds_dir,
            master_path=master,
            motion_frame_paths=sorted(m_good_dir.glob("qa_motion_*.png")),
            hard_mask_path=hard_mask_p,
            mood="night",
        )
        self.assertEqual(r2["round"], 2)
        self.assertEqual(r2["verdict"], "READY_FOR_HANDOVER")
        self.assertEqual(r2["motion_cover"]["hard_locked_moving_px"], 0)
        self.assertGreater(r2["motion_cover"]["tile_cover_pct"], 40.0)
        self.assertTrue(r2["vs_prev"] and Path(r2["vs_prev"]).is_file())

        # Still refused until note is recorded (or --early)
        self.assertEqual(qr.check_handover(rounds_dir)["status"], "HAND OVER REFUSED")
        qr.record_round_notes(rounds_dir, ["Fixed hard stone lock and added layered rain & puddle reflections"])
        ho_ok = qr.check_handover(rounds_dir)
        self.assertEqual(ho_ok["status"], "HAND OVER: OK")
        self.assertTrue(Path(ho_ok["handover_file"]).is_file())

    def test_17_ref_route_and_record_pixel_video_checks(self) -> None:
        # Reference router covers all 5 scene kinds and extracts v4.0 sections cleanly
        for kind in ("cinematic_sideview", "topdown_village", "cyberpunk_rain", "interior_dungeon", "pure_nature"):
            txt = rr.format_route(kind)
            self.assertIn(f"ROUTE: {kind}", txt)
        title4, body4 = rr.get_section("04", "4")
        self.assertIn("Living Ecosystem", title4)
        self.assertIn("volumetric_light_shaft.gdshader", body4)
        title3, body3 = rr.get_section("03", "4")
        self.assertIn("Not seen", body3)

        # Video encoder even-upscale rule + loop seam & cadence validator
        self.assertEqual(rpv.choose_even_upscale(480, 270, 1920), 4)
        self.assertEqual(rpv.choose_even_upscale(640, 360, 1920), 2)
        self.assertEqual(rpv.choose_even_upscale(640, 360, 2560), 4)

        seq_dir = self.d / "seq"
        seq_dir.mkdir()
        # Even 2-frame stepped loop where frame 0 == frame 6 (SEAM_EXACT + CADENCE_OK)
        for idx, offset in enumerate([0, 0, 12, 12, 24, 24, 0]):
            im = Image.new("RGB", (64, 36), (12, 18, 28))
            ImageDraw.Draw(im).rectangle([8 + offset, 10, 20 + offset, 26], fill=(230, 180, 90))
            im.save(seq_dir / f"f_{idx:04d}.png")
        chk = rpv.encode_pixel_video(seq_dir, "f_*.png", self.d / "out.mp4", check_only=True)
        self.assertEqual(chk["status"], "CHECK_ONLY")
        self.assertEqual(chk["analysis"]["seam_verdict"], "SEAM_EXACT")
        self.assertEqual(chk["analysis"]["cadence_verdict"], "CADENCE_OK")

    def test_18_v4_cinematic_godot_recipes_static_lint(self) -> None:
        proj = self.d / "v4_proj"
        sh_dir = proj / "shaders"
        core_dir = sh_dir / "core"
        sc_dir = proj / "scripts"
        core_dir.mkdir(parents=True)
        sc_dir.mkdir(parents=True)

        # Copy ALL shaders & scripts from recipes/godot4/
        src_recipes = ROOT / "recipes" / "godot4"
        for sf in (src_recipes / "shaders").rglob("*.gdshader*"):
            rel = sf.relative_to(src_recipes / "shaders")
            dst = sh_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(sf.read_text(encoding="utf-8"), encoding="utf-8")
        for gdf in (src_recipes / "scripts").glob("*.gd"):
            (sc_dir / gdf.name).write_text(gdf.read_text(encoding="utf-8"), encoding="utf-8")

        (proj / "project.godot").write_text(
            "[application]\nconfig/name=\"v4_lint_test\"\n"
            "[rendering]\ntextures/canvas_textures/default_texture_filter=0\n"
            "2d/snap/snap_2d_transforms_to_pixel=true\nviewport/hdr_2d=false\n"
            "[shader_globals]\n"
            "world_mood_time={\"type\":\"float\",\"value\":1.0}\n"
            "wind_time={\"type\":\"float\",\"value\":0.0}\n"
            "world_emissive_bits={\"type\":\"int\",\"value\":255}\n",
            encoding="utf-8",
        )
        res = cgp.lint_godot_project(proj)
        self.assertEqual(res["status"], "PASS", msg=f"Lint errors: {res.get('errors')}")
        self.assertGreaterEqual(res["checks"]["shaders_checked"], 13)


if __name__ == "__main__":
    unittest.main(verbosity=2)
