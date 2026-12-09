extends SceneTree

# Headless mesh receipt for the #383 second-source hall loft.

const ROOM_ROOT := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1"
const MESH := preload("res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/general_loft_mesh.gd")


func _init() -> void:
	var out_path := ""
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--out="):
			out_path = argument.substr("--out=".length())
	if out_path.is_empty():
		push_error("missing --out= path")
		quit(2)
		return
	var spec := _load_json(ROOM_ROOT + "/geometry_spec.json")
	var materials := _materials()
	var result: Dictionary = MESH.build(spec["stations"], spec["loft"], materials)
	var metrics: Dictionary = result["metrics"]
	var faces: PackedVector3Array = result["faces"]
	var mesh: ArrayMesh = result["mesh"]
	var surface_records: Array[Dictionary] = []
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
		var minimum := Vector2(INF, INF)
		var maximum := Vector2(-INF, -INF)
		for uv: Vector2 in uvs:
			minimum.x = minf(minimum.x, uv.x)
			minimum.y = minf(minimum.y, uv.y)
			maximum.x = maxf(maximum.x, uv.x)
			maximum.y = maxf(maximum.y, uv.y)
		surface_records.append({
			"index": surface,
			"triangles": (arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() / 3,
			"uv_min": [minimum.x, minimum.y],
			"uv_max": [maximum.x, maximum.y],
		})
	var receipt := {
		"schema_version": 1,
		"surfaces": surface_records,
		"candidate_id": String(spec["candidate_id"]),
		"triangle_count": int(metrics["triangle_count"]),
		"corridor_triangle_count": int(metrics["corridor_triangle_count"]),
		"cap_triangle_count": int(metrics["cap_triangle_count"]),
		"ring_count": int(metrics["ring_count"]),
		"ring_vertex_count": int(metrics["ring_vertex_count"]),
		"surface_count": (result["mesh"] as ArrayMesh).get_surface_count(),
		"face_vertex_count": faces.size(),
		"bounds": metrics["bounds"],
		"max_dihedral_degrees": float(metrics["max_dihedral_degrees"]),
		"max_cross_section_dihedral_degrees": float(metrics["max_cross_section_dihedral_degrees"]),
		"max_longitudinal_dihedral_degrees": float(metrics["max_longitudinal_dihedral_degrees"]),
		"max_floor_wall_dihedral_degrees": float(metrics["max_floor_wall_dihedral_degrees"]),
		"max_wall_ceiling_dihedral_degrees": float(metrics["max_wall_ceiling_dihedral_degrees"]),
		"strata": metrics["strata"],
		"vertex_hash_sha256": String(metrics["vertex_hash_sha256"]),
	}
	var absolute := ProjectSettings.globalize_path(out_path)
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	file.store_string(JSON.stringify(receipt, "  ") + "\n")
	file.close()
	print(JSON.stringify(receipt, "  "))
	quit(0)


func _materials() -> Dictionary:
	var root := ROOM_ROOT + "/textures/"
	var material := _material(root + "wall_section_sheet.png")
	var floor_material := _material(root + "floor_sheet.png")
	var ceiling_material := _material(root + "ceiling_sheet.png")
	return {
		"floor": floor_material,
		"lower": material,
		"upper": material,
		"ceiling": ceiling_material,
		"cap": material,
	}


func _material(path: String) -> StandardMaterial3D:
	var image := Image.load_from_file(ProjectSettings.globalize_path(path))
	var material := StandardMaterial3D.new()
	material.albedo_texture = ImageTexture.create_from_image(image)
	return material


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	return parsed as Dictionary
