extends SceneTree
## Tier-2B Real-GPU Automated Capture Runner (`--rendering-method <forward_plus|mobile|gl_compatibility>`).
## Runs on a real display/GPU driver, waits for `RenderingServer.frame_post_draw`, and saves
## anti-false-pass QA screenshots:
##   1. qa_gpu_rest_base.png   : Fixed camera, base_state_index, wind_time=0 (compare against approved_master.png!)
##   2. qa_gpu_alt_night.png   : Alternate mood state (e.g. night with lit windows / neon)
##   3. qa_gpu_moved_objs.png  : Original hero tree & house MOVED (exposes clean wall/ground + verifies zero pinholes!)
##   4. qa_gpu_panned.png      : Panned camera (verifies Parallax2D separation + unique sun/moon non-duplication!)

var _out_dir := "res://qa_gpu_captures"


func _initialize() -> void:
	call_deferred("_run_suite")


func _capture(filename: String) -> void:
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var img := root.get_viewport().get_texture().get_image()
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(_out_dir))
	img.save_png(ProjectSettings.globalize_path(_out_dir.path_join(filename)))


func _active_rendering_method() -> String:
	var cli := OS.get_cmdline_args()
	for i in range(cli.size() - 1):
		if cli[i] == "--rendering-method":
			return cli[i + 1]
	return str(ProjectSettings.get_setting("rendering/renderer/rendering_method", "unknown"))


func _run_suite() -> void:
	var method := _active_rendering_method()
	var adapter := RenderingServer.get_video_adapter_name()
	_out_dir = "res://qa_gpu_captures/%s" % method
	print("QA_GPU_INFO rendering_method=%s adapter=%s" % [method, adapter])

	var env_path: String = str(ProjectSettings.get_setting("application/run/main_scene", ""))
	if env_path.is_empty() or not ResourceLoader.exists(env_path):
		push_error("Main scene missing: %s" % env_path)
		quit(2)
		return

	var inst: Node = load(env_path).instantiate()
	root.add_child(inst)
	var hud := inst.get_node_or_null("SceneDebugHUD")
	if hud is CanvasLayer:
		hud.visible = false

	# 1. Rest-frame base mood capture (wind_time=0)
	if root.has_node("/root/Wind"):
		root.get_node("/root/Wind").set_frozen_time(0.0)
	if root.has_node("/root/WorldColor"):
		var wc = root.get_node("/root/WorldColor")
		wc.set_mood_time(float(wc.base_state_index))
	await _capture("qa_gpu_rest_base.png")

	# 1b. Active-wind multi-frame motion sequence (for qa_round.py real GPU motion_cover & 3-domain proof!)
	var motion_times: Array[float] = [0.0, 0.6, 1.2, 1.8, 2.4, 3.0]
	for mi in range(motion_times.size()):
		if root.has_node("/root/Wind"):
			root.get_node("/root/Wind").set_frozen_time(motion_times[mi])
		for _f in range(3):
			await process_frame
		await _capture("qa_motion_%02d.png" % mi)

	# Compatibility alias for v3.2 qa_gpu_wind_active.png
	if root.has_node("/root/Wind"):
		var w = root.get_node("/root/Wind")
		w.enabled = true
		w.wind_time = 2.2
		RenderingServer.global_shader_parameter_set("wind_time", 2.2)
	for _i in range(6):
		await process_frame
	await _capture("qa_gpu_wind_active.png")
	if root.has_node("/root/Wind"):
		root.get_node("/root/Wind").set_frozen_time(0.0)

	# 2. Alternate mood & dynamic lighting captures (Day 0.0, Night 3.0 + warm lights, Dawn 4.0)
	if root.has_node("/root/WorldColor"):
		root.get_node("/root/WorldColor").set_mood_time(0.0)
	for _i in range(3):
		await process_frame
	await _capture("qa_gpu_day.png")

	if root.has_node("/root/WorldColor"):
		root.get_node("/root/WorldColor").set_mood_time(3.0)
	for _i in range(3):
		await process_frame
	await _capture("qa_gpu_alt_night.png")

	# 2a. Optional lighting parameter sweep (--sweep) on night mood via WorldLightManager
	if ("--sweep" in OS.get_cmdline_args()) or ("--sweep" in OS.get_cmdline_user_args()):
		var lm := get_first_node_in_group("world_light_manager")
		if lm != null and lm.has_method("apply_sweep_override"):
			var variants: Array[Dictionary] = [
				{"name": "qa_sweep_exp08.png", "exposure": 0.80, "gi_bounce_strength": 0.25},
				{"name": "qa_sweep_exp12.png", "exposure": 1.20, "gi_bounce_strength": 0.45},
				{"name": "qa_sweep_gi08.png",  "exposure": 1.15, "gi_bounce_strength": 0.80},
			]
			for v in variants:
				lm.apply_sweep_override(v)
				for _j in range(3):
					await process_frame
				await _capture(str(v["name"]))
			lm.apply_sweep_override({"exposure": 1.0, "gi_bounce_strength": 0.35})

	# 2b. World Color Management System Proof: hot-swap themes + independent window slot toggle!
	if root.has_node("/root/WorldColor"):
		var wc_sys := root.get_node("/root/WorldColor")
		if wc_sys.has_method("set_world_theme"):
			wc_sys.set_world_theme("teal_mist")
			for _i in range(3):
				await process_frame
			await _capture("qa_gpu_theme_teal.png")
			wc_sys.set_world_theme("winter_frost")
			for _i in range(3):
				await process_frame
			await _capture("qa_gpu_theme_winter.png")
			wc_sys.set_world_theme("classic_blue")
		if wc_sys.has_method("set_emissive_slot"):
			# Turn OFF Slot 2 (Right Window) while keeping Slot 1 (Front Door) ON!
			wc_sys.set_emissive_slot(2, false)
			for _i in range(3):
				await process_frame
			await _capture("qa_gpu_slot_door_only.png")
			wc_sys.set_emissive_slot(2, true)

	if root.has_node("/root/WorldColor"):
		root.get_node("/root/WorldColor").set_mood_time(4.0)
	for _i in range(3):
		await process_frame
	await _capture("qa_gpu_dawn.png")

	# 3. Move-original-object test (exposes intact wall behind tree & clean ground behind house)
	if root.has_node("/root/WorldColor"):
		var wc2 = root.get_node("/root/WorldColor")
		wc2.set_mood_time(float(wc2.base_state_index))
	for n in get_nodes_in_group("qa_move_tree"):
		if n is Node2D:
			n.position += Vector2(86, 6)
	for n in get_nodes_in_group("qa_move_structure"):
		if n is Node2D:
			n.position += Vector2(-18, -4)
	await _capture("qa_gpu_moved_objs.png")

	# 4. Pan camera test (parallax separation & single sun/moon uniqueness)
	var cam := root.get_viewport().get_camera_2d()
	if cam != null:
		cam.limit_left = -100000
		cam.limit_right = 100000
		cam.zoom = Vector2(1.2, 1.2)
		cam.position += Vector2(56, 0)
	if root.has_node("/root/Wind"):
		root.get_node("/root/Wind").set_frozen_time(1.6)
	await _capture("qa_gpu_panned.png")

	print("QA_GPU_DONE out=%s" % _out_dir)
	quit(0)
