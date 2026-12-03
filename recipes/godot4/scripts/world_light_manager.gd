extends Node
## Two-Layer Pixel Lighting Manager (Godot 4.3+ Forward+/Mobile/Compatibility):
##   1. Drives Time-of-Day rotating directional sun/moon light + non-LUT world ambient tint
##      from WorldColor.mood_time across 5 continuous mood states.
##   2. Uploads post-accumulation Q_fixed multi-color local point lights (up to 16 active lights)
##      to all registered ShaderMaterials once per frame.

const MAX_LIGHTS := 16

@export var lights_enabled := true
@export var dir_light_enabled := true
@export var exposure := 1.0
## Set base_state_index (e.g. 1=sunset) if approved concept already bakes key sun shading
## so rest frame preserves minimal directional shift while Day/Night/Dawn rotate dramatically.
@export var neutral_base_state := 1

var _sources: Array[Dictionary] = []
var _materials: Array[ShaderMaterial] = []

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
		"str": 0.16, # Gentle warm sunset relief preserving approved sunset concept fidelity
		"amb": Color(1.00, 0.92, 0.82),
	},
	{
		"dir": Vector3(0.55, -0.40, 0.73),
		"col": Color(0.64, 0.52, 0.88),
		"str": 0.34,
		"amb": Color(0.66, 0.68, 0.86),
	},
	{
		"dir": Vector3(0.38, -0.52, 0.76),
		"col": Color(0.56, 0.74, 1.00),
		"str": 0.48, # Crisp cool silver-blue moonlight directional relief!
		"amb": Color(0.42, 0.50, 0.72),
	},
	{
		"dir": Vector3(-0.68, -0.36, 0.64),
		"col": Color(1.0, 0.74, 0.62),
		"str": 0.42, # Opposite-side warm rose-peach sunrise!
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
	active: bool = true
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
	var a0: Color = k0["amb"]
	var a1: Color = k1["amb"]
	var amb := a0.lerp(a1, frac)
	return {"dir": dir, "col": col, "str": s if dir_light_enabled else 0.0, "amb": amb}


func _process(_delta: float) -> void:
	var pos_rad_h: Array[Vector4] = []
	var col_energy: Array[Vector4] = []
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
			pos_rad_h.append(Vector4(p.x, p.y, float(s["radius"]), float(s["height"])))
			col_energy.append(Vector4(c.r, c.g, c.b, float(s["energy"])))

	var active_count := pos_rad_h.size()
	while pos_rad_h.size() < MAX_LIGHTS:
		pos_rad_h.append(Vector4.ZERO)
		col_energy.append(Vector4.ZERO)

	var dl := _sample_dir_light()
	var ddir: Vector3 = dl["dir"]
	var dcol: Color = dl["col"]
	var dstr: float = float(dl["str"])
	var amb: Color = dl["amb"]
	var any_light_on := lights_enabled and (active_count > 0 or dstr > 0.001)

	for mat in _materials:
		if mat == null:
			continue
		mat.set_shader_parameter("use_qfixed_lights", any_light_on)
		mat.set_shader_parameter("light_exposure", exposure)
		mat.set_shader_parameter("world_ambient_tint", Vector3(amb.r, amb.g, amb.b))
		mat.set_shader_parameter("dir_light_dir", ddir)
		mat.set_shader_parameter("dir_light_col_energy", Vector4(dcol.r, dcol.g, dcol.b, dstr))
		mat.set_shader_parameter("active_light_count", active_count)
		mat.set_shader_parameter("light_pos_rad_h", pos_rad_h)
		mat.set_shader_parameter("light_col_energy", col_energy)
