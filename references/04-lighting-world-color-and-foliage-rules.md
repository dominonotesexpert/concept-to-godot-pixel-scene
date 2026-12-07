# 04 — Pixel-Art Lighting, Day/Night World Color & Foliage Wind Isolation Rules

This reference codifies the battle-tested, two-layer lighting and unified world-color architecture plus hard-surface wind isolation rules that the Coding Agent MUST apply when designing any 2D / pseudo-2.5D pixel-art Godot 4 environment.

---

## 1. Two-Layer Architecture: Unified World Color + True Dynamic 2D Lighting

Never implement night or weather by slapping a dark semi-transparent rectangle over the screen (which crushes OKLab chroma by >50%, turns grass/roof/sky into uniform muddy grey, and darkens glowing windows). Always split atmosphere into **two cooperating layers**:

### Layer 1 — Unified Layered Semantic World-Color System (`WorldColor` + `world_semantic_lut.png`)
- **Single source of truth**: One shared LUT texture (`P × 40`, `P ≤ 256` exact approved colors × `8` material roles × `5` mood states) driven by one global shader uniform (`world_mood_time`), applied to all world layers while strictly excluding HUD/UI.
- **Role separation solves same-RGB conflicts**: Recording `(R = palette_index, G = material_role, B = emissive_slot, A = alpha)` ensures identical daytime colors transition differently at night:
  - `0: base_surface` (ground, grass, cobblestones, dirt) → shifts cool blue-indigo in shadow without crushing value hierarchy.
  - `1: organic_foliage` (trees, bushes, reeds) → deepens into rich cool teal-emerald at night.
  - `2: liquid_reflective` (rivers, ponds, puddles) → tracks sky temperature + specular highlights.
  - `3: structure_body` (walls, roofs, stone masonry) → cool moonlit architectural shadows.
  - `4: emissive_warm` (lit windows, open doors, paper lanterns, torches) → stays warm amber-gold at dusk/blue_hour/night! Two identical brown daytime windows can be controlled independently via explicit `emissive_mask` & `emissive_slot`.
  - `5: emissive_neon_cool` (cyan/magenta/lime neon signs, holograms) → constant-hue OKLab gamut projection (`|Δhue| < 2°`).
  - `6: accent_metal_glass` · `7: fx_atmosphere` (sky bands, clouds, mountains, moon/stars).
- **Mandatory intermediate transition state**: Always place an intermediate row (e.g. `blue_hour` between warm orange `sunset` and deep navy `night`) so linear LUT interpolation never passes through grey-beige mud.
- **Exact approved-concept anchor**: Row `base_state_index` stores the user's exact untouched concept-art palette (`0 px` drift at `world_mood_time == base_state_index`).
- **Import discipline**: All art, index textures, normal maps, and LUTs MUST be imported Lossless (`compress/mode=0`), `filter_nearest`, `mipmaps/generate=false`, `hdr_2d=false` (no sRGB-to-linear corruption on raw index bytes).
- **Multi-Role & Multi-Slot Index Baking (`scripts/lut_builder.py bake-index`)**:
  - Pass repeatable `--role-mask <role>:<mask.png>` on composite terrain plates so **river water (`liquid_reflective`)**, **distant buildings (`structure_body`)**, and **elevated treetops (`organic_foliage`)** each follow independent night/day curves even on the same texture!
  - Pass repeatable `--emissive-slot-mask <1..8>:<emissive_warm|emissive_neon_cool>:<mask.png>` so up to **8 independent emissive circuits** (e.g. Slot 1 = Door, Slot 2 = Right Window, Slot 3 = Distant Village, Slot 4 = Neon Sign A) toggle ON/OFF independently at runtime via `WorldColor.set_emissive_slot(slot_id, enabled)` (driven by global `int world_emissive_bits`), automatically syncing their matching `WorldLightManager` point lights!
- **Hot-Swappable World Color Themes & High-Contrast Cinematic Profile (Zero Art Redrawing)**:
  - Pass **`--contrast-profile cinematic`** to `lut_builder.py build-lut` whenever building atmospheric twilight/night/rainy scenes: it preserves row `base_state_index` 100% untouched (`0 px` rest fidelity!) while anchoring non-base night surfaces into deep shared cool-slate shadow ink (`L ≈ 0.05..0.28` instead of washed-out `0.47` blue-grey!) so local lamps, shafts, and reflections achieve `>= 3:1` dramatic contrast!
  - Generate multiple biome/weather LUTs from the exact same `master_palette.json` via `lut_builder.py build-lut --theme classic_blue|teal_mist|rainy_fog|winter_frost|arcane_dusk|cinematic_noir|rainy_neon|amber_hearth` (or `--theme-config custom_theme.json` for any genre!).
  - Register all LUTs with `WorldColor.register_theme(name, lut_tex)` and every world material with `WorldColor.register_material(mat)`. Calling `WorldColor.set_world_theme("cinematic_noir")` re-grades the ENTIRE world in 1 frame without repainting a single pixel!

### Layer 2 — True Dynamic 2D Lighting (`WorldLightManager` + `qfixed_light_core.gdshaderinc` + EDT Normals)
A color LUT sets the world's base mood, but **cannot replace real directional and local 2D light**. Layer 2 runs on top of Layer 1 on every world surface, structure, tree, grass tuft, and actor:

1. **Time-of-Day Directional Sun/Moon Light Arc**:
   - Driven automatically from `WorldColor.mood_time` via `WorldLightManager`:
     - `day (0.0)`: High overhead warm-white sun (`dir ≈ (-0.15, -0.55, 0.82)`), crisp top-edge highlights on roofs, trees, and actors.
     - `sunset (1.0)`: Low warm-amber oblique key light aligned with the concept's sun side (neutral baseline at `base_state_index` if the concept art already bakes sunset lighting, or subtle warm rim relief).
     - `blue_hour (2.0)`: Low violet-rose twilight rim while local warm lights fade up.
     - `night (3.0)`: Cool silver-blue moonlight (`dir ≈ (0.35, -0.50, 0.79)`) casting crisp directional lunar relief on roofs, trees, and stones while shifting visual focus onto warm local lights.
     - `dawn (4.0)`: Low warm rose-peach morning sun rising from the opposite azimuth (`dir ≈ (-0.65, -0.35, 0.67)`).
   - Quantized in discrete pixel-art steps over the sprite's **1px-padded outline-EDT normal map** (`edt_normal.py`) so moving the clock visibly shifts lit vs shaded faces without smooth airbrushed gradients.

2. **Local Point Lights (Windows, Doors, Streetlamps, Campfires, Player Portable Lantern/Torch)**:
   - **Anti-Muddy-Blue Re-Illumination Rule (CRITICAL)**:
     - **NEVER** compute warm night point lights as `albedo_night * (1.0 + warm_light)`. Because night LUT albedo is dark cold blue (e.g., `(0.14, 0.19, 0.33)` with low Red), multiplying it by warm orange light `(1.0, 0.72, 0.32)` leaves Red lower than Blue — producing invisible grey-blue mud!
     - **ALWAYS** sample **both** `albedo_mood` (current LUT mood color) **and** `lit_base_rgb` (un-darkened daylight/base albedo from row `lit_base_state_index` of the SAME `world_semantic_lut.png` — zero extra textures!) via `sample_semantic_lut_ex(...)`.
     - Accumulate all active lights first (`Σ L_i`, up to 16 lights), then quantize ONCE with zero-safe `Q_fixed` (`m = max(a.r, a.g, a.b); if m <= 1e-6 return 0; v = m/(1+m); vq = floor(v*6+0.5)/6; q = (a/m)*vq`) so overlapping multi-color lights stay `<= 7` crisp pixel bands with zero outer-ring pop and zero `0/0` NaN.
     - Blend from `albedo_mood` toward `lit_base_rgb * light_tint` proportional to quantized step strength `vq`:
       - Outside light radius (`vq == 0`): **100% pure `albedo_mood`**!
       - Inside light radius (`vq > 0`): Warm golden window/door/lantern light genuinely illuminates white walls, cobblestones, tree trunks (bright on the light-facing side, dark blue on the far side via EDT normal!), and moving actors!

3. **Outline-EDT Normal Map Parameters & Registration Invariants**:
   - Generate via `scripts/edt_normal.py` with **1px transparent border padding** (prevents lost edge bevels on canvas-touching sprites).
   - Scale bevel by object geometry: boxy crates/walls use crisp `bevel = 1.5–2.5 px`; round trees, barrels, props, and actors use `bevel = 3.0–5.0 px`; keep point-light `height_px >= 2× top_height` (e.g. `height_px = 24–32 px`) so sprites look rounder instead of dark-edged.
   - Negate `n.x` when horizontally flipping a sprite (`sprite_flip_h = true`).
   - **Dynamic Material Registration & v4.0 Cinematic Light Features (`world_light_manager.gd`)**:
     - Every node that builds a `ShaderMaterial` at runtime MUST register with `WorldLightManager` **EXCEPT far parallax sky, clouds, sun/moon, and distant mountain planes** — filter by node type/container (`node is Parallax2D` or `ParallaxStack`, NEVER by loose substrings like `"sun" in name` which accidentally match `"SunsetVillage"` root nodes!). Register far background planes ONLY with `WorldColor` so local lamps never cast floating halos across distant mountains/sky.
     - **Soft Window / Opening Pools (`soft = true`)**: For lit windows, doorways, or stalls with no protruding lamp fixture, pass `soft = true` (plus optional elliptical `aspect < 1.0` for wide ground pools or `aspect > 1.0` for tall archway light columns) to `register_light(...)` — produces a flat-topped smooth pool with zero harsh white center disc or concentric ring artifacts!
     - **2D Pixel Cast Shadows (`occluder_texture` + `cast_shadow = true`)**: Supply a crisp binary world-space occluder mask (`alpha > 0.5` = opaque walls/pillars/overhangs) to `WorldLightManager.occluder_texture` and mark key lamps `cast_shadow = true` for fast 10-step pixel-art raymarched cast shadows!
     - **Warm GI Bounce Spill (`gi_bounce_strength` / `bounce_gain`)**: Lets nearby brick arches, eaves, and cobblestones receive soft colored indirect glow wrapping around lamps (just like 2D GI).
     - **Stepped Flicker Models**: Pass `flicker_kind = "flame" | "lantern" | "neon" | "pulse"` and `flicker_amp = 0.06..0.14` for coherent 5 FPS stepped lamp breathing without pixel boil.
     - **Pixel-Safe Bloom & Framing Grade (`recipes/godot4/shaders/pixel_bloom_grade.gdshader`)**: Place on a `CanvasLayer` above world layers and BELOW UI/HUD to give glowing windows, lanterns, and neon crisp quantized pixel-art glow + optional subtle shadow-ink toe/vignette.

---

## 2. Unified Disjoint Terrain Motion Domains & Zero-Ghosting Foliage Rules

Never build water masks, terrain wind masks, and swaying grass overlays independently — that causes an endless whack-a-mole cycle (stones wobbling, stones flickering like water, frozen grass, or ghosted flickering reed stickers). Enforce this **Single-Owner Partition + Zero-Ghosting Contract** across EVERY scene using **`scripts/terrain_motion_masks.py`**:

1. **Mathematical Disjoint Partition (`terrain_motion_masks.py partition`)**:
   Every opaque pixel on `terrain_plate.png` belongs to **at most ONE** motion domain:
   - **`HARD_LOCKED` (`0 px` motion invariant)**: Cobblestones, stone retaining walls, boulders, architecture, roofs, roads, docks, and masonry — **dilated by `>= 1 px` (`--hard-guard-px 1`)** to form an impenetrable safety moat. Never run `close_mask` across stones!
   - **`OPEN_WATER`**: Plate-refined open water (`water_sdf.py --refine-plate --erode-px 1`), strictly disjoint from `HARD_LOCKED`.
   - **`GROUND_FOLIAGE` (`role == 1` on `TerrainPlate`)**: ALL living meadow grass, bushes, shrubs, hedgerows, distant treetops, and tiny enclosed wildflower clusters (`<= 28 px` completely surrounded by foliage), computed **strictly MINUS `dilate(HARD_LOCKED, 1)` AND MINUS `dilate(OPEN_WATER, 1)`** (tiny `< 12 px` moss specks on stone seams stripped out!).
   - Always inspect `--qa-overlay` (Red = `HARD_LOCKED`, Cyan = `OPEN_WATER`, Green = `GROUND_FOLIAGE`) at ≥2× zoom before baking.

2. **Tall Reeds / Foreground Grass Clumps: Complete Peel + Healed Plate + Sway Padding (`terrain_motion_masks.py peel-clump`)**:
   - **ZERO Static Duplicate Ghosting (CRITICAL!)**: NEVER place a swaying `reactive_tall_grass.gdshader` sprite on top of an un-erased copy of itself painted on `TerrainPlate`! When the sprite shifts `±1..2 px`, the static copy peeking underneath creates double-image edge flickering ("一闪一闪").
   - Always peel the **COMPLETE** clump (all stalks + plumes/flowers, never half-cropped) with **`scripts/terrain_motion_masks.py peel-clump --pad-x 4`** so:
     - The sprite has **`>= 4 px` transparent left/right sway padding** (checked automatically by `check_godot_project.py lint` so tips never clip at `UV.x < 0 || > 1`), AND
     - The underlying footprint on `terrain_plate.png` is cleanly healed (horizontal water/meadow scanline fill or Phase 2 inpaint) so **0 static ghost pixels remain underneath**!

3. **Calm Prevailing-Wind Pixel Cadence (Zero Metronome Flickering!)**:
   - Rapid symmetrical `-1 ↔ +1` sine loops at 8–10 FPS make pixel grass look like nervous strobing, and `wind_amp_px = 1.4` on uniform `up * up` creates one ugly horizontal guillotine cut halfway down a reed clump!
   - Across `reactive_tall_grass.gdshader`, `world_surface.gdshader`, and `six_step_water.gdshader` (`water_preset = 3`), harmonize motion at **calm `5 FPS` stepped cadence** (`wind_fps = 5.0`, `foliage_wind_fps = 5.0`, `ripple_fps = 5.0`), gentle prevailing-wind lean (`wind_bias = 0.35`, swaying smoothly `0 → +1 → +2 → +1 → 0` with `0 px` rest parity at `wind_time == 0`), coherent traveling gusts (never random 10×8 tile hashes!), and soft per-column phase lag (`blade_wave_k = 0.055`) on tall padded clumps (`wind_amp_px = 1.8..2.2`).

4. **Hero & Prominent Perimeter Trees Must Be Peeled Into 1-DC Tight-Atlas Sub-Scenes**:
   - Peel prominent foreground/midground trees with healed terrain behind them and split via `tree_split.py` (`rest_frame_mismatches == 0`, `piece_count <= 64`) into independent `tree_wind_instance.gd` sub-scenes so every tree sways organically in 1 draw call, catches dynamic EDT normal lighting, and can be moved freely in the Godot Editor.

5. **Simultaneous 3-Domain Live GPU Verification (No More Whack-a-Mole!)**:
   - On live multi-frame GPU captures (`t = 0.0..2.5s`), ALWAYS verify **ALL THREE INVARIANTS TOGETHER** in the same build:
     1. `hard_locked_moving_px == 0` (ZERO stone wall, cobblestone, boulder, or house motion),
     2. `open_water_moving_px > 0` strictly inside open water (ZERO bank stone/reed bleed),
     3. `ground_foliage_and_reeds_moving_px > 0` smoothly across meadow grass, flowers, bushes, and ALL peeled tall reed clumps (with ZERO static ghosting underneath!).

---

## 3. Zero Bank-Stone & Bank-Grass Water Mask Bleed Invariant

Any animated water overlay (`six_step_water.gdshader`, especially `water_preset = 3` `painted_shimmer_overlay`) shifts pixels horizontally (`dx = ±1 px`) and adds animated shore-lap shimmer along `depth = 2..3`. If the water mask overlaps solid stone retaining walls, protruding boulders, docks, or bankside reeds/grass, **every overlapped stone and grass pixel will visibly flicker and shimmer like liquid!**

Enforce these 4 non-negotiable rules on every river, pond, canal, harbor, or wet-puddle scene:

1. **NEVER Pass a Coarse Straight-Line Polygon Directly Into `water_sdf.py`**:
   - A coarse polygon inevitably cuts across curved embankments, boulders protruding into the water, and overhanging reed clumps — and running `close_mask` / `fill_holes` over it locks those stones and reeds permanently inside the water mask!
2. **Always Refine Water Masks Against the Actual Terrain Plate (`water_sdf.py --refine-plate`)**:
   - Classify water strictly at pixel level against the terrain plate (or supply `--refine-plate <terrain.png>` + optional `--core-mask` + `--exclude-mask <obstacles.png>`) and flood-fill strictly from safe interior open-water seeds.
   - Fill ONLY tiny enclosed specular holes (`<= 48 px`); NEVER run morphological closing across concave banks.
3. **Apply Land-Only Inward Bank Erosion (`--erode-px 1`) + Inner-Water Neighbor Guard**:
   - Erode the water SDF mask inward by `1 px` against **interior land pixels only** (preserving screen/canvas edges so water flush to the bottom or sides of the frame never gains a dry gap).
   - In `six_step_water.gdshader` (`water_preset = 3`), step wave time (`ripple_fps = 8.0`), reject horizontal ripple shifts whose neighbor has `depth < 2.5`, and keep subtle shore-lap shimmer strictly inside water (`depth = 2..3`, NEVER `depth = 1`).
4. **Mandatory Bank-Bleed Visual & Temporal-Diff QA Gate**:
   - Export `water_sdf.py --debug-overlay <qa_water_overlay.png>` and visually inspect **every riverbank at ≥2× zoom** to verify `0` stone blocks, boulders, or grass/reed blades lie inside the cyan/magenta water rim.
   - On live Godot GPU captures across multiple wind timestamps (`t = 0.0, 0.4, 0.8, 1.2, 1.6s`), verify **0 temporally flickering pixels** on riverbank masonry, boulders, and non-animated bank grass!

---

## 4. Cinematic Atmosphere & Living Ecosystem Recipes (v4.0)

Rest-frame accuracy and `0 px` stone wobble are only half the craft: a memorable game scene **breathes with light, air, reflections, and narrative motion across foreground, midground, and background**. Copy only the recipes matching the scene's mood from `recipes/godot4/` and wire ALL of them to ONE global `Wind` autoload so weather and motion stay completely coherent:

| Recipe (`recipes/godot4/`) | Visual Role | Key Controls & Loop Discipline |
| :--- | :--- | :--- |
| `shaders/volumetric_light_shaft.gdshader` | Stepped pixel-art god rays, broken greenhouse skylight beams, underwater rays, lighthouse sweeps, or horizontal train headlight cones (`horizontal_cone = true`) | `beam_steps = 3..5`, `bayer_edge`, `ray_count`, synced to `wind_time` at `5 FPS` (zero airbrush blur!) |
| `shaders/puddle_reflection.gdshader` | Wet-street puddle & mirror shoreline reflections — Mode A (`use_screen_mirror = true`) mirrors the live lit stall/lamps above `mirror_y_px` with ZERO SubViewport overhead + integer ripple streaks + expanding pixel raindrop rings! | `mirror_y_px`, `vertical_squash`, `glow_boost`, optional organic `puddle_mask_tex` (`filter_nearest`) |
| `shaders/depth_haze_band.gdshader` | Rigid layer-space atmospheric fog on mid/far `Parallax2D` planes with `keep_shade` protecting dark silhouettes and `emissive_preserve_luma` letting distant windows/beacons shine through mist | `haze_share` (`0.25` BG1, `0.50` BG2, `0.70` BG3), `keep_shade = 0.40` |
| `shaders/pixel_bloom_grade.gdshader` | World-post quantized pixel bloom + shared shadow-ink toe + subtle framing vignette (CanvasLayer below HUD!) | `bloom_threshold = 0.78`, `bloom_steps = 4.0`, `bloom_land_on_surface = 0.72` |
| `scripts/coherent_steam.gd` | Connected, tapering, warm under-lit pixel steam/smoke plume (ramen stalls, vents, chimneys, hot springs) — never detached dot bubbles! | `plume_height_px`, `color_base_warm`, `loop_seconds`, reads `Wind.wind_time` |
| `scripts/hanging_sway_prop.gd` | Second-order damped pendulum for lanterns, tavern signs, or cages reading `Wind` + synchronized `WorldLightManager` point light at live bob coordinates | `cord_length_px`, `spring_freq_hz`, `emit_world_light`, `push(impulse)` |
| `scripts/wave_cloth_line.gd` | Sagging catenary laundry lines, street banners, or shop noren curtains with row-by-row whole-pixel billow and fold shading | `span_end`, `sag_px`, `items[]`, `loop_seconds` |
| `scripts/ambient_weather_rain.gd` | Two-depth layered pixel `rain` (with ground/awning `splash_lines`!), `snow`, `fireflies`, and **light-bound `shaft_motes`** strictly masked inside `mote_rects` / `mote_circles` | Closed-form `loop_seconds` (`t=0 == t=T` exact!) |
| `scripts/ambient_critters.gd` | Living `perched_birds` (bob, peck, hop arcs on roofs/wires), `sky_flock` gliding across horizon, and underwater `fish_school` | `perch_points`, `travel_rect`, `loop_seconds` |
| `scripts/transit_mover.gd` | Periodic background/overpass cinematic transit (elevated train/tram with sweeping headlight cone, bobbing river boat with lantern) | `start_pos`, `end_pos`, `loop_seconds`, `emit_headlight` |

### Minimum Living-Scene Standard (Checked by `scripts/qa_round.py`)
- Aim for **`>= 20%`–`50%`** 16×9 screen tile motion coverage across `qa_motion_00..05.png`, with activity present across at least 2–3 horizontal screen bands (e.g., upper sky/transit + mid steam/lanterns/foliage + lower water/puddles/rain splashes) while maintaining **`hard_locked_moving_px == 0`**.
- Keep all periodic movers on shared divisors of `loop_seconds` (e.g. `6.0s` or `8.0s`) so showcase captures recorded via `scripts/record_pixel_video.py` achieve `SEAM_EXACT`/`SEAM_OK` and `CADENCE_OK`!
