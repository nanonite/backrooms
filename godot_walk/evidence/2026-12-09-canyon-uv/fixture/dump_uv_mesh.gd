extends SceneTree

# Headless mesh receipt for the arc-length-UV lofted canyon (issue 379). It
# instantiates the room, reads the committed ArrayMesh back from the scene tree,
# and recomputes the triangle count, surface layout, bounds, maximum dihedral
# angle and the per-surface UV ranges independently of the builder's metadata.
# Writes one JSON receipt.

const DEFAULT_SCENE := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.tscn"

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
	var surfaces: Array[Dictionary] = []
	var corridor_triangles: Array[Dictionary] = []
	var total_triangles := 0
	var surface_count := mesh.get_surface_count()
	for surface in surface_count:
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV] if arrays[Mesh.ARRAY_TEX_UV] != null else PackedVector2Array()
		var triangles := _triangles(vertices, indices)
		var material := mesh.surface_get_material(surface) as StandardMaterial3D
		var uv_stats := _uv_stats(uv)
		var record := {
			"index": surface,
			"triangle_count": triangles.size(),
			"vertex_count": vertices.size(),
			"indexed": not indices.is_empty(),
			"uv_vertex_count": uv.size(),
			"uv": uv_stats,
			"material": "none" if material == null else "textured",
			"albedo_texture_present": false if material == null else material.albedo_texture != null,
			"texture_filter_nearest": false if material == null else material.texture_filter == BaseMaterial3D.TEXTURE_FILTER_NEAREST,
			"albedo_texture_width": 0 if material == null or material.albedo_texture == null else material.albedo_texture.get_width(),
			"albedo_texture_height": 0 if material == null or material.albedo_texture == null else material.albedo_texture.get_height(),
			"albedo_texture_min_channel": 0 if material == null or material.albedo_texture == null else _minimum_channel(material.albedo_texture),
			"name": "cap" if surface >= surface_count - 1 else _surface_name(surface),
			"max_dihedral_degrees": _max_dihedral(triangles)["maximum"],
			"min_normal_y": _min_normal_y(triangles),
		}
		surfaces.append(record)
		total_triangles += triangles.size()
		if surface < surface_count - 1:
			corridor_triangles.append_array(triangles)
	var dihedral := _max_dihedral(corridor_triangles)
	var body := room.get_node_or_null("AuthoredBoundaries/LoftCollision") as StaticBody3D
	var shape: ConcavePolygonShape3D = null
	if body != null:
		var shape_node := body.get_node_or_null("Collision") as CollisionShape3D
		if shape_node != null:
			shape = shape_node.shape as ConcavePolygonShape3D
	var receipt := {
		"scene": scene_path,
		"mesh_node": "AuthoredVisuals/LoftMesh",
		"mesh_class": mesh.get_class(),
		"surface_count": surface_count,
		"triangle_count": total_triangles,
		"max_dihedral_corridor_degrees": dihedral["maximum"],
		"max_dihedral_edge_midpoint": dihedral["max_edge_midpoint"],
		"max_dihedral_edge_normals": dihedral["max_edge_normals"],
		"shared_edges": dihedral["edges"],
		"bounds": {
			"position": [mesh_node.global_transform.origin.x, mesh_node.global_transform.origin.y, mesh_node.global_transform.origin.z],
			"aabb_position": _vector(mesh.get_aabb().position),
			"aabb_size": _vector(mesh.get_aabb().size),
		},
		"collision": {
			"body": "AuthoredBoundaries/LoftCollision",
			"shape_class": "none" if shape == null else shape.get_class(),
			"face_count": 0 if shape == null else shape.get_faces().size(),
			"triangle_count": 0 if shape == null else shape.get_faces().size() / 3,
			"backface_collision": false if shape == null else shape.backface_collision,
		},
		"room_meta": {
			"mesh_triangle_count": int(room.get_meta("mesh_triangle_count")),
			"mesh_corridor_triangle_count": int(room.get_meta("mesh_corridor_triangle_count")),
			"mesh_cap_triangle_count": int(room.get_meta("mesh_cap_triangle_count")),
			"mesh_max_dihedral_degrees": float(room.get_meta("mesh_max_dihedral_degrees")),
			"mesh_max_longitudinal_dihedral_degrees": float(room.get_meta("mesh_max_longitudinal_dihedral_degrees")),
			"mesh_max_cross_section_dihedral_degrees": float(room.get_meta("mesh_max_cross_section_dihedral_degrees")),
			"mesh_max_floor_wall_dihedral_degrees": float(room.get_meta("mesh_max_floor_wall_dihedral_degrees")),
			"mesh_max_wall_dihedral_degrees": float(room.get_meta("mesh_max_wall_dihedral_degrees")),
			"loft_ring_count": int(room.get_meta("loft_ring_count")),
			"loft_ring_vertices": int(room.get_meta("loft_ring_vertices")),
			"uv_mode": str(room.get_meta("uv_mode", "")),
			"uv_wall_section_height_m": float(room.get_meta("uv_wall_section_height_m", 0.0)),
			"uv_floor_cross_section_m": float(room.get_meta("uv_floor_cross_section_m", 0.0)),
			"uv_wall_variants": int(room.get_meta("uv_wall_variants", 0)),
			"uv_floor_variants": int(room.get_meta("uv_floor_variants", 0)),
			"uv_texture_filter": str(room.get_meta("uv_texture_filter", "")),
		},
		"surfaces": surfaces,
	}
	var absolute := ProjectSettings.globalize_path(output_path)
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		printerr("Could not write receipt: ", output_path)
		quit(1)
		return
	file.store_string(JSON.stringify(receipt, "\t") + "\n")
	file.close()
	print(
		"UV_LOFT_MESH_RECEIPT: triangles=%d surfaces=%d max_dihedral=%.3f collision_faces=%d" %
		[
			total_triangles,
			surface_count,
			dihedral["maximum"],
			0 if shape == null else shape.get_faces().size(),
		]
	)
	quit(0)


func _uv_stats(uv: PackedVector2Array) -> Dictionary:
	if uv.is_empty():
		return {"count": 0}
	var minimum_u := INF
	var maximum_u := -INF
	var minimum_v := INF
	var maximum_v := -INF
	var distinct: Dictionary = {}
	for value: Vector2 in uv:
		minimum_u = minf(minimum_u, value.x)
		maximum_u = maxf(maximum_u, value.x)
		minimum_v = minf(minimum_v, value.y)
		maximum_v = maxf(maximum_v, value.y)
		distinct[snappedf(value.x, 0.0001)] = true
	return {
		"count": uv.size(),
		"min_u": minimum_u,
		"max_u": maximum_u,
		"min_v": minimum_v,
		"max_v": maximum_v,
		"distinct_u": distinct.size(),
	}


func _minimum_channel(texture: Texture2D) -> int:
	var image := texture.get_image()
	if image == null or image.is_empty():
		return 0
	var data := image.get_data()
	var minimum := 255
	for index in range(0, data.size(), 4):
		minimum = mini(minimum, mini(data[index], mini(data[index + 1], data[index + 2])))
	return minimum


func _surface_name(surface: int) -> String:
	return ["floor", "lower", "upper"][surface] if surface < 3 else "cap"


func _triangles(vertices: PackedVector3Array, indices: PackedInt32Array) -> Array[Dictionary]:
	var triangles: Array[Dictionary] = []
	if indices.is_empty():
		for index in range(0, vertices.size() - 2, 3):
			triangles.append(
				{
					"a": vertices[index],
					"b": vertices[index + 1],
					"c": vertices[index + 2],
					"normal": (vertices[index + 1] - vertices[index]).cross(vertices[index + 2] - vertices[index]).normalized(),
				}
			)
		return triangles
	for index in range(0, indices.size() - 2, 3):
		var a := vertices[indices[index]]
		var b := vertices[indices[index + 1]]
		var c := vertices[indices[index + 2]]
		triangles.append({"a": a, "b": b, "c": c, "normal": (b - a).cross(c - a).normalized()})
	return triangles


func _max_dihedral(triangles: Array[Dictionary]) -> Dictionary:
	var edges: Dictionary = {}
	for triangle in triangles:
		var corners: Array = [triangle["a"], triangle["b"], triangle["c"]]
		var normal: Vector3 = triangle["normal"]
		for corner in 3:
			var first: Vector3 = corners[corner]
			var second: Vector3 = corners[(corner + 1) % 3]
			var key := _edge_key(first, second)
			if not edges.has(key):
				edges[key] = {"normals": [], "labels": []}
			(edges[key]["normals"] as Array).append(normal)
			(edges[key]["labels"] as Array).append(first)
			(edges[key]["labels"] as Array).append(second)
	var maximum := 0.0
	var shared := 0
	var maximum_midpoint: Vector3 = Vector3.ZERO
	var maximum_angle := 0.0
	var maximum_normals: Array = []
	for edge: Dictionary in edges.values():
		var normals: Array = edge["normals"]
		if normals.size() != 2:
			continue
		shared += 1
		var angle := rad_to_deg(acos(clampf((normals[0] as Vector3).dot(normals[1] as Vector3), -1.0, 1.0)))
		if angle > maximum:
			maximum = angle
			var labels: Array = edge["labels"]
			var first: Vector3 = labels[0] as Vector3
			var second: Vector3 = labels[1] as Vector3
			maximum_midpoint = (first + second) / 2.0
			maximum_angle = angle
			maximum_normals = [normals[0], normals[1]]
	return {
		"maximum": maximum,
		"edges": shared,
		"max_edge_midpoint": _vector(maximum_midpoint),
		"max_edge_normals": [_vector(maximum_normals[0]), _vector(maximum_normals[1])] if maximum_normals.size() == 2 else [],
	}


func _min_normal_y(triangles: Array[Dictionary]) -> float:
	var minimum := 1.0
	for triangle in triangles:
		minimum = minf(minimum, (triangle["normal"] as Vector3).y)
	return minimum


func _edge_key(first: Vector3, second: Vector3) -> String:
	var one := _point_key(first)
	var two := _point_key(second)
	return one + "|" + two if one < two else two + "|" + one


func _point_key(point: Vector3) -> String:
	return "%.4f,%.4f,%.4f" % [point.x, point.y, point.z]


func _vector(value: Vector3) -> Array[float]:
	return [value.x, value.y, value.z]
