extends SceneTree

## Headless ramp threshold test for #297.
##
## godot4 --headless --path godot_walk --script res://scripts/test_issue297_ramp_traversal.gd -- \
##   --map=res://room_catalog/generative_maps/<map>.json \
##   --rooms=res://room_catalog/shape_rooms/<map_id>/index.json \
##   [--out=res://evidence/.../runtime_<map_id>.json]
##
## Two checks per ramp. The validator samples the assembled walkable surface
## across the door plane and fails on any rise steeper than the player can walk.
## The traversal drives a player-shaped CharacterBody3D from the ramp foot into
## the upper room with no jump input, so a threshold lip stops it exactly as it
## stops the operator. A negative control lays the old upper floor seam over the
## door and expects the traversal to fail.

const ASSEMBLY := preload("res://scripts/generative_map_assembly.gd")
const CHECKS := preload("res://scripts/issue297_ramp_checks.gd")
const PROBE := preload("res://scripts/shape_room_probe.gd")

## player.gd: SPEED and the playable capsule from player.tscn.
const SPEED := 4.0
const GRAVITY := 9.8
const MAX_FRAMES := 360
## Shape-room floor seam reach that caused #297: the upper seam straddled the
## door by this much and sat above the descending ramp.
const SEAM_REACH_M := 0.1

var failures: Array[String] = []


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var map_data: Variant = ASSEMBLY.load_json(ASSEMBLY.argument("--map="))
	var index_data: Variant = ASSEMBLY.load_json(ASSEMBLY.argument("--rooms="))
	if not map_data is Dictionary or not index_data is Dictionary:
		_fail("Pass --map=res://...json and --rooms=res://.../index.json after --")
		quit(1)
		return
	var map: Dictionary = map_data
	var specs: Dictionary = ASSEMBLY.load_specs(ASSEMBLY.argument("--rooms="))
	var assembly := ASSEMBLY.new()
	assembly.auto_start = false
	root.add_child(assembly)
	assembly.assemble(map, specs)
	await physics_frame
	await physics_frame

	var thresholds := CHECKS.check_ramp_thresholds(assembly)
	for failure: String in thresholds.failures:
		_fail(failure)
	var ramps := CHECKS.ramp_specs(assembly)
	var walks: Array[Dictionary] = []
	for ramp: Dictionary in ramps:
		if ramp.get("missing", false):
			_fail("%s -> %s: no ramp record in the shape room" % [
				ramp.lower_cell_id, ramp.upper_cell_id])
			continue
		var walk := await _walk(ramp)
		walks.append(walk)
		if not walk.crossed:
			_fail("%s -> %s: walker stopped at %s, %.2f m before the door" % [
				ramp.lower_cell_id, ramp.upper_cell_id, str(walk.final),
				float(walk.before_door_m)])
		if walk.jumped:
			_fail("%s -> %s: walker left the floor; the connection must not need a jump" % [
				ramp.lower_cell_id, ramp.upper_cell_id])
	var control := {}
	if not ramps.is_empty() and not ramps[0].get("missing", false):
		control = await _negative_control(ramps[0])
		if control.crossed:
			_fail("%s -> %s: negative control lip did not stop the walker" % [
				ramps[0].lower_cell_id, ramps[0].upper_cell_id])
	var report := {"map_id": map.map_id, "thresholds": thresholds, "walks": walks,
		"negative_control": control, "failures": failures}
	_write_report(report, map.map_id)
	print("ISSUE297_RAMP_TRAVERSAL: %s map=%s ramps=%d thresholds=%d/%d samples=%d worst_slope=%.2f worst_step_cm=%.1f walks=%d/%d control_blocked=%s" % [
		"PASS" if failures.is_empty() else "FAIL", map.map_id,
		thresholds.ramps, thresholds.passed, thresholds.ramps, thresholds.samples,
		thresholds.worst_slope_ratio, thresholds.worst_step_m * 100.0,
		walks.filter(func(walk: Dictionary) -> bool: return walk.crossed).size(), walks.size(),
		str(control.get("crossed", true) == false)])
	var body_parent := assembly
	root.remove_child(body_parent)
	body_parent.free()
	quit(0 if failures.is_empty() else 1)


func _walk(ramp: Dictionary) -> Dictionary:
	var body := CharacterBody3D.new()
	body.floor_snap_length = 0.3
	var collision := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = PROBE.RADIUS
	capsule.height = PROBE.HEIGHT
	collision.shape = capsule
	body.add_child(collision)
	var downhill: Vector2 = ramp.downhill
	var foot: Vector2 = ramp.door + downhill * float(ramp.run_m)
	body.position = Vector3(foot.x, float(ramp.lower_floor) + 0.7, foot.y)
	root.add_child(body)
	await physics_frame
	var crossed := false
	var jumped := false
	for frame in MAX_FRAMES:
		if not body.is_on_floor():
			body.velocity.y -= GRAVITY / 60.0
		else:
			body.velocity.y = 0.0
		body.velocity.x = -downhill.x * SPEED
		body.velocity.z = -downhill.y * SPEED
		body.move_and_slide()
		jumped = jumped or body.velocity.y > 0.01
		var uphill_distance: float = -(Vector2(body.position.x, body.position.z) - ramp.door).dot(downhill)
		var on_upper_floor := absf(body.position.y - (float(ramp.upper_floor) + PROBE.CENTER_Y)) < 0.3
		if uphill_distance > 0.6 and on_upper_floor:
			crossed = true
			break
		await physics_frame
	var result := {"crossed": crossed, "jumped": jumped,
		"final": [body.position.x, body.position.y, body.position.z],
		"before_door_m": (Vector2(body.position.x, body.position.z) - ramp.door).dot(downhill)}
	root.remove_child(body)
	body.free()
	await physics_frame
	return result


## Lay the pre-fix upper-side floor seam over the door: a slab whose top is the
## upper floor and that reaches SEAM_REACH into the lower room above the ramp.
func _negative_control(ramp: Dictionary) -> Dictionary:
	var downhill: Vector2 = ramp.downhill
	var width := float(ramp.width_m)
	var along_x := absf(downhill.x) > 0.5
	var body := StaticBody3D.new()
	body.name = "Issue297NegativeLip"
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(2.0 * SEAM_REACH_M, 0.12, width) if along_x else Vector3(width, 0.12, 2.0 * SEAM_REACH_M)
	shape.shape = box
	body.add_child(shape)
	body.position = Vector3(float(ramp.door.x), float(ramp.upper_floor) - 0.06, float(ramp.door.y))
	root.add_child(body)
	await physics_frame
	var walk := await _walk(ramp)
	root.remove_child(body)
	body.free()
	await physics_frame
	return walk


func _write_report(report: Dictionary, map_id: String) -> void:
	var out := String(ASSEMBLY.argument("--out="))
	if out.is_empty():
		return
	var path := ProjectSettings.globalize_path(out)
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		_fail("cannot write %s" % out)
		return
	file.store_string(JSON.stringify(report, "  "))
	file.close()


func _fail(message: String) -> void:
	failures.append(message)
	printerr("ISSUE297_RAMP_TRAVERSAL: " + message)
