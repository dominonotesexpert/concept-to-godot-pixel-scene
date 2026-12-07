<div align="center">

# concept-to-godot-pixel-scene (v4.0)

**Turn a single concept art image into a living, cinematic, editable 2D pixel-art Godot 4.3+ game scene — with ~0px rest fidelity, high-contrast cinematic LUTs, soft window pools + 2D cast shadows + pixel bloom, volumetric god rays, wet puddle reflections, living ecosystem motion, GPU wind trees, and 6-step water ripples.**

[![Release: v4.0.0](https://img.shields.io/badge/Version-v4.0.0-f59e0b.svg)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-22c55e.svg)](LICENSE)
[![Godot 4.3+](https://img.shields.io/badge/Godot-4.3%2B%20(Tested%204.7.2)-478cbf.svg)](https://godotengine.org/)
[![Python 3.10+ Pillow](https://img.shields.io/badge/Python-3.10%2B%20%2B%20Pillow-3776ab.svg)](https://python-pillow.org/)
[![Claude Code & Codex Desktop](https://img.shields.io/badge/Agents-Claude%20Code%20%7C%20Codex%20Desktop-a855f7.svg)](#quick-start-codex-desktop-vs-claude-code)

**English** | [简体中文](README_CN.md) | [日本語](README_JA.md) | [한국어](README_KO.md) | [Changelog (v4.0.0)](CHANGELOG.md)

<br/>

![Live Godot 4.7.2 Showcase — Static Concept PNG to Living Twilight Fantasy Canal City](docs/media/hero_showcase.gif)

<sub>Real Godot 4.7.2 GPU capture — <b>1 static <code>640×360</code> concept PNG -> <code>0 diff px (100.0%)</code> Godot 4 lock</b> -> live GPU wind trees, canal ripples &amp; walkable bridge -> continuous Sunset -> Blue Hour -> Night + dynamic streetlamps &amp; portable lantern -> Dawn -> Day -> live Guildhouse drag (<code>+226 px</code>, <code>0</code> pinholes).</sub>

<br/>

[![Watch Full 1080p60 Showcase Video](docs/media/video_poster.jpg)](docs/media/concept-to-godot-pixel-scene-launch.mp4)

<sub>▶️ Click the poster above to view the full 26s 1080p60 launch showcase (<code>docs/media/concept-to-godot-pixel-scene-launch.mp4</code>). <i>Maintainer tip: drag & drop the MP4 directly into GitHub's web README editor to replace this poster with an inline auto-playable GitHub <code>&lt;video&gt;</code> embed.</i></sub>

</div>

---

## Why This Skill Exists

Turning static concept art into a **real, playable, editor-ready** 2D pixel-art game scene normally breaks down in three places:

1. **AI "fake pixels" & palette mud**: Raw AI JPEGs look pixelated at a glance yet contain `100,000+` mixed RGB colors and non-integer mixels that ruin day/night shaders and normal lighting.
2. **Whack-a-mole motion bugs**: Animating water makes riverbank stones shimmer like liquid; animating reeds leaves static duplicate ghosts underneath or makes stone paths wobble.
3. **Unusable flat exports**: Moving a tree or house leaves gaping pinholes, dark shadows, or missing walls behind it.

**`concept-to-godot-pixel-scene`** solves this with a strict **Agent + Deterministic Python Toolkit + Godot 4 Recipe** split:
- The **Coding Agent** (Codex Desktop / Claude Code / Antigravity) handles scene understanding, dual-mask planning, Godot `.tscn` assembly, and visual QA.
- **16 pure Python 3.10+ & Pillow scripts (`scripts/`)** lock exact math & QA: pixel-grid gating, OKLab palette locking (`<= 256` colors), `0 px` outside-mask stitching, `0`-pinhole object extraction, tight-atlas tree splitting, land-eroded water SDFs, disjoint 3-domain terrain locking, 1px-padded EDT normals, standard & cinematic semantic LUT baking, Godot linting, iterative visual look-rounds (`qa_round.py`), on-demand reference routing (`ref_route.py`), and pixel-crisp video/GIF encoding (`record_pixel_video.py`).
- **34 drop-in Godot 4.3+ recipes (`recipes/godot4/`)** assemble a clean, reusable `packs/<scene_slug>/Environment.tscn` + per-object `objects/*.tscn` (with zero hardcoded player/HUD) plus v4.0 cinematic shaders, living ecosystem motion scripts, and an optional `scenes/PlayableDemo.tscn`.

---

## Real End-to-End Showcases (Godot 4.7.2 GPU Verified)

![Twin Studio Worlds — Day/Sunset vs Glowing Night](docs/media/showcase_worlds.png)

### One-Shot Build Time & Measured Parity

| Verified Agent & Model | Mode | Typical One-Shot Build Time (after qualifying concept passes Phase 1) | Showcase Highlights |
| :--- | :--- | :--- | :--- |
| **Codex Desktop (`Codex GPT 6.2 Astra Max`)** | **`host_native` (Zero API Key)** | **~30–40 minutes** | `640×360` Twilight Fantasy Canal City: **`0` diff pixels (`100.0%` exact rest match)**, `0 / 197,558` hard-locked stone pixels moving, `10/10 PROVEN` acceptance checks, Guildhouse (`+226 px`) & Tavern (`-200 px`) movable with `0` mismatches to healed plaza. |
| **Claude Code (`Claude Opus 5.5 Ex High`)** | **BYOK REST (`.env.local`)** | **~30–40 minutes** | Full automated multi-pass peeling, GPU wind trees, rolling foliage, day/dusk/blue-hour/night/dawn LUTs, Bayer 4×4 roof occlusion, `0` lint errors, `0` secret leaks, clean drop-in host verification. |

### 1. Near-0px Concept Fidelity & Movable Objects (Zero Pinholes)

Move the **Guildhouse (`+226 px`)**, **Tavern (`-200 px`)**, or **Weeping Willow (`+86 px`)** freely in the Godot Editor — dual-mask peeling (`object_mask` vs `inpaint_mask`) heals every wall, cobblestone plaza, and shadow behind them:

![0px Rest Fidelity & Movable Objects Proof](docs/media/proof_0px_and_movable.png)

### 2. Two-Layer Atmosphere: 256-Color Semantic LUT + Stepped `Q_fixed` 2D Lights

No muddy grey dark screen overlays. One shared `P × 40` semantic LUT shifts each material role (`ground`, `foliage`, `water`, `masonry`, `warm emissive`, `cool neon`) along its own curve — and hot-swaps entire biome themes (`Teal Mist`, `Winter Frost`, `Rainy Fog`) in 1 frame with **zero art redrawn**, while `Q_fixed` EDT-normal local point lights re-illuminate walls and plazas cleanly in crisp pixel bands:

![Day/Night Semantic LUT & Stepped Q_fixed Lighting Proof](docs/media/proof_day_night_lighting.png)

### 3. Disjoint 3-Domain Motion Lock (`0 px` Stone & Building Wobble)

Every terrain pixel belongs to strictly **one** owner: `HARD_LOCKED` (stones, walls, roads, bridges + `>= 1 px` guard moat -> **`0 px` motion invariant**), `OPEN_WATER` (plate-refined + `1 px` land-only erosion), or `GROUND_FOLIAGE` (meadow grass & enclosed wildflowers), while tall reed clumps are peeled completely with `--pad-x 4` sway headroom and healed underneath (**zero static ghosting**):

![Disjoint 3-Domain Motion Isolation Proof](docs/media/proof_3domain_motion.png)

---

## Quick Start: Codex Desktop vs Claude Code

> **Prerequisites (Both Platforms)**
> - **Python 3.10+** with **`Pillow`** (`pip install Pillow`) — zero heavy PyTorch/CUDA/SDK dependencies!
> - **Strongly Recommended for AI-Generated Concept Art**: Install MIT [`Retro-Diffusion/pixel-art-fixer`](https://github.com/Retro-Diffusion/pixel-art-fixer) (`git clone https://github.com/Retro-Diffusion/pixel-art-fixer && pip install -e pixel-art-fixer/python`) so `scripts/pixel_clean.py` automatically recovers clean `640×360` pixel grids from blurry/high-res AI outputs (e.g., `1672×941` with `700K+` mixed RGB colors)!
> - **Godot 4.3+** (verified on **Godot 4.7.2** `gl_compatibility` and `forward_plus`) for live GPU visual QA and playing `Environment.tscn` / `PlayableDemo.tscn`.
> - **Install via real directory copy (`cp -R`)**: Prefer `cp -R` over symlinks so sandboxed desktop agents can read `scripts/`, `recipes/`, and `references/` cleanly.

### Option A — Codex Desktop (Zero API Key · Works Out of the Box!)

Codex Desktop (ChatGPT Desktop) natively supports image generation and editing (`host_native` mode). **You do NOT need `.env.local`, `OPENAI_API_KEY`, or external OpenAI Images API billing.**

1. Copy this repository into your Codex personal skills directory (do **not** copy it into both `~/.codex/skills/` and `~/.agents/skills/` to avoid duplicate skill registration):
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.codex/skills/concept-to-godot-pixel-scene
   ```
2. Restart or start a new session in Codex Desktop and open your target empty project folder.
3. Invoke `$concept-to-godot-pixel-scene` with your concept art image (or ask Codex Desktop to generate a `640×360` 16:9 concept image first using the built-in template in `references/01-concept-intake-and-peeling.md`), explicitly telling it to use **`host_native` mode** (built-in native image generation/editing) and pointing it to your Pillow-enabled Python & Godot binary if they are not on `PATH`.

### Option B — Claude Code / Headless CLI (BYOK via `.env.local`)

Claude Code CLI does not have a built-in image generator, so Phase 2 background healing and sprite-sheet generation run through `scripts/image_provider.py` using your own API key:

1. Copy this repository into your Claude personal skills directory:
   ```bash
   cp -R /path/to/concept-to-godot-pixel-scene ~/.claude/skills/concept-to-godot-pixel-scene
   ```
2. Inside your **scene project workspace folder**, create a gitignored **`.env.local`** file with your **OpenAI API key** (default recommended for masked `/v1/images/edits` + transparent sheets):
   ```bash
   # <your_project_folder>/.env.local  (NEVER commit this file!)
   OPENAI_API_KEY="sk-..."
   ```
3. **Want to use Google Gemini ("Nano Banana") instead?**
   Copy `provider_config.example.json` to `provider_config.json` in your project folder, switch `default_provider` and `task_routing` (`edit` / `sheet` / `reproject`) to `"gemini_banana"` (updating `model` / `base_url` if needed), and put **`GEMINI_API_KEY`** into your project's `.env.local`:
   ```bash
   # <your_project_folder>/.env.local
   GEMINI_API_KEY="AIza..."
   ```
   *(The toolkit automatically handles OpenAI's white-to-alpha mask polarity flip, Gemini's border chroma-key cleanup, SHA-256 disk caching so reruns cost `$0`, `--dry-run` previewing, and a hard `max_api_calls_per_run` cap!)*

---

## Copy-Paste Prompt Templates (Drop Your Concept Image & Go!)

Put your concept image (e.g., `concept.png`) inside an empty project folder, open that folder in **Codex Desktop** or **Claude Code**, and paste one of the templates below.

### Template 1 — Recommended: You Already Have a Concept Image (Safe 2-Step Gate)

> Stops after Phase 1 so you can verify the cleaned `640×360` pixel master before spending 30–40 min on full scene generation.

```text
Use the `concept-to-godot-pixel-scene` skill on `./concept.png` in this workspace.

Environment:
- Mode: host_native (Codex Desktop built-in image tools, zero API key)
  [If using Claude Code, replace this line with: Mode: BYOK REST using ./.env.local]
- Python (with Pillow): python3   [or your .venv/bin/python path]
- Godot 4 binary: /Applications/Godot.app/Contents/MacOS/Godot   [or godot4]
- Target tier: 640x360 (16:9)

Step 1 (Phase 1 Intake Gate — STOP for my review):
1. Run `scripts/pixel_clean.py --input ./concept.png --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png`.
2. If it returns CONCEPT_REJECTED because the raw AI image is high-res/blurry or lacks `pixelfixer`, install `Retro-Diffusion/pixel-art-fixer` in the active Python environment, extract the true 640x360 grid (<=160 OKLab colors), and re-run Phase 1 until CONCEPT_PASS.
3. Show me `work/approved_master.png` and the check metrics, then WAIT for my confirmation before starting Phase 2.

Step 2 (Only after I reply "OK, continue"):
Run Phases 2–5 end-to-end (v4.0): peel major buildings/trees/tall reeds with 0px outside-mask drift, bake GPU wind trees, 6-step water ripples (0px stone wobble), high-contrast cinematic Day/Sunset/Blue Hour/Night/Dawn LUT (`--contrast-profile cinematic`) + soft window pools/dynamic lights + 3–5 living ecosystem elements (steam/swaying lanterns/rain/critters/reflections as appropriate), assemble clean drop-in `packs/<slug>/Environment.tscn` + `scenes/PlayableDemo.tscn`, and complete iterative `qa_round.py` real-GPU look-rounds through `handover`.
```

### Template 2 — One-Shot Hands-Off Prompt (After Approving `work/approved_master.png`)

```text
Approved — `work/approved_master.png` looks great! Please continue Phases 2–5 end-to-end with `concept-to-godot-pixel-scene`:
- Peel all foreground buildings, hero trees, and riverbank/plaza reeds with dual-mask 0px outside drift (0 pinholes).
- Wire GPU wind trees, 6-step water ripples (0px stone/road wobble), continuous 5-state Day/Sunset/Blue Hour/Night/Dawn LUT, dynamic point lights + switchable lamps/windows, and walkable terrain/bridges.
- Deliver clean drop-in `packs/<slug>/Environment.tscn` (no hardcoded player/HUD), `HOST_INTEGRATION.md`, and `scenes/PlayableDemo.tscn`, then pass Godot 4 real-GPU QA and static lint.
```

### Template 3 — Starting From Scratch (Generate Concept Art + Build Scene)

```text
Use `concept-to-godot-pixel-scene` in this workspace (Codex Desktop `host_native` mode / or Claude Code BYOK `.env.local`).
First, generate a 16:9 pixel-art concept image of [DESCRIBE YOUR SCENE, e.g. "a cozy twilight European canal plaza with a clocktower guildhouse, oak & cherry blossom trees, stone arch bridge, and quiet empty cobblestones with NO crowds blocking doorways"], save it as `./concept.png`, and immediately run Phase 1 `pixel_clean.py --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png` (using `pixelfixer` if needed).
Show me the approved 640x360 master image and check results first — wait for my "OK" before starting Phase 2–5.
```

---

## Important Tips & Gotchas Before You Run

1. **AI Concept Art Is Rarely True `640×360` — How to Fix It in 30 Seconds (Phase 1 Gate)**:
   - Most AI image generators (ChatGPT/GPT Image, Gemini, Midjourney) output high-resolution pseudo-pixel images (for example, our raw fantasy city was `1672×941` with `771,061` mixed RGB colors and `98.34%` color entropy!).
   - Phase 1 (`scripts/pixel_clean.py --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png`) intentionally **hard-stops** (`CONCEPT_REJECTED`) so blurry fake pixels never ruin downstream lighting or waste 30–40 minutes.
   - **3 fast ways to turn a great-composition AI image into a passing `640×360` master**:
     1. **One-time install for automatic repair (Recommended)**: Install MIT [`Retro-Diffusion/pixel-art-fixer`](https://github.com/Retro-Diffusion/pixel-art-fixer) (`git clone https://github.com/Retro-Diffusion/pixel-art-fixer && pip install -e pixel-art-fixer/python`). Once `pixelfixer` is installed, `pixel_clean.py --auto-fix-out` calls it automatically!
     2. **Zero-install browser tool**: Upload your AI image to the free web version [retrodiffusion.ai/tools/pixel-art-fixer](https://www.retrodiffusion.ai/tools/pixel-art-fixer) (or [`Tezumie/Image-to-Pixel`](https://github.com/Tezumie/Image-to-Pixel)), download the extracted crisp grid, and pass it back to the agent.
     3. **Ask the Agent directly**: If `CONCEPT_REJECTED` reports `pixelfixer not found`, just tell Claude Code / Codex Desktop: *"Install `Retro-Diffusion/pixel-art-fixer` in the active Python env, extract the grid to `640×360` (`<= 160` OKLab colors via `pixel_clean.py`), and re-run Phase 1 check."* (That is exactly how our `1672×941` / `771,061`-color city became a crisp `640×360` / `160`-color `CONCEPT_PASS` master!)
   - `640×360` is the default PC sweet spot (`720p ×2`, `1080p ×3`, `1440p ×4`, `4K ×6` with exact uniform integer pixels; note Steam Deck `1280×800` 16:10 leaves `40 px` top/bottom letterbox unless extra vertical art is authored). Keep characters/crowds out of doorways in your concept image so peeling and navigation stay spotless.
2. **Point to the Right Python & Godot Binaries**:
   - On macOS/Linux, system `python3` often lacks `Pillow`. Pass your virtualenv path (e.g., `.venv/bin/python`) in your prompt, and pass `/Applications/Godot.app/Contents/MacOS/Godot` (or `godot4`) if Godot isn't on `$PATH`.
3. **Host-Native Aspect Ratio Check (Codex Desktop)**:
   - Some chat/desktop image editors default to `3:2` (`1536×1024`) even when given a `16:9` base image. `scripts/plate_stitch.py` automatically detects this and emits `aspect_warning` — always keep edited plates at `16:9` matching `approved_master.png`.
4. **Never Commit Secrets or Scratch Runs**:
   - `.gitignore` already excludes `.env.local`, `provider_config.json`, `work/`, `runs/`, `qa/`, and `.godot/`. In addition, `scripts/check_godot_project.py lint` automatically scans the generated Godot project for leaked API keys (`sk-*`, `AIza*`).
5. **What Is Included vs Your Game Code**:
   - This skill outputs a **clean, modular environment framework** (`packs/<scene_slug>/Environment.tscn` + `objects/*.tscn` + `HOST_INTEGRATION.md` + `scenes/PlayableDemo.tscn`). To integrate into an existing Godot 4 game, follow `HOST_INTEGRATION.md` or test with `scripts/check_godot_project.py install-pack --pack ... --host ...`. Gameplay quests, combat, audio, and UI remain cleanly yours.

---

## Included Deterministic Toolkit (`scripts/`)

| Script | Responsibility |
| :--- | :--- |
| `pixel_clean.py` | Two-stage Phase-1 concept intake gate (`640×360` / `480×270`), optional `pixel-art-fixer` recovery, OKLab palette lock (`<= 256` colors), hard `0/255` alpha |
| `image_provider.py` | `host_native` zero-key handoff + `chroma-clean` binary-alpha sprite-sheet cleanup + BYOK REST client (`openai_gpt_image`, `gemini_banana`, `openai_compatible`) with SHA-256 disk cache & budget cap |
| `plate_stitch.py` | Zero-drift mask compositor (`0 px` drift outside `inpaint_mask` + aspect-ratio mismatch diagnostic) |
| `diff_extract.py` | Dual-mask (`object_mask` zero-pinhole) & multi-component diff extractor + `layers.json` foot-anchor metadata |
| `sheet_slicer.py` | Packed sprite-sheet slicer (`auto` / `grid`) + full-canvas external layer cropper (`layers`) |
| `tree_split.py` | Broadleaf Watershed (`trunk + inside + 10-14 clumps`) & pine tier tight-atlas packer (`clump_id < 64`, 100% rest parity) |
| `edt_normal.py` | 1px-padded exact Felzenszwalb 2D EDT outline normal map baker |
| `water_sdf.py` | Plate-refined liquid `shore_sdf.png` baker (`--refine-plate --erode-px 1 --debug-overlay`) for `0 px` bank-stone flicker |
| `terrain_motion_masks.py` | Disjoint 3-domain partitioner (`HARD_LOCKED` / `OPEN_WATER` / `GROUND_FOLIAGE`) + padded tall-grass/reed clump peeler (`peel-clump --pad-x 4`) |
| `lut_builder.py` | 8-role × 5-mood OKLab semantic LUT (`P × 40`, `--contrast-profile standard\|cinematic` + hot-swappable `cinematic_noir` / `rainy_neon` / `amber_hearth` themes) & multi-role / 8-slot independent emissive `RGBA8` index baker |
| `contact_sheet.py` | 4× zoom magenta/cyan pinhole sheet, false-color clump review, and A/B diff heatmap |
| `check_godot_project.py` | Godot 4.3+ static lint (sway padding, `1:1` single-screen zoom, zero secret leaks, `ref_route.py` hints), `TileMapLayer` encoder, clean host `install-pack`, Tier-2 GPU QA runner (`--sweep`), and `verify-acceptance` gate |
| `qa_round.py` | v4.0 iterative visual look-round engine: generates `rNN/sheet.png` + `vs-prev.png`, measures perceptual value structure & 16×9 GPU `motion_cover`, separates `GATE` vs `ADVICE`, logs notes in `ROUND_LOG.md`, and enforces `handover` |
| `ref_route.py` | v4.0 on-demand scene-kind & phase reference router (keeps agent context tight and maps lint/QA warnings to exact `references/*.md` sections) |
| `record_pixel_video.py` | v4.0 even-integer-upscale (`×2`/`×4`) / `yuv444p` pixel-crisp MP4 & GIF showcase encoder with loop seam (`SEAM_EXACT`/`SEAM_OK`) & stepped cadence (`CADENCE_OK`) validation |

### v4.0 Cinematic Atmosphere & Living Ecosystem Recipes (`recipes/godot4/`)
- **Lighting & Post-Grade**: Soft flat-topped window light pools (`soft = true`), elliptical pool `aspect`, 10-step 2D occluder cast shadows (`occluder_texture`), warm GI bounce spill, stepped flicker (`world_light_manager.gd`), and quantized pixel bloom + framing grade (`pixel_bloom_grade.gdshader`).
- **Atmosphere & Reflections**: Stepped pixel volumetric god rays / searchlights / train headlight cones (`volumetric_light_shaft.gdshader`), live screen-mirror wet puddles with expanding pixel raindrop rings (`puddle_reflection.gdshader`), and rigid per-plane depth haze (`depth_haze_band.gdshader`).
- **Living Ecosystem**: Connected tapering pixel steam (`coherent_steam.gd`), second-order damped pendulum hanging lanterns with synchronized lights (`hanging_sway_prop.gd`), catenary wave cloth laundry/banners (`wave_cloth_line.gd`), dual-depth rain with splashes + light-bound dust motes (`ambient_weather_rain.gd`), perched/flying bird flocks & fish schools (`ambient_critters.gd`), and periodic loop-aligned transit movers (`transit_mover.gd`).

---

## Offline Verification Suite (`$0` API Spend)

Run all 18 offline unit tests (covering BYOK mocks, `host_native` zero-key handoff, `chroma-clean`, `0 px` stitching, `tree_split` 100% rest parity, EDT normal symmetry, `Q_fixed` zero-light safety, water bank refinement, 3-domain isolation, two-stage intake auto-fix, Godot host drop-in, plus v4.0 cinematic LUT contrast, `qa_round.py` look-rounds & handover gate, `ref_route.py`, `record_pixel_video.py`, and full v4.0 shader lint):

```bash
python3 tests/test_toolkit.py
```

---

## Repository Structure

```text
concept-to-godot-pixel-scene/
├── SKILL.md                        # Agent 5-phase v4.0 Cinematic & Living Worlds SOP
├── CHANGELOG.md                    # Release history (v4.0.0, v3.2.1, v3.2.0)
├── README.md / README_CN.md / README_JA.md / README_KO.md  # EN / ZH / JA / KO documentation
├── provider_config.example.json    # host_native + OpenAI / Gemini / custom gateway template
├── scripts/                        # 16 pure Python 3.10+ & Pillow deterministic CLI tools
├── recipes/godot4/                 # 34 hardened .gdshaderinc, .gdshader & .gd building blocks
├── references/                     # Intake gate, Godot architecture, QA pitfalls & lighting/life rules
├── assets/checkerboard_16x16.png   # Pixel-grid ruler reference for sprite-sheet locks
├── docs/media/                     # Real Godot 4.7.2 GPU showcase figures, GIF & launch video
└── tests/test_toolkit.py           # 18 offline unit tests ($0 API spend)
```

## License

MIT License — see [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
