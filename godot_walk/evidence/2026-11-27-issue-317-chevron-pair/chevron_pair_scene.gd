extends Node3D

const CORRIDOR_SCENE := preload("res://source_library/sources/video-2671b32f256a4ee7/rooms/chevron-corridor-v2-north-south-socket/room.tscn")
const CROSS_SCENE := preload("res://source_library/sources/video-61b91dbeb9026dc7/rooms/chevron-cross-corridor-v2-north-south-socket/room.tscn")
const PLAYER_SCENE := preload("res://scenes/player.tscn")

const CORRIDOR_ORIGIN := Vector3.ZERO
const CROSS_ORIGIN := Vector3(0.0, 0.0, -20.0)
const PLAYER_SPAWN := Vector3(0.0, 0.6, -5.0)

var player: CharacterBody3D


func _ready() -> void:
	_set_contract_metadata()
	_add_rooms()
	_spawn_player()
	set_meta("walkthrough_ready", true)


func _set_contract_metadata() -> void:
	set_meta("room_id", "issue317_chevron_pair_test_v1")
	set_meta("pair_status", "mechanical_test_pending")
	set_meta("registration_accepted", false)
	set_meta("scale_calibrated", false)
	set_meta("walk_floor_y", 0.0)
	set_meta("safe_spawn", PLAYER_SPAWN)


func _add_rooms() -> void:
	var corridor := CORRIDOR_SCENE.instantiate() as Node3D
	corridor.name = "ChevronCorridorV2"
	corridor.position = CORRIDOR_ORIGIN
	add_child(corridor)
	_remove_embedded_player(corridor)
	var cross := CROSS_SCENE.instantiate() as Node3D
	cross.name = "ChevronCrossCorridorV2"
	cross.position = CROSS_ORIGIN
	add_child(cross)
	_remove_embedded_player(cross)


func _remove_embedded_player(room: Node3D) -> void:
	var embedded := room.get_node_or_null("Player")
	if embedded != null:
		embedded.free()


func _spawn_player() -> void:
	player = PLAYER_SCENE.instantiate() as CharacterBody3D
	player.name = "Player"
	player.position = PLAYER_SPAWN
	add_child(player)


func _reset_player() -> void:
	player.global_position = PLAYER_SPAWN
	player.velocity = Vector3.ZERO
	player.rotation = Vector3.ZERO
	player.get_node("Head").rotation = Vector3.ZERO
