extends Node
## G1-A Interactive Tall Grass Manager (active-list + deterministic multi-actor tie-break).
## Optimal for <= 2,000 tufts & 1-4 actors:
##   - Max push magnitude wins
##   - Tie-break by smallest actor_id
##   - Lock push side on first contact
##   - Unified 1e-4 zero threshold

const ZERO_THRESH := 1e-4

@export var push_radius_px := 14.0
@export var max_bend_px := 5.0
@export var spring_stiffness := 42.0
@export var spring_damping := 7.5

var _actors: Array[Dictionary] = [] # [{id: int, node: Node2D}]
var _tufts: Array[Dictionary] = []  # [{mm: MultiMesh, idx: int, pos: Vector2, bend: float, vel: float, side: float, phase: float}]


func register_actor(actor_id: int, node: Node2D) -> void:
	_actors = _actors.filter(func(a): return a["id"] != actor_id)
	_actors.append({"id": actor_id, "node": node})
	_actors.sort_custom(func(a, b): return a["id"] < b["id"])


func register_tuft(mm: MultiMesh, idx: int, world_pos: Vector2, phase: float) -> void:
	_tufts.append({
		"mm": mm,
		"idx": idx,
		"mat": null,
		"node": null,
		"pos": world_pos,
		"bend": 0.0,
		"vel": 0.0,
		"side": 0.0,
		"phase": phase,
	})


func register_sprite_tuft(node: Node2D, mat: ShaderMaterial, phase: float = 0.0) -> void:
	if node == null or mat == null:
		return
	mat.set_shader_parameter("sprite_phase", phase)
	_tufts.append({
		"mm": null,
		"idx": -1,
		"mat": mat,
		"node": node,
		"pos": node.global_position,
		"bend": 0.0,
		"vel": 0.0,
		"side": 0.0,
		"phase": phase,
	})


func _process(delta: float) -> void:
	for t in _tufts:
		var tpos: Vector2 = t["pos"]
		if t["node"] != null and is_instance_valid(t["node"]):
			tpos = (t["node"] as Node2D).global_position
			t["pos"] = tpos
		var best_mag := 0.0
		var best_actor_id := 1 << 30
		var best_dx := 0.0

		for a in _actors:
			if not is_instance_valid(a["node"]):
				continue
			var diff: Vector2 = tpos - a["node"].global_position
			var d := diff.length()
			if d < push_radius_px:
				var mag := (1.0 - d / push_radius_px) * max_bend_px
				if mag > best_mag + 1e-6 or (absf(mag - best_mag) <= 1e-6 and a["id"] < best_actor_id):
					best_mag = mag
					best_actor_id = a["id"]
					best_dx = diff.x

		var target := 0.0
		if best_mag > ZERO_THRESH:
			if absf(t["side"]) < 0.5:
				t["side"] = 1.0 if best_dx >= 0.0 else -1.0
			target = t["side"] * best_mag
		else:
			t["side"] = 0.0

		var b: float = t["bend"]
		var v: float = t["vel"]
		v += ((target - b) * spring_stiffness - v * spring_damping) * delta
		b += v * delta
		if absf(b) < ZERO_THRESH and absf(v) < ZERO_THRESH and best_mag <= ZERO_THRESH:
			b = 0.0
			v = 0.0
		t["bend"] = b
		t["vel"] = v
		if t["mm"] != null:
			var mm: MultiMesh = t["mm"]
			mm.set_instance_custom_data(t["idx"], Color(b, t["phase"], 0.0, 0.0))
		elif t["mat"] != null:
			(t["mat"] as ShaderMaterial).set_shader_parameter("sprite_bend_px", b)
