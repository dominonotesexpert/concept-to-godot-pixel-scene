extends Node
## Rank-guarded O3 RoofOnly + O2 Bayer Occlusion Tracker.
## Implements verified anti-flicker & depth-guard gates:
##   - Unified sort rank = floor(foot_y * 10) * 1024 + id (actor in front NEVER cuts hole!)
##   - D3 Anti-Flicker Hysteresis: open on overlap, ONLY close after complete leave (`hold_sec = 0.25s`).

@export var hold_sec := 0.25
@export var fade_speed := 8.0

var _actors: Array[Dictionary] = []    # [{node: Node2D, id: int}]
var _occluders: Array[Dictionary] = [] # [{node: Node2D, mat: ShaderMaterial, rect_local: Rect2, id: int, hold: float, dissolve: float}]


func _rank(y_px: float, stable_id: int) -> int:
	return int(floor(y_px * 10.0)) * 1024 + clampi(stable_id, 0, 1023)


func register_actor(node: Node2D, stable_id: int = 0) -> void:
	_actors.append({"node": node, "id": clampi(stable_id, 0, 1023)})


func register_occluder(node: Node2D, mat: ShaderMaterial, rect_local: Rect2, stable_id: int) -> void:
	_occluders.append({
		"node": node,
		"mat": mat,
		"rect_local": rect_local,
		"id": clampi(stable_id, 0, 1023),
		"hold": 0.0,
		"dissolve": 0.0,
	})


func _process(delta: float) -> void:
	for occ in _occluders:
		if not is_instance_valid(occ["node"]) or occ["mat"] == null:
			continue
		var onode: Node2D = occ["node"]
		var occ_rank := _rank(onode.global_position.y, occ["id"])
		var world_rect := Rect2(onode.global_position + occ["rect_local"].position, occ["rect_local"].size)

		var occluded := false
		var hit_pos := Vector2(-9999.0, -9999.0)
		for act in _actors:
			if not is_instance_valid(act["node"]):
				continue
			var anode: Node2D = act["node"]
			var act_rank := _rank(anode.global_position.y, act["id"])
			# Strict D2/D7 rank guard: actor standing IN FRONT (act_rank >= occ_rank) NEVER triggers dissolve!
			if act_rank < occ_rank and world_rect.has_point(anode.global_position):
				occluded = true
				hit_pos = anode.global_position
				break

		if occluded:
			occ["hold"] = hold_sec
		else:
			occ["hold"] = maxf(0.0, float(occ["hold"]) - delta)

		var target := 1.0 if float(occ["hold"]) > 0.0 else 0.0
		occ["dissolve"] = move_toward(float(occ["dissolve"]), target, delta * fade_speed)
		var mat: ShaderMaterial = occ["mat"]
		mat.set_shader_parameter("bayer_dissolve", float(occ["dissolve"]))
		if occluded:
			mat.set_shader_parameter("occluder_actor_world", hit_pos)
