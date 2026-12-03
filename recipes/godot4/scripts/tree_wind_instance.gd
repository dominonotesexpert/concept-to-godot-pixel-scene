@tool
extends Node2D
## Per-tree 1-DC tight-atlas GPU wind renderer (M2 architecture).
## Runs as @tool so designers see the full tree visibly inside the Godot 2D Editor!
## Each near/mid tree is its own reusable sub-scene (`Tree_*.tscn`) so:
##   1. Godot CanvasItem Y-Sort interleaves actors cleanly between staggered trees 2px apart!
##   2. Designers can freely move, duplicate, or swap any tree in the Godot Editor!
##   3. Zero per-frame MultiMesh buffer rebuilds: spring `tree_lean` updates one shader uniform.

@export_file("*.json") var atlas_json_path := ""
@export var atlas_texture: Texture2D
@export var index_texture: Texture2D
@export var lut_texture: Texture2D
@export var normal_texture: Texture2D
@export var foot_anchor := Vector2(0.5, 0.92)
@export var push_px := 2.2
@export var spring_period := 2.2
@export var damping := 0.35
@export var wind_enabled := true

var _mm_node: MultiMeshInstance2D
var _mat: ShaderMaterial
var _lean := 0.0
var _lean_speed := 0.0


func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	if atlas_json_path.is_empty() or atlas_texture == null:
		return
	_build_multimesh()


func _build_unit_quad() -> ArrayMesh:
	var mesh := ArrayMesh.new()
	var verts := PackedVector2Array([
		Vector2(0.0, 0.0),
		Vector2(1.0, 0.0),
		Vector2(1.0, 1.0),
		Vector2(0.0, 0.0),
		Vector2(1.0, 1.0),
		Vector2(0.0, 1.0),
	])
	var uvs := PackedVector2Array([
		Vector2(0.0, 0.0),
		Vector2(1.0, 0.0),
		Vector2(1.0, 1.0),
		Vector2(0.0, 0.0),
		Vector2(1.0, 1.0),
		Vector2(0.0, 1.0),
	])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func _build_multimesh() -> void:
	var old := get_node_or_null("TightAtlasCanopy")
	if old != null:
		old.queue_free()
	var raw := FileAccess.get_file_as_string(atlas_json_path)
	var meta: Dictionary = JSON.parse_string(raw)
	var pieces: Array = meta.get("pieces", [])
	var orig_sz: Array = meta.get("original_size", [64, 64])
	var atlas_sz: Array = meta.get("atlas_size", [256, 256])
	var foot_px := Vector2(round(foot_anchor.x * float(orig_sz[0])), round(foot_anchor.y * float(orig_sz[1])))

	# Build 1D RGBA32F clump_meta_tex storing exact pixel rects (x, y, w, h)
	var count := pieces.size()
	var meta_img := Image.create(max(1, count), 1, false, Image.FORMAT_RGBAF)
	for i in range(count):
		var r: Array = pieces[i]["atlas_rect"]
		meta_img.set_pixel(i, 0, Color(float(r[0]), float(r[1]), float(r[2]), float(r[3])))
	var meta_tex := ImageTexture.create_from_image(meta_img)

	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_2D
	mm.use_custom_data = true
	mm.mesh = _build_unit_quad()
	mm.instance_count = count

	for i in range(count):
		var rest: Array = pieces[i]["rest_pos"]
		var local_pos := Vector2(float(rest[0]), float(rest[1])) - foot_px
		mm.set_instance_transform_2d(i, Transform2D(0.0, local_pos))
		# Compatibility fp16 exact integer IDs (0..63)
		mm.set_instance_custom_data(i, Color(float(i), float(pieces[i]["weight"]), 0.0, 0.0))

	_mm_node = MultiMeshInstance2D.new()
	_mm_node.name = "TightAtlasCanopy"
	_mm_node.multimesh = mm
	_mm_node.texture = atlas_texture
	_mm_node.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST

	var script_res: Resource = get_script()
	var shader_path: String = script_res.resource_path.get_base_dir().get_base_dir().path_join("shaders/wind_canopy_atlas.gdshader")
	if ResourceLoader.exists(shader_path):
		_mat = ShaderMaterial.new()
		_mat.shader = load(shader_path)
		_mat.set_shader_parameter("clump_meta_tex", meta_tex)
		_mat.set_shader_parameter("atlas_size", Vector2(float(atlas_sz[0]), float(atlas_sz[1])))
		_mat.set_shader_parameter("wind_enabled", wind_enabled)
		if index_texture != null and lut_texture != null:
			_mat.set_shader_parameter("use_semantic_lut", true)
			_mat.set_shader_parameter("index_tex", index_texture)
			_mat.set_shader_parameter("lut_tex", lut_texture)
		else:
			_mat.set_shader_parameter("use_semantic_lut", false)
		if normal_texture != null:
			_mat.set_shader_parameter("use_edt_normal", true)
			_mat.set_shader_parameter("edt_normal_tex", normal_texture)
		_mm_node.material = _mat
		if not Engine.is_editor_hint():
			call_deferred("_register_with_light_manager")

	add_child(_mm_node)


func _register_with_light_manager() -> void:
	if _mat == null or not is_inside_tree():
		return
	var lm := get_tree().get_first_node_in_group("world_light_manager")
	if lm != null and lm.has_method("register_material"):
		lm.register_material(_mat)
	if has_node("/root/WorldColor"):
		var wc := get_node("/root/WorldColor")
		if wc.has_method("register_material"):
			wc.register_material(_mat)


func _process(delta: float) -> void:
	if Engine.is_editor_hint() or _mat == null or not wind_enabled:
		return
	var g := 0.0
	if has_node("/root/Wind"):
		g = get_node("/root/Wind").gust(global_position)
	var k := TAU / maxf(0.1, spring_period)
	_lean_speed += (k * k * (push_px * g - _lean) - 2.0 * damping * k * _lean_speed) * delta
	_lean += _lean_speed * delta
	_mat.set_shader_parameter("tree_lean", _lean)
