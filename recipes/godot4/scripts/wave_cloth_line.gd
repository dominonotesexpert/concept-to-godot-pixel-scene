extends Node2D
## Closed-form integer-pixel wave cloth line (laundry lines, street banners, shop noren curtains, flags).
## Renders a sagging catenary cable with hung cloth panels whose bottom rows ripple coherently
## under the global `Wind` field in whole art pixels with exact seamless loop alignment!

@export var span_end := Vector2(120.0, -8.0) ## End anchor relative to Node2D origin
@export var sag_px := 10.0                   ## Catenary rope sag at midpoint
@export var cable_color := Color(0.08, 0.10, 0.14, 1.0)
@export var wind_amp_px := 3.0               ## Max horizontal ripple amplitude in whole px
@export var fps_step := 5.0                  ## Harmonized stepped pixel cadence
@export var loop_seconds := 6.0              ## Seamless loop duration
@export var items: Array = [
	{"t": 0.18, "w": 12, "h": 16, "kind": "shirt", "color": Color(0.56, 0.62, 0.70), "shade": Color(0.32, 0.38, 0.48)},
	{"t": 0.42, "w": 10, "h": 18, "kind": "cloth", "color": Color(0.68, 0.46, 0.42), "shade": Color(0.42, 0.26, 0.26)},
	{"t": 0.64, "w": 11, "h": 19, "kind": "pants", "color": Color(0.28, 0.36, 0.48), "shade": Color(0.16, 0.22, 0.32)},
	{"t": 0.84, "w": 9,  "h": 13, "kind": "cloth", "color": Color(0.76, 0.74, 0.66), "shade": Color(0.48, 0.46, 0.42)},
]

var _time := 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST


func _process(delta: float) -> void:
	if has_node("/root/Wind"):
		_time = float(get_node("/root/Wind").wind_time)
	else:
		_time += delta
	queue_redraw()


func _cable_point(t: float) -> Vector2:
	var p := span_end * t
	p.y += 4.0 * sag_px * t * (1.0 - t)
	return Vector2(roundf(p.x), roundf(p.y))


func _draw() -> void:
	var t_q := floorf(_time * fps_step) / fps_step if fps_step > 0.5 else _time
	var phase := (TAU * t_q / loop_seconds) if loop_seconds > 0.1 else (t_q * 2.0)
	var gust := 0.0
	if has_node("/root/Wind"):
		gust = float(get_node("/root/Wind").gust(global_position))

	# 1. Draw sagging pixel catenary line
	var segs := maxi(16, int(ceilf(span_end.length())))
	for s in range(segs + 1):
		var pt := _cable_point(float(s) / float(segs))
		draw_rect(Rect2(pt, Vector2(1, 1)), cable_color, true)

	# 2. Draw each pinned waving cloth item row-by-row in integer pixels
	for idx in range(items.size()):
		var it: Dictionary = items[idx]
		var frac := float(it.get("t", 0.5))
		var w := maxi(3, int(it.get("w", 10)))
		var h := maxi(4, int(it.get("h", 14)))
		var kind := str(it.get("kind", "cloth"))
		var col: Color = it.get("color", Color(0.65, 0.68, 0.74))
		var shd: Color = it.get("shade", col.darkened(0.42))
		var top := _cable_point(frac)
		var item_phase := phase * 2.0 - frac * 3.2 - float(idx) * 0.55

		for row in range(h):
			var v := float(row) / maxf(1.0, float(h - 1)) # 0=pinned top, 1=free flapping hem
			var billow := sin(item_phase - v * 2.8) * (0.65 + 0.35 * gust)
			var lean := (0.45 + 0.55 * gust) * wind_amp_px * (v * v)
			var dx := roundf((lean + billow * wind_amp_px * v) * (1.0 if absf(_time) > 0.0001 else 0.0))
			var y := top.y + 1.0 + float(row)
			var x0 := top.x - floorf(float(w) * 0.5) + dx

			# Dynamic fold shading (wave crest bright, trough shaded)
			var fold := sin(item_phase - v * 3.6 + 0.7)
			var rcol := col if fold > -0.15 else shd

			if kind == "pants" and row > int(float(h) * 0.42):
				var leg_w := maxi(2, int(floorf(float(w) * 0.38)))
				draw_rect(Rect2(x0, y, float(leg_w), 1), rcol, true)
				draw_rect(Rect2(x0 + float(w - leg_w), y, float(leg_w), 1), shd, true)
			elif kind == "shirt" and row < int(float(h) * 0.32):
				# Sleeves extend 2px on each side near shoulders
				draw_rect(Rect2(x0 - 2.0, y, float(w + 4), 1), rcol, true)
			else:
				draw_rect(Rect2(x0, y, float(w), 1), rcol, true)
				# Keep subtle shaded trailing edge for pixel readability
				if w >= 5:
					draw_rect(Rect2(x0 + float(w - 2), y, 2, 1), shd, true)
