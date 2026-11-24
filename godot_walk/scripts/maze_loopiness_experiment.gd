class_name MazeLoopinessExperiment
extends Node

## Opt-in runtime prototype for the #299 loopiness walk experiment.
##
## One driver, four modes, selected by ``--loopiness=A0|A1|B|C``:
##
## * ``A0`` observes the existing ``c02`` / ``c11`` near-repeat pair and logs
##   two ``room_entered`` triggers.  It changes nothing.
## * ``A1`` waits until the player has seen both rooms and left both hidden,
##   then changes the ``c02`` ceiling from ``clean`` to ``worn`` through the
##   existing surface overlay.  The target is forced by the experiment.
## * ``B`` prints the usable door re-roll crossings at load and marks those
##   doors with a small unlit experiment object.  It changes no rule and, with
##   no usable crossing, marks nothing.
## * ``C`` places one proxy landmark column in ``c00`` and moves it to ``c04``
##   after the player has seen ``c00`` and left while both cells are hidden.
##
## Every accepted mutation is written to one append-only JSONL log as a
## reversible runtime overlay; the committed map, shape rooms, catalog, library
## rooms, player script and project settings are never touched.  The flag is
## off by default, so a normal walk takes exactly the old path.

const LOG := preload("res://scripts/maze_loopiness_log.gd")
const DOORS := preload("res://scripts/maze_doors.gd")
const REROLL := preload("res://scripts/maze_reroll.gd")
const VISIBILITY := preload("res://scripts/maze_visibility.gd")

const FLAG_PREFIX := "--loopiness="
const LOG_FLAG_PREFIX := "--loopiness-log="
const MODES := ["A0", "A1", "B", "C"]
const VISIBILITY_DEPTH := 2
const A1_TARGET := "c02"
const A1_PAIR := "c11"
const A1_STREAM := "loopiness-a:near-repeat"
const B_STREAM := "loopiness-b:findable-reroll"
const C_STREAM := "loopiness-c:landmark-move"
const SURFACE_LAYER_VERSION := "maze-surface-0.1.0"
const PROXY_LAYER_VERSION := "landmark-proxy-0.1.0-experiment"
const PROXY_ID := "proxy-1"
const PROXY_CELL := "c00"
const PROXY_DESTINATION := "c04"
const EXCEPTION_ID := "operator_landmark_move_experiment_299"
const MARKER_COLOR := Color(0.25, 0.95, 1.0, 1.0)
const MARKER_SIZE_M := 0.14
const MARKER_HEIGHT_M := 1.35
const PROXY_RADIUS_M := 0.25
const PROXY_HEIGHT_M := 2.0
## Offset from the c00 centre so the proxy does not share the spawn point.
const PROXY_SOURCE_OFFSET := Vector3(-4.5, 0.0, -1.0)

var enabled := false
var mode := ""
var assembly: Node3D
var player: CharacterBody3D
var map: Dictionary = {}
var log := LOG.new()
var current_cell := ""
var previous_cell := ""
var visited: Array[String] = []
var findability: Dictionary = {}
var proxy: Node3D
var markers: Array[Node3D] = []
var last_change: Dictionary = {}
var changed := false
var door_events_seen := 0
var door_triggers_logged := {}


static func mode_from_args(args: PackedStringArray) -> String:
	for item in args:
		if not String(item).begins_with(FLAG_PREFIX):
			continue
		var value := String(item).trim_prefix(FLAG_PREFIX).strip_edges().to_upper()
		if value == "C-PROXY":
			value = "C"
		if MODES.has(value):
			return value
	return ""


static func log_path_from_args(args: PackedStringArray, selected_mode: String) -> String:
	for item in args:
		if String(item).begins_with(LOG_FLAG_PREFIX):
			var value := String(item).trim_prefix(LOG_FLAG_PREFIX).strip_edges()
			if not value.is_empty():
				return value
	if selected_mode.is_empty():
		return ""
	return "user://loopiness-%s.jsonl" % selected_mode.to_lower()


## Enable the prototype.  ``player_node`` may be null in headless checks that
## drive entries through :func:`observe_entry`.
func setup(assembly_node: Node3D, player_node: CharacterBody3D,
		selected_mode: String, log_path: String) -> void:
	assembly = assembly_node
	player = player_node
	mode = selected_mode.to_upper()
	if mode == "C-PROXY":
		mode = "C"
	enabled = MODES.has(mode)
	if not enabled:
		return
	map = assembly.map
	log.setup(assembly.run_base_identity(), log_path)
	current_cell = String(assembly.origin_cell)
	if not current_cell.is_empty():
		visited.append(current_cell)
	if mode == "B":
		_install_findability()
	elif mode == "C":
		_install_proxy()
	_connect_door_runtime()
	set_meta("loopiness_mode", mode)
	set_meta("loopiness_log_path", log.path)


func _physics_process(_delta: float) -> void:
	if not enabled or assembly == null or player == null:
		return
	if not player.is_physics_processing():
		return
	var cell: String = assembly.cell_at(player.global_position)
	if cell.is_empty() or cell == current_cell:
		return
	observe_entry(cell, current_cell)


## Record one cell entry.  The runtime calls this from ``_physics_process``; a
## headless check may call it directly so the trigger predicate is testable
## without a simulated walk.
func observe_entry(cell_id: String, from_cell: String) -> Dictionary:
	if not enabled or cell_id.is_empty() or cell_id == current_cell:
		return {}
	previous_cell = current_cell
	current_cell = cell_id
	if not visited.has(cell_id):
		visited.append(cell_id)
	match mode:
		"A0":
			return _observe_a0(cell_id, from_cell)
		"A1":
			return _observe_a1(cell_id, from_cell)
		"C":
			return _observe_c(cell_id, from_cell)
	return {}


func trigger_count() -> int:
	return log.trigger_events().size()


func mutation_count() -> int:
	return log.mutation_events().size()


func proxy_cell() -> String:
	if proxy == null:
		return ""
	var cell_id: String = assembly.cell_at(proxy.global_position)
	return cell_id


func marker_count() -> int:
	return markers.size()


## Apply the before side of the last experiment change and append a ``repair``
## record, so the reversal is itself a logged overlay event.
func revert_last_change() -> Dictionary:
	if last_change.is_empty():
		return {"ok": false, "reason": "no_change"}
	var change: Dictionary = (last_change.get("change", {}) as Dictionary).duplicate(true)
	var reversed := {
		"class": String(change.get("class", "")),
		"layer_version": String(change.get("layer_version", "")),
		"before": (change.get("after", {}) as Dictionary).duplicate(true),
		"after": (change.get("before", {}) as Dictionary).duplicate(true),
	}
	var restored := _restore_runtime(reversed)
	if not bool(restored.get("ok", false)):
		return restored
	var event := log.append_mutation("repair",
		(last_change["target"] as Dictionary).duplicate(true), String(last_change["stream"]),
		reversed, {"outcome": "accepted",
			"checks": ["revert_experiment_change", "forced_experiment_target"]},
		_visibility(current_cell, String((last_change["target"] as Dictionary).get("cell_id", ""))))
	last_change = {}
	changed = false
	return {"ok": not event.is_empty(), "event": event}


## Replay proof for the note's reversal rule: drop the experiment's own
## mutation records and recompute the overlay state hash.
func state_hash_without_experiment_changes() -> String:
	return log.state_hash_without_experiment_changes()


## Fresh-run reset: put back the experiment's own change (the append-only log
## keeps its chain and records the repair), forget the visit history, and put
## the proxy and the markers back where a load places them.
func reset_for_new_run() -> void:
	if not enabled:
		return
	if not last_change.is_empty():
		revert_last_change()
	visited.clear()
	current_cell = String(assembly.origin_cell)
	if not current_cell.is_empty():
		visited.append(current_cell)
	previous_cell = ""
	changed = false
	last_change = {}
	door_events_seen = 0
	door_triggers_logged = {}
	if mode == "B":
		for marker: Node3D in markers:
			if marker != null:
				marker.queue_free()
		markers.clear()
		_install_findability()
	elif mode == "C" and proxy != null:
		proxy.global_position = _proxy_position(PROXY_CELL)


func validate_log_chain() -> Dictionary:
	return log.validate_chain()


## Relay a door runtime record into the experiment log.  The runtime keeps its
## own event indices; the experiment log renumbers its copies so the JSONL stays
## a single contiguous chain.
func note_door_event(event: Dictionary) -> Dictionary:
	if not enabled or mode != "B" or event.is_empty():
		return {}
	var event_type := String(event.get("event_type", ""))
	if not ["door_lock", "door_unlock", "door_reroll"].has(event_type):
		return {}
	return log.append_mutation(event_type,
		_dict(event.get("target")),
		String(event.get("stream", "door:gmap-0.13.0")),
		_dict(event.get("change")),
		_dict(event.get("validation")),
		_dict(event.get("visibility")),
		_dict(event.get("rewire")),
		_dict(event.get("draw")))


static func _dict(value: Variant) -> Dictionary:
	return (value as Dictionary).duplicate(true) if value is Dictionary else {}


func _observe_a0(cell_id: String, from_cell: String) -> Dictionary:
	if cell_id != A1_TARGET and cell_id != A1_PAIR:
		return {}
	return log.append_trigger("room_entered", cell_id, from_cell,
		_visibility(cell_id, cell_id))


func _observe_a1(cell_id: String, from_cell: String) -> Dictionary:
	if changed or not _a1_predicate(cell_id):
		return {}
	if A1_TARGET == String(assembly.origin_cell) or A1_TARGET == String(assembly.exit_cell_id()):
		return _reject("target_is_spawn_or_exit", cell_id, from_cell)
	var before: Dictionary = assembly.cell_surface_variants(A1_TARGET)
	if before.is_empty():
		return _reject("surface_unavailable", cell_id, from_cell)
	if String(before.get("ceiling", "")) == "worn":
		return _reject("change_already_applied", cell_id, from_cell)
	var after: Dictionary = before.duplicate(true)
	after["ceiling"] = "worn"
	if not assembly.set_cell_surface_variants(A1_TARGET, after):
		return _reject("surface_override_refused", cell_id, from_cell)
	var visibility := _visibility(cell_id, A1_TARGET)
	var trigger := log.append_trigger("room_entered", cell_id, from_cell, visibility)
	if trigger.is_empty():
		assembly.set_cell_surface_variants(A1_TARGET, before)
		return {}
	var change := {"class": "surface_variant",
		"layer_version": SURFACE_LAYER_VERSION, "before": before, "after": after}
	var event := log.append_mutation("follower_edit", {"cell_id": A1_TARGET},
		A1_STREAM, change, _a1_validation(), visibility)
	if event.is_empty():
		assembly.set_cell_surface_variants(A1_TARGET, before)
		return {}
	last_change = {"target": {"cell_id": A1_TARGET}, "stream": A1_STREAM,
		"change": change}
	changed = true
	return event


func _observe_c(cell_id: String, from_cell: String) -> Dictionary:
	if changed or not _c_predicate(cell_id):
		return {}
	if not _cell_exists(PROXY_DESTINATION):
		return _reject("destination_missing", cell_id, from_cell)
	var exit_cell := String(assembly.exit_cell_id())
	if not exit_cell.is_empty() and not DOORS.exit_reachable(map, exit_cell, PROXY_DESTINATION):
		return _reject("exit_unreachable", cell_id, from_cell)
	var before := _proxy_transform(PROXY_CELL)
	var after := _proxy_transform(PROXY_DESTINATION)
	var visibility := _visibility(cell_id, PROXY_CELL)
	var trigger := log.append_trigger("room_entered", cell_id, from_cell, visibility)
	if trigger.is_empty():
		return {}
	proxy.global_position = _proxy_position(PROXY_DESTINATION)
	var change := {"class": "landmark_move",
		"layer_version": PROXY_LAYER_VERSION,
		"before": {"cell_id": PROXY_CELL, "object": PROXY_ID, "transform": before},
		"after": {"cell_id": PROXY_DESTINATION, "object": PROXY_ID, "transform": after}}
	var event := log.append_mutation("follower_edit", {"cell_id": PROXY_CELL},
		C_STREAM, change, _c_validation(), visibility)
	if event.is_empty():
		proxy.global_position = _proxy_position(PROXY_CELL)
		return {}
	last_change = {"target": {"cell_id": PROXY_CELL}, "stream": C_STREAM,
		"change": change}
	changed = true
	return event


func _reject(reason: String, _cell_id: String, _from_cell: String) -> Dictionary:
	# The approved 2060 route never reaches these guards.  They stay silent so a
	# refused change leaves no malformed record in the append-only log.
	push_warning("loopiness %s: %s" % [mode, reason])
	return {}


func _a1_predicate(cell_id: String) -> bool:
	if not visited.has(A1_TARGET) or not visited.has(A1_PAIR):
		return false
	if cell_id == A1_TARGET or cell_id == A1_PAIR:
		return false
	return VISIBILITY.cell_is_hidden(map, cell_id, A1_TARGET, VISIBILITY_DEPTH) \
		and VISIBILITY.cell_is_hidden(map, cell_id, A1_PAIR, VISIBILITY_DEPTH)


func _c_predicate(cell_id: String) -> bool:
	if not visited.has(PROXY_CELL) or cell_id == PROXY_CELL:
		return false
	return VISIBILITY.cell_is_hidden(map, cell_id, PROXY_CELL, VISIBILITY_DEPTH) \
		and VISIBILITY.cell_is_hidden(map, cell_id, PROXY_DESTINATION, VISIBILITY_DEPTH)


func _a1_validation() -> Dictionary:
	return {"outcome": "accepted", "checks": [
		"saw_target", "left_target", "target_hidden", "forced_experiment_target",
		"not_current_cell", "not_spawn_or_exit"]}


func _c_validation() -> Dictionary:
	return {"outcome": "accepted", "checks": [
		"exception_active", "exception:%s" % EXCEPTION_ID,
		"scope_single_landmark", "scope_single_event",
		"saw_landmark", "left_landmark", "target_hidden", "exit_reachable",
		"pinned_route", "forced_experiment_target"]}


func _visibility(cell_id: String, target_cell: String) -> Dictionary:
	var hidden := false
	if not target_cell.is_empty():
		hidden = VISIBILITY.cell_is_hidden(map, cell_id, target_cell, VISIBILITY_DEPTH)
	return {
		"player_cell": cell_id,
		"target_hidden": hidden,
		"visible_cells": Array(VISIBILITY.visible_cells(map, cell_id, VISIBILITY_DEPTH)),
	}


func _restore_runtime(change: Dictionary) -> Dictionary:
	var restore_to: Dictionary = change.get("after", {})
	if mode == "A1":
		if not assembly.set_cell_surface_variants(A1_TARGET, restore_to):
			return {"ok": false, "reason": "surface_restore_refused"}
		return {"ok": true}
	if mode == "C":
		if proxy == null:
			return {"ok": false, "reason": "proxy_missing"}
		proxy.global_position = _proxy_position(String(restore_to.get("cell_id", PROXY_CELL)))
		return {"ok": true}
	return {"ok": false, "reason": "mode_not_reversible"}


func _install_findability() -> void:
	findability = _findability_report()
	print("MAZE_DOORS stats=%s eligible=%d usable=%d crossings=%s" % [
		str(findability.get("stats", {})),
		int(findability.get("eligible_count", 0)),
		int(findability.get("usable_count", 0)),
		str(findability.get("usable_crossings", []))])
	if int(findability.get("usable_count", 0)) == 0:
		print("MAZE_DOORS no usable door re-roll on %s; no marker placed" %
			String(map.get("map_id", "")))
		return
	for crossing: Dictionary in findability.get("usable_crossings", []):
		_add_marker(crossing)


func _findability_report() -> Dictionary:
	var plan: Dictionary = assembly.door_plan_data()
	var exit_cell := String(plan.get("exit_cell", ""))
	var usable: Array[Dictionary] = []
	var eligible: Array = plan.get("eligible_crossings", [])
	for crossing: Dictionary in eligible:
		var from_cell := String(crossing.get("from_cell", ""))
		var to_cell := String(crossing.get("to_cell", ""))
		var analysis := REROLL.plan(map, from_cell, to_cell, 1,
			{"exit_cell": exit_cell})
		if bool(analysis.get("ok", false)):
			usable.append({"threshold_id": String(crossing.get("threshold_id", "")),
				"from_cell": from_cell, "to_cell": to_cell})
	return {
		"map_id": String(map.get("map_id", "")),
		"stream": B_STREAM,
		"stats": (plan.get("stats", {}) as Dictionary).duplicate(true),
		"eligible_count": eligible.size(),
		"usable_count": usable.size(),
		"eligible_crossings": eligible.duplicate(true),
		"usable_crossings": usable,
	}


func _add_marker(crossing: Dictionary) -> void:
	var threshold := String(crossing.get("threshold_id", ""))
	var door := DOORS.door_by_threshold(assembly.door_plan_data(), threshold)
	if door.is_empty():
		return
	var marker := MeshInstance3D.new()
	marker.name = "LoopinessDoorMarker-%s" % threshold.replace("|", "-")
	var box := BoxMesh.new()
	box.size = Vector3(MARKER_SIZE_M, MARKER_SIZE_M, MARKER_SIZE_M)
	marker.mesh = box
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = MARKER_COLOR
	marker.material_override = material
	add_child(marker)
	marker.global_position = _door_point(door)
	markers.append(marker)


func _door_point(door: Dictionary) -> Vector3:
	var side := String(door.get("cell_a", ""))
	var port := String(door.get("port_a", ""))
	var point := _cell_center(side)
	var spec: Dictionary = assembly.specs.get(side, {})
	for doorway: Dictionary in spec.get("doorways", []):
		if String(doorway.get("port_id", "")) == port:
			var xz: Array = doorway.get("pos_xz", [])
			if xz.size() == 2:
				point = Vector3(float(xz[0]), float(point.y) + MARKER_HEIGHT_M,
					float(xz[1]))
			break
	return point


func _install_proxy() -> void:
	proxy = Node3D.new()
	proxy.name = "LoopinessProxyLandmark"
	proxy.set_meta("loopiness_proxy", PROXY_ID)
	var mesh := MeshInstance3D.new()
	mesh.name = "ProxyMesh"
	var cylinder := CylinderMesh.new()
	cylinder.top_radius = PROXY_RADIUS_M
	cylinder.bottom_radius = PROXY_RADIUS_M
	cylinder.height = PROXY_HEIGHT_M
	cylinder.radial_segments = 12
	mesh.mesh = cylinder
	mesh.position.y = PROXY_HEIGHT_M * 0.5
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.albedo_color = Color(0.82, 0.78, 0.62, 1.0)
	mesh.material_override = material
	proxy.add_child(mesh)
	var body := StaticBody3D.new()
	body.name = "ProxyCollider"
	body.position.y = PROXY_HEIGHT_M * 0.5
	var shape := CollisionShape3D.new()
	var cylinder_shape := CylinderShape3D.new()
	cylinder_shape.radius = PROXY_RADIUS_M
	cylinder_shape.height = PROXY_HEIGHT_M
	shape.shape = cylinder_shape
	body.add_child(shape)
	proxy.add_child(body)
	add_child(proxy)
	proxy.global_position = _proxy_position(PROXY_CELL)


func _proxy_transform(cell_id: String) -> Array:
	var point := _proxy_position(cell_id)
	return [snappedf(point.x, 0.001), snappedf(point.y, 0.001),
		snappedf(point.z, 0.001)]


func _proxy_position(cell_id: String) -> Vector3:
	var point := _cell_center(cell_id)
	if cell_id == PROXY_CELL:
		point += PROXY_SOURCE_OFFSET
	return point


func _cell_center(cell_id: String) -> Vector3:
	for cell: Dictionary in map.get("cells", []):
		if String(cell.get("cell_id", "")) != cell_id:
			continue
		var floor_y := float(cell.get("floor_y", 0.0))
		var points: Array = cell.get("envelope_xz", [])
		if points.is_empty():
			return Vector3(0.0, floor_y, 0.0)
		var total := Vector2.ZERO
		for point: Array in points:
			if point.size() >= 2:
				total += Vector2(float(point[0]), float(point[1]))
		var center := total / float(points.size())
		return Vector3(center.x, floor_y, center.y)
	return Vector3.ZERO


func _cell_exists(cell_id: String) -> bool:
	for cell: Dictionary in map.get("cells", []):
		if String(cell.get("cell_id", "")) == cell_id:
			return true
	return false


func _connect_door_runtime() -> void:
	var runtime: Node = assembly.get_meta("maze_door_runtime", null) \
		if assembly.has_meta("maze_door_runtime") else null
	if runtime == null or mode != "B":
		return
	if runtime.has_signal("door_latched"):
		runtime.door_latched.connect(_on_door_latched)
	if runtime.has_signal("door_rerolled"):
		runtime.door_rerolled.connect(_on_door_rerolled)
	if runtime.has_signal("door_opened"):
		runtime.door_opened.connect(_on_door_opened)


func _on_door_latched(_threshold: String) -> void:
	_relay_last_door_event()


func _on_door_rerolled(threshold: String) -> void:
	_log_door_trigger(threshold)
	_relay_last_door_event()


func _on_door_opened(threshold: String) -> void:
	_log_door_trigger(threshold)
	_relay_last_door_event()


func _log_door_trigger(threshold: String) -> void:
	if door_triggers_logged.has(threshold):
		return
	door_triggers_logged[threshold] = true
	var from_cell := _other_side(threshold)
	log.append_trigger("player_opened_door", current_cell, from_cell,
		_visibility(current_cell, ""))


func _other_side(threshold: String) -> String:
	var door := DOORS.door_by_threshold(assembly.door_plan_data(), threshold)
	if door.is_empty():
		return previous_cell
	var left := String(door.get("cell_a", ""))
	var right := String(door.get("cell_b", ""))
	return right if current_cell == left else left


func _relay_last_door_event() -> void:
	var runtime: Node = assembly.get_meta("maze_door_runtime", null) \
		if assembly.has_meta("maze_door_runtime") else null
	if runtime == null:
		return
	var records: Array = runtime.get("door_events")
	if records.size() <= door_events_seen:
		return
	door_events_seen = records.size()
	note_door_event(records[records.size() - 1] as Dictionary)
