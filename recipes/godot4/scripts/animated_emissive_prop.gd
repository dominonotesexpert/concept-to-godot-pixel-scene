extends Node2D
## Animated Emissive Prop Controller (neon flicker, hologram, scrolling billboard, looping traffic/drones).
## Synchronizes on/off & flicker state with WorldLightManager so sign sprite, wall Q_fixed light,
## AND live wet-puddle reflections update in the exact same frame!

@export_enum("neon_flicker", "hologram_scanline", "scrolling_billboard", "looping_path_actor")
var anim_kind := "neon_flicker"
@export var light_id := ""
@export var base_light_energy := 1.6
@export var sign_enabled := true
@export var flicker_seed := 7
@export var path_start := Vector2(-32, 42)
@export var path_end := Vector2(512, 42)
@export var path_speed_px_s := 42.0
@export var sprite_node: Sprite2D

var _t := 0.0
var _path_prog := 0.0


func set_sign_enabled(on: bool) -> void:
	sign_enabled = on
	_apply_power(1.0 if on else 0.0)


func _process(delta: float) -> void:
	_t += delta
	if anim_kind == "looping_path_actor":
		var dist := maxf(1.0, path_start.distance_to(path_end))
		_path_prog = fposmod(_path_prog + (path_speed_px_s * delta) / dist, 1.0)
		var p := path_start.lerp(path_end, _path_prog)
		position = Vector2(round(p.x), round(p.y))
		return

	if not sign_enabled:
		_apply_power(0.0)
		return

	var power := 1.0
	if anim_kind == "neon_flicker":
		var t12: float = floorf(_t * 12.0)
		var h := fposmod(sin(t12 * 12.9898 + float(flicker_seed) * 78.233) * 43758.5453, 1.0)
		if h > 0.94:
			power = 0.25
		elif h > 0.90:
			power = 0.72
	_apply_power(power)


func _apply_power(power: float) -> void:
	if sprite_node != null and sprite_node.material is ShaderMaterial:
		var mat: ShaderMaterial = sprite_node.material
		mat.set_shader_parameter("emissive_power", power)
	if not light_id.is_empty():
		var lm := get_tree().get_first_node_in_group("world_light_manager")
		if lm != null and lm.has_method("set_light_active"):
			lm.set_light_active(light_id, sign_enabled and power > 0.05, base_light_energy * power)
