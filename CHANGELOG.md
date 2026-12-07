# Changelog / 更新日志

All notable changes to **`concept-to-godot-pixel-scene`** are documented in this file.
本文件记录 **`concept-to-godot-pixel-scene`** 的全部重要版本更新。

---

## [4.0.0] — 2026-12-07 · Cinematic & Living Worlds / 电影氛围与活物生态大版本

> **Core Upgrade**: Rest-frame `0 px` fidelity and `0 px` stone wobble are now the **engineering floor**, not the finish line. v4.0 adds cinematic high-contrast lighting, live screen-mirror wet puddles, volumetric light shafts, pixel-safe bloom, a 6-module Wind-coupled living ecosystem kit, iterative visual look-rounds (`qa_round.py`), on-demand reference routing (`ref_route.py`), and pixel-crisp video/GIF encoding (`record_pixel_video.py`).
>
> **核心升级**：静帧 `0 px` 偏差与硬地表 `0 px` 抖动从此只是「工程底线」而非终点。v4.0 全面补齐高光比电影夜景打光、雨夜水洼实时镜面反射、像素阶梯体积光柱、安全像素 Bloom、6 套风场联动活物生态模块、视觉迭代打磨引擎（`qa_round.py`）、按需文档路由（`ref_route.py`）与像素无损录屏编码器（`record_pixel_video.py`）。

### Added / 新增功能

- **4 Cinematic Godot 4 Shaders (`recipes/godot4/shaders/`)**:
  - `volumetric_light_shaft.gdshader`: Stepped pixel volumetric god rays, searchlights, and headlight cones. / 像素阶梯体积光柱、探照灯与电车头灯光锥。
  - `puddle_reflection.gdshader`: Zero-SubViewport live screen-mirror wet street/water reflections with expanding pixel raindrop ripple rings. / 免 SubViewport 实时屏幕镜像雨夜水洼倒影与雨滴扩散涟漪。
  - `depth_haze_band.gdshader`: Rigid per-plane atmospheric depth haze preserving silhouette clarity (`keep_shade > 0.35`). / 图层空间刚性景深空气雾。
  - `pixel_bloom_grade.gdshader`: Quantized pixel-safe bloom + subtle framing vignette grade for world post-processing CanvasLayers (below HUD). / 像素安全阶梯 Bloom 与压暗框景后处理。
- **6 Wind-Coupled Living Ecosystem GDScripts (`recipes/godot4/scripts/`)**:
  - `coherent_steam.gd`: Connected tapering warm-lit pixel steam columns. / 连贯暖光蒸汽烟雾柱。
  - `hanging_sway_prop.gd`: Second-order damped pendulum swaying lanterns/signs with synchronized dynamic lights. / 二阶弹簧滞后摆动灯笼与随行点光源。
  - `wave_cloth_line.gd`: Catenary wave laundry lines, pennants, and cloth banners. / 悬链波浪晾衣绳与旗帜布幡。
  - `ambient_weather_rain.gd`: Dual-depth rain streaks with ground splashes plus light-shaft-bound dust motes. / 双景深带水花雨丝与仅限光柱显现的空气浮尘。
  - `ambient_critters.gd`: Perched/takeoff bird flocks and swimming fish schools. / 栖息/惊飞鸟群与水中鱼群。
  - `transit_mover.gd`: Loop-aligned periodic trams, boats, or sweeping beams. / 循环对齐的周期性电车、小船或探照灯载具。
- **3 New Deterministic Python CLI Tools (`scripts/`)**:
  - `scripts/qa_round.py`: Iterative visual look-round engine generating `rNN/sheet.png` and `rNN/vs-prev.png`, quantifying perceptual value structure and 16×9 real-GPU `motion_cover`, separating hard `GATE` vs `ADVICE`, logging structured notes to `ROUND_LOG.md`, and enforcing `handover` sign-off. / 视觉迭代打磨与交接门禁引擎。
  - `scripts/ref_route.py`: On-demand reference router by `scene_kind` (`cinematic_sideview`, `topdown_village`, `cyberpunk_rain`, `interior_dungeon`, `pure_nature`) and lint/QA warning code to keep agent context lean. / 按题材与阶段按需加载参考规则的文档路由器。
  - `scripts/record_pixel_video.py`: Even-integer-upscale (`×2`/`×4`) or `yuv444p` pixel-crisp MP4 & GIF encoder with automatic loop seam (`SEAM_EXACT`/`SEAM_OK`) and stepped cadence (`CADENCE_OK`) validation. / 防止 YUV 色度糊边的像素无损 MP4 & GIF 录屏编码器。
- **Copy-Paste Prompt Templates (`README.md` / `README_CN.md`)**:
  - Added 3 ready-to-paste English & Chinese prompt templates (2-step Phase 1 review gate, one-shot Phases 2–5 handoff, and scratch concept generation + full build) for Codex Desktop (`host_native`) and Claude Code (`BYOK`). / 新增中英双语 3 套开箱即用提示词模板。

### Changed & Improved / 优化与增强

- **High-Contrast Cinematic OKLab LUTs (`scripts/lut_builder.py`)**:
  - Added `--contrast-profile standard|cinematic`: keeps `base_state_index` `100%` untouched (`0 px` rest drift) while anchoring non-base night/blue-hour surfaces into deep shared cool-slate shadow ink (`>= 3:1` lamp & reflection contrast instead of washed-out blue-grey).
  - Added 3 new hot-swappable cinematic themes: `cinematic_noir`, `rainy_neon`, and `amber_hearth`.
- **Two-Layer Cinematic Lighting Engine (`recipes/godot4/scripts/world_light_manager.gd`, `shaders/core/qfixed_light_core.gdshaderinc`, `shaders/world_surface.gdshader`)**:
  - Added flat-topped soft window/opening light pools (`soft = true`), elliptical pool `aspect`, 10-step 2D raymarched pixel cast shadows (`occluder_texture` + `cast_shadow`), warm GI bounce spill (`gi_bounce_strength`), stepped light flicker, and `apply_sweep_override()` for multi-variant QA lighting grids.
  - Hardened background plane filtering (`Parallax2D` / `ParallaxStack` exclusion) so local streetlamps never leak halos onto distant sky/mountains.
- **Multi-Frame GPU QA & Lint Guidance (`recipes/godot4/scripts/qa_capture_runner.gd`, `scripts/check_godot_project.py`)**:
  - Upgraded `qa_capture_runner.gd` to capture 6-frame active-wind sequences (`qa_motion_00..05.png`) and optional `--sweep` lighting variants for `qa_round.py`.
  - Extended `check_godot_project.py lint` to enforce `filter_nearest` on `mask`/`occluder` samplers and attach direct `python3 scripts/ref_route.py ...` fix pointers to lint errors.
- **Grid Pitch Detection Robustness (`scripts/pixel_clean.py`)**:
  - Added aspect-ratio harmonic rejection (`max(px, py) / min(px, py) > 2.2`) to prevent horizontal brick mortar lines or repeating architectural striations from triggering bogus non-square logical sizes during Phase 1 intake.
- **SOP, Reference Docs & Offline Test Suite (`SKILL.md`, `references/`, `tests/test_toolkit.py`)**:
  - Upgraded `SKILL.md` to v4.0 Cinematic & Living Worlds workflow and refreshed `references/01`, `03`, and `04` (cinematic regeneration prompts, look-round workflow, `Not seen` blind-spot audit, lighting & living motion rules).
  - Expanded offline verification suite (`tests/test_toolkit.py`) from **14 → 18 unit tests** (`$0` API spend), covering cinematic LUT contrast & zero base drift, `qa_round.py`, `ref_route.py`, `record_pixel_video.py`, and all new v4.0 Godot shaders.

---

## [3.2.1] — 2026-12-03 (`96a60a5`)

### Changed / 变更
- Replaced launch showcase MP4, poster, and README hero GIF with full-screen static-concept-to-live Godot 4.7.2 GPU capture (Twilight Fantasy Canal City `640×360`, `0 diff px` rest lock, continuous 24h cycle, and live `+226 px` Guildhouse drag). / 替换主推演示视频与封面 GIF 为全屏静态概念图转 Godot 4.7.2 实机演示。

---

## [3.2.0] — 2026-12-02 (`b2f3b04`)

### Added / 初始开源发布
- Initial MIT release of **`concept-to-godot-pixel-scene`**:
  - 5-phase Agent + Python + Godot 4.3+ workflow supporting both `host_native` (zero API key in Codex Desktop / ChatGPT / Antigravity) and BYOK REST (`OPENAI_API_KEY`, `GEMINI_API_KEY`, or OpenAI-compatible gateways).
  - 12 pure Python 3.10+ & Pillow deterministic scripts (`pixel_clean.py`, `image_provider.py`, `plate_stitch.py`, `diff_extract.py`, `sheet_slicer.py`, `tree_split.py`, `edt_normal.py`, `water_sdf.py`, `terrain_motion_masks.py`, `lut_builder.py`, `contact_sheet.py`, `check_godot_project.py`).
  - Disjoint 3-domain motion locking (`HARD_LOCKED` / `OPEN_WATER` / `GROUND_FOLIAGE`), dual-mask zero-drift peeling, tight-atlas GPU wind trees, 1px-padded EDT normals, 8-role × 5-mood semantic OKLab LUTs, and 14 offline unit tests.
