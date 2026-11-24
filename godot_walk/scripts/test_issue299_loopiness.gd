extends SceneTree

## Headless checks for the #299 loopiness walk prototype.
## godot4 --headless --path godot_walk --script res://scripts/test_issue299_loopiness.gd \
##   [-- --out-dir=user://issue299_loopiness_test]
##
## The checks write their scratch logs and report to ``user://`` by default; a
## requested out-dir inside the project tree (``res://``) is refused so a run
## never rewrites the committed evidence under
## ``res://evidence/2026-11-24-issue-299``.  The checks drive cell entries
## directly through ``observe_entry`` so the
## "saw it" predicate is exercised without a simulated walk.  They assert:
##   * A0 writes the two observation triggers and no mutation;
##   * A1 fires only after both rooms were seen and both are hidden, logs one
##     surface change, and is reversible by a repair and by replay without it;
##   * B reports exactly the two usable 279 crossings, marks their doors, and
##     changes no rule;
##   * C moves the proxy only after c00 and c04 are hidden, and is reversible;
##   * mode "" (flag off) installs nothing.

const ASSEMBLY := preload("res://scripts/generative_map_assembly.gd")
const LOOPINESS := preload("res://scripts/maze_loopiness_experiment.gd")
const DOORS := preload("res://scripts/maze_doors.gd")
const FOLLOWER := preload("res://scripts/maze_follower_runtime.gd")

const MAP_2060 := "res://room_catalog/generative_maps/gmap-2060-gmap-0.14.0.json"
const ROOMS_2060 := "res://room_catalog/shape_rooms/gmap-2060-gmap-0.14.0/index.json"
const MAP_279 := "res://room_catalog/generative_maps/gmap-279-gmap-0.13.0.json"
const ROOMS_279 := "res://room_catalog/shape_rooms/gmap-279-gmap-0.13.0/index.json"
const DEFAULT_OUT_DIR := "user://issue299_loopiness_test"

var failures: Array[String] = []
var out_dir := ""
var map_2060: Dictionary = {}
var specs_2060: Dictionary = {}
var map_279: Dictionary = {}
var specs_279: Dictionary = {}


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	out_dir = _scratch_out_dir(ASSEMBLY.argument("--out-dir="))
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out_dir))
	var loaded_2060: Variant = ASSEMBLY.load_json(MAP_2060)
	var loaded_279: Variant = ASSEMBLY.load_json(MAP_279)
	if not loaded_2060 is Dictionary or not loaded_279 is Dictionary:
		_fail("cannot read the two experiment maps")
		quit(1)
		return
	map_2060 = loaded_2060
	map_279 = loaded_279
	specs_2060 = ASSEMBLY.load_specs(ROOMS_2060)
	specs_279 = ASSEMBLY.load_specs(ROOMS_279)
	var hash_2060 := _file_sha256(MAP_2060)
	var hash_279 := _file_sha256(MAP_279)
	var report := {
		"issue": 299,
		"maps": {"2060": map_2060.map_id, "279": map_279.map_id},
		"flag": _check_flag_helpers(),
		"a0": await _check_a0(),
		"a1": await _check_a1(),
		"b": await _check_b(),
		"c": await _check_c(),
		"flag_off": await _check_flag_off(),
	}
	report["map_sha256_2060_before"] = hash_2060
	report["map_sha256_2060_after"] = _file_sha256(MAP_2060)
	report["map_sha256_279_before"] = hash_279
	report["map_sha256_279_after"] = _file_sha256(MAP_279)
	_expect(report.map_sha256_2060_after == hash_2060, "the 2060 map file changed")
	_expect(report.map_sha256_279_after == hash_279, "the 279 map file changed")
	report["failures"] = failures
	_write_report(report)
	print("ISSUE299_LOOPINESS: %s a0=%s a1=%s b=%s c=%s flag_off=%s map_2060=%s map_279=%s" % [
		"PASS" if failures.is_empty() else "FAIL",
		"ok" if bool(report.a0.get("ok", false)) else "FAIL",
		"ok" if bool(report.a1.get("ok", false)) else "FAIL",
		"ok" if bool(report.b.get("ok", false)) else "FAIL",
		"ok" if bool(report.c.get("ok", false)) else "FAIL",
		"ok" if bool(report.flag_off.get("ok", false)) else "FAIL",
		"unchanged" if report.map_sha256_2060_after == hash_2060 else "CHANGED",
		"unchanged" if report.map_sha256_279_after == hash_279 else "CHANGED"])
	quit(0 if failures.is_empty() else 1)


## The test only writes scratch data: refuse an out-dir inside the project tree
## so a run can never rewrite the committed evidence files.
func _scratch_out_dir(requested: String) -> String:
	var candidate := requested.strip_edges()
	if candidate.is_empty():
		return DEFAULT_OUT_DIR
	var project_root := ProjectSettings.globalize_path("res://")
	var global_candidate := ProjectSettings.globalize_path(candidate)
	if global_candidate.begins_with(project_root):
		print("ISSUE299: refusing out-dir %s inside the project tree; using %s" %
			[candidate, DEFAULT_OUT_DIR])
		return DEFAULT_OUT_DIR
	return candidate


func _check_flag_helpers() -> Dictionary:
	var empty_args := PackedStringArray()
	var result := {
		"off": LOOPINESS.mode_from_args(empty_args) == "",
		"a0": LOOPINESS.mode_from_args(PackedStringArray(["--loopiness=A0"])) == "A0",
		"a1": LOOPINESS.mode_from_args(PackedStringArray(["--loopiness=A1"])) == "A1",
		"b": LOOPINESS.mode_from_args(PackedStringArray(["--loopiness=B"])) == "B",
		"c": LOOPINESS.mode_from_args(PackedStringArray(["--loopiness=C"])) == "C",
		"c_proxy": LOOPINESS.mode_from_args(PackedStringArray(["--loopiness=C-proxy"])) == "C",
		"invalid": LOOPINESS.mode_from_args(PackedStringArray(["--loopiness=Z"])) == "",
		"default_log_off": LOOPINESS.log_path_from_args(empty_args, "") == "",
	}
	for key: String in result:
		_expect(bool(result[key]), "flag helper %s failed" % key)
	return result


func _check_a0() -> Dictionary:
	var start_failures := failures.size()
	var assembly := await _build(map_2060, specs_2060, MAP_2060)
	var experiment: Variant = _install(assembly, "A0", "loopiness-A0-test.jsonl")
	if experiment == null:
		_fail("A0 did not install")
		_release(assembly)
		return {"ok": false}
	for entry: Array in _route_a0():
		experiment.observe_entry(String(entry[0]), String(entry[1]))
	var triggers: Array = experiment.log.trigger_events()
	_expect(triggers.size() == 2, "A0 wrote %d triggers, expected 2" % triggers.size())
	_expect(experiment.mutation_count() == 0, "A0 wrote a mutation")
	_expect(experiment.validate_log_chain().ok, "A0 log chain is broken")
	var seen := {}
	for event: Dictionary in triggers:
		seen[String((event.get("trigger", {}) as Dictionary).get("player_cell", ""))] = true
	_expect(seen.has("c02") and seen.has("c11"), "A0 did not observe c02 and c11")
	var result := {"ok": failures.size() == start_failures,
		"triggers": triggers.size(), "mutations": experiment.mutation_count(),
		"log": experiment.log.path}
	_release(assembly)
	return result


func _check_a1() -> Dictionary:
	var start_failures := failures.size()
	var only_c11 := await _build(map_2060, specs_2060, MAP_2060)
	var early: Variant = _install(only_c11, "A1", "loopiness-A1-negative-c11-test.jsonl")
	for entry: Array in [["c00", ""], ["c01", "c00"], ["c03", "c01"],
			["dp00", "c03"], ["c06", "dp00"], ["c11", "c06"]]:
		early.observe_entry(String(entry[0]), String(entry[1]))
	_expect(early.mutation_count() == 0, "A1 fired after seeing only c11")
	_release(only_c11)

	var only_c02 := await _build(map_2060, specs_2060, MAP_2060)
	var order: Variant = _install(only_c02, "A1", "loopiness-A1-negative-c02-test.jsonl")
	for entry: Array in [["c00", ""], ["c02", "c00"], ["c00", "c02"],
			["c01", "c00"], ["c03", "c01"]]:
		order.observe_entry(String(entry[0]), String(entry[1]))
	_expect(order.mutation_count() == 0, "A1 fired after seeing only c02")
	_release(only_c02)

	var assembly := await _build(map_2060, specs_2060, MAP_2060)
	var experiment: Variant = _install(assembly, "A1", "loopiness-A1-test.jsonl")
	for entry: Array in _route_a1_full():
		experiment.observe_entry(String(entry[0]), String(entry[1]))
	var mutations: Array = experiment.log.mutation_events()
	_expect(mutations.size() == 1, "A1 wrote %d mutations, expected 1" % mutations.size())
	_expect(experiment.trigger_count() == 1, "A1 wrote an unexpected trigger count")
	var applied: Dictionary = assembly.cell_surface_variants("c02")
	_expect(String(applied.get("ceiling", "")) == "worn", "A1 did not wear the c02 ceiling")
	var event: Dictionary = mutations[0] if not mutations.is_empty() else {}
	_expect(String(event.get("target", {}).get("cell_id", "")) == "c02",
		"A1 target is not c02")
	var change: Dictionary = event.get("change", {})
	_expect(String(change.get("class", "")) == "surface_variant",
		"A1 change class is not surface_variant")
	_expect(String((change.get("before", {}) as Dictionary).get("ceiling", "")) == "clean",
		"A1 before ceiling is not clean")
	_expect(String((change.get("after", {}) as Dictionary).get("ceiling", "")) == "worn",
		"A1 after ceiling is not worn")
	_expect(experiment.validate_log_chain().ok, "A1 log chain is broken")
	_expect(experiment.state_hash_without_experiment_changes() ==
		experiment.log.initial_state_hash(), "A1 is not reversible by replay")
	var repair: Dictionary = experiment.revert_last_change()
	_expect(bool(repair.get("ok", false)), "A1 revert refused")
	var restored: Dictionary = assembly.cell_surface_variants("c02")
	_expect(String(restored.get("ceiling", "")) == "clean", "A1 revert left the ceiling worn")
	_expect(experiment.validate_log_chain().ok, "A1 repair broke the log chain")
	_expect(experiment.state_hash_without_experiment_changes() ==
		experiment.log.initial_state_hash(), "A1 stayed irreversible after repair")
	var result := {"ok": failures.size() == start_failures,
		"triggers": experiment.trigger_count(),
		"mutations": experiment.mutation_count(),
		"repaired": bool(repair.get("ok", false)),
		"log": experiment.log.path}
	_release(assembly)
	return result


func _check_b() -> Dictionary:
	var start_failures := failures.size()
	var assembly := await _build(map_279, specs_279, MAP_279)
	var plan_before: Dictionary = (assembly.door_plan_data() as Dictionary).duplicate(true)
	var experiment: Variant = _install(assembly, "B", "loopiness-B-test.jsonl")
	if experiment == null:
		_fail("B did not install")
		_release(assembly)
		return {"ok": false}
	_expect(int(experiment.findability.get("eligible_count", -1)) == 3,
		"B eligible crossing count changed")
	_expect(int(experiment.findability.get("usable_count", -1)) == 2,
		"B usable crossing count is not 2")
	var crossings: Array = experiment.findability.get("usable_crossings", [])
	var thresholds := {}
	for crossing: Dictionary in crossings:
		thresholds[String(crossing.get("threshold_id", ""))] = true
	_expect(thresholds.has("c06|c11"), "B missed the c06 -> c11 usable crossing")
	_expect(thresholds.has("c02|c11"), "B missed the c11 -> c02 usable crossing")
	_expect(experiment.marker_count() == 2, "B did not mark both usable doors")
	_expect(experiment.mutation_count() == 0, "B changed the run before a door opened")
	var plan_after: Dictionary = assembly.door_plan_data() as Dictionary
	_expect(int((plan_after.get("stats", {}) as Dictionary).get("eligible_crossings", -1)) ==
		int((plan_before.get("stats", {}) as Dictionary).get("eligible_crossings", -2)),
		"B changed the door eligibility rule")
	var door: Dictionary = DOORS.door_by_threshold(plan_after, "c06|c11")
	var lock: Dictionary = DOORS.lock_event(door, "c06", "c11", 1,
		{"player_cell": "c11", "target_hidden": true, "visible_cells": ["c11"]})
	var logged: Dictionary = experiment.note_door_event(lock)
	_expect(not logged.is_empty(), "B refused to relay a door_lock record")
	_expect(experiment.mutation_count() == 1, "B did not log the relayed door_lock")
	_expect(experiment.validate_log_chain().ok, "B log chain is broken")
	var result := {"ok": failures.size() == start_failures,
		"eligible": int(experiment.findability.get("eligible_count", 0)),
		"usable": int(experiment.findability.get("usable_count", 0)),
		"markers": experiment.marker_count(),
		"usable_crossings": crossings,
		"log": experiment.log.path}
	_release(assembly)
	return result


func _check_c() -> Dictionary:
	var start_failures := failures.size()
	var visible_destination := await _build(map_2060, specs_2060, MAP_2060)
	var early: Variant = _install(visible_destination, "C", "loopiness-C-negative-test.jsonl")
	for entry: Array in [["c00", ""], ["c01", "c00"], ["c03", "c01"], ["c04", "c03"]]:
		early.observe_entry(String(entry[0]), String(entry[1]))
	_expect(early.mutation_count() == 0,
		"C fired while the destination c04 was the current cell")
	_release(visible_destination)

	var assembly := await _build(map_2060, specs_2060, MAP_2060)
	var experiment: Variant = _install(assembly, "C", "loopiness-C-test.jsonl")
	if experiment.proxy == null:
		_fail("C did not build the proxy landmark")
	for entry: Array in _route_c():
		experiment.observe_entry(String(entry[0]), String(entry[1]))
	var mutations: Array = experiment.log.mutation_events()
	_expect(mutations.size() == 1, "C wrote %d mutations, expected 1" % mutations.size())
	_expect(experiment.proxy_cell() == "c04", "C did not move the proxy to c04")
	var event: Dictionary = mutations[0] if not mutations.is_empty() else {}
	_expect(String(event.get("target", {}).get("cell_id", "")) == "c00",
		"C target is not c00")
	var change: Dictionary = event.get("change", {})
	_expect(String(change.get("class", "")) == "landmark_move",
		"C change class is not landmark_move")
	_expect(String((change.get("after", {}) as Dictionary).get("cell_id", "")) == "c04",
		"C after cell is not c04")
	_expect(experiment.validate_log_chain().ok, "C log chain is broken")
	_expect(experiment.state_hash_without_experiment_changes() ==
		experiment.log.initial_state_hash(), "C is not reversible by replay")
	var repair: Dictionary = experiment.revert_last_change()
	_expect(bool(repair.get("ok", false)), "C revert refused")
	_expect(experiment.proxy_cell() == "c00", "C revert did not return the proxy to c00")
	_expect(experiment.validate_log_chain().ok, "C repair broke the log chain")
	_expect(experiment.state_hash_without_experiment_changes() ==
		experiment.log.initial_state_hash(), "C stayed irreversible after repair")
	var result := {"ok": failures.size() == start_failures,
		"triggers": experiment.trigger_count(),
		"mutations": experiment.mutation_count(),
		"proxy_cell_after_revert": experiment.proxy_cell(),
		"repaired": bool(repair.get("ok", false)),
		"log": experiment.log.path}
	_release(assembly)
	return result


func _check_flag_off() -> Dictionary:
	var start_failures := failures.size()
	var assembly := await _build(map_2060, specs_2060, MAP_2060)
	var follower := FOLLOWER.new()
	follower.name = "FlagOffFollower"
	assembly.add_child(follower)
	follower.enabled = true
	assembly.set_meta("maze_follower_runtime", follower)
	var experiment: Node = assembly.install_loopiness_runtime("", "")
	_expect(experiment == null, "the empty flag installed an experiment driver")
	_expect(follower.enabled, "the empty flag disabled the follower")
	_expect(not assembly.has_meta("maze_loopiness_experiment"),
		"the empty flag left an experiment meta")
	_expect(assembly.get_node_or_null("MazeLoopinessExperiment") == null,
		"the empty flag left an experiment node")
	var selected: Node = assembly.install_loopiness_runtime("A1",
		out_dir.path_join("loopiness-flag-on-test.jsonl"))
	_expect(selected != null, "A1 did not install when selected")
	_expect(not follower.enabled, "a selected mode did not disable the follower")
	var result := {"ok": failures.size() == start_failures,
		"driver": experiment != null,
		"follower_after_off": true,
		"follower_after_on": follower.enabled,
		"markers": 0}
	_release(assembly)
	return result


func _install(assembly: Node3D, mode: String, log_name: String) -> Variant:
	var path := out_dir.path_join(log_name)
	if FileAccess.file_exists(path):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(path))
	var experiment: Node = assembly.install_loopiness_runtime(mode, path)
	_expect(experiment != null, "%s install returned null" % mode)
	return experiment


func _build(document: Dictionary, specs: Dictionary, map_path: String) -> Node3D:
	var assembly := ASSEMBLY.new()
	assembly.auto_start = false
	assembly.source_map_path = map_path
	root.add_child(assembly)
	assembly.assemble(document, specs)
	await physics_frame
	await physics_frame
	return assembly


func _release(assembly: Node3D) -> void:
	assembly.queue_free()


func _route_a0() -> Array:
	return [["c00", ""], ["c02", "c00"], ["c00", "c02"], ["c01", "c00"],
		["c03", "c01"], ["dp00", "c03"], ["c06", "dp00"], ["c11", "c06"]]


func _route_a1_full() -> Array:
	return [["c00", ""], ["c02", "c00"], ["c00", "c02"], ["c01", "c00"],
		["c03", "c01"], ["dp00", "c03"], ["c06", "dp00"], ["c11", "c06"],
		["c06", "c11"], ["dp00", "c06"], ["c03", "dp00"]]


func _route_c() -> Array:
	return [["c00", ""], ["c01", "c00"], ["c03", "c01"], ["dp00", "c03"],
		["c06", "dp00"], ["c11", "c06"]]


func _expect(condition: bool, message: String) -> void:
	if not condition:
		_fail(message)


func _fail(message: String) -> void:
	failures.append(message)
	push_error("ISSUE299: %s" % message)


func _file_sha256(path: String) -> String:
	var absolute := ProjectSettings.globalize_path(path)
	if not FileAccess.file_exists(absolute):
		return ""
	return FileAccess.get_sha256(absolute)


func _write_report(report: Dictionary) -> void:
	var path := out_dir.path_join("runtime_issue299.json")
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		_fail("cannot write %s" % path)
		return
	file.store_string(JSON.stringify(report, "  ", true) + "\n")
	file.close()
