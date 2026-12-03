extends Node
## Global wind field autoload (`Wind`).
## Drives shader global `wind_time` and provides exact 6-gust traveling wave queries
## for per-tree damped springs and integer-snapped pixel particles.

const LOOP := 20.0
const WAVE_PERIOD := 1.54
const WAVE_LENGTH := 69.0

# [enter_time_s, speed_px_s, center_y, half_height (0=whole map), length_px, strength]
var gusts := [
	[18.6, 65.0, 0.0, 0.0, 44.0, 1.25],
	[19.8, 65.0, 0.0, 0.0, 26.0, 0.50],
	[1.5, 60.0, 95.0, 45.0, 30.0, 0.60],
	[6.0, 55.0, 150.0, 60.0, 34.0, 0.75],
	[7.3, 55.0, 145.0, 65.0, 30.0, 0.90],
	[8.5, 50.0, 50.0, 55.0, 30.0, 0.55],
]

@export var enabled := true
@export var strength_scale := 1.0
var wind_time := 0.0


func _process(delta: float) -> void:
	if enabled:
		wind_time += delta
	RenderingServer.global_shader_parameter_set("wind_time", wind_time)


func set_frozen_time(t: float) -> void:
	enabled = false
	wind_time = t
	RenderingServer.global_shader_parameter_set("wind_time", wind_time)


func along(p: Vector2) -> float:
	return p.x + 0.25 * p.y


func _field(p: Vector2, spread: float) -> float:
	var total := 0.0
	for g in gusts:
		var path: float = g[1] * LOOP
		var d := fposmod(along(p) - g[1] * (wind_time - g[0]) + path * 0.5, path) - path * 0.5
		var a: float = g[5] * exp(-pow(d / (g[4] * spread), 2.0))
		if g[3] > 0.0:
			var sy: float = g[3] * (1.6 if spread > 1.0 else 1.0)
			a *= exp(-pow((p.y - g[2]) / sy, 2.0))
		total += a
	return total * strength_scale


func gust(p: Vector2) -> float:
	return _field(p, 1.0) if enabled else 0.0


func breeze(p: Vector2) -> float:
	return minf(1.6 * _field(p, 2.2), 1.0) if enabled else 0.0
