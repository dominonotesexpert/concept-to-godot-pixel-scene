extends Node2D
## Integer-snapped discrete pixel particle emitter (zero radial feathering).
## Presets: chimney_smoke, steam_vent, pixel_rain, sparks, fireflies, falling_leaves, snow.

@export_enum("chimney_smoke", "steam_vent", "pixel_rain", "sparks", "fireflies", "falling_leaves", "snow")
var kind := "chimney_smoke"
@export var rate_hz := 2.5
@export var max_particles := 64
@export var bounds_rect := Rect2(0, 0, 480, 270) # Used for rain / snow / fireflies
@export var couple_wind := true
@export var color_a := Color(0.88, 0.86, 0.82, 1.0)
@export var color_b := Color(0.62, 0.60, 0.58, 1.0)
@export var enabled := true

var _rng := RandomNumberGenerator.new()
var _particles: Array[Dictionary] = []
var _accum := 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_rng.seed = hash(name) ^ 0x51A7


func _process(delta: float) -> void:
	if not enabled:
		return
	var wind_x := 0.0
	if couple_wind and has_node("/root/Wind"):
		wind_x = 12.0 * (0.35 + get_node("/root/Wind").gust(global_position))

	_accum += delta * rate_hz
	while _accum >= 1.0 and _particles.size() < max_particles:
		_accum -= 1.0
		_spawn()

	var alive: Array[Dictionary] = []
	for p in _particles:
		p["age"] += delta
		if p["age"] >= p["life"]:
			continue
		var vel: Vector2 = p["vel"]
		if kind == "chimney_smoke" or kind == "steam_vent":
			vel.x = lerpf(vel.x, wind_x + 4.0, delta * 1.2)
		elif kind == "fireflies":
			vel = Vector2(sin(p["age"] * 2.1 + p["phase"]) * 8.0, cos(p["age"] * 1.7 + p["phase"]) * 6.0)
		elif kind == "falling_leaves" or kind == "snow":
			vel.x = wind_x * 0.6 + sin(p["age"] * 3.0 + p["phase"]) * 7.0
		p["vel"] = vel
		p["pos"] += vel * delta
		alive.append(p)
	_particles = alive
	queue_redraw()


func _spawn() -> void:
	var pos := Vector2.ZERO
	var vel := Vector2.ZERO
	var life := 2.5
	var sz := 2
	match kind:
		"chimney_smoke", "steam_vent":
			pos = Vector2(_rng.randf_range(-2.0, 2.0), 0.0)
			vel = Vector2(_rng.randf_range(2.0, 6.0), _rng.randf_range(-14.0, -9.0))
			life = _rng.randf_range(2.2, 3.6)
			sz = 2 if kind == "chimney_smoke" else 1
		"pixel_rain":
			pos = Vector2(_rng.randf_range(bounds_rect.position.x, bounds_rect.end.x), bounds_rect.position.y - 4.0)
			vel = Vector2(-28.0, 175.0)
			life = (bounds_rect.size.y + 12.0) / 175.0
			sz = 1
		"sparks":
			pos = Vector2.ZERO
			vel = Vector2(_rng.randf_range(-24.0, 24.0), _rng.randf_range(-38.0, -14.0))
			life = _rng.randf_range(0.35, 0.75)
			sz = 1
		"fireflies":
			pos = Vector2(
				_rng.randf_range(bounds_rect.position.x, bounds_rect.end.x),
				_rng.randf_range(bounds_rect.position.y, bounds_rect.end.y)
			)
			life = _rng.randf_range(3.0, 6.0)
			sz = 1
		"falling_leaves", "snow":
			pos = Vector2(_rng.randf_range(bounds_rect.position.x, bounds_rect.end.x), bounds_rect.position.y)
			vel = Vector2(0.0, _rng.randf_range(12.0, 24.0))
			life = _rng.randf_range(4.0, 7.0)
			sz = 2 if kind == "falling_leaves" else 1
	_particles.append({"pos": pos, "vel": vel, "age": 0.0, "life": life, "sz": sz, "phase": _rng.randf_range(0.0, TAU)})


func _draw() -> void:
	for p in _particles:
		var t: float = p["age"] / maxf(0.01, p["life"])
		var ipos := Vector2(round(p["pos"].x), round(p["pos"].y))
		var col := color_a if t < 0.55 else color_b
		var sz: int = p["sz"]
		if kind == "chimney_smoke" and t > 0.35:
			sz = 3 if t < 0.75 else 2
		if kind == "pixel_rain":
			draw_line(ipos, ipos + Vector2(-1, 4), col, 1.0)
		else:
			draw_rect(Rect2(ipos, Vector2(sz, sz)), col, true)
