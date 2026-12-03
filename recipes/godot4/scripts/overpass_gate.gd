extends Node2D
## Containment-based Walkable Overpass / Bridge Collision Gate.
## Supports:
##   - over_hazard_only    : Bridge over impassable river/chasm (disables Water layer 2 while enabling SideRails layer 3)
##   - dual_level_overpass : Skywalk over walkable alley (tracks actor_elevation_level in {0, 1} so underpass & deck never collide!)
## Uses interior deck containment + portal entry (never fragile edge toggle flips) and handles spawning on deck.

@export_enum("over_hazard_only", "dual_level_overpass") var mode := "over_hazard_only"
@export var hazard_layer_bit := 2     # Physics Layer 2 = Impassable Water / Chasm
@export var side_rail_layer_bit := 3  # Physics Layer 3 = Bridge Side Rails (stops sideways fall-off!)
@export var deck_area: Area2D
@export var entry_portals: Array[Area2D] = []

var _on_deck: Dictionary = {} # instance_id -> bool


func _ready() -> void:
	for p in entry_portals:
		if p != null:
			p.body_entered.connect(_on_portal_entered)
	if deck_area != null:
		deck_area.body_entered.connect(_on_deck_entered)
		deck_area.body_exited.connect(_on_deck_exited)
		# Handle player spawning directly on bridge deck!
		call_deferred("_check_initial_overlaps")


func _check_initial_overlaps() -> void:
	if deck_area == null:
		return
	for body in deck_area.get_overlapping_bodies():
		if body is CharacterBody2D:
			_set_actor_on_deck(body, true)


func _on_portal_entered(body: Node) -> void:
	if body is CharacterBody2D:
		_set_actor_on_deck(body, true)


func _on_deck_entered(body: Node) -> void:
	if body is CharacterBody2D and mode == "over_hazard_only":
		# Only elevate if already on deck or entered via a valid portal (prevents jumping sideways from water)
		if _on_deck.get(body.get_instance_id(), false):
			_set_actor_on_deck(body, true)


func _on_deck_exited(body: Node) -> void:
	if not (body is CharacterBody2D):
		return
	# Verify actor truly left the deck before restoring hazard collision
	if deck_area != null and deck_area.overlaps_body(body):
		return
	_set_actor_on_deck(body, false)


func _set_actor_on_deck(body: CharacterBody2D, elevated: bool) -> void:
	_on_deck[body.get_instance_id()] = elevated
	if mode == "over_hazard_only":
		body.set_collision_mask_value(hazard_layer_bit, not elevated)
		body.set_collision_mask_value(side_rail_layer_bit, elevated)
	else:
		# Dual-level skywalk: track explicit elevation level & adjust Z-index above/below deck
		if body.has_method("set_elevation_level"):
			body.set_elevation_level(1 if elevated else 0)
		body.set_collision_mask_value(side_rail_layer_bit, elevated)
