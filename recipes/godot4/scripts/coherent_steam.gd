extends Node2D
## Coherent, tapering, billowing pixel-art steam / smoke plume (Godot 4.3+).
## Draws one connected multi-tone pixel mass (NOT detached circular dots) with warm under-lit
## base tones near a stove/stall/lamp transitioning to translucent misty curls aloft.
## Deterministic closed-form time function synced to `Wind.wind_time` (seamless loop support!).

@export var plume_height_px := 64.0
@export var base_width_px := 18.0
@export var top_width_px := 34.0
@export var row_step_px := 2             ## Vertical pixel block quantization (2 = crisp chunky steam)
@export var rise_speed_px := 22.0        ## Upward billow velocity
@export var sway_amp_px := 6.0           ## Horizontal billow oscillation amplitude
@export var wind_lean_px := 8.0          ## Base prevailing wind lean at plume top
@export var fps_step := 5.0              ## Harmonized stepped pixel-art cadence
@export var loop_seconds := 6.0          ## Exact seamless loop period when > 0
@export var color_base_warm := Color(0.96, 0.84, 0.62, 0.62)  ## Under-lit warm stove/stall glow
@export var color_mid := Color(0.76, 0.72, 0.68, 0.44)
@export var color_top := Color(0.54, 0.58, 0.64, 0.24)
@export var seed_offset := 1.0
@export var enabled := true

var _time := 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST


func _process(delta: float) -> void:
	if not enabled:
		return
	if has_node("/root/Wind"):
		_time = float(get_node("/root/Wind").wind_time)
	else:
		_time += delta
	queue_redraw()


func _draw() -> void:
	if not enabled:
		return
	var t_q := floorf(_time * fps_step) / fps_step if fps_step > 0.5 else _time
	var phase := (TAU * t_q / loop_seconds) if loop_seconds > 0.1 else (t_q * 1.4)

	var gust := 0.0
	if has_node("/root/Wind"):
		gust = float(get_node("/root/Wind").gust(global_position))
	var lean_total := wind_lean_px * (1.0 + 0.35 * gust)

	var step_y := maxi(1, row_step_px)
	var rows := int(ceilf(plume_height_px / float(step_y)))
	for i in range(rows):
		var u := float(i) / maxf(1.0, float(rows - 1)) # 0 = bottom source, 1 = dissolving top
		var y := -float(i * step_y)

		# Coherent traveling S-curl + puff lobes
		var scroll := u * 4.2 - phase * (2.0 if loop_seconds > 0.1 else 1.0) + seed_offset
		var curl := sin(scroll) * sway_amp_px * (0.25 + 0.75 * u)
		var curl2 := cos(scroll * 1.7 + 0.9) * (sway_amp_px * 0.35) * u
		var cx := roundf(curl + curl2 + lean_total * pow(u, 1.35))

		# Envelope tapers gently at very base and breaks into drifting wisps near top
		var env := sin(clampf(u, 0.0, 1.0) * PI * 0.92 + 0.12)
		var puff := 0.78 + 0.26 * sin(scroll * 2.0 + 0.5)
		var half_w := roundf(0.5 * lerpf(base_width_px, top_width_px, u) * env * puff)
		if half_w < 1.0:
			continue

		# Break uppermost 25% into organic staggered wisps
		var col: Color
		if u < 0.32:
			col = color_base_warm
		elif u < 0.68:
			col = color_mid
		else:
			col = color_top

		var x0 := cx - half_w
		var w := half_w * 2.0
		if u > 0.74:
			var gap := sin(scroll * 3.0 + float(i) * 0.7)
			if gap < -0.25:
				continue
			# Split upper wisp into two soft pixel ribbons
			var lw := maxf(2.0, floorf(w * 0.38))
			draw_rect(Rect2(x0, y - float(step_y), lw, float(step_y)), col, true)
			draw_rect(Rect2(x0 + w - lw, y - float(step_y), lw, float(step_y)), col, true)
		else:
			draw_rect(Rect2(x0, y - float(step_y), w, float(step_y)), col, true)
			# Brighter warm core in lower plume for authentic volumetric stove glow
			if u < 0.45 and w >= 6.0:
				var core_w := maxf(2.0, floorf(w * 0.45))
				var core_col := Color(color_base_warm.r, color_base_warm.g, color_base_warm.b, color_base_warm.a * 0.55)
				draw_rect(Rect2(cx - floorf(core_w * 0.5), y - float(step_y), core_w, float(step_y)), core_col, true)
