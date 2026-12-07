extends Node
## Two-Layer Cinematic Pixel Lighting Manager v4.0 (Godot 4.3+ Forward+/Mobile/Compatibility):
##   1. Drives Time-of-Day rotating directional sun/moon light + non-LUT world ambient tint
##      from WorldColor.mood_time across 5 continuous mood states.
##   2. Uploads post-accumulation Q_fixed multi-color local point & SOFT window/opening lights
##      (up to 16 active lights) with elliptical aspect, stepped flicker models, optional 2D
##      occluder shadow casting, and soft GI bounce spill to all registered ShaderMaterials.
##   3. Supports non-destructive `apply_sweep_override()` for multi-variant QA lighting grids.

const MAX_LIGHTS := 16

@export var lights_enabled := true
@export var dir_light_enabled := true
@export var exposure := 1.0
## Set base_state_index (e.g. 1=sunset) if approved concept already bakes key sun shading.
@export var neutral_base_state := 1
## Optional 2D pixel shadow-casting occluder texture (alpha > 0.5 blocks cast_shadow lights).
@export var occluder_texture: Texture2D
@export var occluder_origin := Vector2.ZERO
@export var occluder_size := Vector2(640.0, 360.0)
@export_range(0.0, 0.6, 0.02) var shadow_floor := 0.16
@export_range(0.0, 1.5, 0.05) var gi_bounce_strength := 0.35

var _sources: Array[Dictionary] = []
var _materials: Array[ShaderMaterial] = []
var _fallback_time := 0.0
var _sweep_dir_strength_override := -1.0

# 5-state directional sun/moon keyframes: [dir: Vector3, color: Color, strength: float, ambient_tint: Color]
# States: 0=day, 1=sunset, 2=blue_hour, 3=night, 4=dawn
var _dir_keys: Array[Dictionary] = [
	{
		"dir": Vector3(-0.18, -0.58, 0.79),
		"col": Color(1.0, 0.98, 0.88),
		"str": 0.42,
		"amb": Color(1.00, 1.00, 0.98),
	},
	{
		"dir": Vector3(0.68, -0.34, 0.65),
		"col": Color(1.0, 0.68, 0.34),
		"str": 0.16,
		"amb": Color(1.00, 0.92, 0.82),
	},
	{
		"dir": Vector3(0.55, -0.40, 0.73),
		"col": Color(0.64, 0.52, 0.88),
		"str": 0.34,
		"amb": Color(0.58, 0.62, 0.80),
	},
	{
		"dir": Vector3(0.38, -0.52, 0.76),
		"col": Color(0.56, 0.74, 1.00),
		"str": 0.50,
		"amb": Color(0.30, 0.38, 0.56),
	},
	{
		"dir": Vector3(-0.68, -0.36, 0.64),
		"col": Color(1.0, 0.74, 0.62),
		"str": 0.42,
		"amb": Color(0.92, 0.82, 0.80),
	},
]


func _enter_tree() -> void:
	add_to_group("world_light_manager")


func register_material(mat: ShaderMaterial) -> void:
	if mat != null and not _materials.has(mat):
		_materials.append(mat)


func register_light(
	id: String,
	node: Node2D,
	color: Color,
	radius_px: float = 70.0,
	height_px: float = 26.0,
	energy: float = 1.6,
	active: bool = true,
	soft: bool = false,
	aspect: float = 1.0,
	bounce_gain: float = 0.45,
	cast_shadow: bool = false,
	flicker_kind: String = "steady",
	flicker_amp: float = 0.0
) -> void:
	unregister_light(id)
	_sources.append({
		"id": id,
		"node": node,
		"color": color,
		"radius": radius_px,
		"height": height_px,
		"energy": energy,
		"active": active,
		"soft": soft,
		"aspect": aspect,
		"bounce_gain": bounce_gain,
		"cast_shadow": cast_shadow,
		"flicker_kind": flicker_kind,
		"flicker_amp": flicker_amp,
		"phase": float(abs(hash(id)) % 1000) * 0.00628318,
	})


func unregister_light(id: String) -> void:
	_sources = _sources.filter(func(s): return s["id"] != id)


func set_light_active(id: String, active: bool, energy_override: float = -1.0) -> void:
	for s in _sources:
		if s["id"] == id:
			s["active"] = active
			if energy_override >= 0.0:
				s["energy"] = energy_override
			return


func apply_sweep_override(params: Dictionary) -> void:
	if params.has("exposure"):
		exposure = float(params["exposure"])
	if params.has("gi_bounce_strength"):
		gi_bounce_strength = float(params["gi_bounce_strength"])
	if params.has("shadow_floor"):
		shadow_floor = float(params["shadow_floor"])
	if params.has("dir_strength"):
		_sweep_dir_strength_override = float(params["dir_strength"])
	if params.has("lights_enabled"):
		lights_enabled = bool(params["lights_enabled"])


func _light_clock() -> float:
	if has_node("/root/Wind"):
		return float(get_node("/root/Wind").wind_time)
	return _fallback_time


func _flicker_factor(kind: String, amp: float, phase: float, t: float) -> float:
	if amp <= 0.0001 or kind == "steady" or absf(t) <= 0.0001:
		return 1.0
	# Stepped 5-6 FPS pixel cadence so lamp shimmer never boils!
	var tq := floorf(t * 5.0) / 5.0
	match kind:
		"flame":
			var w := sin(tq * 6.28318 * 1.0 + phase) * 0.6 + sin(tq * 6.28318 * 2.0 + phase * 1.7) * 0.4
			return clampf(1.0 + w * amp, 0.35, 1.45)
		"lantern":
			var w := sin(tq * 6.28318 * 0.5 + phase)
			return clampf(1.0 + w * amp, 0.55, 1.35)
		"neon":
			var cyc := fposmod(tq + phase, 4.0)
			if cyc > 3.65 and cyc < 3.80:
				return maxf(0.15, 1.0 - amp * 2.5)
			return 1.0
		"pulse":
			var w := 0.5 + 0.5 * sin(tq * 6.28318 * 0.5 + phase)
			return clampf(1.0 - amp + 2.0 * amp * w, 0.2, 1.6)
	return 1.0


func _sample_dir_light() -> Dictionary:
	var mt := 1.0
	if has_node("/root/WorldColor"):
		mt = fposmod(float(get_node("/root/WorldColor").mood_time), 5.0)
	var i0: int = int(floorf(mt)) % 5
	var i1: int = (i0 + 1) % 5
	var frac: float = mt - floorf(mt)
	var k0: Dictionary = _dir_keys[i0]
	var k1: Dictionary = _dir_keys[i1]
	var d0: Vector3 = k0["dir"]
	var d1: Vector3 = k1["dir"]
	var dir := d0.lerp(d1, frac).normalized()
	var c0: Color = k0["col"]
	var c1: Color = k1["col"]
	var col := c0.lerp(c1, frac)
	var s := lerpf(float(k0["str"]), float(k1["str"]), frac)
	if _sweep_dir_strength_override >= 0.0:
		s = _sweep_dir_strength_override
	var a0: Color = k0["amb"]
	var a1: Color = k1["amb"]
	var amb := a0.lerp(a1, frac)
	return {"dir": dir, "col": col, "str": s if dir_light_enabled else 0.0, "amb": amb}


func _process(delta: float) -> void:
	_fallback_time += delta
	var clk := _light_clock()
	var pos_rad_h: Array[Vector4] = []
	var col_energy: Array[Vector4] = []
	var meta_arr: Array[Vector4] = []
	if lights_enabled:
		for s in _sources:
			if pos_rad_h.size() >= MAX_LIGHTS:
				break
			if not s["active"] or not is_instance_valid(s["node"]):
				continue
			var n: Node2D = s["node"]
			if not n.visible:
				continue
			var p := n.global_position
			var c: Color = s["color"]
			var fl := _flicker_factor(str(s["flicker_kind"]), float(s["flicker_amp"]), float(s["phase"]), clk)
			pos_rad_h.append(Vector4(p.x, p.y, float(s["radius"]), float(s["height"])))
			col_energy.append(Vector4(c.r, c.g, c.b, float(s["energy"]) * fl))
			meta_arr.append(Vector4(
				1.0 if bool(s["soft"]) else 0.0,
				float(s["aspect"]),
				float(s["bounce_gain"]),
				1.0 if bool(s["cast_shadow"]) else 0.0
			))

	var active_count := pos_rad_h.size()
	while pos_rad_h.size() < MAX_LIGHTS:
		pos_rad_h.append(Vector4.ZERO)
		col_energy.append(Vector4.ZERO)
		meta_arr.append(Vector4.ZERO)

	var dl := _sample_dir_light()
	var ddir: Vector3 = dl["dir"]
	var dcol: Color = dl["col"]
	var dstr: float = float(dl["str"])
	var amb: Color = dl["amb"]
	var any_light_on := lights_enabled and (active_count > 0 or dstr > 0.001)
	var has_occ := occluder_texture != null

	var alive_mats: Array[ShaderMaterial] = []
	for mat in _materials:
		if not is_instance_valid(mat):
			continue
		alive_mats.append(mat)
		mat.set_shader_parameter("use_qfixed_lights", any_light_on)
		mat.set_shader_parameter("light_exposure", exposure)
		mat.set_shader_parameter("world_ambient_tint", Vector3(amb.r, amb.g, amb.b))
		mat.set_shader_parameter("dir_light_dir", ddir)
		mat.set_shader_parameter("dir_light_col_energy", Vector4(dcol.r, dcol.g, dcol.b, dstr))
		mat.set_shader_parameter("active_light_count", active_count)
		mat.set_shader_parameter("light_pos_rad_h", pos_rad_h)
		mat.set_shader_parameter("light_col_energy", col_energy)
		mat.set_shader_parameter("light_meta", meta_arr)
		mat.set_shader_parameter("use_light_occluder", has_occ)
		if has_occ:
			mat.set_shader_parameter("light_occluder_tex", occluder_texture)
			mat.set_shader_parameter("light_occluder_origin", occluder_origin)
			mat.set_shader_parameter("light_occluder_size", occluder_size)
		mat.set_shader_parameter("shadow_floor", shadow_floor)
		mat.set_shader_parameter("gi_bounce_strength", gi_bounce_strength)
	_materials = alive_mats
