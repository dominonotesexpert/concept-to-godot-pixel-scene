extends SubViewport
## Synchronizes the liquid reflection SubViewport to the main Camera2D's exact integer-snapped
## CanvasTransform2D so scrolling worlds (> 480x270) never suffer 0.5px shimmer or reflection clipping.

@export var main_camera: Camera2D
@export var overscan_px := 0


func _process(_delta: float) -> void:
	if main_camera == null:
		return
	var vp_size := get_viewport().get_visible_rect().size
	var cam_pos := main_camera.get_screen_center_position()
	var top_left := Vector2(round(cam_pos.x - vp_size.x * 0.5), round(cam_pos.y - vp_size.y * 0.5))
	canvas_transform = Transform2D(0.0, -top_left + Vector2(overscan_px, overscan_px))
