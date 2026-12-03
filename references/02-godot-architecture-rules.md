# Reference 02 — Godot 4.3+ Editable Environment Pack & Placement Rules

## 1. Separate `Environment.tscn` from `PlayableDemo.tscn`
- Primary deliverable lives in a self-contained relocatable folder: `packs/<scene_slug>/`:
  - `packs/<scene_slug>/Environment.tscn` (ZERO test player, ZERO Debug HUD!)
  - `packs/<scene_slug>/objects/*.tscn` (individually movable, duplicable sub-scenes for every hero building, tree, prop, overpass, and neon sign)
  - `packs/<scene_slug>/assets/`, `shaders/`, `scripts/`, `HOST_INTEGRATION.md`
- `scenes/PlayableDemo.tscn` is only a thin test wrapper instancing `Environment.tscn` + `Player.tscn` + `scene_debug_hud.gd` + `qa_capture_runner.gd`.
- Always use relative shader includes (`#include "core/lut_core.gdshaderinc"`) so packs drop cleanly into any host Godot project via `check_godot_project.py install-pack`.

## 2. Exact `layers.json` & Godot 4.3 `Sprite2D.centered = false` Math
Godot 4.3 defaults `Sprite2D.centered = true`, which shifts cropped sprites by `size / 2` if left untouched!
For every cropped object recorded in `work/layers.json` (`crop_rect = [crop_x, crop_y, crop_w, crop_h]`, `foot_anchor = [fx, fy]`):
```gdscript
# Mandatory inside every objects/*.tscn:
sprite.centered = false
sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
var foot_px := Vector2(round(fx * crop_w), round(fy * crop_h))
node.position = Vector2(crop_x, crop_y) + foot_px
sprite.offset = -foot_px
```
Check: Top-left pixel draws at `node.position + sprite.offset == Vector2(crop_x, crop_y)` with `0 px` error, AND `YSortWorld` (`y_sort_enabled = true`) sorts the node strictly by ground foot pixel `crop_y + round(fy * crop_h)`!

## 3. Parallax2D Sky Rule (Repeating Bands vs Unique Celestial)
- **Repeating cloud bands & distant mountain ridges**:
  - `scroll_scale = Vector2(0.15, 0.05)` (clouds) / `Vector2(0.25, 0.10)` (far mountains)
  - `repeat_size = Vector2(loop_w, 0)`, `repeat_times = max(2, ceil(viewport_w / loop_w) + 1)`
- **Unique celestial body (single sun or moon)**:
  - **`repeat_size = Vector2(0, 0)` and `repeat_times = 1`**! Never repeat a single sun or moon across the sky when panning.

## 4. Per-Tree Editable Y-Sort vs Dense Background Mass
- Godot Y-sorts per **`CanvasItem`**, NOT per instance inside a `MultiMeshInstance2D`.
- Therefore, every near/mid walkable tree MUST be its own reusable `objects/Tree_*.tscn` (`tree_wind_instance.gd`, 1 compact tight-atlas `MultiMeshInstance2D` = 1 DC/tree, `clump_id < 64` exact in Compatibility `fp16`, per-tree `uniform float tree_lean`).
- Only use multi-tree row-batched MultiMeshes for unwalkable distant forest masses where actors never weave between trees.

## 5. Texture Filtering & Raw LUT Data Settings
- In `project.godot`: `textures/canvas_textures/default_texture_filter=0`, `2d/snap/snap_2d_transforms_to_pixel=true`, `viewport/hdr_2d=false`, and `[shader_globals]` declaring `world_mood_time` & `wind_time`.
- In every `.gdshader`: explicitly annotate samplers with `: filter_nearest, repeat_disable`.
- In `.import` presets for LUT/index/SDF/normal PNGs: `compress/mode=0` (Lossless), `mipmaps/generate=false`, `process/hdr_as_srgb=false`. Never fabricate `.godot/imported/*.ctex` or `uid://` caches — let `godot --headless --import` generate them.
