# Reference 01 — Concept Art Intake Gate, Prompt Templates, Dual-Mask Peeling & Style Locks

## 0. Hard Phase-1 Concept Intake Gate & Resolution Tiers (Run BEFORE Phase 2!)

### PC 16:9 Target Tiers (Grounded in Valve Oct 2026 Survey: 1080p 50.23%, 1440p 21.82%, 4K 5.05%)
| Tier | True Pixel Grid | 720p | 1080p (`1920×1080`) | 1440p (`2560×1440`) | 4K (`3840×2160`) | Scale Anchor |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Default PC HD-Pixel** | **`640×360`** | `×2` | **`×3`** | **`×4`** | `×6` | Door / actor `~1/10` frame height (`32–42 px`) |
| Classic Retro Pixel | `480×270` | non-int | `×4` | non-int (`5.33×`) | `×8` | Door / actor `24–32 px`; single-screen `1:1` only |
| Hi-Bit Showcase | `960×540` | non-int | `×2` | non-int | `×4` | Door / actor `48–60 px` |

- **Never fake-upscale a coarse master**: If the approved concept only drew `480×270` effective detail, upscaling to `640×360` adds **zero** roof-tile or leaf detail. Verify actual drawn detail at Phase 1!
- **Separate 16:10 (`1280×800`, e.g. Steam Deck) from 16:9 (`1280×720`)**: `640×360 × 2 = 1280×720`, leaving `40 px` top/bottom letterboxing on `1280×800` to preserve exact composition; filling `1280×800` requires authoring extra vertical scene content.
- **Single-screen default camera is `1:1`**: Never default `Camera2D.zoom` to `2×` on a single-screen concept (it doubles pixel coarseness!). For scrolling parallax at `1:1` sharpness, author a wide concept banner (e.g., `1280×360` with `--allow-wide-scroll`).

### Mandatory Two-Stage Pre-Check Command (Auto-Fix Repairable Mixels → Strict Re-Gate → Hard Stop!)
```bash
python3 scripts/pixel_clean.py --input <concept_image> --check-concept --target-tier 640x360 --auto-fix-out work/approved_master.png
```
**Two-Stage Policy**:
1. **Unfixable structural failures** (`ASPECT_RATIO_MISMATCH`, `SOURCE_RESOLUTION_TOO_SMALL`): Reject immediately (`CONCEPT_REJECTED`, exit code 2).
2. **Potentially repairable blur / JPEG ringing / mixel grid drift** on a `>= target` 16:9 image:
   - Automatically invokes MIT **`Retro-Diffusion/pixel-art-fixer`** (`pixelfixer <input> --extract <tmp>` or `python -m pixelfixer.cli`) if installed, or built-in grid snap when a clean `>= target` grid pitch is detected.
   - **Strictly re-gates the recovered image** against `target_tier`:
     - Recovered true grid meets `640×360` → returns `CONCEPT_PASS_AFTER_FIX` and saves crisp `work/approved_master.png` for visual sign-off!
     - Recovered true grid is **still coarse** (e.g., `480×270`) or unrecoverable → **STOPS IMMEDIATELY (`CONCEPT_REJECTED`, exit code 2)** without spending any Phase 2 API credits!
3. **Optional External Fixer Install (MIT, Zero AI Model)**:
   ```bash
   git clone https://github.com/Retro-Diffusion/pixel-art-fixer
   pip install -e pixel-art-fixer/python
   # Web version: https://www.retrodiffusion.ai/tools/pixel-art-fixer
   # Palette + dithering companion (MIT): https://github.com/Tezumie/Image-to-Pixel
   ```
4. Whenever `CONCEPT_REJECTED` triggers, report the detected effective pixel grid (`detected_logical_size`, `detected_pitch`), `auto_fix` status, and rejection reason(s), then present the ready-to-adapt **Regeneration Prompt Templates** below so the user can regenerate a qualifying concept image (or explicitly confirm proceeding at the detected native tier `1:1`).

### Ready-to-Adapt Concept Art Regeneration Prompt Templates (`640×360` Hi-Bit 16:9)

> **v4.0 美术导演铁律（彻底消灭“AI 平铺堆料味”）**：
> AI 原图之所以进引擎后显得“平、满、像插画贴纸”，核心原因是**全屏 100% 塞满均匀高频细节、没有暗色前景框景、没有明暗大反差**。无论横版侧视还是 3/4 俯视，生图时必须死守 4 条电影构图纪律：
> 1. **10%–20% 极暗前景框景（Dark Foreground Framing Ink）**：画面边缘用暗屋檐、藤蔓、烟囱、礁石或栏杆剪影框出电影景深；
> 2. **70% 平静区 / 30% 细节聚焦区**：背景天空、暗墙、远景与大水面保持克制简洁，只把高频细节与亮色集中在核心叙事焦点上；
> 3. **强主光与深暗部统一（Shared Shadow Ink）**：拒绝全屏均匀甜腻中亮调，把环境暗部压入统一冷暗基色，让 `1–4` 处暖灯/霓虹/天光光柱形成 `>= 3:1` 视觉焦点；
> 4. **自带叙事活物线索**：预留可动元素位置（蒸汽摊位、悬挂灯笼、晾衣绳、电车轨道、水洼镜面、飞鸟天际、破屋顶光束）。
>
> **改写要领**：AI 生图模型只看画面构图比例，不看你写的像素数字。锁死 `640×360` 级细腻度的核心是写明 **「16:9 宽屏 + 清晰 4–5 层景深 + 暗前景框景 + 70/30 留白 + 强光比 + 门/人物比例锚点 + 禁止粗块 8-bit 与油画模糊」**。

1. **电影感横版侧视通用模板（Cinematic Side-View — 强烈推荐用于高氛围/强倒影/强光柱场景）**：
   ```text
   [Cinematic atmospheric subject, single strong narrative focal point, weather & time-of-day mood], fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, cinematic side-view layered 2D composition (like Eastward / Replaced / Norco), 10-20% very dark foreground framing silhouette at left/right/bottom edges (eaves, vines, railings, rocks), 70% calm low-contrast atmospheric space vs 30% rich detail concentrated on the focal subject, 4-5 distinct depth planes separated by atmospheric haze, dramatic key-to-shade lighting contrast with deep unified cool shadow ink and 1 to 3 intense warm or neon light pools casting vivid reflections on wet puddles/water, crisp 1px pixel edges, disciplined limited palette (64-128 colors), NO busy wallpaper clutter, NO uniform bright pastel wash, NO chunky 8-bit blocks, NO painterly blur, NO UI or text overlays.
   ```
2. **电影范例 S1 — 雨夜高架桥拉面摊（Rainy Bridge Ramen Stall — 强倒影 + 蒸汽 + 电车 + 暖光反差）**：
   ```text
   A peaceful rainy night Japanese ramen stall tucked beneath a weathered brick railway viaduct arch, warm amber glowing stall counter with wooden stools, steaming broth pot, hanging paper lanterns under the arch, wet dark asphalt foreground puddle vividly reflecting the golden stall glow, distant misty teal city high-rises with tiny blinking red beacons, elevated train track along the top of the bridge, very dark foreground framing silhouette of dripping eaves and parked bicycle on left/right edges; fine 32-bit hi-bit pixel art (640x360), 16:9 side-view cinematic 2D composition, 70% calm dark rainy mood vs 30% warm detailed focal stall, crisp 1px edges, 64-96 disciplined colors, NO painterly blur, NO busy clutter.
   ```
3. **电影范例 S2 — 废墟温室旧车站（Overgrown Glasshouse Station — 丁达尔光束 + 植物 + 叙事主角）**：
   ```text
   An overgrown abandoned train station under a shattered iron-and-glass greenhouse roof, dramatic diagonal golden afternoon sunbeams piercing through broken glass panes onto a moss-covered platform and rusted vintage train carriage, tiny sapling sprouting from cracked concrete, hazy ruined city towers in the far background, dark tangled foreground vines and iron railings framing the outer edges; fine 32-bit hi-bit pixel art (640x360), 16:9 cinematic side-view 2D composition, strong sunlit-vs-shadow contrast, 70% calm hazy depth vs 30% detailed focal platform, crisp 1px pixel edges, limited 80-color olive/amber/ink palette, NO airbrush blur.
   ```
4. **3/4 俯视通用模板（3/4 Top-Down RPG — 适用于可自由行走探索的城镇/关卡）**：
   ```text
   [Scene subject, architecture, terrain, and time-of-day mood], fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, wide establishing shot in clean 3/4 top-down orthographic camera (~30 deg pitch, NO fish-eye), subtle dark foreground foliage/eave framing at corners, 70% calm readable walkable ground/water vs 30% rich landmark detail, small detailed scale where a doorway or villager is ~1/10 of frame height, 5 clear depth layers, clear directional key light + deep unified shadows + 3 to 5 distinct glowing light sources (warm windows/lanterns/neon signs), crisp 1px pixel edges, clean limited palette (<= 140 colors), NO busy noisy cobblestones everywhere, NO chunky 8-bit/16-bit blocks, NO blurry oil painting, NO UI or text overlays.
   ```
5. **范例 A — 水车磨坊 / 江南古镇 / 田园村落（Pastoral Mill / Village）**：
   ```text
   A serene twilight pixel-art watermill village beside a clear winding stream with an arched stone bridge, wooden waterwheel, timber-and-plaster mill house, weeping willow and roadside reeds, warm amber glowing windows and lantern reflections on dark evening water, sunset-to-blue-hour sky over distant misty mountains, dark willow branches framing upper corners; fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, 3/4 top-down orthographic view (~30 deg pitch), small detailed scale (doorway ~1/10 of frame height), crisp 1px edges, strong twilight shadow contrast, NO busy clutter, NO painterly blur, NO fish-eye.
   ```
6. **范例 B — 赛博朋克霓虹雨夜小巷（Cyberpunk Rainy Alley）**：
   ```text
   A moody nocturnal cyberpunk backstreet alley with dark wet asphalt puddles vividly reflecting cyan and magenta neon signs, noodle stall, overhead cables, fire escapes, and hazy distant megastructure skyline, dark foreground pipes framing edges; fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, side-angled or 3/4 orthographic view, crisp pixel brickwork and legible neon strokes, deep dark ink ambient base with focused emissive signage, NO chunky 8-bit blocks, NO soft airbrush bloom, NO 3D render blur, NO fish-eye.
   ```
7. **范例 C — 森林神社 / 遗迹地牢（Forest Shrine / Dungeon）**：
   ```text
   An ancient mossy forest shrine clearing with carved stone steps, torii gate, diagonal sunbeams through canopy trees, stone lanterns with warm firelight, shallow stepping-stone brook, and dark foreground tree trunks/ferns framing outer edges; fine 32-bit hi-bit pixel art (640x360 crisp pixel density), 16:9 widescreen, 3/4 top-down orthographic or deep side-view, fine leaf clusters and stone carvings, crisp 1px pixel edges, strong key-vs-shadow separation, NO chunky 8-bit blocks, NO painterly blur.
   ```

---

## 1. Approved Master First (No Silent Color Mutation)
- A user-approved pixel concept image (`work/approved_master.png`) is the **immutable visual source of truth**.
- The semantic LUT `R` channel holds up to **256 exact colors**. Never silently quantize a clean 64-color sunset or 128-color cyberpunk master down to 32–48 colors.
- Only quantize when (a) raw JPEG ringing / painterly input exceeds 256 colors, OR (b) the user explicitly requests, previews, and approves a reduced palette prior to Phase 2.
- First-frame Godot rest verification (`base_state_index`, `wind_time = 0`, fixed camera) is always compared directly against `work/approved_master.png`.

## 2. Lighting Intake Modes (`concept_lighting_mode`)
- `daylight_base`: Neutral daytime art anchors row `0` (`["day", "dusk", "blue_hour", "night", "dawn"]`).
- `sunset_base`: Golden-hour / sunset art anchors row `1` (`["day", "sunset", "blue_hour", "night", "dawn"]`) so the exact sunset palette renders untouched at `world_mood_time = 1.0`.
- `night_or_neon_base`: Native cyberpunk / nocturnal neon art anchors row `2` (`["overcast_dusk", "neon_evening", "cyber_night", "heavy_rain_night", "power_flicker"]`). Never repaint a dark neon concept into bright noon!
- `indoor_alert_base`: Sci-fi stations / dungeons anchor row `0` (`["nominal", "dim_standby", "red_alert", "emergency_dark", "power_surge"]`).

## 3. Dual-Mask Peeling (`object_mask` vs `inpaint_mask`)
Raw `|scene - plate|` differencing fails in two real cases:
1. **Same-color pinhole bug**: If a pixel inside a foreground tree happens to match the white wall behind it, `|scene - plate| == 0` punches a transparent hole inside the tree! Returning the tree to its original spot hides the hole, but moving it over blue sky/water exposes a gaping pinhole.
2. **Shadow / glow spillover**: Background restoration must erase cast ground shadows, baked neon wall glows, and cast water reflections — an area strictly larger than the foreground object's own silhouette.

**Solution**:
- Provide **`object_mask`** (solid filled object silhouette) to `diff_extract.py` → preserves 100% interior pixels, zero pinholes!
- Provide **`inpaint_mask`** (`object_mask` union shadow/glow footprint) to your **host-native image editor (`host_native` mode)** OR **`image_provider.py edit` (BYOK REST mode)**, then ALWAYS pass the raw output through `plate_stitch.py` → heals the wall/ground cleanly while locking every pixel outside `inpaint_mask` bit-for-bit (`0 px` drift!).
- For multi-stroke props (neon Chinese/Latin signs, chains) in diff mode, `diff_extract.py` retains ALL components `>= min_area`, never only the single largest blob.

### 3.1 Host-Native Image Mode (Codex Desktop / ChatGPT / Antigravity — Zero API Key)
When running inside a host that natively supports image generation and image editing (such as **Codex Desktop / ChatGPT Desktop** or **Antigravity**), use `host_native` mode instead of calling external REST APIs:
1. **Zero API Keys Required**: Do NOT ask for `OPENAI_API_KEY` / `GEMINI_API_KEY`, do NOT create `.env.local`, and do NOT invoke REST endpoints in `scripts/image_provider.py`.
2. **Plate Healing Passes (`Pass 1` / `Pass 2` / `Pass 3`)**:
   - Feed `work/approved_master.png` (or `work/mid_plate.png`) directly into the host's built-in image editing tool.
   - Explicitly require matching the exact **16:9 framing, camera angle, lighting mood, and crisp pixel-art palette** while erasing ONLY the named foreground object(s) plus their cast shadows/glows.
   - Save the raw returned image to `work/raw_edits/pass1_raw.png` (etc.), then IMMEDIATELY stitch:
     ```bash
     python3 scripts/plate_stitch.py --base work/approved_master.png --edit work/raw_edits/pass1_raw.png --inpaint-mask work/pass1_inpaint_mask.png --out work/mid_plate.png
     ```
   - Check the JSON output: `outside_drift_pixels` MUST be `0`, and if `aspect_warning` appears (e.g., the host returned a `3:2` image for a `16:9` master), re-prompt with explicit `16:9` aspect ratio or align/crop cleanly before stitching so healed masonry/horizons stay undistorted!
3. **Packed Sprite Sheets (`SHEET_REGEN_LOCKED`)**:
   - Optionally call `scripts/image_provider.py sheet --provider host_native --palette-json work/master_palette.json --prompt "..." --out work/sheet_rgba.png` (`$0`, zero API key) to inspect a guaranteed collision-free `chroma_key` hex for this scene's palette.
   - Generate the packed sheet with the host's built-in image tool (attaching `approved_master.png` + peeled real sprites + `assets/checkerboard_16x16.png`) on a **transparent background** OR a **flat unshaded solid chroma backdrop** (zero drop shadows!).
   - Save to `work/raw_edits/sheet_raw.png`, then run deterministic cleanup & slicing:
     ```bash
     python3 scripts/image_provider.py chroma-clean --image work/raw_edits/sheet_raw.png --out work/sheet_rgba.png
     python3 scripts/sheet_slicer.py auto --input work/sheet_rgba.png --out-dir work/sliced_props
     ```
   - Run `pixel_clean.py --palette-json work/master_palette.json` and `contact_sheet.py pinhole` at 4× zoom before placing any sprite in Godot!

## 4. The 5 Style Locks for Regenerated Assets (`SHEET_REGEN_LOCKED`)
1. Generate related variants in **1–2 packed sprite sheets** (host-native image generator + `chroma-clean`, OR `image_provider.py sheet` in BYOK mode), never isolated one-off calls.
2. Always attach `approved_master.png` + already-peeled real sprites as style references.
3. Attach `assets/checkerboard_16x16.png` as a pixel-grid ruler for `16×16`–`32×32` props/tufts.
4. Run `pixel_clean.py --expected-size W H --palette-json work/master_palette.json` (`>30%` pitch drift rejects mushy assets early).
5. Inspect `contact_sheet.py pinhole` at 4× zoom over magenta & cyan checkerboards before placement!
