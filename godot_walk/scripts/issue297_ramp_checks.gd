extends RefCounted

## Ramp threshold checks for #297: a stair or ramp must meet its door sill
## flush, so the player walks in without jumping.
##
## `scripts/player.gd` is a plain CharacterBody3D: it has no step-up code, it
## only snaps down (`floor_snap_length = 0.3`). Any square lip at the threshold
## is therefore a wall to `move_and_slide`, while a slope up to the engine's
## default `floor_max_angle` (45 degrees) is walkable. The checks below measure
## the assembled walkable surface, not the intended one, so a collider laid over
## the ramp (the #297 floor seam was one) fails even though the map data is
## flush.

const PROBE := preload("res://scripts/shape_room_probe.gd")

## CharacterBody3D default `floor_max_angle`; player.gd leaves it untouched.
const MAX_WALK_SLOPE_DEG := 45.0
## Surface samples every 2 cm across the threshold are enough to see a 1 cm lip.
const SAMPLE_STEP_M := 0.02
## How far past each ramp end the profile is checked, into both rooms.
const PROFILE_REACH_M := 0.4
## One collision sample may not rise more than the walkable slope allows.
const SLOPE_EPSILON_M := 0.002
## Lane offset from the ramp centre; keeps the player capsule inside the opening.
const LANE_INSET_M := 0.4


static func ramp_specs(assembly: Node3D) -> Array[Dictionary]:
	## Each entry: the ramp record plus the world-space door point and downhill direction.
	var result: Array[Dictionary] = []
	for edge: Dictionary in assembly.map.edges:
		var ramp: Dictionary = edge.get("ramp", {})
		if ramp.is_empty():
			continue
		var lower_id := String(ramp.get("lower_cell_id", ""))
		var upper_id := String(ramp.get("upper_cell_id", ""))
		var spec: Dictionary = assembly.specs.get(lower_id, {})
		var record := {}
		for candidate: Dictionary in spec.get("ramps", []):
			if String(candidate.get("port_id", "")) == _edge_port_for(edge, lower_id):
				record = candidate
				break
		if record.is_empty():
			result.append({"edge": edge, "lower_cell_id": lower_id, "upper_cell_id": upper_id,
				"missing": true})
			continue
		result.append({
			"edge": edge,
			"lower_cell_id": lower_id,
			"upper_cell_id": upper_id,
			"door": Vector2(float(record.start_xz[0]), float(record.start_xz[1])),
			"downhill": Vector2(float(record.direction_xz[0]), float(record.direction_xz[1])).normalized(),
			"run_m": float(record.get("run_m", 0.0)),
			"width_m": float(record.get("width_m", 0.0)),
			"lower_floor": _floor_of(assembly.map, lower_id),
			"upper_floor": _floor_of(assembly.map, upper_id),
		})
	return result


## Walk the assembled surface along the ramp centreline (and two lanes) across
## the door plane and fail on any rise steeper than the player can walk.
static func check_ramp_thresholds(assembly: Node3D) -> Dictionary:
	var result := {"ramps": 0, "passed": 0, "samples": 0, "worst_slope_ratio": 0.0,
		"worst_step_m": 0.0, "failures": [] as Array[String]}
	var space := assembly.get_world_3d().direct_space_state
	for ramp: Dictionary in ramp_specs(assembly):
		result.ramps += 1
		var before: int = result.failures.size()
		_check_one(space, ramp, result)
		if result.failures.size() == before:
			result.passed += 1
	return result


static func _check_one(space: PhysicsDirectSpaceState3D, ramp: Dictionary, result: Dictionary) -> void:
	var label := "%s -> %s" % [ramp.lower_cell_id, ramp.upper_cell_id]
	if ramp.get("missing", false):
		result.failures.append("%s: the shape room has no ramp record for this threshold" % label)
		return
	var downhill: Vector2 = ramp.downhill
	var lateral := Vector2(-downhill.y, downhill.x)
	var half := maxf(0.0, float(ramp.width_m) / 2.0 - LANE_INSET_M)
	var lanes: Array[float] = [0.0]
	if half > 0.05:
		lanes = [-half, 0.0, half]
	var allow := SAMPLE_STEP_M * tan(deg_to_rad(MAX_WALK_SLOPE_DEG)) + SLOPE_EPSILON_M
	var start_y := float(ramp.upper_floor) + 1.0
	for lane: float in lanes:
		var previous := NAN
		var distance := -PROFILE_REACH_M
		while distance <= float(ramp.run_m) + PROFILE_REACH_M + 0.0001:
			var point: Vector2 = ramp.door + downhill * distance + lateral * lane
			var height := _surface_height(space, point, start_y, float(ramp.lower_floor) - 0.5)
			if is_nan(height):
				result.failures.append("%s: no walkable surface at %s (lane %.2f)" % [label, str(point), lane])
				return
			result.samples += 1
			if not is_nan(previous):
				var rise := absf(height - previous)
				var ratio := rise / SAMPLE_STEP_M
				result.worst_slope_ratio = maxf(float(result.worst_slope_ratio), ratio)
				if rise > allow:
					result.worst_step_m = maxf(float(result.worst_step_m), rise)
					result.failures.append("%s: %.0f cm step at %s (%.0f deg, lane %.2f)" % [
						label, rise * 100.0, str(point), rad_to_deg(atan2(rise, SAMPLE_STEP_M)), lane])
					return
			previous = height
			distance += SAMPLE_STEP_M


## Highest walkable collider hit under `point`, or NAN. `start_y` is inside the
## door opening, so a header cannot shadow the floor.
static func _surface_height(space: PhysicsDirectSpaceState3D, point: Vector2, start_y: float,
		end_y: float) -> float:
	var query := PhysicsRayQueryParameters3D.create(
		Vector3(point.x, start_y, point.y), Vector3(point.x, end_y, point.y))
	query.collision_mask = 1
	var hit := space.intersect_ray(query)
	if hit.is_empty():
		return NAN
	var collider := hit.collider as Node
	if collider == null or not PROBE.is_floor_body(collider):
		return NAN
	return float(hit.position.y)


static func _edge_port_for(edge: Dictionary, cell_id: String) -> String:
	return String(edge.from) if String(edge.from).get_slice(":", 0) == cell_id else String(edge.to)


static func _floor_of(map_data: Dictionary, cell_id: String) -> float:
	for cell: Dictionary in map_data.cells:
		if String(cell.cell_id) == cell_id:
			return float(cell.get("floor_y", 0.0))
	return 0.0
