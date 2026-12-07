---
name: concept-to-godot-pixel-scene
description: Convert a single concept art image of any genre or camera framing (cinematic side-view rainy alley/station/rooftop/harbor, 3/4 top-down pastoral village, ancient town, cyberpunk neon alley, sci-fi station, dungeon) into a living, cinematic, editable 2D/pseudo-2.5D pixel-art Godot 4.3+ Environment.tscn pack supporting both host-native image generation/editing (Codex Desktop / ChatGPT / Antigravity, zero API key) and BYOK REST APIs (GPT Image / Gemini Banana), with zero-drift object peeling, unified pixel grid & palette locking, high-contrast cinematic OKLab LUTs, soft window pools + 2D occluder shadows + GI bounce + pixel bloom, volumetric god rays, live screen-mirror wet puddles, coherent steam/rain/cloth/pendulum lanterns/wildlife/transit movers, tight-atlas GPU wind trees, reactive grass, and disciplined visual look-round QA.
---

# Concept-to-Godot Pixel Scene Skill (v4.0 Cinematic & Living Worlds)

Use this skill whenever the user wants to turn a **concept art image** into a **cinematic, alive, playable, editor-ready 2D / pseudo-2.5D pixel-art Godot 4.3+ scene pack** (`Environment.tscn` + reusable per-object sub-scenes `objects/*.tscn` + optional `PlayableDemo.tscn`).

> **v4.0 Core Upgrade — Beyond "Static Art + Engineering Lint"**:
> Rest-frame pixel fidelity (`0 px` drift) and `0 px` stone wobble are **only the engineering floor**, NOT the visual finish line! Every delivered scene must ALSO achieve **cinematic atmosphere, dramatic key-to-shade contrast, and living environmental motion** (volumetric light shafts, vivid wet/water reflections, coherent steam, swaying hanging lanterns, layered weather, wildlife flocks, or periodic transit) verified through iterative visual look-rounds (`scripts/qa_round.py`).

## Division of Labor & On-Demand Reference Routing

- **Route references first (save context!)**: Run `python3 scripts/ref_route.py --scene-kind <cinematic_sideview|topdown_village|cyberpunk_rain|interior_dungeon|pure_nature>` at Phase 1 and load ONLY the sections needed for your scene & phase (`python3 scripts/ref_route.py <01|02|03|04> <section>`).
- **You (the Agent)** handle vision understanding, scene breakdown, object masking strategy, proportion checking, Godot `.tscn` authoring, cinematic atmosphere & living ecosystem staging, iterative visual look-rounds (`qa_round.py`), **and — when running in a host with built-in image generation/editing (`host_native` mode, e.g., Codex Desktop / ChatGPT Desktop / Antigravity) — direct Phase 2 plate healing & sprite-sheet generation with ZERO external API keys**.
- **`scripts/*.py` (Pure Python 3.10+ + Pillow)** handle deterministic math & QA plumbing you should NEVER improvise by hand: optional BYOK REST calls (`OPENAI_API_KEY` / `GEMINI_API_KEY`), `chroma-clean` binary-alpha cleanup, zero-drift mask stitching (`plate_stitch.py`), dual-mask extraction, pixel grid recovery & OKLab palette locking, broadleaf/pine tight-atlas splitting, 1px-padded EDT normal baking, water SDF baking, 8-role × 5-mood standard & high-contrast cinematic LUT baking, 4× pinhole contact sheets, Godot static linting, **visual look-rounds & handover gate (`qa_round.py`)**, **doc routing (`ref_route.py`)**, and **even-scale pixel video/GIF recording (`record_pixel_video.py`)**.
- **`recipes/godot4/`** holds benchmark-hardened `.gdshaderinc`, `.gdshader`, and `.gd` building blocks — including v4.0 cinematic shaders (`volumetric_light_shaft.gdshader`, `puddle_reflection.gdshader`, `depth_haze_band.gdshader`, `pixel_bloom_grade.gdshader`) and living ecosystem kits (`coherent_steam.gd`, `hanging_sway_prop.gd`, `wave_cloth_line.gd`, `ambient_weather_rain.gd`, `ambient_critters.gd`, `transit_mover.gd`). Copy ONLY the recipes needed for the current scene into `packs/<scene_slug>/`.

### Image Backend Selection (Phase 2 — Choose One Automatically)
1. **Mode A — `host_native` (Zero API Key, PREFERRED in Codex Desktop / ChatGPT Desktop / Antigravity)**: Use the host's built-in image generation/editing tool directly for Phase 2 plate healing & sprite-sheet generation and save raw images to `work/raw_edits/`. **Do NOT call OpenAI Images / Gemini REST APIs and do NOT require `OPENAI_API_KEY` or `.env.local`.** Every host-native edited plate MUST STILL pass through `scripts/plate_stitch.py` (`0 px` drift outside `inpaint_mask`) and every host-native sprite sheet MUST pass through `scripts/image_provider.py chroma-clean` → `scripts/sheet_slicer.py` → `scripts/pixel_clean.py`.
2. **Mode B — BYOK REST (`scripts/image_provider.py edit|sheet`)**: Use only when the host has no built-in image generator/editor (e.g., Claude Code CLI or headless terminals) with `OPENAI_API_KEY`, `GEMINI_API_KEY`, or an `openai_compatible` gateway.

> **Mandatory Cinematic Lighting, Atmosphere & Foliage Rules (`scripts/ref_route.py 04`)**:
> 1. **High-Contrast Two-Layer Atmosphere (Zero Washed-Out Blue-Grey Nights!)**: Layer 1 = unified semantic `WorldColor` LUT with **`--contrast-profile cinematic`** (or `cinematic_noir` / `rainy_neon` / `amber_hearth` themes) so unlit night surfaces anchor into deep shared shadow ink while `emissive_warm`/`emissive_neon_cool` stay luminous. Layer 2 = `WorldLightManager` directional sun/moon light + post-accumulation `Q_fixed` point & **`soft: true` flat-topped window lights** + optional **2D occluder cast shadows (`occluder_texture`)** + **GI bounce spill** + **`pixel_bloom_grade.gdshader`**!
> 2. **Every runtime-created `ShaderMaterial`** (including `tree_wind_instance.gd` & `Player`) MUST register with `WorldLightManager` and `WorldColor`.
> 3. **Disjoint Motion Domains & Zero-Ghosting Foliage (`scripts/terrain_motion_masks.py`)**: Partition `terrain_plate.png` into strictly disjoint `HARD_LOCKED` (dilated `>= 1px` guard, `0 px` motion!), `OPEN_WATER`, and `GROUND_FOLIAGE`. Peel ALL tall reeds/grass clumps completely with `peel-clump --pad-x 4` AND heal `terrain_plate.png` underneath (**ZERO static duplicate ghosting**, **ZERO unpadded tip clipping**).
> 4. **Zero Bank-Stone Water Bleed + Living Ecosystem Motion**: Refine water masks via `water_sdf.py --refine-plate <terrain.png> --erode-px 1 --debug-overlay <qa.png>`. Pair hard-surface locking with **broad cinematic life** (`volumetric_light_shaft.gdshader`, `puddle_reflection.gdshader`, `coherent_steam.gd`, `hanging_sway_prop.gd`, `wave_cloth_line.gd`, `ambient_weather_rain.gd`, `ambient_critters.gd`, `transit_mover.gd`) all coupled to ONE global `Wind` field at harmonized stepped cadence — target `>= 20%` (ideally `35%–55%`) 16×9 screen tile motion coverage on multi-frame GPU captures!

---

## 5-Phase Execution SOP

### Phase 1 — Hard Concept Intake Gate, Aesthetic Audit & Acceptance Contract
1. **MANDATORY Hard Concept Intake Gate (BEFORE ANY Phase 2 Spend!)**:
   - Default PC 16:9 HD-pixel tier is **`640×360`** (`720p ×2`, `1080p ×3`, `1440p ×4`, `4K ×6` with uniform integer pixel width; prioritize verifying `1080p` and `1440p`).
   - Run immediately on the user's input image (2-stage: attempts 1-pass grid repair via MIT `Retro-Diffusion/pixel-art-fixer` `pixelfixer --extract` or built-in snap when a >=target 16:9 image has blur/compression mixels, then **strictly re-gates the recovered grid**!):
     ```bash
     python3 scripts/pixel_clean.py --input <concept_image> --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png
     ```
     *(Pass `--target-tier 480x270` only if the user explicitly wants `480×270` native density, or `--allow-wide-scroll` for wide scrolling maps.)*
   - **STOP IMMEDIATELY ON `CONCEPT_REJECTED` (exit code 2)**: Report `detected_logical_size`, `detected_pitch`, `auto_fix`, and give ready-to-adapt **Cinematic Regeneration Prompt Templates** from `references/01-concept-intake-and-peeling.md` (covering both cinematic side-view and 3/4 top-down framing with dark foreground framing ink, 70/30 calm-vs-detail balance, and strong key-to-shade contrast).
2. **Inspect Scene Metadata & Lock `work/approved_master.png`**:
   - Choose **`scene_kind`** (`cinematic_sideview` | `topdown_village` | `cyberpunk_rain` | `interior_dungeon` | `pure_nature`) and run `python3 scripts/ref_route.py --scene-kind <kind>`.
   - Record **Genre & Lighting Mode**: `daylight_base` | `sunset_base` | `night_or_neon_base` | `indoor_alert_base`. **Never** repaint a native dark cyberpunk/sunset concept into sunny noon unless asked.
   - Preserve up to `256` exact approved colors (`scripts/pixel_clean.py --input ... --out work/approved_master.png --extract-palette work/master_palette.json --max-colors 256`).
   - *External layers shortcut*: If the user already split layers externally, pass full-canvas PNGs to `scripts/sheet_slicer.py layers` to auto-generate `work/layers.json` and jump to Phase 3.
3. **Create `work/acceptance_contract.json`**:
   - List `concept_fidelity`, `user_requirements` (including cinematic atmosphere & living ecosystem motion elements!), and `resolution_checks` (`1080p` and `1440p`).

### Phase 2 — Dual-Mask Zero-Drift Peeling & Locked Generation
1. Plan each object as `PEEL_DIRECT`, `PEEL_AND_HEAL`, or `SHEET_REGEN_LOCKED`.
2. **Always separate `object_mask` (filled silhouette, zero pinholes!) vs `inpaint_mask` (`⊇ object_mask`, includes cast shadows/glows/reflections)**.
3. Run 2–3 bounded depth passes using **Mode A (`host_native`)** OR **Mode B (`scripts/image_provider.py edit`)** → ALWAYS stitch with `scripts/plate_stitch.py` (`outside_drift_pixels == 0`, no `aspect_warning`) → extract with `scripts/diff_extract.py`.
4. Pack any `SHEET_REGEN_LOCKED` variants into 1–2 sheets → `chroma-clean` (Mode A) → `sheet_slicer.py` → `pixel_clean.py`.
5. **Mandatory 4× Pinhole & Proportion Review**: Inspect `scripts/contact_sheet.py pinhole` over magenta/cyan checkerboards before Phase 3.

### Phase 3 — Deterministic Pixel Baking
Run only the CLI tools needed by this scene, keeping ONE shared grid and `work/master_palette.json` (`<= 256` colors):
- `scripts/pixel_clean.py --palette-json work/master_palette.json`
- `scripts/tree_split.py` (broadleaf/pine tight atlas, `clump_id < 64`, 100% rest-frame parity)
- `scripts/edt_normal.py` (1px-padded outline EDT normal map for lit sprites)
- `scripts/water_sdf.py --refine-plate <terrain.png> --erode-px 1 --debug-overlay <qa.png>`
- `scripts/terrain_motion_masks.py` (`peel-clump --pad-x 4` + disjoint `partition`)
- `scripts/lut_builder.py build-lut --contrast-profile cinematic` (preserves `0 px` untouched `base_state_index` while deepening non-base night/blue-hour shadows for dramatic `>= 3:1` lamp & reflection contrast!) + `lut_builder.py bake-index` (explicit `--emissive-slot-mask` for up to 8 independent light circuits).

### Phase 4 — Drop-In Editable Godot 4.3+ Pack Assembly + Living Ecosystem Staging
Build a self-contained pack at `packs/<scene_slug>/`:
1. **`packs/<scene_slug>/Environment.tscn`** (PRIMARY deliverable — ZERO test player or Debug HUD baked in!):
   - Copy required shaders/scripts from `recipes/godot4/`.
   - **Parallax2D Sky & Depth Haze**: Repeating bands use `repeat_size = Vector2(loop_w, 0)`; unique celestials (single sun/moon) MUST use `repeat_size = Vector2(0, 0)` and `repeat_times = 1`. Apply `depth_haze_band.gdshader` (`keep_shade > 0.35`) to mid/far planes for rigid atmospheric depth separation!
   - **Exact Foot-Anchor Positioning** (`centered = false`, `node.position = crop + foot_px`, `sprite.offset = -foot_px`) and **Per-Tree Editable Y-Sort** (`objects/Tree_*.tscn`, 1 DC/tree).
   - **Cinematic Lighting, Reflections & Bloom**: Register `WorldLightManager` with `soft: true` for window panes, optional `occluder_texture` for real 2D cast shadows, `gi_bounce_strength` for warm masonry spill, `volumetric_light_shaft.gdshader` for sunbeams/headlights, `puddle_reflection.gdshader` for wet-street/water mirror reflections, and `pixel_bloom_grade.gdshader` on a world-post CanvasLayer (below HUD!).
   - **Living Ecosystem Layer (Mandatory for Non-Still Deliverables)**: Stage at least **3–5 scene-appropriate living elements** coupled to global `Wind` (`coherent_steam.gd`, `hanging_sway_prop.gd`, `wave_cloth_line.gd`, `ambient_weather_rain.gd` rain/snow/shaft-motes, `ambient_critters.gd` flocks/fish, `transit_mover.gd` tram/boat/beam) so the world breathes across foreground, midground, and background!
   - Include `packs/<scene_slug>/HOST_INTEGRATION.md`.
2. **`scenes/PlayableDemo.tscn`**: Instances `Environment.tscn` + optional `Player.tscn` + collapsible `scene_debug_hud.gd` + `qa_capture_runner.gd` (with `1:1` default camera zoom).

### Phase 5 — Visual Look-Rounds, Acceptance Verification & Crisp Showcase Capture
1. **Tier 1 (Always-On Static Gate)**:
   - `python3 scripts/check_godot_project.py lint <project_dir>` (0 errors required).
   - `python3 scripts/check_godot_project.py install-pack --pack <proj>/packs/<slug> --host <clean_host_proj>`.
2. **Tier 2 — Real Godot GPU Captures & Iterative Visual Look-Rounds (`qa_round.py`)**:
   - Run `python3 scripts/check_godot_project.py run-godot-qa --project <proj> --method <forward_plus|gl_compatibility>` (captures rest, multi-frame `qa_motion_00..05.png`, day/night/themes, moved-object, panned, and optional `--sweep` lighting variants!).
   - **Do NOT stop on the first passing build!** Run visual look-rounds:
     ```bash
     python3 scripts/qa_round.py run --frame <gpu_frame.png> --master work/approved_master.png --motion-dir <captures_dir> --hard-mask work/hard_locked_mask.png --mood <daylight|dusk|night> --dir qa/rounds
     ```
   - Inspect `qa/rounds/rNN/sheet.png` (and `vs-prev.png`) visually, record the 3 biggest visual improvements via `python3 scripts/qa_round.py note --dir qa/rounds "problem -> fix"`, polish lighting contrast, atmosphere, and motion coverage, and re-run until all `GATE` items clear and `vs-prev.png` confirms visual improvement.
   - Finalize ONLY through **`python3 scripts/qa_round.py handover --dir qa/rounds`** (`HAND OVER: OK`) AND **`python3 scripts/check_godot_project.py verify-acceptance --contract work/acceptance_contract.json`**.
3. **Optional Crisp Pixel Video / GIF Export**:
   - Use `python3 scripts/record_pixel_video.py --frames-dir <frames> --out showcase.mp4 --gif showcase.gif` (auto-selects even integer upscale `×2`/`×4` or `--pix-fmt yuv444p` to prevent YUV chroma smearing, and verifies `SEAM_EXACT`/`SEAM_OK` + `CADENCE_OK`).
4. **Honest Reporting**: Explicitly separate `PROVEN`, `INFERRED`, and `UNMEASURABLE` (e.g., if `GODOT_BIN` is absent), and cite any `Not seen` visual checks performed by eye (`references/03-benchmark-pitfalls-and-qa.md §4`).
