extends SceneTree

# Dump one hall loft's authored mesh as plain JSON for the #402 CPU fusion
# scripts.  This is a read-only observation of a committed or derivative room:
# nothing is written into the library room, catalog or frozen files.

const DEFAULT_SCENE := "res://evidence/2026-12-11-planar-fusion/rooms/industrial-hall-unique/room.tscn"
const SURFACE_NAMES := ["floor", "lower", "upper", "ceiling", "cap"]

var scene_path := DEFAULT_SCENE
var output_path := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	if output_path.is_empty():
		printerr("An --out= path is required")
		quit(2)
		return
	call_deferred("_run")


func _run() -> void:
	var packed := load(scene_path) as PackedScene
	if packed == null:
		printerr("Could not load scene: ", scene_path)
		quit(1)
		return
	var room := packed.instantiate() as Node3D
	root.add_child(room)
	await process_frame
	await physics_frame
	var mesh_node := room.get_node_or_null("AuthoredVisuals/LoftMesh") as MeshInstance3D
	if mesh_node == null or mesh_node.mesh == null:
		printerr("LoftMesh is missing")
		quit(1)
		return
	var mesh := mesh_node.mesh as ArrayMesh
	if mesh == null:
		printerr("LoftMesh is not an ArrayMesh")
		quit(1)
		return
	var to_world := mesh_node.global_transform
	var surfaces: Array[Dictionary] = []
	var total_triangles := 0
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = (
			arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		)
		var uv: PackedVector2Array = (
			arrays[Mesh.ARRAY_TEX_UV] if arrays[Mesh.ARRAY_TEX_UV] != null else PackedVector2Array()
		)
		var positions: Array[float] = []
		var uvs: Array[float] = []
		for index in vertices.size():
			var world := to_world * vertices[index]
			positions.append_array([world.x, world.y, world.z])
			if index < uv.size():
				uvs.append_array([uv[index].x, uv[index].y])
			else:
				uvs.append_array([0.0, 0.0])
		var triangle_indices: Array[int] = []
		if indices.is_empty():
			for index in vertices.size():
				triangle_indices.append(index)
		else:
			for index in indices:
				triangle_indices.append(index)
		total_triangles += triangle_indices.size() / 3
		var name: String = SURFACE_NAMES[surface] if surface < SURFACE_NAMES.size() else "surface_%d" % surface
		surfaces.append(
			{
				"index": surface,
				"name": name,
				"vertex_count": vertices.size(),
				"triangle_count": triangle_indices.size() / 3,
				"positions": positions,
				"uvs": uvs,
				"indices": triangle_indices,
			}
		)
	var receipt := {
		"schema_version": 1,
		"issue": 402,
		"scene": scene_path,
		"mesh_node": "AuthoredVisuals/LoftMesh",
		"triangle_count": total_triangles,
		"room_meta": {
			"room_id": str(room.get_meta("room_id", "")),
			"uv_layout": str(room.get_meta("uv_layout", "")),
			"uv_left_span_m": float(room.get_meta("uv_left_span_m", 0.0)),
			"uv_right_span_m": float(room.get_meta("uv_right_span_m", 0.0)),
			"uv_left_section_span_m": float(room.get_meta("uv_left_section_span_m", 0.0)),
			"uv_right_section_span_m": float(room.get_meta("uv_right_section_span_m", 0.0)),
			"mesh_triangle_count": int(room.get_meta("mesh_triangle_count")),
			"mesh_max_dihedral_degrees": float(room.get_meta("mesh_max_dihedral_degrees")),
			"mesh_max_floor_wall_dihedral_degrees": float(room.get_meta("mesh_max_floor_wall_dihedral_degrees")),
			"mesh_max_wall_ceiling_dihedral_degrees": float(room.get_meta("mesh_max_wall_ceiling_dihedral_degrees")),
			"loft_ring_count": int(room.get_meta("loft_ring_count")),
			"loft_ring_vertices": int(room.get_meta("loft_ring_vertices")),
			"waist_median_m": float(room.get_meta("waist_median_m")),
			"ceiling_height_m": float(room.get_meta("ceiling_height_m")),
		},
		"surfaces": surfaces,
	}
	var absolute := ProjectSettings.globalize_path(output_path)
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		printerr("Could not write mesh dump: ", output_path)
		quit(1)
		return
	file.store_string(JSON.stringify(receipt) + "\n")
	file.close()
	print("DUMPED_PLANAR_MESH: triangles=%d surfaces=%d" % [total_triangles, surfaces.size()])
	quit(0)
