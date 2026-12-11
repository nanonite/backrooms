extends SceneTree

# Dump one room's authored loft mesh as plain JSON so the CPU projection script
# can read world-space triangles, their UVs and their surface split without
# reimplementing the #385 displacement/displacement-fade code. The dump is a
# read-only observation of the committed room: nothing is written into the
# library room, catalog or frozen files.

const DEFAULT_SCENE := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/room.tscn"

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
		var colours := PackedColorArray()
		if arrays[Mesh.ARRAY_COLOR] != null:
			colours = arrays[Mesh.ARRAY_COLOR]
		var positions: Array[float] = []
		var uvs: Array[float] = []
		var vertex_colours: Array[float] = []
		for index in vertices.size():
			var world := to_world * vertices[index]
			positions.append_array([world.x, world.y, world.z])
			if index < uv.size():
				uvs.append_array([uv[index].x, uv[index].y])
			else:
				uvs.append_array([0.0, 0.0])
			if index < colours.size():
				vertex_colours.append_array(
					[
						colours[index].r,
						colours[index].g,
						colours[index].b,
						colours[index].a,
					]
				)
			else:
				vertex_colours.append_array([1.0, 1.0, 1.0, 1.0])
		var triangle_indices: Array[int] = []
		if indices.is_empty():
			for index in vertices.size():
				triangle_indices.append(index)
		else:
			for index in indices:
				triangle_indices.append(index)
		total_triangles += triangle_indices.size() / 3
		surfaces.append(
			{
				"index": surface,
				"name": ["floor", "lower", "upper", "cap"][surface] if surface < 4 else "surface_%d" % surface,
				"vertex_count": vertices.size(),
				"triangle_count": triangle_indices.size() / 3,
				"positions": positions,
				"uvs": uvs,
				"colours_rgba": vertex_colours,
				"indices": triangle_indices,
			}
		)
	var receipt := {
		"schema_version": 1,
		"issue": 395,
		"scene": scene_path,
		"mesh_node": "AuthoredVisuals/LoftMesh",
		"transform": [
			to_world.basis.x.x,
			to_world.basis.y.x,
			to_world.basis.z.x,
			to_world.origin.x,
			to_world.basis.x.y,
			to_world.basis.y.y,
			to_world.basis.z.y,
			to_world.origin.y,
			to_world.basis.x.z,
			to_world.basis.y.z,
			to_world.basis.z.z,
			to_world.origin.z,
		],
		"aabb_position": [mesh.get_aabb().position.x, mesh.get_aabb().position.y, mesh.get_aabb().position.z],
		"aabb_size": [mesh.get_aabb().size.x, mesh.get_aabb().size.y, mesh.get_aabb().size.z],
		"triangle_count": total_triangles,
		"room_meta": {
			"mesh_triangle_count": int(room.get_meta("mesh_triangle_count")),
			"loft_ring_count": int(room.get_meta("loft_ring_count")),
			"loft_ring_vertices": int(room.get_meta("loft_ring_vertices")),
			"uv_wall_section_height_m": float(room.get_meta("uv_wall_section_height_m", 0.0)),
			"uv_floor_cross_section_m": float(room.get_meta("uv_floor_cross_section_m", 0.0)),
			"mesh_max_dihedral_degrees": float(room.get_meta("mesh_max_dihedral_degrees")),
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
	print("DUMPED_LOFT_MESH: triangles=%d surfaces=%d" % [total_triangles, surfaces.size()])
	quit(0)
