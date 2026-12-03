---
name: concept-to-godot-pixel-scene
description: Convert a single concept art image of any genre (pastoral village, pure nature, ancient town, cyberpunk neon alley, sci-fi station, dungeon) into an editable, modular 2D/pseudo-2.5D pixel-art Godot 4.3+ Environment.tscn pack supporting both host-native image generation/editing (Codex Desktop / ChatGPT / Antigravity, zero API key) and BYOK REST APIs (GPT Image / Gemini Banana), with zero-drift object peeling, unified pixel grid & palette locking, tight-atlas GPU wind trees, reactive grass, 6-step water/neon puddles, walkable overpasses, Bayer roof occlusion, 8-role semantic LUT moods, and zero-safe Q_fixed EDT lighting.
---

# Concept-to-Godot Pixel Scene Skill (v3.2 Agent-First)

Use this skill whenever the user wants to turn a **concept art image** into a **playable, editor-ready 2D / pseudo-2.5D pixel-art Godot 4.3+ scene pack** (`Environment.tscn` + reusable per-object sub-scenes `objects/*.tscn` + optional `PlayableDemo.tscn`).

## Division of Labor (Follow Strictly)

- **You (the Agent)** handle vision understanding, scene breakdown, object masking strategy, proportion checking, Godot `.tscn` authoring, visual polish across iterations, **and — when running in a host with built-in image generation/editing (`host_native` mode, e.g., Codex Desktop / ChatGPT Desktop / Antigravity) — direct Phase 2 plate healing & sprite-sheet generation with ZERO external API keys**.
- **`scripts/*.py` (Pure Python 3.10+ + Pillow)** handle deterministic math & plumbing you should NEVER improvise by hand: optional BYOK REST calls (`OPENAI_API_KEY` / `GEMINI_API_KEY`) when no host-native image tool exists, `chroma-clean` binary-alpha cleanup for host-native sheets, zero-drift mask stitching (`plate_stitch.py`), dual-mask multi-component extraction, pixel grid recovery & OKLab palette locking, broadleaf/pine tight-atlas splitting, 1px-padded EDT normal baking, water SDF baking, 8-role × 5-mood LUT & raw index baking, 4× pinhole contact sheets, and Godot static linting.
- **`recipes/godot4/`** holds benchmark-hardened `.gdshaderinc`, `.gdshader`, and `.gd` building blocks. Copy ONLY the recipes needed for the current scene into `packs/<scene_slug>/` and wire them directly.

### Image Backend Selection (Phase 2 — Choose One Automatically)
1. **Mode A — `host_native` (Zero API Key, PREFERRED in Codex Desktop / ChatGPT Desktop / Antigravity)**: If your host runtime has a built-in image generation/editing tool, use it directly for Phase 2 plate healing & sprite-sheet generation and save raw images to `work/raw_edits/`. **Do NOT call OpenAI Images / Gemini REST APIs and do NOT require `OPENAI_API_KEY` or `.env.local`.** Every host-native edited plate MUST STILL pass through `scripts/plate_stitch.py` (`0 px` drift outside `inpaint_mask`) and every host-native sprite sheet MUST pass through `scripts/image_provider.py chroma-clean` → `scripts/sheet_slicer.py` → `scripts/pixel_clean.py`.
2. **Mode B — BYOK REST (`scripts/image_provider.py edit|sheet`)**: Use only when the host has no built-in image generator/editor (e.g., Claude Code CLI or headless terminals) with `OPENAI_API_KEY`, `GEMINI_API_KEY`, or an `openai_compatible` gateway.

Read `references/01-concept-intake-and-peeling.md`, `references/02-godot-architecture-rules.md`, `references/03-benchmark-pitfalls-and-qa.md`, and **`references/04-lighting-world-color-and-foliage-rules.md`** on demand when working through the corresponding phase.

> **Mandatory Lighting & Foliage Rules (`references/04-lighting-world-color-and-foliage-rules.md`)**:
> 1. Always build **Two-Layer Atmosphere**: Layer 1 = unified semantic `WorldColor` LUT (never muddy grey dark overlays), Layer 2 = time-of-day rotating directional sun/moon light + `Q_fixed` EDT-normal local point lights (windows, doors, streetlamps, player lantern) re-illuminating `lit_base_rgb` so warm lights glow warmly over dark night surfaces!
> 2. Every runtime-created `ShaderMaterial` (including `tree_wind_instance.gd` & `Player`) MUST register with `WorldLightManager`.
> 3. **Disjoint Motion Domains & Zero-Ghosting Foliage (`scripts/terrain_motion_masks.py`)**: Always partition `terrain_plate.png` into strictly disjoint `HARD_LOCKED` (dilated `>= 1px` guard, `0 px` motion!), `OPEN_WATER`, and `GROUND_FOLIAGE` (meadow grass, bushes, enclosed wildflowers). Peel ALL tall reeds/grass clumps COMPLETELY with `peel-clump --pad-x 4` AND heal `terrain_plate.png` underneath (**ZERO static duplicate ghosting**, **ZERO unpadded tip clipping**).
> 4. **Zero Bank-Stone / Bank-Grass Water Mask Bleed & Calm 5 FPS Cadence**: Always refine water masks via `water_sdf.py --refine-plate <terrain.png> --erode-px 1 --debug-overlay <qa.png>`, keep water/grass/reeds on a harmonized serene `5 FPS` prevailing-wind cadence, and verify **ALL THREE domains simultaneously** on multi-frame live GPU captures (`hard_locked == 0 px`, `open_water > 0`, `foliage + reeds > 0`).

---

## 5-Phase Execution SOP

### Phase 1 — Hard Concept Intake Gate, Approved Master & Acceptance Contract
1. **MANDATORY Hard Concept Intake Gate (BEFORE ANY Phase 2 API Spend!)**:
   - Default PC 16:9 HD-pixel tier is **`640×360`** (`720p ×2`, `1080p ×3`, `1440p ×4`, `4K ×6` with uniform integer pixel width; prioritize verifying `1080p` and `1440p`). Note: 16:10 displays such as Steam Deck `1280×800` are separate (`640×360 × 2` leaves `40 px` top/bottom letterbox to keep exact 16:9 framing unless extra vertical scene art is authored).
   - Run immediately on the user's input image (2-stage: attempts 1-pass grid repair via MIT `Retro-Diffusion/pixel-art-fixer` `pixelfixer --extract` or built-in snap when a >=target 16:9 image has blur/compression mixels, then **strictly re-gates the recovered grid**!):
     ```bash
     python3 scripts/pixel_clean.py --input <concept_image> --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png
     ```
     *(Pass `--target-tier 480x270` only if the user explicitly wants `480×270` native density, or `--allow-wide-scroll` for wide scrolling maps such as `1280×360`.)*
   - **STOP IMMEDIATELY ON `CONCEPT_REJECTED` (exit code 2)**:
     - If aspect ratio/raw size is wrong, OR if even after `pixel-art-fixer` extraction the true pixel grid is still coarser than `640×360` (e.g., `480×270`), **STOP IMMEDIATELY before Phase 2** — never fake-upscale `480×270` to `640×360`!
     - Report the exact detected effective grid (`detected_logical_size`, `detected_pitch`), fixer result (`auto_fix`), and rejection code(s), AND give the user the ready-to-adapt **Regeneration Prompt Templates** from the JSON output / `references/01-concept-intake-and-peeling.md` (plus optional `Retro-Diffusion/pixel-art-fixer` install link if `pixelfixer` was absent on a blurry input) so they can regenerate a qualifying concept image (or explicitly authorize proceeding at the detected native tier `1:1`).
2. **Inspect Scene Metadata & Lock `work/approved_master.png`**:
   - Record **Genre & Lighting Mode**: `daylight_base` | `sunset_base` | `night_or_neon_base` | `indoor_alert_base`. **Never** repaint a native dark cyberpunk/sunset concept into sunny noon unless asked.
   - Preserve up to `256` exact approved colors — do NOT silently crush a 64-color sunset to 32/48 colors! Clean JPEG noise or upscaled grid snaps via `scripts/pixel_clean.py --input ... --out work/approved_master.png --extract-palette work/master_palette.json --max-colors 256` and visually verify against the original before peeling.
   - *External layers shortcut*: If the user already split layers externally (Seedream 5.0, Pixploder, LayerGrab, Krita `.psd`, Qwen/SAM), pass full-canvas PNGs to `scripts/sheet_slicer.py layers` to auto-generate `work/layers.json` with exact `crop_rect`s and skip straight to Phase 3.
3. **Create `work/acceptance_contract.json` (Locks the Single Delivery Goal)**:
   - Before peeling, write `work/acceptance_contract.json` (schema in `references/03-benchmark-pitfalls-and-qa.md`) listing:
     - **`concept_fidelity`**: Every key landmark (position, proportion, agreed `1:1` camera framing, and initial lighting/mood parity against `approved_master.png`);
     - **`user_requirements`**: Every explicit requirement from the user (e.g., rotating waterwheel, walkable bridge, movable buildings with clean healed footprint, mood/theme/emissive switches, `0 px` stone motion);
     - **`resolution_checks`**: `1080p (1920×1080)` and `1440p (2560×1440)` full framing & uniform pixel-edge integrity checks.
   - *Scope boundary*: 2.5D (`Node3D` + `Sprite3D`) stays `DEFERRED` unless a concrete scene explicitly requests true 3D perspective or depth camera movement.

### Phase 2 — Dual-Mask Zero-Drift Peeling & Locked Generation
1. Plan each object in the scene as `PEEL_DIRECT` (intact hero object), `PEEL_AND_HEAL` (occluded hero object behind a foreground tree/lamp), or `SHEET_REGEN_LOCKED` (reusable/cut-off/multi-frame variants).
2. **Always separate `object_mask` vs `inpaint_mask`**:
   - **`object_mask`**: Filled silhouette of the object itself (interior holes filled!). Prevents same-color background pixels from punching pinholes inside extracted trees/houses when moved!
   - **`inpaint_mask` (`⊇ object_mask`)**: Object silhouette PLUS cast ground shadow, baked wall neon glow, or reflection footprint.
3. Run bounded depth passes (typically 2–3 passes) using **Mode A (`host_native` built-in image tool → `work/raw_edits/passN_raw.png`)** OR **Mode B (`scripts/image_provider.py edit`)**:
   - **Pass 1**: Erase foreground props/signs (+ baked glow) and trees overlapping hero buildings → stitch via `scripts/plate_stitch.py --base ... --edit ... --inpaint-mask ... --out work/mid_plate.png` (**0 px drift outside `inpaint_mask`**, check `aspect_warning` is absent) → extract objects via `scripts/diff_extract.py --object-mask ... --layers-json work/layers.json`.
   - **Pass 2**: Erase standalone hero structures/trees from `work/mid_plate.png` → stitch guaranteed clean `work/terrain_plate.png` + extract intact buildings (with healed walls behind moved trees!) into `work/layers.json`.
   - **Pass 3** *(if horizon/sky exists)*: Peel `sky_base`, unique celestials (single sun/moon), repeating cloud bands, and distant mountain ridges.
4. For `SHEET_REGEN_LOCKED` items (extra trees, grass tufts, 15-tile ground sets, stalls, distant traffic), pack into 1–2 sheets using **Mode A (host-native image generator passing `approved_master.png` + peeled real sprites + `assets/checkerboard_16x16.png` → `scripts/image_provider.py chroma-clean`)** OR **Mode B (`scripts/image_provider.py sheet`)** → slice with `scripts/sheet_slicer.py`.
5. **Mandatory 4× Pinhole & Proportion Review**: Run `scripts/contact_sheet.py pinhole` over magenta (`#ff00ff`) and cyan (`#00ffff`) checkerboards and visually inspect every extracted object! Fix any internal pinholes, leftover halos, or scale mismatches before Phase 3.

### Phase 3 — Deterministic Pixel Baking
Run only the CLI tools needed by this scene, keeping ONE shared grid and `work/master_palette.json` (`<= 256` colors):
- `scripts/pixel_clean.py --palette-json work/master_palette.json` (hard binary alpha `0/255`, `>30%` drift gate on regenerated assets).
- `scripts/tree_split.py` (broadleaf `--color-profile green|autumn|sakura|alien` or `--kind pine` → tight Atlas with `1px` gutter, `clump_id < 64`, 100% rest-frame parity check).
- `scripts/edt_normal.py` (1px-padded outline EDT normal map for lit sprites).
- `scripts/water_sdf.py` (liquid mask → RGBA8 `shore_sdf.png` for ponds/rivers/wet neon puddles; always pass `--refine-plate <terrain.png> --erode-px 1 --debug-overlay <qa.png>` so bank stones, boulders, and reeds NEVER overlap the water ripple mask!).
- `scripts/terrain_motion_masks.py` (`peel-clump --pad-x 4` to extract complete tall reed/grass clumps with horizontal sway padding + healed background underneath so ZERO static ghost remains; `partition` to produce strictly disjoint `HARD_LOCKED` / `OPEN_WATER` / `GROUND_FOLIAGE` masks + 3-color QA overlay).
- `scripts/lut_builder.py build-lut` (`--mode daylight_base|sunset_base|night_or_neon_base|indoor_alert_base` + `--base-state-index` so the approved master's native mood is preserved 1:1!) and `lut_builder.py bake-index` (**explicit `emissive_mask` takes strict precedence** so bright graffiti stays dark while white neon tubes / warm windows glow).
- Visually inspect `scripts/contact_sheet.py clumps` and LUT mood swatches before assembling Godot.

### Phase 4 — Drop-In Editable Godot 4.3+ Pack Assembly
Build a self-contained pack at `packs/<scene_slug>/` (relocatable into any existing Godot 4.3+ game!):
1. **`packs/<scene_slug>/Environment.tscn`** (PRIMARY deliverable — ZERO player or Debug HUD baked in!):
   - Copy required `shaders/core/*.gdshaderinc`, per-primitive `.gdshader`, and `.gd` files from `recipes/godot4/`.
   - **Parallax2D Sky Rule**: Repeating cloud/mountain bands use `repeat_size = Vector2(loop_w, 0)` and `repeat_times = max(2, ceil(vw / loop_w) + 1)`. **Unique celestials (single sun/moon) MUST use `repeat_size = Vector2(0, 0)` and `repeat_times = 1`!**
   - **Exact Foot-Anchor Positioning (From `work/layers.json`)**: On EVERY cropped `Sprite2D` sub-scene (`packs/<slug>/objects/*.tscn`), explicitly set:
     ```gdscript
     centered = false
     node.position = Vector2(crop_x, crop_y) + Vector2(round(fx * crop_w), round(fy * crop_h))
     sprite.offset = -Vector2(round(fx * crop_w), round(fy * crop_h))
     ```
   - **Per-Tree Editable Y-Sort**: Every near/mid interactive tree is its own reusable sub-scene (`objects/Tree_*.tscn` using `tree_wind_instance.gd`, 1 DC/tree, `clump_id < 64`) so Godot `y_sort_enabled` interleaves actors cleanly between staggered trees AND designers can freely move/duplicate any tree.
   - Include `packs/<scene_slug>/HOST_INTEGRATION.md` documenting required `[shader_globals]` and `[autoload]` entries.
2. **`scenes/PlayableDemo.tscn`** (SECONDARY test wrapper): Instances `packs/<scene_slug>/Environment.tscn` + optional `Player.tscn` + collapsible `scene_debug_hud.gd` (`Hide (H)` / `F2` clean mode) + `qa_capture_runner.gd`.
   - **Default `1:1` Camera Rule**: For single-screen concepts (`480×270` / `640×360` / `960×540`), `Camera2D` MUST start at **`zoom = Vector2(1, 1)`** (checked by `check_godot_project.py lint`) — NEVER default to `2×` zoom that doubles pixel coarseness!

### Phase 5 — Requirement-Driven Acceptance Verification & Host-Project Drop-In
1. **Tier 1 (Always-On)**:
   - Run `scripts/check_godot_project.py lint <project_dir>` (0 errors required — validates res:// paths, lossless imports, `tall_grass` sway padding, single-screen `1:1` camera zoom, zero secret leaks).
   - Run `scripts/check_godot_project.py install-pack --pack <proj>/packs/<slug> --host <clean_host_proj>` to verify clean drop-in integration into a separate host project!
   - Visually compare rest-frame composite against `work/approved_master.png` via `scripts/contact_sheet.py compare`.
2. **Tier 2A & 2B (When `GODOT_BIN` Exists — Prove Every Contract Item!)**:
   - Run `scripts/check_godot_project.py run-godot-qa --project <proj> --method <forward_plus|mobile|gl_compatibility>`.
   - Verify **every single item in `work/acceptance_contract.json`** on real Godot GPU captures:
     - **Concept Fidelity**: Open `Environment.tscn` at agreed `1:1` camera & initial mood → inspect landmark positions, proportions, and base color/lighting parity vs `approved_master.png`.
     - **User Requirements**: Prove every requested motion (multi-frame GPU proof), every walkable bridge/path, every movable building/tree (moved original exposes clean healed footprint + zero pinholes), and simultaneous 3-domain stability (`hard_locked == 0 px`, `open_water > 0`, `foliage + reeds > 0`).
     - **1080p & 1440p Output Checks**: Verify full framing and uniform integer pixel edges at `1920×1080` and `2560×1440` (explicitly noting integer letterboxing if native master is `480×270` on `1440p` or on `1280×800` 16:10).
   - Update every item's `status` + `proof_path` in `work/acceptance_contract.json` and run:
     ```bash
     python3 scripts/check_godot_project.py verify-acceptance --contract work/acceptance_contract.json
     ```
3. **Honest Reporting**: Explicitly separate `PROVEN` (executed checks & visually inspected proofs), `INFERRED`, and `UNMEASURABLE` (e.g., Godot GPU execution when `GODOT_BIN` is absent on the current machine).
