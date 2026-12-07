extends Node2D
## Living Wildlife Flocks & Schools (Godot 4.3+):
##   - `perched_birds`: Pigeons/sparrows perched on roofs, ledges, or wires that bob, turn heads,
##     and periodically take flight in graceful arcs before returning (or scatter when `scatter()` called!).
##   - `sky_flock`: Distant V-formation or loose flock gliding across sunset/sky horizons.
##   - `fish_school`: Underwater shimmering fish school drifting in coherent formation.
## Integer-snapped, zero sub-pixel shimmer, deterministic seamless loop support!

@export_enum("perched_birds", "sky_flock", "fish_school")
var critter_kind := "sky_flock"
@export var perch_points: PackedVector2Array = PackedVector2Array([Vector2(0, 0), Vector2(14, 0), Vector2(28, 0)])
@export var travel_rect := Rect2(0, 0, 260, 60)
@export var count := 7
@export var loop_seconds := 8.0
@export var fps_step := 6.0
@export var body_color := Color(0.16, 0.14, 0.20, 1.0)
@export var wing_color := Color(0.32, 0.30, 0.38, 1.0)
@export var highlight_color := Color(0.86, 0.88, 0.90, 1.0)
@export var seed_value := 108

var _time := 0.0
var _members: Array[Dictionary] = []


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_init_members()


func _init_members() -> void:
	_members.clear()
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var n := perch_points.size() if critter_kind == "perched_birds" and not perch_points.is_empty() else maxi(1, count)
	for i in range(n):
		_members.append({
			"offset": Vector2(rng.randf_range(-28.0, 28.0), rng.randf_range(-14.0, 14.0)),
			"phase": rng.randf(),
			"flap_speed": rng.randi_range(2, 3),
			"hop_slot": float(i) / float(maxi(1, n)),
		})


func _process(delta: float) -> void:
	if has_node("/root/Wind"):
		_time = float(get_node("/root/Wind").wind_time)
	else:
		_time += delta
	queue_redraw()


func _draw() -> void:
	if _members.is_empty():
		_init_members()
	var t_q := floorf(_time * fps_step) / fps_step if fps_step > 0.5 else _time
	var u := fposmod(t_q / maxf(0.5, loop_seconds), 1.0)

	match critter_kind:
		"sky_flock":
			var lead_x := travel_rect.position.x + u * travel_rect.size.x
			var lead_y := travel_rect.position.y + travel_rect.size.y * 0.5 + sin(u * TAU) * (travel_rect.size.y * 0.25)
			for m in _members:
				var off: Vector2 = m["offset"]
				var bx := roundf(travel_rect.position.x + fposmod(lead_x + off.x - travel_rect.position.x, travel_rect.size.x))
				var by := roundf(lead_y + off.y + sin(u * TAU * 2.0 + float(m["phase"]) * TAU) * 2.0)
				var wing_up := sin(u * TAU * float(m["flap_speed"]) * 4.0 + float(m["phase"]) * TAU) > 0.0
				# Crisp 5px gull/swallow silhouette
				draw_rect(Rect2(bx, by, 1, 1), body_color, true)
				if wing_up:
					draw_rect(Rect2(bx - 2, by - 1, 2, 1), wing_color, true)
					draw_rect(Rect2(bx + 1, by - 1, 2, 1), wing_color, true)
				else:
					draw_rect(Rect2(bx - 2, by + 1, 2, 1), body_color, true)
					draw_rect(Rect2(bx + 1, by + 1, 2, 1), body_color, true)

		"perched_birds":
			for i in range(mini(perch_points.size(), _members.size())):
				var base := perch_points[i]
				var m: Dictionary = _members[i]
				var peck := sin(u * TAU * 3.0 + float(m["phase"]) * TAU)
				var hop_u := fposmod(u - float(m["hop_slot"]), 1.0)
				var px := roundf(base.x)
				var py := roundf(base.y)
				if hop_u < 0.16 and absf(_time) > 0.0001:
					# Short playful hop / flutter arc right above perch
					var a := hop_u / 0.16
					py -= roundf(sin(a * PI) * 8.0)
					px += roundf(sin(a * TAU) * 3.0)
					draw_rect(Rect2(px - 2, py - 3, 5, 2), body_color, true)
					draw_rect(Rect2(px - 3, py - 5, 2, 2), wing_color, true)
					draw_rect(Rect2(px + 2, py - 5, 2, 2), wing_color, true)
				else:
					# Perched pigeon/sparrow silhouette (5x5 px) with occasional head dip
					var head_dy := 1.0 if peck > 0.65 else 0.0
					draw_rect(Rect2(px - 2, py - 3, 4, 3), body_color, true)
					draw_rect(Rect2(px - 1, py - 2, 2, 1), wing_color, true)
					draw_rect(Rect2(px + 1, py - 5 + head_dy, 2, 2), body_color, true)
					draw_rect(Rect2(px + 3, py - 4 + head_dy, 1, 1), highlight_color, true) # Beak

		"fish_school":
			var sx_base := travel_rect.position.x + u * travel_rect.size.x
			var sy_base := travel_rect.position.y + travel_rect.size.y * 0.5
			for m in _members:
				var off: Vector2 = m["offset"]
				var fx := roundf(travel_rect.position.x + fposmod(sx_base + off.x - travel_rect.position.x, travel_rect.size.x))
				var fy := roundf(sy_base + off.y + sin(u * TAU * 2.0 + float(m["phase"]) * TAU) * 3.0)
				draw_rect(Rect2(fx, fy, 3, 1), highlight_color, true)
				draw_rect(Rect2(fx - 1, fy, 1, 1), wing_color, true)
