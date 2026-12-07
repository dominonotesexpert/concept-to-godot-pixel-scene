extends Node2D
## Second-order damped hanging prop pendulum (lanterns, tavern signs, birdcages, banners).
## Reads the shared global `Wind` field so all hanging props sway in coherent weather waves,
## optionally draws a pixel cord/lantern body OR swings a child Sprite2D, AND registers a
## synchronized WorldLightManager light at the bob's live integer position!

@export var cord_length_px := 16.0
@export var spring_freq_hz := 0.85        ## Lower for heavier signs, higher for paper lanterns
@export var damping_ratio := 0.22         ## 0.15..0.35 = realistic gentle follow-through
@export var wind_gain_deg := 14.0         ## Peak sway degrees under unit gust
@export var max_angle_deg := 28.0
@export var fps_step := 5.0               ## Stepped pixel cadence (0 = continuous)
@export var draw_builtin_lantern := true  ## Set false if attaching a custom child Sprite2D at `BobAnchor`
@export var lantern_size_px := Vector2(8, 12)
@export var cord_color := Color(0.10, 0.12, 0.16, 1.0)
@export var lantern_rim_color := Color(0.24, 0.12, 0.08, 1.0)
@export var lantern_body_color := Color(0.96, 0.62, 0.24, 1.0)
@export var lantern_core_color := Color(1.00, 0.90, 0.62, 1.0)

@export_group("Synchronized Dynamic Light")
@export var emit_world_light := true
@export var light_id := ""
@export var light_color := Color(1.0, 0.72, 0.34)
@export var light_radius_px := 72.0
@export var light_energy := 1.45
@export var light_soft := false
@export var light_cast_shadow := false
@export var light_flicker_kind := "lantern"
@export var light_flicker_amp := 0.08

var _angle_rad := 0.0
var _ang_vel := 0.0
var _bob_anchor: Node2D
var _phase := 0.0
var _registered_light_id := ""


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_phase = float(abs(hash(name + str(global_position))) % 1000) * 0.00628318
	_bob_anchor = get_node_or_null("BobAnchor") as Node2D
	if _bob_anchor == null:
		_bob_anchor = Node2D.new()
		_bob_anchor.name = "BobAnchor"
		add_child(_bob_anchor)
	_bob_anchor.position = Vector2(0.0, roundf(cord_length_px))
	if emit_world_light:
		call_deferred("_register_attached_light")


func _register_attached_light() -> void:
	var mgr := get_tree().get_first_node_in_group("world_light_manager")
	if mgr == null or not mgr.has_method("register_light"):
		return
	_registered_light_id = light_id if not light_id.is_empty() else ("hang_%s_%d" % [name, get_instance_id()])
	mgr.register_light(
		_registered_light_id,
		_bob_anchor,
		light_color,
		light_radius_px,
		24.0,
		light_energy,
		true,
		light_soft,
		1.0,
		0.55,
		light_cast_shadow,
		light_flicker_kind,
		light_flicker_amp
	)


func _exit_tree() -> void:
	if not _registered_light_id.is_empty():
		var mgr := get_tree().get_first_node_in_group("world_light_manager")
		if mgr != null and mgr.has_method("unregister_light"):
			mgr.unregister_light(_registered_light_id)


func push(impulse_rad_s: float) -> void:
	_ang_vel += impulse_rad_s


func _process(delta: float) -> void:
	var dt := minf(delta, 0.05)
	var wind_t := 0.0
	var gust := 0.0
	var frozen := false
	if has_node("/root/Wind"):
		var w = get_node("/root/Wind")
		wind_t = float(w.wind_time)
		frozen = not bool(w.enabled)
		gust = float(w.gust(global_position))

	if frozen:
		# Deterministic closed-form angle when wind_time is frozen for exact QA / loop captures!
		if absf(wind_t) <= 0.0001:
			_angle_rad = 0.0
		else:
			var tq := floorf(wind_t * fps_step) / fps_step if fps_step > 0.5 else wind_t
			var target_deg := clampf(
				wind_gain_deg * (0.35 + 0.65 * sin(tq * TAU * 0.5 + _phase)),
				-max_angle_deg,
				max_angle_deg
			)
			_angle_rad = deg_to_rad(target_deg)
	else:
		var target_deg := clampf(
			wind_gain_deg * (0.28 + 0.72 * gust + 0.22 * sin(wind_t * 2.1 + _phase)),
			-max_angle_deg,
			max_angle_deg
		)
		var target_rad := deg_to_rad(target_deg)
		var omega := TAU * maxf(0.15, spring_freq_hz)
		var acc := omega * omega * (target_rad - _angle_rad) - 2.0 * damping_ratio * omega * _ang_vel
		_ang_vel += acc * dt
		_angle_rad = clampf(_angle_rad + _ang_vel * dt, -deg_to_rad(max_angle_deg), deg_to_rad(max_angle_deg))

	var disp_angle := _angle_rad
	if fps_step > 0.5 and not frozen:
		# Snap visible sway to subtle discrete angle steps for clean pixel movement
		disp_angle = roundf(_angle_rad / 0.04) * 0.04

	var bx := roundf(sin(disp_angle) * cord_length_px)
	var by := roundf(cos(disp_angle) * cord_length_px)
	_bob_anchor.position = Vector2(bx, by)
	queue_redraw()


func _draw() -> void:
	var tip := _bob_anchor.position
	# Integer-stepped pixel cord from pivot (0,0) to bob top
	var steps := maxi(2, int(roundf(cord_length_px)))
	for i in range(steps):
		var f := float(i) / float(steps)
		var p := Vector2(roundf(tip.x * f), roundf(tip.y * f))
		draw_rect(Rect2(p, Vector2(1, 1)), cord_color, true)

	if draw_builtin_lantern:
		var w := int(roundf(lantern_size_px.x))
		var h := int(roundf(lantern_size_px.y))
		var x0 := tip.x - floorf(float(w) * 0.5)
		var y0 := tip.y
		# Top & bottom caps
		draw_rect(Rect2(x0 + 1, y0, float(maxi(2, w - 2)), 1), lantern_rim_color, true)
		draw_rect(Rect2(x0 + 1, y0 + float(h - 1), float(maxi(2, w - 2)), 1), lantern_rim_color, true)
		# Lantern body + warm luminous core + horizontal paper ribs
		draw_rect(Rect2(x0, y0 + 1, float(w), float(maxi(2, h - 2))), lantern_body_color, true)
		if w >= 4 and h >= 6:
			draw_rect(Rect2(x0 + 1, y0 + 2, float(w - 2), float(h - 4)), lantern_core_color, true)
			# Subtle horizontal paper lantern ribs
			var rib_y := y0 + 3
			while rib_y < y0 + float(h - 2):
				draw_rect(Rect2(x0, rib_y, float(w), 1), Color(lantern_rim_color.r, lantern_rim_color.g, lantern_rim_color.b, 0.35), true)
				rib_y += 3
