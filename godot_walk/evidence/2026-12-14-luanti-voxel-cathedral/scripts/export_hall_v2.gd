extends SceneTree

# #410 helper: build the #406 convention-fixed hall loft (industrial-hall-loft-v2,
# 2,400 triangles, 12.72 x 4.5 x 28.71 m) headless and export it as OBJ for the
# Luanti voxeliser. Nothing is written into the repository; the OBJ goes to the
# runtime directory given on the command line. CPU/dummy renderer only.
#
# Usage:
#   godot4 --headless --path godot_walk -s res://evidence/2026-12-14-luanti-voxel-cathedral/scripts/export_hall_v2.gd -- <out_dir>

const ROOM_DIR := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v2/"
const SPEC_PATH := ROOM_DIR + "geometry_spec.json"
const BUILDER_PATH := ROOM_DIR + "general_loft_mesh.gd"
const TEXTURE_ROOT := ROOM_DIR + "textures/"


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	if args.is_empty():
		push_error("out directory argument missing")
		quit(2)
		return
	var out_dir := String(args[0])
	DirAccess.make_dir_recursive_absolute(out_dir)

	var spec: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(SPEC_PATH))
	if spec.is_empty():
		push_error("spec failed to parse")
		quit(3)
		return

	var builder = load(BUILDER_PATH)
	var result: Dictionary = builder.build(spec["stations"], spec["loft"], _materials())
	var mesh: ArrayMesh = result["mesh"]
	var metrics: Dictionary = result["metrics"]

	var obj_path := out_dir.path_join("hall_v2.obj")
	var obj_report := _write_obj(mesh, obj_path)
	var report := {
		"spec_path": SPEC_PATH,
		"builder_path": BUILDER_PATH,
		"spec_sha256": FileAccess.get_sha256(SPEC_PATH),
		"builder_sha256": FileAccess.get_sha256(BUILDER_PATH),
		"mesh_triangle_count": int(metrics["triangle_count"]),
		"mesh_corridor_triangle_count": int(metrics["corridor_triangle_count"]),
		"mesh_cap_triangle_count": int(metrics["cap_triangle_count"]),
		"mesh_surface_count": mesh.get_surface_count(),
		"mesh_aabb": [mesh.get_aabb().position.x, mesh.get_aabb().position.y,
			mesh.get_aabb().position.z, mesh.get_aabb().size.x,
			mesh.get_aabb().size.y, mesh.get_aabb().size.z],
		"vertex_hash_sha256": String(metrics.get("vertex_hash_sha256", "")),
		"obj": obj_report,
		"textures": {
			"floor": _texture_report(TEXTURE_ROOT + "floor_sheet.png"),
			"wall": _texture_report(TEXTURE_ROOT + "wall_section_sheet.png"),
			"ceiling": _texture_report(TEXTURE_ROOT + "ceiling_sheet.png"),
		},
	}
	var report_path := out_dir.path_join("hall_v2_export_report.json")
	var handle := FileAccess.open(report_path, FileAccess.WRITE)
	handle.store_string(JSON.stringify(report, "  "))
	handle.close()
	print(JSON.stringify(report, "  "))
	quit(0)


func _texture_material(texture: Texture2D) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_texture = texture
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	return material


func _materials() -> Dictionary:
	var wall := _texture_material(_load_texture(TEXTURE_ROOT + "wall_section_sheet.png"))
	var floor_material := _texture_material(_load_texture(TEXTURE_ROOT + "floor_sheet.png"))
	var ceiling := _texture_material(_load_texture(TEXTURE_ROOT + "ceiling_sheet.png"))
	return {
		"floor": floor_material,
		"lower": wall,
		"upper": wall,
		"ceiling": ceiling,
		"cap": wall,
	}


func _load_texture(resource_path: String) -> Texture2D:
	var absolute := ProjectSettings.globalize_path(resource_path)
	var image := Image.new()
	var error := image.load(absolute)
	if error != OK:
		push_error("texture load failed for %s (%d)" % [absolute, error])
		return null
	return ImageTexture.create_from_image(image)


func _texture_report(resource_path: String) -> Dictionary:
	var absolute := ProjectSettings.globalize_path(resource_path)
	var image := Image.new()
	var error := image.load(absolute)
	if error != OK:
		return {"path": resource_path, "loaded": false, "error": error}
	return {
		"path": resource_path,
		"sha256": FileAccess.get_sha256(absolute),
		"width": image.get_width(),
		"height": image.get_height(),
		"file_bytes": FileAccess.open(absolute, FileAccess.READ).get_length(),
	}


func _write_obj(mesh: ArrayMesh, obj_path: String) -> Dictionary:
	var lines := PackedStringArray()
	lines.append("# Hall loft v2 (#406) exported for Luanti voxel #410")
	var vertex_base := 1
	var uv_base := 1
	var normal_base := 1
	var triangles := 0
	var surfaces := 0
	for surface_index in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface_index)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
		var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
		var raw_indices = arrays[Mesh.ARRAY_INDEX]
		var indices := PackedInt32Array()
		if raw_indices != null:
			indices = raw_indices
		var has_normals := normals.size() == vertices.size()
		var has_uvs := uvs.size() == vertices.size()
		if indices.is_empty():
			indices.resize(vertices.size())
			for index in vertices.size():
				indices[index] = index
		for vertex in vertices:
			lines.append("v %.6f %.6f %.6f" % [vertex.x, vertex.y, vertex.z])
		if has_uvs:
			for uv in uvs:
				lines.append("vt %.6f %.6f" % [uv.x, uv.y])
		if has_normals:
			for normal in normals:
				lines.append("vn %.6f %.6f %.6f" % [normal.x, normal.y, normal.z])
		for triangle in range(0, indices.size(), 3):
			var face := PackedStringArray()
			for corner in 3:
				var index := indices[triangle + corner]
				var v := index + vertex_base
				if has_uvs and has_normals:
					face.append("%d/%d/%d" % [v, index + uv_base, index + normal_base])
				elif has_normals:
					face.append("%d//%d" % [v, index + normal_base])
				elif has_uvs:
					face.append("%d/%d" % [v, index + uv_base])
				else:
					face.append("%d" % v)
			lines.append("f " + " ".join(face))
			triangles += 1
		vertex_base += vertices.size()
		uv_base += uvs.size()
		normal_base += normals.size()
		surfaces += 1
		lines.append("usemtl surface_%d" % surface_index)
		lines.append("mtllib hall_v2.mtl")

	var file := FileAccess.open(obj_path, FileAccess.WRITE)
	if file == null:
		push_error("cannot open %s" % obj_path)
		return {"path": obj_path, "written": false}
	file.store_string("\n".join(lines) + "\n")
	file.close()
	return {
		"path": obj_path,
		"written": true,
		"bytes": FileAccess.open(obj_path, FileAccess.READ).get_length(),
		"triangles": triangles,
		"surfaces": surfaces,
		"sha256": FileAccess.get_sha256(obj_path),
	}
