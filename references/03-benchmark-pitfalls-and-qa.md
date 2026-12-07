# Reference 03 — Real-GPU Benchmark Pitfalls & Anti-False-Pass QA Gates

## 1. Benchmark-Backed Engineering Guardrails (Intel UHD 630 · ANGLE Metal WebGL2)
All numbers below state exact measured scope; Godot 4 `forward_plus` / `mobile` / `gl_compatibility` runtime parity and FPS must be verified separately via Tier-2B on a machine with Godot 4 installed.

1. **Wind Trees (`M2` Tight Atlas)**:
   - Uncropped 12-PNG oak layers are `93.8%` transparent air (`196,608 px/tree`). Tight-cropping `inside + trunk + clumps` into 1 Atlas cuts draw area by `-87.6%` (`24,383 px/tree`), running `6.5×–11.1×` faster (`<0.1ms` CPU).
   - Measured parity: `M1 vs M1-B` (tight atlas + GPU instancing) = **`99.7633%`**; `M1 vs M2` (GPU vertex wind timing) = **`84.9423%`**.
   - Never flatten overlapping clumps into a single Clump-ID texture (destroys occluded back-leaf pixels and runs >2× slower). Always draw `inside (0.55×) → trunk → clumps` and keep `clump_id < 64` (exact Compatibility `fp16`).
2. **Reactive Tall Grass (`G1-A`)**:
   - Use `floor(x + 0.5)` integer row shift + exact `base.y` sort + deterministic multi-actor tie-break (max push → min `actor_id` → lock `side` → `1e-4` zero).
   - Measured parity: `G1 vs G1-A` = **`100.0000%`** on `60T/1A` & `400T/4A` (`0.80ms` GPU at `2k` tufts). Reserve GPU spring fields (`G2`) for `>2,000` tufts / `>4` actors.
3. **Occlusion See-Through (`O3 RoofOnly + O2 Bayer`)**:
   - Alpha `Fade 40%` pollutes palettes with `+1,568` off-palette colors. `Bayer 4×4` produces **`0` dirty colors**.
   - Enforce unified integer depth guard `rank = floor(foot_y * 10) * 1024 + id` (`0 <= id < 1024`) so standing in front never cuts a hole.
   - Use `OFF == 0 / 0.25s` hold hysteresis (reduces `±1px` boundary oscillations from `13 → 0`).
4. **Post-Accumulation Zero-Safe `Q_fixed` Lighting**:
   - Never quantize per-light inside Godot's built-in `light()` (`Σ Q(L_i) ≠ Q(Σ L_i)` inflates quantized light-buffer max-channel bands from `≤ 7` to `17` under 3 overlapping colored lights).
   - Always include `if (m <= 1e-6) return vec3(0.0);` to prevent `0/0` NaN when zero lights are active.
   - Negate `n.x` when a sprite uses horizontal flip (`flip_h`, benchmark gate D3).
   - Verify 3 separate metrics: (a) zero-light exact LUT match (`0` NaN), (b) light-buffer max-channel `Vq` `≤ 7` discrete levels & outer-ring `d = R - 0.5` == `0.0`, (c) final composited RGB8 clipped-pixel count reported separately.
5. **6-Step Pixel Water & Wet Neon Puddles**:
   - Output discrete indexed palette tones (never alpha-blend layers into muddy hundreds of shades).
   - Sync the reflection `SubViewport` to the main `Camera2D`'s integer-snapped `CanvasTransform2D` (`reflection_viewport_sync.gd`) so scrolling never shimmers by `0.5px`.

## 2. Anti-False-Pass QA Checklist (Tier 1 + Tier 2A/2B)

### Always-On Core Checks (Every Scene, Including Pure Nature)
1. **Master First-Frame Fidelity**: Fixed camera, `base_state_index`, `wind_time = 0` compared directly against `work/approved_master.png`.
2. **Move-Original-Object + Contrasting-Backdrop Pinhole Check**: Move the ORIGINAL foreground tree AND ORIGINAL hero house (not merely duplicate!) → verify old footprint shows intact wall/ground with zero residual shadow/glow AND moved object shows zero internal pinholes over `#ff00ff` / `#00ffff`.
3. **Parallax & Shoreline Lock**: Pan scrolling camera → clouds/mountains separate smoothly, unique sun/moon stays strictly `1` instance (`repeat_size == Vector2(0, 0)`), water shoreline & reflections stay aligned.
4. **Host-Project Drop-In**: `check_godot_project.py install-pack` into a clean separate host Godot project passes `lint` with `0` errors.

### Conditional Feature Checks (Run Only When Scene Includes Them)
- **Animated Neon / Emissive Signs**: Turning a sign OFF extinguishes sprite, wall `Q_fixed` light, AND wet puddle reflection simultaneously; bright non-emissive graffiti stays dark while white neon tube lights up.
- **Staggered Walkable Trees + Player**: Player weaves between two `Tree_*.tscn` instances (`y=140`, `y=152`, player at `y=146`) with identical draw order across Godot and Bayer rank guard.
- **Impassable-Hazard Overpass + Player**: Bisecting impassable hazard (`wading_allowed: false`) blocks off-portal crossing, permits portal crossing + blocks sideways fall-off + initializes spawn-on-deck (+ under-pass for `dual_level_overpass`).

### Tier-2 Commands (When `GODOT_BIN` Is Installed)
```bash
"$GODOT_BIN" --headless --path "$PROJ" --import
"$GODOT_BIN" --path "$PROJ" --rendering-method forward_plus --script res://scripts/qa_capture_runner.gd
"$GODOT_BIN" --path "$PROJ" --rendering-method gl_compatibility --script res://scripts/qa_capture_runner.gd
```
Always report `PROVEN` strictly per executed `--rendering-method` and `UNMEASURABLE` when `GODOT_BIN` is absent.

---

## 3. Requirement-Driven Acceptance Contract (`work/acceptance_contract.json`)

Every delivery must prove the Skill's single true goal: **Given a selected concept image and the user's requirements, does the delivered Godot scene faithfully match BOTH?**

Create `work/acceptance_contract.json` in Phase 1 and verify every item inside Godot in Phase 5 via:
```bash
python3 scripts/check_godot_project.py verify-acceptance --contract work/acceptance_contract.json
```

### Required Contract Schema (Example: Watermill Village)
```json
{
  "schema_version": "1.0",
  "scene_slug": "mill_village",
  "target_tier": "640x360",
  "concept_fidelity": [
    {
      "id": "fidelity_rest_landmarks",
      "description": "Opening Environment.tscn at agreed 1:1 camera and initial twilight mood matches mill house, waterwheel, stone bridge positions, proportions, and sunset/dusk palette against work/approved_master.png.",
      "status": "PROVEN",
      "proof_path": "qa/01_rest_vs_master.png"
    }
  ],
  "user_requirements": [
    {
      "id": "req_waterwheel_rotation",
      "description": "Waterwheel rotates smoothly in-engine with zero background ghosting.",
      "status": "PROVEN",
      "proof_path": "qa/02_waterwheel_multiframe.png"
    },
    {
      "id": "req_bridge_walkable",
      "description": "Player walks onto and across the arched stone bridge without falling into the river.",
      "status": "PROVEN",
      "proof_path": "qa/03_bridge_walk_proof.png"
    },
    {
      "id": "req_movable_buildings_clean_ground",
      "description": "Moving the mill house and hero tree reveals clean healed ground/wall with 0 pinholes and 0 leftover shadow.",
      "status": "PROVEN",
      "proof_path": "qa/04_moved_objects_clean_footprint.png"
    },
    {
      "id": "req_3domain_motion_stability",
      "description": "Simultaneous multi-frame GPU check: stones/walls=0px motion, open water ripples strictly inside banks, reeds/meadow sway cleanly with 0 static ghosting.",
      "status": "PROVEN",
      "proof_path": "qa/05_3domain_live_gpu_proof.png"
    }
  ],
  "resolution_checks": [
    {
      "id": "res_1080p",
      "description": "Full framing and uniform integer pixel edges verified at 1920x1080 (640x360 x3, default 1:1 camera).",
      "status": "PROVEN",
      "proof_path": "qa/06_output_1080p.png"
    },
    {
      "id": "res_1440p",
      "description": "Full framing and uniform integer pixel edges verified at 2560x1440 (640x360 x4; for native 480x270 masters, explicitly document integer letterboxing).",
      "status": "PROVEN",
      "proof_path": "qa/07_output_1440p.png"
    }
  ]
}
```
- **Hard Rules**:
  - `verify-acceptance` fails if any item remains `PENDING` or `FAIL`, if any `PROVEN` item points to a missing `proof_path`, or if `1080p` / `1440p` checks are omitted.
  - When `GODOT_BIN` is absent on the host machine, runtime-only items MUST be marked `UNMEASURABLE` (never fabricated as `PROVEN`).
  - Keep 2.5D (`Node3D` + `Sprite3D`) strictly `DEFERRED` unless a concrete scene explicitly asks for real 3D perspective or depth camera movement.

---

## 4. Iterative Visual Look-Rounds (`qa_round.py`), GATE vs ADVICE & Blind-Spot Checklist (`Not seen`)

Passing static lint and rest-frame `0 px` diff proves **engineering correctness**, NOT **cinematic beauty**. Never hand over on the very first build that boots cleanly! Run iterative visual look-rounds:

```bash
# 1. Capture live GPU frames (includes qa_motion_00..05.png + optional --sweep lighting grid!)
"$GODOT_BIN" --path "$PROJ" --rendering-method gl_compatibility --script res://scripts/qa_capture_runner.gd -- --sweep

# 2. Run one look round (generates rNN/sheet.png, rNN/vs-prev.png, ROUND_LOG.md, and == NEXT ==)
python3 scripts/qa_round.py run \
  --frame "$PROJ/qa_gpu_captures/gl_compatibility/qa_gpu_alt_night.png" \
  --master work/approved_master.png \
  --motion-dir "$PROJ/qa_gpu_captures/gl_compatibility" \
  --hard-mask work/hard_locked_mask.png \
  --mood night \
  --dir qa/rounds

# 3. Visually inspect sheet.png & vs-prev.png, log the top 1..3 visual improvements:
python3 scripts/qa_round.py note --dir qa/rounds \
  "Night plaza too pale -> switched LUT to --contrast-profile cinematic" \
  "Upper sky static -> added ambient_critters sky_flock + drifting clouds"

# 4. Only hand over once all GATEs clear and vs-prev confirms improvement:
python3 scripts/qa_round.py handover --dir qa/rounds
```

### GATE (Blocks Handover) vs ADVICE (Never Falsely Blocks Genre Choices)
- **`GATE` (Hard Blockers)**:
  - `hard_locked_wobble`: Any pixel inside `HARD_LOCKED` moving across `qa_motion_*.png` (`> 0 px`).
  - `flat_dynamic_range`: Frame `p95 - p5 < 0.24` (washed-out flat image).
  - `blown_highlights`: Saturated hot highlights `> 8.0%` of frame.
  - `low_motion_cover`: Less than `20%` of 16×9 screen tiles moving across `qa_motion_*.png` (scene reads frozen; add volumetric/weather/steam/lantern/critter/transit/reflection kits).
- **`ADVICE` (Diagnostic Only — Judge by Eye)**:
  - `night_too_bright`, `hot_highlights_high`, `speckle_isolated_px`, `large_flat_share`, `static_screen_bands`, `palette_drift` (expected when pixel bloom or additive light shafts run!), `high_master_divergence` (expected when evaluating night mood vs daylight master).

### `Not seen` — Blind Spots Automated Checks Cannot Catch (MUST Verify by Eye at 1× & 4×!)
1. **Healed Masonry / Horizon Perspective Distortion**: `plate_stitch.py` proves `0 px` drift *outside* `inpaint_mask`, NOT that newly painted bricks/bridges *inside* the mask match perspective cleanly. Always inspect moved-object captures!
2. **1px Peeling Color Fringes & Background Halos**: Binary alpha passes lint even if a tree edge retained 1 px of bright sky fringe. Inspect `contact_sheet.py pinhole` over both `#ff00ff` and `#00ffff`!
3. **Mid-Transition LUT Mud**: Checking only `mood_time = 0.0` and `3.0` misses ugly grey-beige interpolation at `mood_time = 1.5` or `2.5` if `blue_hour` was skipped.
4. **Unmotivated / Noisy Motion**: `motion_cover` can pass 60% from ugly random full-screen static noise or misplaced rain falling indoors! Visually verify every moving pixel belongs to a physically motivated weather, water, foliage, light, or narrative element.
5. **Unnatural Steam/Light Overlap**: Verify `volumetric_light_shaft.gdshader` beams respect roofs/openings (don't shine straight through solid stone walls!) and `puddle_reflection.gdshader` stays strictly inside wet ground contours.
6. **Odd-Scale Video Smearing**: Always export showcase MP4s via `scripts/record_pixel_video.py` (even integer upscale `×2`/`×4` or `--pix-fmt yuv444p` + `SEAM_OK`/`CADENCE_OK` verification).
