extends Node2D
## Cinematic Dual-Depth Weather & Light-Bound Atmospheric Motes (Godot 4.3+).
## Supports:
##   - `rain`: Two-depth layered pixel rain streaks (far misty + near crisp) with integer ground
##     splash ticks along configured splash surfaces (curbs, roofs, awnings, puddles)!
##   - `snow`: Two-depth drifting pixel snowflakes coupled to global `Wind`.
##   - `shaft_motes`: Floating sunlit dust motes STRICTLY masked inside declared light-shaft rects
##     or around lamp circles (zero stray motes floating in unlit darkness!).
##   - `fireflies`: Calm evening glowing insects bobbing over meadows/water.
## Pure closed-form function of `Wind.wind_time` so `t=0` and `t=loop_seconds` match pixel-for-pixel!

@export_enum("rain", "snow", "shaft_motes", "fireflies")
var weather_kind := "rain"
@export var area_rect := Rect2(0, 0, 640, 360)
@export var density := 90                 ## Total active marks (e.g. 80..140 for rain, 24..48 for motes)
@export var loop_seconds := 6.0           ## Seamless loop period
@export var fps_step := 12.0              ## 10..15 FPS for crisp rain streaks; 5..6 FPS for snow/motes
@export var wind_slant_px := -18.0        ## Horizontal rain/snow slant over fall height
@export var color_near := Color(0.68, 0.80, 0.88, 0.62)
@export var color_far := Color(0.42, 0.56, 0.66, 0.34)
@export var splash_color := Color(0.76, 0.88, 0.94, 0.72)
## Optional Rect2 boxes where rain streaks trigger crisp 2-frame pixel splashes!
@export var splash_lines: Array = []
## For `shaft_motes`: list of Rect2 (light shafts) or Vector3(cx, cy, radius) lamp zones
@export var mote_rects: Array = []
@export var mote_circles: Array = []
@export var seed_value := 404
@export var enabled := true

var _seeds: Array[Dictionary] = []
var _time := 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_rebuild_seeds()


func _rebuild_seeds() -> void:
	_seeds.clear()
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	for i in range(maxi(1, density)):
		var is_near := (i % 3 == 0)
		_seeds.append({
			"u": rng.randf(),
			"v": rng.randf(),
			"phase": rng.randf(),
			"speed_mult": 2.0 if is_near else 1.0, # Integer cycles per loop for byte-exact seam!
			"near": is_near,
			"len": rng.randi_range(6, 11) if is_near else rng.randi_range(3, 6),
			"wobble": rng.randf_range(0.0, TAU),
		})


func _process(delta: float) -> void:
	if not enabled:
		return
	if has_node("/root/Wind"):
		_time = float(get_node("/root/Wind").wind_time)
	else:
		_time += delta
	queue_redraw()


func _in_mote_zone(p: Vector2) -> bool:
	if mote_rects.is_empty() and mote_circles.is_empty():
		return true
	for r in mote_rects:
		if r.has_point(p):
			return true
	for c in mote_circles:
		if p.distance_to(Vector2(c.x, c.y)) <= c.z:
			return true
	return false


func _draw() -> void:
	if not enabled:
		return
	if _seeds.size() != maxi(1, density):
		_rebuild_seeds()

	var t_q := floorf(_time * fps_step) / fps_step if fps_step > 0.5 else _time
	var loop_u := fposmod(t_q / maxf(0.5, loop_seconds), 1.0)
	var w := area_rect.size.x
	var h := area_rect.size.y
	var x0 := area_rect.position.x
	var y0 := area_rect.position.y

	match weather_kind:
		"rain":
			for s in _seeds:
				var is_near: bool = s["near"]
				var cycles := 4.0 if is_near else 3.0 # Whole cycles per loop!
				var prog := fposmod(float(s["phase"]) + loop_u * cycles, 1.0)
				var sx := x0 + fposmod(float(s["u"]) * w + wind_slant_px * prog, w)
				var sy := y0 + prog * h
				var ip := Vector2(roundf(sx), roundf(sy))
				var rlen: int = int(s["len"])
				var slant_dx := roundf(wind_slant_px / maxf(1.0, h) * float(rlen))
				var col := color_near if is_near else color_far
				# Draw crisp integer pixel rain streak
				for k in range(rlen):
					var f := float(k) / float(maxi(1, rlen))
					draw_rect(Rect2(roundf(ip.x + slant_dx * f), ip.y + float(k), 1, 1), col, true)

			# Crisp 2-frame ground/awning raindrop splashes on configured splash_lines
			for sl_i in range(splash_lines.size()):
				var rect: Rect2 = splash_lines[sl_i]
				var sp_count := maxi(3, int(rect.size.x / 22.0))
				for k in range(sp_count):
					var hsh := fposmod(sin(float(k * 73 + sl_i * 19 + seed_value)) * 43758.5453, 1.0)
					var life := fposmod(loop_u * 6.0 + hsh, 1.0)
					if life < 0.14:
						var px := roundf(rect.position.x + fposmod(hsh * 13.7 + float(k) / float(sp_count), 1.0) * rect.size.x)
						var py := roundf(rect.position.y + fposmod(hsh * 5.3, 1.0) * maxf(1.0, rect.size.y))
						if life < 0.07:
							draw_rect(Rect2(px, py, 2, 1), splash_color, true)
						else:
							draw_rect(Rect2(px - 1, py - 1, 1, 1), splash_color, true)
							draw_rect(Rect2(px + 2, py - 1, 1, 1), splash_color, true)

		"snow":
			for s in _seeds:
				var is_near: bool = s["near"]
				var cycles := 2.0 if is_near else 1.0
				var prog := fposmod(float(s["phase"]) + loop_u * cycles, 1.0)
				var sway := sin(loop_u * TAU * 2.0 + float(s["wobble"])) * (6.0 if is_near else 3.0)
				var sx := x0 + fposmod(float(s["u"]) * w + wind_slant_px * prog + sway, w)
				var sy := y0 + prog * h
				var sz := 2.0 if is_near else 1.0
				draw_rect(Rect2(roundf(sx), roundf(sy), sz, sz), color_near if is_near else color_far, true)

		"shaft_motes", "fireflies":
			for s in _seeds:
				var is_near: bool = s["near"]
				var ang := loop_u * TAU + float(s["wobble"])
				var sx := x0 + float(s["u"]) * w + sin(ang) * (7.0 if weather_kind == "fireflies" else 4.0)
				var sy := y0 + float(s["v"]) * h + cos(ang * 2.0) * (5.0 if weather_kind == "fireflies" else 3.0)
				var p := Vector2(roundf(sx), roundf(sy))
				if weather_kind == "shaft_motes" and not _in_mote_zone(p):
					continue
				var pulse := 0.5 + 0.5 * sin(loop_u * TAU * 2.0 + float(s["phase"]) * TAU)
				if pulse < 0.25:
					continue
				var col := color_near if (is_near and pulse > 0.65) else color_far
				var sz := 2.0 if (weather_kind == "fireflies" and pulse > 0.8) else 1.0
				draw_rect(Rect2(p, Vector2(sz, sz)), col, true)
