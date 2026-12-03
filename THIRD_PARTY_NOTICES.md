# Third-Party Notices & Attributions

This skill package (`concept-to-godot-pixel-scene`) is licensed under the MIT License for all original scripts, documentation, and Godot 4 recipes.

Several algorithmic patterns, Godot 4 serialization conventions, and optional external integrations were informed by or interoperate with the following open-source projects and technical references:

1. **Retro-Diffusion/pixel-art-fixer** (MIT License)
   - https://github.com/Retro-Diffusion/pixel-art-fixer
   - Optional external adapter hook in `scripts/pixel_clean.py` for zero-model two-stage pixel grid recovery.

2. **Saladin2020/easyscene** (MIT License)
   - https://github.com/Saladin2020/easyscene
   - Informed Godot 4.3+ `TileMapLayer` format-0 little-endian binary `tile_map_data` encoding, `Parallax2D` `repeat_times` sizing, and minimal `project.godot` pixel-perfect settings.

3. **2shady4u/godot-krita-importer** (MIT License)
   - https://github.com/2shady4u/godot-krita-importer
   - Informed tight-crop bounding-box coordinate compensation, `sRGB IEC61966-2.1` 8-bit RGBA round-trip hygiene, and stale texture cleanup discipline.

4. **fujikento/sam-figma-layer** (MIT License)
   - https://github.com/fujikento/sam-figma-layer
   - Informed small-first overlap pixel ownership resolution and strip-vs-object layer classification heuristics.

5. **pablogila/TileMapDual** (MIT License)
   - https://github.com/pablogila/TileMapDual
   - Optional Godot 4 dual-grid autotile integration documented in `references/`.

6. **QwenLM/Qwen-Image-Layered** (Apache-2.0 License)
   - https://github.com/QwenLM/Qwen-Image-Layered
   - Documented as an optional external multi-RGBA layer source via `work/layers.json`.

7. **Pixel-Art Technique References**
   - Watershed tree-canopy clump splitting, indexed-tone 6-step pond water, outline EDT normal maps, and LUT day/night indexing concepts informed by public pixel-art engineering guides (`@asynkimo` / SpriteCook) and independent real-GPU (Intel UHD Graphics 630 ANGLE Metal WebGL2) ablation benchmarks (`M2` tight-atlas GPU wind trees, `G1-A` active-list row-batched grass, `O3+O2` RoofOnly Bayer occlusion with hysteresis, and post-accumulation zero-safe `Q_fixed` multi-color lighting).
