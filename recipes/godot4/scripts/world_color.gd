extends Node
## Unified Scene-Agnostic World Color Management System (`WorldColor` autoload).
## Controls ALL three dimensions of pixel-art world color from one place (UI excluded):
##   1. Continuous 5-state mood / time-of-day clock (`world_mood_time` in [0, 5))
##   2. Runtime hot-swappable World Themes (`classic_blue`, `teal_mist`, `rainy_fog`,
##      `winter_frost`, `arcane_dusk`, or custom scene themes) — zero art redrawing!
##   3. Independent per-slot emissive bitmask (`world_emissive_bits`, slots 1..8) —
##      lets two identical daytime windows or neon signs toggle ON/OFF independently!

signal mood_changed(mood_time: float)
signal theme_changed(theme_name: String)
signal emissive_slot_changed(slot_id: int, enabled: bool)

@export var mood_names: PackedStringArray = PackedStringArray(["day", "sunset", "blue_hour", "night", "dawn"])
@export var base_state_index := 1
@export var mood_time := 1.0
@export var auto_cycle := false
@export var seconds_per_state := 8.0
@export var emissive_bits := 255

var _themes: Dictionary = {}        # theme_name: String -> Texture2D
var _theme_order: PackedStringArray = PackedStringArray()
var current_theme := ""
var slot_names: Dictionary = {}     # slot_id: int (1..8) -> label: String
var _materials: Array[ShaderMaterial] = []


func _ready() -> void:
	set_mood_time(float(base_state_index))
	RenderingServer.global_shader_parameter_set("world_emissive_bits", emissive_bits)


func _process(delta: float) -> void:
	if auto_cycle and seconds_per_state > 0.01:
		set_mood_time(fposmod(mood_time + delta / seconds_per_state, 5.0))


func set_mood_time(t: float) -> void:
	mood_time = fposmod(t, 5.0)
	RenderingServer.global_shader_parameter_set("world_mood_time", mood_time)
	mood_changed.emit(mood_time)


func set_mood_by_name(state_name: String) -> void:
	var idx := mood_names.find(state_name)
	if idx >= 0:
		auto_cycle = false
		set_mood_time(float(idx))


func current_mood_label() -> String:
	if mood_names.is_empty():
		return str(mood_time)
	var idx: int = int(floorf(mood_time)) % mood_names.size()
	return mood_names[idx]


# --- Hot-Swappable World Color Themes (Zero Art Redrawing) ---

func register_theme(theme_name: String, lut_tex: Texture2D, make_default: bool = false) -> void:
	if theme_name.is_empty() or lut_tex == null:
		return
	if not _themes.has(theme_name):
		_theme_order.append(theme_name)
	_themes[theme_name] = lut_tex
	if make_default or current_theme.is_empty():
		set_world_theme(theme_name)


func get_theme_names() -> PackedStringArray:
	return _theme_order


func register_material(mat: ShaderMaterial) -> void:
	if mat == null:
		return
	if not _materials.has(mat):
		_materials.append(mat)
	if not current_theme.is_empty() and _themes.has(current_theme):
		mat.set_shader_parameter("lut_tex", _themes[current_theme])


func set_world_theme(theme_name: String) -> void:
	if not _themes.has(theme_name):
		return
	current_theme = theme_name
	var tex: Texture2D = _themes[theme_name]
	var alive: Array[ShaderMaterial] = []
	for mat in _materials:
		if is_instance_valid(mat):
			mat.set_shader_parameter("lut_tex", tex)
			alive.append(mat)
	_materials = alive
	theme_changed.emit(theme_name)


# --- Independent Per-Slot Emissive Control (Slots 1..8) ---

func register_emissive_slot(slot_id: int, label: String, initially_on: bool = true) -> void:
	if slot_id < 1 or slot_id > 8:
		return
	slot_names[slot_id] = label
	set_emissive_slot(slot_id, initially_on)


func set_emissive_slot(slot_id: int, enabled: bool) -> void:
	if slot_id < 1 or slot_id > 8:
		return
	var bit := 1 << (slot_id - 1)
	if enabled:
		emissive_bits = emissive_bits | bit
	else:
		emissive_bits = emissive_bits & (~bit)
	RenderingServer.global_shader_parameter_set("world_emissive_bits", emissive_bits)
	emissive_slot_changed.emit(slot_id, enabled)


func is_emissive_slot_enabled(slot_id: int) -> bool:
	if slot_id < 1 or slot_id > 8:
		return true
	return (emissive_bits & (1 << (slot_id - 1))) != 0
