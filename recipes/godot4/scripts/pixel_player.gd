extends CharacterBody2D
## Lightweight PlayableDemo pixel test character (4/8-direction integer-snapped movement).
## Kept strictly inside PlayableDemo.tscn — NEVER baked into reusable Environment.tscn!

@export var move_speed := 64.0
var elevation_level := 0


func set_elevation_level(level: int) -> void:
	elevation_level = level
	z_index = 20 if level > 0 else 0


func _physics_process(_delta: float) -> void:
	var dir := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	if absf(dir.x) > 0.05:
		var flip := dir.x < 0.0
		var sp := get_node_or_null("Sprite2D") as Sprite2D
		if sp != null:
			sp.flip_h = flip
			if sp.material is ShaderMaterial:
				(sp.material as ShaderMaterial).set_shader_parameter("sprite_flip_h", flip)
		var lantern := get_node_or_null("LanternLight") as Node2D
		if lantern != null:
			lantern.position.x = -5.0 if flip else 5.0
	velocity = dir * move_speed
	move_and_slide()
	position = Vector2(round(position.x), round(position.y))
