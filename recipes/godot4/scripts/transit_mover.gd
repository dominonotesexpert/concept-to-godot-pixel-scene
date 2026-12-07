extends Node2D
## Deterministic Periodic Cinematic Transit Mover (Godot 4.3+).
## Moves an elevated night train/tram, drifting river boat, or sweeping sky airship cleanly
## across a horizontal/sloped path in whole pixels with exact loop-period alignment (`t=0 == t=T`).
## Optionally registers a moving WorldLightManager headlight AND bobbing oscillation!

@export var start_pos := Vector2(680.0, 44.0)
@export var end_pos := Vector2(-220.0, 44.0)
@export var loop_seconds := 10.0         ## Full cycle duration (including offscreen dwell)
@export var active_fraction := 0.72      ## Fraction of loop spent traversing start -> end (rest = calm pause)
@export var phase_offset := 0.0          ## Initial normalized phase in [0, 1)
@export var bob_amp_px := 0.0            ## Vertical bobbing (e.g. 1..2 px for river boats, 0 for trains)
@export var bob_cycles := 4.0
@export var fps_step := 12.0             ## Integer motion cadence (0 = smooth integer-rounded every frame)
@export var emit_headlight := true
@export var headlight_offset := Vector2(-8.0, 14.0)
@export var headlight_color := Color(1.0, 0.88, 0.62)
@export var headlight_radius_px := 110.0
@export var headlight_energy := 1.45
@export var headlight_id := ""

var _light_anchor: Node2D
var _registered_id := ""
var _time := 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_light_anchor = get_node_or_null("HeadlightAnchor") as Node2D
	if _light_anchor == null:
		_light_anchor = Node2D.new()
		_light_anchor.name = "HeadlightAnchor"
		add_child(_light_anchor)
	_light_anchor.position = headlight_offset
	if emit_headlight:
		call_deferred("_register_headlight")
	_apply_pose(0.0)


func _register_headlight() -> void:
	var mgr := get_tree().get_first_node_in_group("world_light_manager")
	if mgr == null or not mgr.has_method("register_light"):
		return
	_registered_id = headlight_id if not headlight_id.is_empty() else ("transit_%s_%d" % [name, get_instance_id()])
	mgr.register_light(
		_registered_id,
		_light_anchor,
		headlight_color,
		headlight_radius_px,
		20.0,
		headlight_energy,
		true,
		true,   # Soft broad headlight spill
		0.75,
		0.35,
		false,
		"steady",
		0.0
	)


func _exit_tree() -> void:
	if not _registered_id.is_empty():
		var mgr := get_tree().get_first_node_in_group("world_light_manager")
		if mgr != null and mgr.has_method("unregister_light"):
			mgr.unregister_light(_registered_id)


func _apply_pose(t: float) -> void:
	var t_q := floorf(t * fps_step) / fps_step if fps_step > 0.5 else t
	var u := fposmod(t_q / maxf(0.5, loop_seconds) + phase_offset, 1.0)
	var active := u <= active_fraction
	visible = active
	if active:
		var frac := clampf(u / maxf(0.01, active_fraction), 0.0, 1.0)
		var p := start_pos.lerp(end_pos, frac)
		if bob_amp_px > 0.01:
			p.y += sin(u * TAU * bob_cycles) * bob_amp_px
		position = Vector2(roundf(p.x), roundf(p.y))
	else:
		position = Vector2(roundf(start_pos.x), roundf(start_pos.y))


func _process(delta: float) -> void:
	if has_node("/root/Wind"):
		_time = float(get_node("/root/Wind").wind_time)
	else:
		_time += delta
	_apply_pose(_time)
