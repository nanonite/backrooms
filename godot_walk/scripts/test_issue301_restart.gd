extends SceneTree

## Headless checks for #301: R starts a fresh run.
##
## godot4 --headless --path godot_walk --script res://scripts/test_issue301_restart.gd \
##   [--out=res://evidence/2026-11-24-issue-301/runtime_issue301.json]
##
## A fresh run means the same map, the same seed and the same attempt, with every
## runtime overlay back at its load state: the exit driver's run log and end card,
## the door leaves and their events, the re-roll derived rooms, the follower's
## visits and edits, the cue log and the loopiness experiment. The run log
## continues under a new run id.
##
## Each scenario mutates the live state, ends the run when the scenario is the
## "after run end" one, presses R, and compares the full runtime snapshot with a
## second assembly that was loaded from the same files and never touched.

const ASSEMBLY := preload("res://scripts/generative_map_assembly.gd")

const MAP_2060 := "res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json"
const ROOMS_2060 := "res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json"
## gmap-32 is a committed map where the walking gate latches c00|c01 and the
## later open accepts a re-roll, so the door and derived-room reset paths run
## there. The operator map 2060 keeps the walking scenario.
const MAP_32 := "res://room_catalog/generative_maps/gmap-32-gmap-0.13.0.json"
const ROOMS_32 := "res://room_catalog/shape_rooms/gmap-32-gmap-0.13.0/index.json"
const EYE_HEIGHT_M := 0.6
## Long enough for the player to settle on the floor, so comparing a restarted
## pose with a freshly loaded one does not depend on one frame of gravity.
const SETTLE_FRAMES := 20

var failures: Array[String] = []
var map: Dictionary = {}
var log_serial := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var map_path := ASSEMBLY.argument("--map=")
	if map_path.is_empty():
		map_path = MAP_2060
	var rooms_path := ASSEMBLY.argument("--rooms=")
	if rooms_path.is_empty():
		rooms_path = ROOMS_2060
	var document: Variant = ASSEMBLY.load_json(map_path)
	if not document is Dictionary:
		_fail("cannot read %s" % map_path)
		quit(1)
		return
	map = document
	var sha_before := _sha256(map_path)
	var sha32_before := _sha256(MAP_32)
	var report := {
		"issue": 301,
		"map": map_path,
		"rooms": rooms_path,
		"map_id": String(map.get("map_id", "")),
		"seed": int(map.get("seed", 0)),
		"attempt": int(map.get("attempt", 0)),
		"mid_run": await _scenario_mid_run(map_path, rooms_path),
		"after_end": await _scenario_after_end(map_path, rooms_path),
		"loopiness_a1": await _scenario_loopiness("A1", map_path, rooms_path),
		"loopiness_c": await _scenario_loopiness("C", map_path, rooms_path),
		"door_reroll": await _scenario_door_reroll(),
	}
	report["map_sha256_before"] = sha_before
	report["map_sha256_after"] = _sha256(map_path)
	_expect(report.map_sha256_after == sha_before, "the map file changed")
	report["map32_sha256_before"] = sha32_before
	report["map32_sha256_after"] = _sha256(MAP_32)
	_expect(report.map32_sha256_after == sha32_before, "the gmap-32 map file changed")
	report["failures"] = failures
	_write_report(report)
	print("ISSUE301_RESTART: %s mid_run=%s after_end=%s loopiness_a1=%s loopiness_c=%s door_reroll=%s map=%s" % [
		"PASS" if failures.is_empty() else "FAIL",
		_ok(report.mid_run), _ok(report.after_end), _ok(report.loopiness_a1),
		_ok(report.loopiness_c), _ok(report.door_reroll),
		"unchanged" if report.map_sha256_after == sha_before else "CHANGED"])
	quit(0 if failures.is_empty() else 1)


static func _ok(value: Variant) -> String:
	if value is Dictionary and bool((value as Dictionary).get("ok", false)):
		return "ok"
	return "FAIL"


## R during a live run: mutate, press R without ending the run.
func _scenario_mid_run(map_path: String, rooms_path: String) -> Dictionary:
	var start_failures := failures.size()
	var fresh := await _build(map_path, rooms_path, "")
	await _settle()
	var fresh_snapshot := _snapshot(fresh)
	await _release(fresh)
	var live := await _build(map_path, rooms_path, "")
	await _settle()
	var mutation := await _mutate(live)
	_expect(fresh_snapshot != _snapshot(live), "mid-run: the mutation changed nothing")
	var before_restart := _snapshot(live)
	var old_run_id := String(live.run_id)
	var restart := _press_r(live)
	_expect(bool(restart.get("ok", false)), "mid-run: R did not restart the run")
	await _settle()
	var restarted := _snapshot(live)
	_assert_equals("mid-run", restarted, fresh_snapshot)
	_assert_new_run("mid-run", live, old_run_id)
	_expect(String(live.run_id) != old_run_id, "mid-run: the run id did not change")
	_expect(_same_seed(live, before_restart), "mid-run: the seed or attempt advanced")
	var new_run_id := String(live.run_id)
	await _release(live)
	return {"ok": failures.size() == start_failures, "mutation": mutation,
		"run_id": new_run_id, "previous_run_id": old_run_id}


## R after the run ended: the reported operator case.
func _scenario_after_end(map_path: String, rooms_path: String) -> Dictionary:
	var start_failures := failures.size()
	var fresh := await _build(map_path, rooms_path, "")
	await _settle()
	var fresh_snapshot := _snapshot(fresh)
	await _release(fresh)
	var live := await _build(map_path, rooms_path, "")
	await _settle()
	var mutation := await _mutate(live)
	var exit_runtime: Node = live.run_runtime("maze_exit_runtime")
	var card: Dictionary = exit_runtime.force_end()
	_expect(not card.is_empty(), "after-end: force_end returned no card")
	_expect(bool(exit_runtime.ended), "after-end: the run did not end")
	_expect(bool(exit_runtime.end_card.shown), "after-end: the end card is hidden")
	_expect(exit_runtime.run_log.size() > 0, "after-end: the run log is empty")
	var old_run_id := String(live.run_id)
	var restart := _press_r(live)
	_expect(bool(restart.get("ok", false)), "after-end: R did not restart the run")
	await _settle()
	var restarted := _snapshot(live)
	_assert_equals("after-end", restarted, fresh_snapshot)
	_expect(not bool(exit_runtime.ended), "after-end: the restarted run is still ended")
	_expect(not bool(exit_runtime.end_card.shown), "after-end: the end card is still shown")
	_expect(exit_runtime.run_log.size() > 0 or live.player == null,
		"after-end: the fresh run wrote no log record")
	_assert_new_run("after-end", live, old_run_id)
	_expect(String(live.run_id) != old_run_id, "after-end: the run id did not change")
	var new_run_id := String(live.run_id)
	await _release(live)
	return {"ok": failures.size() == start_failures, "mutation": mutation,
		"card": card, "run_id": new_run_id, "previous_run_id": old_run_id}


## Loopiness A1/C: an experiment change must be put back and the visit state
## dropped on restart. A fresh load keeps its append-only log, so the log length
## is not part of the compared state; the derived state is.
func _scenario_loopiness(mode: String, map_path: String, rooms_path: String) -> Dictionary:
	var start_failures := failures.size()
	var fresh := await _build(map_path, rooms_path, mode)
	await _settle()
	var fresh_snapshot := _snapshot(fresh)
	await _release(fresh)
	var live := await _build(map_path, rooms_path, mode)
	await _settle()
	var experiment: Node = live.run_runtime("maze_loopiness_experiment")
	_expect(experiment != null, "loopiness %s: no experiment node" % mode)
	if experiment == null:
		await _release(live)
		return {"ok": false}
	if mode == "A1":
		for entry: Array in _route_a1():
			experiment.observe_entry(String(entry[0]), String(entry[1]))
		_expect(experiment.mutation_count() > 0, "A1: no experiment mutation")
		_expect(String(live.cell_surface_variants("c02").get("ceiling", "")) == "worn",
			"A1: c02 ceiling is not worn before the restart")
	else:
		for entry: Array in _route_c():
			experiment.observe_entry(String(entry[0]), String(entry[1]))
		_expect(experiment.mutation_count() > 0, "C: no experiment mutation")
		_expect(experiment.proxy_cell() == "c04", "C: the proxy did not move")
	var old_run_id := String(live.run_id)
	var restart := _press_r(live)
	_expect(bool(restart.get("ok", false)), "loopiness %s: R did not restart" % mode)
	await _settle()
	var restarted := _snapshot(live)
	_assert_equals("loopiness %s" % mode, restarted, fresh_snapshot)
	if mode == "A1":
		_expect(String(live.cell_surface_variants("c02").get("ceiling", "")) == "clean",
			"A1: the restarted c02 ceiling is not clean")
	else:
		_expect(experiment.proxy_cell() == "c00", "C: the proxy did not return to c00")
	_assert_new_run("loopiness %s" % mode, live, old_run_id)
	var new_run_id := String(live.run_id)
	await _release(live)
	return {"ok": failures.size() == start_failures, "mode": mode,
		"run_id": new_run_id, "previous_run_id": old_run_id}


## R after a real latch and accepted re-roll (gmap-32): the door leaves, the
## door log, the derived rooms and the re-roll epoch must all go back to the
## base map.
func _scenario_door_reroll() -> Dictionary:
	var start_failures := failures.size()
	var fresh := await _build(MAP_32, ROOMS_32, "")
	await _settle()
	var fresh_snapshot := _snapshot(fresh)
	await _release(fresh)
	var live := await _build(MAP_32, ROOMS_32, "")
	await _settle()
	var doors: Node = live.run_runtime("maze_door_runtime")
	var rewire: Node = live.run_runtime("maze_rewire_runtime")
	var plan: Dictionary = live.door_plan_data()
	var crossings: Array = plan.get("eligible_crossings", [])
	_expect(not crossings.is_empty(), "gmap-32: no eligible crossing")
	if crossings.is_empty():
		await _release(live)
		return {"ok": false}
	var crossing: Dictionary = crossings[0]
	var threshold := String(crossing.get("threshold_id", ""))
	var to_cell := String(crossing.get("to_cell", ""))
	_expect(doors.force_latch(threshold, String(crossing.get("from_cell", "")), to_cell),
		"gmap-32: the first eligible crossing did not latch")
	_expect(doors.state_of(threshold) == "latched", "gmap-32: the door is not latched")
	_expect(doors.leaf_node(threshold) != null, "gmap-32: the latched door has no leaf")
	_expect(doors.open_door(threshold, to_cell), "gmap-32: the manual open failed")
	var epoch := int(rewire.get("branch_epoch"))
	var revisions: Dictionary = (rewire.get("passage_revisions") as Dictionary).duplicate(true)
	_expect(epoch > 0, "gmap-32: the open did not accept a re-roll")
	_expect(not revisions.is_empty(), "gmap-32: the re-roll derived no room")
	_expect(doors.door_events.size() >= 3, "gmap-32: the door log is missing events")
	var exit_runtime: Node = live.run_runtime("maze_exit_runtime")
	exit_runtime.force_end()
	var old_run_id := String(live.run_id)
	var restart := _press_r(live)
	_expect(bool(restart.get("ok", false)), "gmap-32: R did not restart the run")
	await _settle()
	var restarted := _snapshot(live)
	_assert_equals("door reroll", restarted, fresh_snapshot)
	_expect(int(rewire.get("branch_epoch")) == 0, "gmap-32: the re-roll epoch survived")
	_expect((rewire.get("passage_revisions") as Dictionary).is_empty(),
		"gmap-32: a derived passage revision survived")
	_expect(doors.door_events.is_empty(), "gmap-32: the door log survived")
	_expect(doors.leaves.is_empty(), "gmap-32: a door leaf survived")
	_assert_new_run("door reroll", live, old_run_id)
	var new_run_id := String(live.run_id)
	await _release(live)
	return {"ok": failures.size() == start_failures, "threshold": threshold,
		"epoch_before_restart": epoch, "derived_cells": revisions.size(),
		"run_id": new_run_id, "previous_run_id": old_run_id}


func _build(map_path: String, rooms_path: String, mode: String) -> Node3D:
	var document: Variant = ASSEMBLY.load_json(map_path)
	var room_specs := ASSEMBLY.load_specs(rooms_path)
	var assembly := ASSEMBLY.new()
	assembly.auto_start = false
	assembly.source_map_path = map_path
	root.add_child(assembly)
	assembly.assemble(document, room_specs)
	log_serial += 1
	var suffix := mode if not mode.is_empty() else "off"
	assembly.install_runtimes(mode, "user://issue301-%s-%d.jsonl" % [suffix, log_serial])
	await physics_frame
	return assembly


func _settle() -> void:
	for _frame in SETTLE_FRAMES:
		await physics_frame


## Move the player, earn a real follower edit, latch/re-roll a real door.
func _mutate(assembly: Node3D) -> Dictionary:
	var player: CharacterBody3D = assembly.player
	_expect(player != null, "the assembly has no player")
	if player == null:
		return {"ok": false}
	player.global_position += Vector3(1.25, 0.0, -0.75)
	player.rotation = Vector3(0.0, 0.8, 0.0)
	player.velocity = Vector3(0.3, 0.0, -0.2)
	var head := player.get_node_or_null("Head") as Node3D
	if head != null:
		head.rotation = Vector3(0.15, 0.0, 0.0)
	var follower: Node = assembly.run_runtime("maze_follower_runtime")
	for cell_id: String in _bfs_order(String(assembly.origin_cell)):
		await _move_player(assembly, player, cell_id)
		if follower != null and not follower.edit_events.is_empty():
			break
	var edits: int = 0 if follower == null else int(follower.edit_events.size())
	_expect(edits > 0, "the mutation route produced no follower edit")
	var door_state := _mutate_door(assembly)
	_expect(bool(door_state.get("ok", false)), "no door event was logged")
	var rewire_state := _dirty_rewire_state(assembly)
	_expect(bool(rewire_state.get("ok", false)), "no re-roll target to dirty")
	return {"ok": true, "follower_edits": edits, "door": door_state,
		"rewire": rewire_state}


## The current maps have no re-roll candidate that also passes the walking
## visibility gate, so the door crossing logs a rejected door_lock record. That
## rejected record is the live door re-roll state a restart must clear.
func _mutate_door(assembly: Node3D) -> Dictionary:
	var doors: Node = assembly.run_runtime("maze_door_runtime")
	if doors == null:
		return {"ok": false, "logged": false}
	var plan: Dictionary = assembly.door_plan_data()
	for crossing: Dictionary in plan.get("eligible_crossings", []):
		var threshold := String(crossing.get("threshold_id", ""))
		var from_cell := String(crossing.get("from_cell", ""))
		var to_cell := String(crossing.get("to_cell", ""))
		var before := int(doors.get("door_events").size())
		doors.force_latch(threshold, from_cell, to_cell)
		if int(doors.get("door_events").size()) > before:
			return {
				"ok": true, "logged": true, "threshold": threshold,
				"latched": doors.state_of(threshold) == "latched",
				"events": int(doors.get("door_events").size()),
			}
	return {"ok": false, "logged": false}


## Push the re-roll runtime into the shape an accepted re-roll leaves: a pending
## target, a block, an accepted threshold and a non-zero epoch and serial. The
## reset hook must drop every one of them, because the committed 2060 and 2027
## maps have no candidate that also passes the walking visibility gate.
func _dirty_rewire_state(assembly: Node3D) -> Dictionary:
	var rewire: Node = assembly.run_runtime("maze_rewire_runtime")
	var plan: Dictionary = assembly.door_plan_data()
	var crossings: Array = plan.get("eligible_crossings", [])
	if rewire == null or crossings.is_empty():
		return {"ok": false}
	var crossing: Dictionary = crossings[0]
	var threshold := String(crossing.get("threshold_id", ""))
	(rewire.get("blocked") as Dictionary)[threshold] = true
	(rewire.get("accepted_thresholds") as Dictionary)[threshold] = true
	(rewire.get("pending") as Dictionary)[threshold] = {
		"analysis": {}, "from_cell": String(crossing.get("from_cell", "")),
		"to_cell": String(crossing.get("to_cell", "")),
	}
	rewire.set("branch_epoch", 2)
	rewire.set("reroll_serial", 2)
	return {"ok": true, "threshold": threshold,
		"epoch": int(rewire.get("branch_epoch"))}


func _move_player(assembly: Node3D, player: CharacterBody3D, cell_id: String) -> void:
	var spec: Dictionary = assembly.specs[cell_id]
	var center := _center(spec)
	player.global_position = Vector3(center.x,
		float(spec.get("floor_y", 0.0)) + EYE_HEIGHT_M, center.y)
	await physics_frame
	await physics_frame


func _center(spec: Dictionary) -> Vector2:
	var largest: Array = spec.rects[0]
	for rect: Array in spec.rects:
		if _rect_area(rect) > _rect_area(largest):
			largest = rect
	return Vector2((float(largest[0]) + float(largest[2])) / 2.0,
		(float(largest[1]) + float(largest[3])) / 2.0)


static func _rect_area(rect: Array) -> float:
	return (float(rect[2]) - float(rect[0])) * (float(rect[3]) - float(rect[1]))


func _press_r(assembly: Node3D) -> Dictionary:
	var event := InputEventKey.new()
	event.keycode = KEY_R
	event.physical_keycode = KEY_R
	event.pressed = true
	event.echo = false
	assembly._unhandled_key_input(event)
	return {
		"ok": String(assembly.run_id) != "",
		"run_id": String(assembly.run_id),
		"ended": bool(assembly.run_runtime("maze_exit_runtime").get("ended")),
	}


## The full observable state of a run, minus the run ids (a restart mints a new
## one) and minus the loopiness append-only log length.
func _snapshot(assembly: Node3D) -> Dictionary:
	var exit_runtime: Node = assembly.run_runtime("maze_exit_runtime")
	var follower: Node = assembly.run_runtime("maze_follower_runtime")
	var doors: Node = assembly.run_runtime("maze_door_runtime")
	var rewire: Node = assembly.run_runtime("maze_rewire_runtime")
	var cues: Node = assembly.run_runtime("maze_follower_cues")
	var player: CharacterBody3D = assembly.player
	var result := {
		"seed": int(assembly.map.get("seed", 0)),
		"attempt": int(assembly.map.get("attempt", 0)),
		"origin_cell": String(assembly.origin_cell),
		"player": _player_snapshot(player),
		"exit": {
			"ended": bool(exit_runtime.get("ended")),
			"log": _without_run_ids(exit_runtime.get("run_log")),
			"card": exit_runtime.card(),
			"card_shown": bool(exit_runtime.end_card.shown),
			"card_shows": int(exit_runtime.end_card.show_count),
			"current_cell": String(exit_runtime.get("current_cell")),
		},
		"follower": {
			"enabled": bool(follower.get("enabled")),
			"current_cell": String(follower.get("current_cell")),
			"last_edited_cell": String(follower.get("last_edited_cell")),
			"event_index": int(follower.get("event_index")),
			"visited": (follower.get("visited") as Array).duplicate(),
			"overrides": (follower.get("cell_overrides") as Dictionary).duplicate(true),
			"edits": _without_run_ids(follower.get("edit_events")),
		},
		"doors": doors.snapshot(),
		"rewire": rewire.snapshot(),
		"cues": _cues_snapshot(cues),
		"rooms": _rooms_snapshot(assembly),
		"visited_meta": assembly.get_meta("maze_visited_cells", []),
	}
	if assembly.has_meta("maze_loopiness_experiment"):
		var experiment: Node = assembly.run_runtime("maze_loopiness_experiment")
		result["loopiness"] = {
			"mode": String(experiment.get("mode")),
			"enabled": bool(experiment.get("enabled")),
			"current_cell": String(experiment.get("current_cell")),
			"previous_cell": String(experiment.get("previous_cell")),
			"visited": (experiment.get("visited") as Array).duplicate(),
			"changed": bool(experiment.get("changed")),
			"last_change_empty": (experiment.get("last_change") as Dictionary).is_empty(),
			"proxy_cell": String(experiment.proxy_cell()),
			"marker_count": int(experiment.marker_count()),
			"door_events_seen": int(experiment.get("door_events_seen")),
			"door_triggers": (experiment.get("door_triggers_logged") as Dictionary).size(),
		}
	return result


func _player_snapshot(player: CharacterBody3D) -> Dictionary:
	if player == null:
		return {}
	var head := player.get_node_or_null("Head") as Node3D
	return {
		"position": _vector(player.global_position),
		"rotation": _vector(player.rotation),
		"velocity": _vector(player.velocity),
		"head_rotation": _vector(head.rotation) if head != null else [],
	}


## Cue state without the free-running clock and the audio bus snapshot, which a
## fresh load and a restart need not reproduce sample for sample.
func _cues_snapshot(cues: Node) -> Dictionary:
	if cues == null:
		return {}
	var audio: Node = cues.get("audio")
	var played := 0
	var visible_nodes := 0
	if audio != null:
		played = int((audio.get("played") as Array).size())
		visible_nodes = int(audio.visible_node_count())
	return {
		"enabled": bool(cues.get("enabled")),
		"current_cell": String(cues.get("current_cell")),
		"visit_count": int(cues.get("visit_count")),
		"next_allowed_s": snappedf(float(cues.get("next_allowed_s")), 0.001),
		"cue_count": int(cues.cue_events.size()),
		"pending": int((cues.get("pending_step") as Dictionary).size()),
		"played": played,
		"visible_nodes": visible_nodes,
	}


func _rooms_snapshot(assembly: Node3D) -> Dictionary:
	var result := {}
	var cell_ids: Array = assembly.rooms.keys()
	cell_ids.sort()
	for cell_id: String in cell_ids:
		var room: Node3D = assembly.room_node(cell_id)
		if room == null:
			continue
		result[cell_id] = {
			"name": String(room.name),
			"position": _vector(room.position),
			"rotation": _vector(room.rotation),
			"reverb": assembly.room_reverb_enabled(cell_id),
			"wear": assembly.cell_wear(cell_id),
			"variants": assembly.cell_surface_variants(cell_id),
			"lamp_states": assembly.cell_light_states(cell_id),
			"lamp_seeds": assembly.cell_lamp_flicker_seeds(cell_id),
		}
	return result


func _without_run_ids(value: Variant) -> Array:
	var result: Array = []
	if not value is Array:
		return result
	for raw: Variant in value:
		if not raw is Dictionary:
			result.append(raw)
			continue
		var record: Dictionary = (raw as Dictionary).duplicate(true)
		record.erase("run_id")
		result.append(record)
	return result


static func _vector(value: Vector3) -> Array:
	return [snappedf(value.x, 0.001), snappedf(value.y, 0.001),
		snappedf(value.z, 0.001)]


func _assert_equals(scenario: String, restarted: Dictionary,
		fresh: Dictionary) -> void:
	if JSON.stringify(restarted, "\t", true) == JSON.stringify(fresh, "\t", true):
		return
	for key: String in fresh:
		if JSON.stringify(fresh[key], "\t", true) \
				!= JSON.stringify(restarted.get(key), "\t", true):
			_fail("%s: %s differs from a fresh load (%s)" % [
				scenario, key, _first_difference(fresh[key], restarted.get(key), key)])


## The first differing leaf of two snapshot values, for a readable failure.
func _first_difference(left: Variant, right: Variant, path: String) -> String:
	if left is Dictionary and right is Dictionary:
		var left_dict: Dictionary = left
		var right_dict: Dictionary = right
		var keys: Array = left_dict.keys()
		for key: Variant in right_dict.keys():
			if not keys.has(key):
				keys.append(key)
		keys.sort()
		for key: Variant in keys:
			if not left_dict.has(key):
				return "%s/%s missing on the fresh side" % [path, key]
			if not right_dict.has(key):
				return "%s/%s missing on the restarted side" % [path, key]
			var nested := _first_difference(left_dict[key], right_dict[key],
				"%s/%s" % [path, key])
			if not nested.is_empty():
				return nested
		return ""
	if left is Array and right is Array:
		var left_array: Array = left
		var right_array: Array = right
		if left_array.size() != right_array.size():
			return "%s size %d != %d" % [path, left_array.size(), right_array.size()]
		for index in left_array.size():
			var nested := _first_difference(left_array[index], right_array[index],
				"%s[%d]" % [path, index])
			if not nested.is_empty():
				return nested
		return ""
	if str(left) != str(right):
		return "%s fresh=%s restarted=%s" % [path, str(left), str(right)]
	return ""


func _assert_new_run(scenario: String, assembly: Node3D, old_run_id: String) -> void:
	var exit_runtime: Node = assembly.run_runtime("maze_exit_runtime")
	var new_run_id := String(assembly.run_id)
	_expect(not new_run_id.is_empty(), "%s: the restarted run id is empty" % scenario)
	_expect(new_run_id != old_run_id, "%s: the run id did not change" % scenario)
	var records: Array = exit_runtime.get("run_log")
	_expect(records.size() > 0, "%s: the restarted run wrote no log record" % scenario)
	for record: Dictionary in records:
		_expect(String(record.get("run_id", "")) == new_run_id,
			"%s: a run log record carries another run id" % scenario)
	_expect(String(assembly.get_meta("run_id", "")) == new_run_id,
		"%s: the run id meta is stale" % scenario)


func _same_seed(assembly: Node3D, snapshot: Dictionary) -> bool:
	return int(assembly.map.get("seed", 0)) == int(snapshot.get("seed", -1)) \
		and int(assembly.map.get("attempt", 0)) == int(snapshot.get("attempt", -1))


func _bfs_order(start: String) -> Array[String]:
	var cells := {}
	for cell: Dictionary in map.get("cells", []):
		if String(cell.get("role", "")) != "void":
			cells[String(cell.cell_id)] = cell
	var graph := {}
	for cell_id: String in cells:
		graph[cell_id] = []
	for edge: Dictionary in map.get("edges", []):
		if not ["direct", "closed_visible"].has(String(edge.get("connector", ""))):
			continue
		var left := String(edge.get("from", "")).get_slice(":", 0)
		var right := String(edge.get("to", "")).get_slice(":", 0)
		if left != right and graph.has(left) and graph.has(right):
			(graph[left] as Array).append(right)
			(graph[right] as Array).append(left)
	for cell_id: String in graph:
		(graph[cell_id] as Array).sort()
	var order: Array[String] = []
	if not graph.has(start):
		return order
	var seen := {start: true}
	var queue: Array[String] = [start]
	var head := 0
	while head < queue.size():
		var current := queue[head]
		head += 1
		order.append(current)
		for neighbour: String in graph[current]:
			if seen.has(neighbour):
				continue
			seen[neighbour] = true
			queue.append(neighbour)
	return order


## The #299 approved A1 route: both targets seen, then an entry with both hidden.
func _route_a1() -> Array:
	return [["c00", ""], ["c02", "c00"], ["c00", "c02"], ["c01", "c00"],
		["c03", "c01"], ["dp00", "c03"], ["c06", "dp00"], ["c11", "c06"],
		["c06", "c11"], ["dp00", "c06"], ["c03", "dp00"]]


## The #299 approved C route: c00 seen, c04 hidden on the later entry.
func _route_c() -> Array:
	return [["c00", ""], ["c01", "c00"], ["c03", "c01"], ["dp00", "c03"],
		["c06", "dp00"], ["c11", "c06"]]


func _release(assembly: Node3D) -> void:
	root.remove_child(assembly)
	assembly.free()
	await physics_frame


func _sha256(path: String) -> String:
	var absolute := ProjectSettings.globalize_path(path)
	if not FileAccess.file_exists(absolute):
		return ""
	return FileAccess.get_sha256(absolute)


func _write_report(report: Dictionary) -> void:
	var out := ASSEMBLY.argument("--out=")
	if out.is_empty():
		return
	var absolute := ProjectSettings.globalize_path(out)
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		_fail("cannot write runtime report: %s" % out)
		return
	file.store_string(JSON.stringify(report, "\t", true) + "\n")


func _expect(condition: bool, message: String) -> void:
	if not condition:
		_fail(message)


func _fail(message: String) -> void:
	failures.append(message)
	push_error("ISSUE301: %s" % message)
