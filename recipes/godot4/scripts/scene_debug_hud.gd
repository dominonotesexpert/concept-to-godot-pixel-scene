extends CanvasLayer
## Genre-aware Collapsible PlayableDemo Debug HUD (excluded from WorldColor LUT!).
## Dynamically reads mood state names, registered World Themes, and independent Emissive Slots
## directly from the WorldColor autoload so it adapts to ANY scene automatically.
##
## Controls:
##   - Click "Hide (H)" / "HUD (H)" button or press `H` / `F1` to collapse/expand the panel.
##   - Press `F2` to toggle 100% clean screenshot/recording mode (hides even the corner pill).

@export var hud_scale := 0.55
@export var start_collapsed := false

var _panel: PanelContainer
var _body_box: VBoxContainer
var _toggle_btn: Button
var _slider: HSlider
var _status_lbl: Label
var _cycle_chk: CheckBox
var _wind_chk: CheckBox
var _theme_row: HBoxContainer
var _slot_row: HBoxContainer
var _collapsed := false


func _ready() -> void:
	layer = 100
	_panel = PanelContainer.new()
	_panel.position = Vector2(4, 4)
	_panel.scale = Vector2(hud_scale, hud_scale)
	add_child(_panel)

	var vbox := VBoxContainer.new()
	_panel.add_child(vbox)

	# Compact always-accessible header bar with 1-click Hide/Show button
	var header := HBoxContainer.new()
	vbox.add_child(header)

	_toggle_btn = Button.new()
	_toggle_btn.text = "Hide (H)"
	_toggle_btn.focus_mode = Control.FOCUS_NONE
	_toggle_btn.pressed.connect(_toggle_collapsed)
	header.add_child(_toggle_btn)

	_status_lbl = Label.new()
	_status_lbl.text = "Mood: ..."
	header.add_child(_status_lbl)

	_body_box = VBoxContainer.new()
	vbox.add_child(_body_box)

	_slider = HSlider.new()
	_slider.min_value = 0.0
	_slider.max_value = 4.99
	_slider.step = 0.05
	_slider.custom_minimum_size = Vector2(210, 14)
	_slider.value_changed.connect(_on_slider_changed)
	_body_box.add_child(_slider)

	var btn_row := HBoxContainer.new()
	_body_box.add_child(btn_row)
	var names := PackedStringArray(["day", "sunset", "blue_hour", "night", "dawn"])
	if has_node("/root/WorldColor"):
		names = get_node("/root/WorldColor").mood_names
		_slider.value = float(get_node("/root/WorldColor").mood_time)
	for i in range(names.size()):
		var b := Button.new()
		b.text = names[i]
		b.focus_mode = Control.FOCUS_NONE
		var target_t := float(i)
		b.pressed.connect(func(): _jump_mood(target_t))
		btn_row.add_child(b)

	var tog_row := HBoxContainer.new()
	_body_box.add_child(tog_row)
	_cycle_chk = CheckBox.new()
	_cycle_chk.text = "AutoCycle"
	_cycle_chk.focus_mode = Control.FOCUS_NONE
	_cycle_chk.toggled.connect(func(on: bool):
		if has_node("/root/WorldColor"):
			get_node("/root/WorldColor").auto_cycle = on
	)
	tog_row.add_child(_cycle_chk)

	_wind_chk = CheckBox.new()
	_wind_chk.text = "Wind"
	_wind_chk.focus_mode = Control.FOCUS_NONE
	_wind_chk.button_pressed = true
	_wind_chk.toggled.connect(func(on: bool):
		if has_node("/root/Wind"):
			get_node("/root/Wind").enabled = on
	)
	tog_row.add_child(_wind_chk)

	var light_chk := CheckBox.new()
	light_chk.text = "Lights"
	light_chk.focus_mode = Control.FOCUS_NONE
	light_chk.button_pressed = true
	light_chk.toggled.connect(func(on: bool):
		var lm := get_tree().get_first_node_in_group("world_light_manager")
		if lm != null:
			lm.lights_enabled = on
	)
	tog_row.add_child(light_chk)

	var lantern_chk := CheckBox.new()
	lantern_chk.text = "Lantern"
	lantern_chk.focus_mode = Control.FOCUS_NONE
	lantern_chk.button_pressed = true
	lantern_chk.toggled.connect(func(on: bool):
		for n in get_tree().get_nodes_in_group("player_lantern"):
			if n is Node2D:
				(n as Node2D).visible = on
	)
	tog_row.add_child(lantern_chk)

	_theme_row = HBoxContainer.new()
	_body_box.add_child(_theme_row)
	_slot_row = HBoxContainer.new()
	_body_box.add_child(_slot_row)
	call_deferred("_populate_world_color_controls")
	_set_collapsed(start_collapsed)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var kev := event as InputEventKey
		if kev.pressed and not kev.echo:
			if kev.keycode == KEY_H or kev.keycode == KEY_F1:
				if not visible:
					visible = true
					_set_collapsed(false)
				else:
					_toggle_collapsed()
			elif kev.keycode == KEY_F2:
				visible = not visible


func _toggle_collapsed() -> void:
	_set_collapsed(not _collapsed)


func _set_collapsed(c: bool) -> void:
	_collapsed = c
	if _body_box != null:
		_body_box.visible = not c
	if _status_lbl != null:
		_status_lbl.visible = not c
	if _toggle_btn != null:
		_toggle_btn.text = "HUD (H)" if c else "Hide (H)"


func _populate_world_color_controls() -> void:
	if not has_node("/root/WorldColor"):
		return
	var wc := get_node("/root/WorldColor")
	if wc.has_method("get_theme_names"):
		var tnames: PackedStringArray = wc.get_theme_names()
		if tnames.size() > 1:
			var tlbl := Label.new()
			tlbl.text = "Theme:"
			_theme_row.add_child(tlbl)
			for tname: String in tnames:
				var tb := Button.new()
				tb.text = tname
				tb.focus_mode = Control.FOCUS_NONE
				var chosen := tname
				tb.pressed.connect(func(): wc.set_world_theme(chosen))
				_theme_row.add_child(tb)

	if "slot_names" in wc and wc.slot_names is Dictionary and not wc.slot_names.is_empty():
		var slbl := Label.new()
		slbl.text = "Emissive:"
		_slot_row.add_child(slbl)
		var keys: Array = wc.slot_names.keys()
		keys.sort()
		for sid in keys:
			var chk := CheckBox.new()
			chk.text = str(wc.slot_names[sid])
			chk.focus_mode = Control.FOCUS_NONE
			chk.button_pressed = wc.is_emissive_slot_enabled(int(sid))
			var slot_id := int(sid)
			chk.toggled.connect(func(on: bool): wc.set_emissive_slot(slot_id, on))
			_slot_row.add_child(chk)


func _on_slider_changed(v: float) -> void:
	if has_node("/root/WorldColor"):
		get_node("/root/WorldColor").set_mood_time(v)


func _jump_mood(v: float) -> void:
	_slider.value = v
	if has_node("/root/WorldColor"):
		var wc := get_node("/root/WorldColor")
		wc.auto_cycle = false
		_cycle_chk.button_pressed = false
		wc.set_mood_time(v)


func _process(_delta: float) -> void:
	if _collapsed or not visible:
		return
	var mood_lbl := "?"
	var theme_lbl := ""
	if has_node("/root/WorldColor"):
		var wc := get_node("/root/WorldColor")
		mood_lbl = "%s (%.2f)" % [wc.current_mood_label(), float(wc.mood_time)]
		if "current_theme" in wc and not str(wc.current_theme).is_empty():
			theme_lbl = " | %s" % str(wc.current_theme)
	var fps := Engine.get_frames_per_second()
	var dc := int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME))
	_status_lbl.text = "Mood: %s%s | %d FPS | %d DC" % [mood_lbl, theme_lbl, fps, dc]
