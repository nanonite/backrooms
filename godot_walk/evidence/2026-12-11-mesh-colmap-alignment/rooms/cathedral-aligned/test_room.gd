extends SceneTree

# Headless acceptance for the #398 aligned Cathedral candidate.  It checks that the
# mesh is the 2 832-triangle COLMAP loft, that collision is the same mesh, that
# the unique layout is selected, and that the player settles on the floor.

const SCENE := "res://evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/room.tscn"
const SPEC := "res://evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/geometry_spec_aligned.json"
const MAX_TRIANGLES := 3000

var _failed := false


func _initialize() -> void:
	call_deferred("_run")


func _assert(condition: bool, message: String) -> void:
	if not condition:
		push_error(message)
		_failed = true


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	return parsed as Dictionary if parsed is Dictionary else {}


func _run() -> void:
	var spec := _load_json(SPEC)
	_assert(not spec.is_empty(), "spec could not be loaded")
	_assert(String((spec["loft"] as Dictionary)["uv"]["uv_layout"]) == "unique_two_sided", "unique layout not selected")
	_assert((spec["stations"] as Array).size() == 20, "station count is not 20")
	var packed := load(SCENE) as PackedScene
	_assert(packed != null, "scene could not be loaded")
	if packed == null:
		quit(1)
		return
	var room := packed.instantiate() as Node3D
	root.add_child(room)
	for step in 20:
		await physics_frame
	var player := room.get_node_or_null("Player") as CharacterBody3D
	_assert(player != null, "player was not spawned")
	if player != null:
		_assert(player.is_on_floor(), "player did not settle onto the loft floor")
	var visual := room.get_node_or_null("AuthoredVisuals/LoftMesh") as MeshInstance3D
	_assert(visual != null and visual.mesh != null, "loft visual is missing")
	var triangles := 0
	if visual != null and visual.mesh is ArrayMesh:
		var mesh := visual.mesh as ArrayMesh
		for surface in mesh.get_surface_count():
			var arrays := mesh.surface_get_arrays(surface)
			var indices: PackedInt32Array = (
				arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
			)
			if indices.is_empty():
				var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				triangles += vertices.size() / 3
			else:
				triangles += indices.size() / 3
	_assert(triangles == 2832, "mesh is not the 2 832-triangle loft")
	_assert(triangles <= MAX_TRIANGLES, "mesh exceeds the triangle budget")
	var collision := room.get_node_or_null("AuthoredBoundaries/LoftCollision/Collision") as CollisionShape3D
	_assert(collision != null and collision.shape is ConcavePolygonShape3D, "collision is not the loft concave mesh")
	if collision != null and collision.shape is ConcavePolygonShape3D:
		var faces := (collision.shape as ConcavePolygonShape3D).get_faces()
		_assert(faces.size() / 3 == triangles, "collision and visual triangle counts differ")
	_assert(int(room.get_meta("mesh_max_cross_section_dihedral_degrees", 0)) <= 80, "cross-section dihedral exceeds the bound")
	if _failed:
		print("CATHEDRAL_LOFT_TESTS_FAILED")
		quit(1)
		return
	print("CATHEDRAL_LOFT_TESTS_PASSED triangles=%d" % triangles)
	quit(0)
