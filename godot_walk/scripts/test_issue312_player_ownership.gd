extends SceneTree

## Headless ownership check for #312: a generated walkthrough has exactly one
## player, one camera and one position overlay, and they all belong to the
## assembly player at the generated spawn.
##
## godot4 --headless --path godot_walk --script res://scripts/test_issue312_player_ownership.gd -- \
##   --map=res://room_catalog/generative_maps/<map>.json \
##   --rooms=res://room_catalog/shape_rooms/<map>/index.json \
##   [--out=res://evidence/.../runtime_issue312_<map_id>.json]
##
## The positive case builds the map the way the walkthrough does. The standalone
## case instantiates the chevron v2 module directly, which proves the module
## still spawns its own player when it is used outside an assembly. The negative
## control rebuilds the map with the embedded-viewer strip disabled, so the same
## detector must find the extra player, camera and overlay.

const ASSEMBLY := preload("res://scripts/generative_map_assembly.gd")
const CHEVRON_V2_SCENE := preload("res://source_library/sources/video-102caf53423018b7/rooms/chevron-corridor-v2-north-south-socket/room.tscn")
const SPAWN_TOLERANCE_M := 0.05

var failures: Array[String] = []
var map: Dictionary = {}
var specs: Dictionary = {}
var log_serial := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var map_data: Variant = ASSEMBLY.load_json(ASSEMBLY.argument("--map="))
	var index_data: Variant = ASSEMBLY.load_json(ASSEMBLY.argument("--rooms="))
	if not map_data is Dictionary or not index_data is Dictionary:
		_fail("Pass --map=res://...json and --rooms=res://.../index.json after --")
		quit(1)
		return
	map = map_data
	specs = ASSEMBLY.load_specs(ASSEMBLY.argument("--rooms="))
	var report := {"issue": 312, "map_id": String(map.get("map_id", "")),
		"origin_cell": "", "module_cells": _module_cells()}
	report.positive = await _run_positive()
	report.origin_cell = String(report.positive.spawn_cell)
	report.standalone = await _run_standalone()
	report.negative_control = await _run_negative_control()
	report.failures = failures
	_write_report(report)
	print("ISSUE312_OWNERSHIP: %s map=%s players=%d cameras=%d overlays=%d embedded=%d standalone=%s control=%s" % [
		"PASS" if failures.is_empty() else "FAIL", report.map_id,
		int(report.positive.players), int(report.positive.cameras),
		int(report.positive.overlays), int(report.positive.embedded_players),
		_ok(report.standalone), _ok(report.negative_control)])
	quit(0 if failures.is_empty() else 1)


func _build(strip_embedded_viewers: bool) -> Node3D:
	var assembly := ASSEMBLY.new()
	assembly.auto_start = false
	assembly.strip_embedded_viewers = strip_embedded_viewers
	root.add_child(assembly)
	assembly.assemble(map, specs)
	log_serial += 1
	assembly.install_runtimes("off", "user://issue312-%d.jsonl" % log_serial)
	await physics_frame
	await physics_frame
	await process_frame
	return assembly


func _release(node: Node) -> void:
	root.remove_child(node)
	node.free()
	await physics_frame


func _module_cells() -> Array[String]:
	var cells: Array[String] = []
	for cell: Dictionary in map.cells:
		if cell.has("module"):
			cells.append(String(cell.cell_id))
	return cells


func _cell(cell_id: String) -> Dictionary:
	for cell: Dictionary in map.cells:
		if String(cell.cell_id) == cell_id:
			return cell
	return {}


func _run_positive() -> Dictionary:
	var result := {"players": 0, "cameras": 0, "overlays": 0,
		"embedded_players": 0, "embedded_cameras": 0, "embedded_overlays": 0,
		"module_rooms_checked": 0, "spawn_error_m": 0.0, "spawn_cell": "",
		"current_camera": false}
	var assembly := await _build(true)
	result.spawn_cell = String(assembly.origin_cell)
	var players := _players(assembly)
	var cameras := _cameras(assembly)
	var overlays := _position_overlays(assembly)
	result.players = players.size()
	result.cameras = cameras.size()
	result.overlays = overlays.size()
	_expect(result.players == 1, "%s: expected 1 player, found %d" % [result.spawn_cell, result.players])
	_expect(result.cameras == 1, "%s: expected 1 camera, found %d" % [result.spawn_cell, result.cameras])
	_expect(result.overlays == 1, "%s: expected 1 position overlay, found %d" % [result.spawn_cell, result.overlays])
	var controlled: CharacterBody3D = assembly.player
	_expect(controlled != null, "%s: assembly has no player" % result.spawn_cell)
	if controlled != null:
		if result.players == 1:
			_expect(players[0] == controlled, "%s: the only player is not the assembly player" % result.spawn_cell)
		if result.cameras == 1:
			_expect(cameras[0] == controlled.get_node_or_null("Head/Camera3D"),
				"%s: the only camera is not on the assembly player" % result.spawn_cell)
		if result.overlays == 1:
			_expect(_overlay_owner(overlays[0]) == controlled,
				"%s: the only position overlay is not on the assembly player" % result.spawn_cell)
		var assembly_camera := controlled.get_node_or_null("Head/Camera3D") as Camera3D
		result.current_camera = assembly_camera != null and assembly_camera.current
		_expect(result.current_camera, "%s: the assembly camera is not current" % result.spawn_cell)
		result.spawn_error_m = controlled.global_position.distance_to(assembly.spawn_position)
		_expect(result.spawn_error_m <= SPAWN_TOLERANCE_M,
			"%s: player is %.3f m from the generated spawn" % [result.spawn_cell, result.spawn_error_m])
	var origin := _cell(String(assembly.origin_cell))
	_expect(not origin.is_empty() and not origin.has("module"),
		"%s: the generated spawn is not a generated room" % result.spawn_cell)
	for cell_id: String in _module_cells():
		var room: Node3D = assembly.room_node(cell_id)
		_expect(room != null, "%s: module room is missing" % cell_id)
		if room == null:
			continue
		result.module_rooms_checked += 1
		result.embedded_players += _players(room).size()
		result.embedded_cameras += _cameras(room).size()
		result.embedded_overlays += _position_overlays(room).size()
		_expect(_players(room).is_empty(), "%s: module kept a player" % cell_id)
		_expect(_cameras(room).is_empty(), "%s: module kept a camera" % cell_id)
		_expect(_position_overlays(room).is_empty(), "%s: module kept a position overlay" % cell_id)
	_expect(result.module_rooms_checked > 0, "map has no module room to check")
	result["module_visits"] = await _visit_module_rooms(assembly, controlled)
	await _release(assembly)
	return result


## Put the one assembly player inside each placed module and read the same
## ownership facts again. The modules have already lost their own viewer, so the
## camera and overlay must stay on the assembly player while it stands in the
## chevron and debris rooms.
func _visit_module_rooms(assembly: Node3D, player: CharacterBody3D) -> Array[Dictionary]:
	var visits: Array[Dictionary] = []
	if player == null:
		return visits
	for cell_id: String in _module_cells():
		var cell := _cell(cell_id)
		if cell.is_empty():
			continue
		var center := _envelope_center(cell.envelope_xz)
		var floor_y := float(cell.get("floor_y", 0.0))
		player.global_position = Vector3(center.x, floor_y + ASSEMBLY.SPAWN_HEIGHT, center.y)
		player.velocity = Vector3.ZERO
		await physics_frame
		await physics_frame
		await process_frame
		var camera := player.get_node_or_null("Head/Camera3D") as Camera3D
		var visit := {
			"cell_id": cell_id,
			"players": _players(assembly).size(),
			"cameras": _cameras(assembly).size(),
			"overlays": _position_overlays(assembly).size(),
			"embedded_players": _players(assembly.room_node(cell_id)).size() if assembly.room_node(cell_id) != null else 0,
			"camera_current": camera != null and camera.current,
			"floor_y": floor_y,
			"player_y": player.global_position.y,
		}
		_expect(visit.players == 1, "%s: visiting the module changed the player count" % cell_id)
		_expect(visit.cameras == 1, "%s: visiting the module changed the camera count" % cell_id)
		_expect(visit.overlays == 1, "%s: visiting the module changed the overlay count" % cell_id)
		_expect(visit.embedded_players == 0, "%s: an embedded player exists while inside the module" % cell_id)
		_expect(visit.camera_current, "%s: the assembly camera lost current while inside the module" % cell_id)
		_expect(visit.player_y > floor_y - 0.5, "%s: the player fell below the module floor" % cell_id)
		visits.append(visit)
	player.global_position = assembly.spawn_position
	player.velocity = Vector3.ZERO
	await physics_frame
	return visits


func _envelope_center(points: Array) -> Vector2:
	var minimum := Vector2(INF, INF)
	var maximum := Vector2(-INF, -INF)
	for point: Array in points:
		minimum.x = minf(minimum.x, float(point[0]))
		minimum.y = minf(minimum.y, float(point[1]))
		maximum.x = maxf(maximum.x, float(point[0]))
		maximum.y = maxf(maximum.y, float(point[1]))
	return (minimum + maximum) * 0.5


func _run_standalone() -> Dictionary:
	var room := CHEVRON_V2_SCENE.instantiate() as Node3D
	root.add_child(room)
	await physics_frame
	await physics_frame
	await process_frame
	var result := {"players": _players(room).size(), "cameras": _cameras(room).size(),
		"overlays": _position_overlays(room).size()}
	_expect(result.players == 1, "standalone chevron v2 expected 1 player, found %d" % result.players)
	_expect(result.cameras == 1, "standalone chevron v2 expected 1 camera, found %d" % result.cameras)
	_expect(result.overlays == 1, "standalone chevron v2 expected 1 overlay, found %d" % result.overlays)
	await _release(room)
	return result


func _run_negative_control() -> Dictionary:
	var result := {"applicable": true, "players": 0, "embedded_players": 0,
		"embedded_cameras": 0, "embedded_overlays": 0, "failed_as_expected": false}
	var assembly := await _build(false)
	result.players = _players(assembly).size()
	for cell_id: String in _module_cells():
		var room: Node3D = assembly.room_node(cell_id)
		if room == null:
			continue
		result.embedded_players += _players(room).size()
		result.embedded_cameras += _cameras(room).size()
		result.embedded_overlays += _position_overlays(room).size()
	result.failed_as_expected = result.players > 1 and result.embedded_players > 0 \
		and result.embedded_cameras > 0 and result.embedded_overlays > 0
	_expect(result.failed_as_expected,
		"negative control did not expose the embedded player, camera and overlay")
	await _release(assembly)
	return result


func _players(node: Node) -> Array[Node]:
	var found: Array[Node] = []
	for child in node.find_children("*", "CharacterBody3D", true, false):
		found.append(child)
	return found


func _cameras(node: Node) -> Array[Node]:
	return node.find_children("*", "Camera3D", true, false)


func _position_overlays(node: Node) -> Array[Node]:
	var found: Array[Node] = []
	for label in node.find_children("*", "Label", true, false):
		if _overlay_owner(label) is CharacterBody3D:
			found.append(label)
	return found


func _overlay_owner(label: Node) -> Node:
	var canvas := label.get_parent()
	return null if canvas == null else canvas.get_parent()


func _ok(result: Dictionary) -> bool:
	return bool(result.get("failed_as_expected", result.get("players", 0) == 1))


func _write_report(report: Dictionary) -> void:
	var out := ASSEMBLY.argument("--out=")
	if out.is_empty():
		return
	var text := JSON.stringify(report, "\t", true) + "\n"
	var absolute := ProjectSettings.globalize_path(out)
	if FileAccess.file_exists(absolute) and FileAccess.get_file_as_string(absolute) != text:
		_fail("Refusing to overwrite a different runtime report: " + out)
		return
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		_fail("Cannot write runtime report: " + out)
		return
	file.store_string(text)


func _expect(condition: bool, message: String) -> void:
	if not condition:
		_fail(message)


func _fail(message: String) -> void:
	failures.append(message)
	printerr("ISSUE312_OWNERSHIP: " + message)
