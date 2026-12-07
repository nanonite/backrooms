extends SceneTree

## Generic headless verifier for a splat-derived Godot scene (#352).
##
## The corridor-named verifiers (`verify_scene.gd`, `verify_alignment.gd`) read
## `res://scenes/corridor.tscn` and `res://assets/corridor_splat/...` by
## constant, so they cannot judge a scene staged by `stage_godot.sh` for any
## other reconstruction. This script takes the scene and its manifests as
## arguments and asserts the same physical facts:
##
## * the scene instantiates and carries the four nodes `stage_godot.sh` writes;
## * the splat resource imports and reports a non-zero Gaussian count;
## * `GeneratedCollision` built a real trimesh from the imported GLB;
## * the splat node's transform is the contract's mapping, to the recorded
##   metres-per-unit (a drifted scale or up axis fails here);
## * a downward ray under `PlayerSpawn` lands on the contract's floor height.
##
## Usage::
##
##   godot4 --headless --path godot_walk \
##     --script res://scripts/verify_staged_scene.gd -- \
##     --scene=res://assets/<scene>/<scene>.tscn \
##     --manifest=res://assets/<scene>/alignment_manifest.json \
##     --out=/abs/path/godot_verification.json
##
## Exit 0 = every check passed; 1 = at least one check failed; 2 = bad arguments.
## The JSON receipt is written either way, because a route-specific failure is
## the useful record.

const PLAYER_SCENE := "res://scenes/player.tscn"

## Nodes `stage_godot.sh` must have produced. `GeneratedCollision` is the only
## body that supports the player; `SafetyNet` is a diagnostic failsafe.
const REQUIRED_BODIES := ["GeneratedCollision", "SafetyNet"]

const SPAWN_RAY_REACH := 1.5
const OVERLAP_TOLERANCE := 0.02
const MAX_SPAWN_DROP := 1.0

## Slack on the collision node's origin vs the contract, in metres. The basis is
## checked with BASIS_TOLERANCE; the origin is a few metres long, where float32
## still keeps millimetres.
const COLLISION_ORIGIN_TOLERANCE := 1e-3

## Slack on the splat node's basis vs the contract. Float32 Transform3D storage
## loses about seven digits; 1e-4 of a metre is far below any real drift.
const BASIS_TOLERANCE := 1e-4

var _scene_path := ""
var _manifest_path := ""
var _out_path := ""
var _checks: Array[Dictionary] = []


func _initialize() -> void:
	_parse_arguments()
	if _scene_path.is_empty() or _manifest_path.is_empty():
		printerr("FAIL: pass --scene= and --manifest= after --")
		quit(2)
		return
	call_deferred("_run")


func _parse_arguments() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			_scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--manifest="):
			_manifest_path = argument.trim_prefix("--manifest=")
		elif argument.begins_with("--out="):
			_out_path = argument.trim_prefix("--out=")


func _run() -> void:
	var manifest := _read_manifest()
	if manifest.is_empty():
		quit(1)
		return
	var scene: PackedScene = load(_scene_path)
	_record("scene_loads", scene != null, _scene_path)
	if scene == null:
		_finish()
		return
	var instance: Node = scene.instantiate()
	_record("scene_instantiates", instance != null, _scene_path)
	if instance == null:
		_finish()
		return

	var authored_spawn := _authored_origin(instance, "PlayerSpawn")
	var authored_player := _authored_origin(instance, "Player")
	root.add_child(instance)
	await process_frame

	_verify_bodies(instance)
	_verify_splat(instance, manifest)
	_verify_collision(instance, manifest)
	_verify_spawn(instance, manifest, authored_spawn, authored_player)
	_finish()


func _verify_bodies(instance: Node) -> void:
	for body_name: String in REQUIRED_BODIES:
		var body := instance.get_node_or_null(body_name)
		_record("body_%s" % body_name, body is StaticBody3D,
			"present=%s static=%s" % [str(body != null), str(body is StaticBody3D)])


func _verify_splat(instance: Node, manifest: Dictionary) -> void:
	var node := instance.get_node_or_null("CorridorSplatNode")
	_record("splat_node_present", node is Node3D, "CorridorSplatNode")
	if not node is Node3D:
		return
	var gaussian: Variant = node.get("gaussian")
	var count := 0
	if gaussian != null:
		count = int(gaussian.get("point_count")) if gaussian.get("point_count") != null else 0
	_record("splat_resource_present", gaussian != null, "res:// resource on the node")
	_record("splat_count_positive", count > 0, "%d splats" % count)
	_verify_splat_transform(node as Node3D, manifest, count)


func _verify_splat_transform(node: Node3D, manifest: Dictionary, count: int) -> void:
	## The node's basis must be the contract's frame rotation scaled by
	## metres_per_unit. This is the check that catches a scene staged with a
	## manifest from a different reconstruction, or a scale drift.
	var mapping: Dictionary = manifest.get("ply_to_world", {})
	var basis_columns: Array = mapping.get("basis_columns", [])
	var metres_per_unit := float(mapping.get("metres_per_unit", 0.0))
	if basis_columns.size() != 3 or metres_per_unit <= 0.0:
		_record("alignment_mapping_present", false, "manifest has no usable ply_to_world")
		return
	var expected := Basis()
	for column in range(3):
		var vector: Array = basis_columns[column]
		expected[column] = Vector3(float(vector[0]), float(vector[1]), float(vector[2])) * metres_per_unit
	var matches := _basis_close(node.transform.basis, expected)
	_record("alignment_transform_matches_manifest", matches,
		"metres_per_unit=%.6f splat_count=%d basis_delta=%.6f"
		% [metres_per_unit, count, _basis_delta(node.transform.basis, expected)])


func _verify_collision(instance: Node, manifest: Dictionary) -> void:
	var body := instance.get_node_or_null("GeneratedCollision")
	if body == null:
		return
	var triangles: Variant = body.get("triangle_count")
	var triangle_count := int(triangles) if typeof(triangles) == TYPE_INT else 0
	_record("collision_triangles", triangle_count > 0,
		"%d triangles load_error=%s" % [triangle_count, str(body.get("load_error"))])
	var shape_node := body.get_node_or_null("CollisionShape3D")
	var shape: Shape3D = null
	if shape_node is CollisionShape3D:
		shape = (shape_node as CollisionShape3D).shape
	var faces := 0
	if shape is ConcavePolygonShape3D:
		faces = (shape as ConcavePolygonShape3D).get_faces().size()
	_record("collision_shape", shape is ConcavePolygonShape3D,
		"shape=%s face_vertices=%d" % [shape.get_class() if shape != null else "null", faces])
	_verify_collision_transform(body as Node3D, manifest)


func _verify_collision_transform(body: Node3D, manifest: Dictionary) -> void:
	## The collider's node transform must be the contract's mapping composed with
	## the engine-frame rotation, with no scale and with the centroid offset as
	## its translation.  A transposed basis is still a valid rotation, so triangle
	## and shape checks pass while the room lies on its side; only this check
	## catches it.
	var mapping: Dictionary = manifest.get("ply_to_world", {})
	var basis_columns: Array = mapping.get("basis_columns", [])
	var origin: Array = mapping.get("origin_ply_units", [])
	var metres_per_unit := float(mapping.get("metres_per_unit", 0.0))
	if basis_columns.size() != 3 or origin.size() != 3 or metres_per_unit <= 0.0:
		_record("collision_transform_matches_manifest", false, "manifest has no usable ply_to_world")
		return
	var contract_basis := Basis()
	for column in range(3):
		var vector: Array = basis_columns[column]
		contract_basis[column] = Vector3(float(vector[0]), float(vector[1]), float(vector[2]))
	var engine_rotation := Basis(Vector3(-1.0, 0.0, 0.0), Vector3(0.0, -1.0, 0.0), Vector3(0.0, 0.0, 1.0))
	var expected_basis := contract_basis * engine_rotation
	var origin_vector := Vector3(float(origin[0]), float(origin[1]), float(origin[2]))
	var expected_origin := -(contract_basis * origin_vector) * metres_per_unit
	var basis_delta := _basis_delta(body.transform.basis, expected_basis)
	var origin_delta := (body.transform.origin - expected_origin).length()
	var matches := basis_delta <= BASIS_TOLERANCE and origin_delta <= COLLISION_ORIGIN_TOLERANCE
	_record("collision_transform_matches_manifest", matches,
		"basis_delta=%.6f origin_delta=%.6f m (limits %.6f / %.6f)"
		% [basis_delta, origin_delta, BASIS_TOLERANCE, COLLISION_ORIGIN_TOLERANCE])


func _verify_spawn(instance: Node, manifest: Dictionary, spawn_origin: Vector3, player_origin: Vector3) -> void:
	var capsule := _capsule_from_disk(PLAYER_SCENE)
	if capsule == null:
		_record("player_capsule_present", false, "player.tscn has no CapsuleShape3D")
		return
	_record("player_capsule_present", true, "r=%.3f h=%.3f" % [capsule.radius, capsule.height])
	var from := Vector3(player_origin.x, player_origin.y, player_origin.z)
	var hit: Dictionary = _floor_hit(instance, from, capsule.height + SPAWN_RAY_REACH)
	if hit.is_empty():
		_record("spawn_floor_hit", false, "no collision surface under PlayerSpawn")
		_record("spawn_floor_body", false, "no collision surface under PlayerSpawn")
		return
	_record("spawn_floor_body", _body_name(hit) == "GeneratedCollision",
		"body=%s" % _body_name(hit))
	var floor_y := float(hit["position"].y)
	var contract_floor := float(manifest.get("collider", {}).get("floor_height", 0.0))
	var bottom := player_origin.y - 0.5 * capsule.height
	var fall := float(floor_y) - bottom
	var agrees_with_contract := absf(float(floor_y) - contract_floor) <= 0.25
	_record("spawn_floor_hit", true, "floor_y=%.4f contract_floor=%.4f" % [float(floor_y), contract_floor])
	_record("spawn_floor_matches_contract", agrees_with_contract,
		"delta=%.4f m (limit 0.25)" % (float(floor_y) - contract_floor))
	_record("spawn_capsule_clear", bottom >= float(floor_y) - OVERLAP_TOLERANCE,
		"capsule_bottom=%.4f floor=%.4f" % [bottom, float(floor_y)])
	_record("spawn_fall", fall <= MAX_SPAWN_DROP, "fall=%.4f m (limit %.2f)" % [fall, MAX_SPAWN_DROP])


func _body_name(hit: Dictionary) -> String:
	## The node name a physics query reports for the body it hit.
	var collider: Variant = hit.get("collider")
	return String((collider as Node).name) if collider is Node else ""


func _read_manifest() -> Dictionary:
	## Read the alignment contract from disk rather than trusting the scene.
	var file := FileAccess.open(_manifest_path, FileAccess.READ)
	if file == null:
		_record("manifest_read", false, _manifest_path)
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	if not parsed is Dictionary:
		_record("manifest_read", false, "%s is not a JSON object" % _manifest_path)
		return {}
	_record("manifest_read", true, _manifest_path)
	return parsed


func _record(name: String, passed: bool, detail: String) -> void:
	_checks.append({"check": name, "passed": passed, "detail": detail})
	print(("OK   " if passed else "FAIL ") + name + ": " + detail)


func _finish() -> void:
	var failed: Array[String] = []
	for check: Dictionary in _checks:
		if not check["passed"]:
			failed.append(String(check["check"]))
	var passed := failed.is_empty() and not _checks.is_empty()
	var receipt := {
		"scene": _scene_path,
		"manifest": _manifest_path,
		"engine_version": Engine.get_version_info()["string"],
		"passed": passed,
		"failed_checks": failed,
		"checks": _checks,
	}
	if not _out_path.is_empty():
		_write_receipt(receipt)
	print("verdict: %s (%d checks, %d failed)" % ["PASS" if passed else "FAIL", _checks.size(), failed.size()])
	quit(0 if passed else 1)


func _write_receipt(receipt: Dictionary) -> void:
	var file := FileAccess.open(_out_path, FileAccess.WRITE)
	if file == null:
		printerr("could not write %s (error %d)" % [_out_path, FileAccess.get_open_error()])
		return
	file.store_string(JSON.stringify(receipt, "  ") + "\n")
	file.close()


func _floor_hit(instance: Node, from: Vector3, distance: float) -> Dictionary:
	## Cast down for the generated collision surface under a point.
	##
	## `SafetyNet` is excluded: it is a failsafe 1.3 m under the floor, and a ray
	## that lands on it has found no floor at all. Counting it would turn "the
	## player falls through the generated collision" into "the spawn is fine".
	var space := (instance as Node3D).get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(from, from + Vector3.DOWN * distance)
	query.collide_with_areas = false
	var net := instance.get_node_or_null("SafetyNet")
	if net is CollisionObject3D:
		query.exclude = [(net as CollisionObject3D).get_rid()]
	return space.intersect_ray(query)


func _capsule(body: Node) -> CapsuleShape3D:
	if body == null:
		return null
	for child in body.get_children():
		if child is CollisionShape3D:
			var shape: Shape3D = (child as CollisionShape3D).shape
			if shape is CapsuleShape3D:
				return shape
	return null


func _capsule_from_disk(scene_path: String) -> CapsuleShape3D:
	var scene: PackedScene = load(scene_path)
	if scene == null:
		return null
	var instance := scene.instantiate()
	if instance == null:
		return null
	var capsule := _capsule(instance)
	instance.free()
	return capsule


func _authored_origin(instance: Node, node_name: String) -> Vector3:
	var node := instance.get_node_or_null(node_name)
	if node is Node3D:
		return (node as Node3D).transform.origin
	return Vector3.ZERO


func _basis_close(left: Basis, right: Basis) -> bool:
	return _basis_delta(left, right) <= BASIS_TOLERANCE


func _basis_delta(left: Basis, right: Basis) -> float:
	var worst := 0.0
	for axis in range(3):
		var left_axis: Vector3 = left[axis]
		var right_axis: Vector3 = right[axis]
		worst = maxf(worst, (left_axis - right_axis).length())
	return worst
