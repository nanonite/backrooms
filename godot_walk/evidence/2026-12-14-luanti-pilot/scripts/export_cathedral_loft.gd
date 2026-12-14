extends SceneTree

# #409 P3 helper: build the measured Cathedral slot loft (the #398 aligned
# candidate, 2,882 triangles) and write it out as OBJ and GLB for the Luanti
# pilot.  Nothing is written into the repository: both files go to the runtime
# directory given on the command line.
#
# Usage (headless, no GPU):
#   godot --headless --path godot_walk -s res://evidence/2026-12-14-luanti-pilot/scripts/export_cathedral_loft.gd \
#       -- <out_dir>

const SPEC_PATH := "res://evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/geometry_spec_aligned.json"
const BUILDER_PATH := "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/loft_mesh.gd"
const TEXTURE_ROOT := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/textures/"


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

	var materials := _materials()
	var builder = load(BUILDER_PATH)
	var result: Dictionary = builder.build(spec["stations"], spec["loft"], materials, {})
	var mesh: ArrayMesh = result["mesh"]
	var metrics: Dictionary = result["metrics"]

	var obj_path := out_dir.path_join("cathedral_loft_aligned.obj")
	var glb_path := out_dir.path_join("cathedral_loft_aligned.glb")
	var merged_glb_path := out_dir.path_join("cathedral_loft_aligned_merged.glb")
	var obj_report := _write_obj(mesh, obj_path)
	var glb_ok := _write_glb(mesh, glb_path)
	var merged_ok := _write_glb(_merge_surfaces(mesh, null), merged_glb_path)

	var report := {
		"spec_path": SPEC_PATH,
		"builder_path": BUILDER_PATH,
		"spec_sha256": FileAccess.get_sha256(SPEC_PATH),
		"builder_sha256": FileAccess.get_sha256(BUILDER_PATH),
		"mesh_triangle_count": int(metrics["triangle_count"]),
		"mesh_surface_count": mesh.get_surface_count(),
		"mesh_aabb": [mesh.get_aabb().position.x, mesh.get_aabb().position.y, mesh.get_aabb().position.z,
			mesh.get_aabb().size.x, mesh.get_aabb().size.y, mesh.get_aabb().size.z],
		"uv_layout": String(metrics.get("uv_layout", "")),
		"vertex_hash_sha256": String(metrics.get("vertex_hash_sha256", "")),
		"obj": obj_report,
		"glb_path": glb_path,
		"glb_written": glb_ok,
		"glb_bytes": _file_size(glb_path),
		"merged_glb_path": merged_glb_path,
		"merged_glb_written": merged_ok,
		"merged_glb_bytes": _file_size(merged_glb_path),
		"merged_glb_sha256": FileAccess.get_sha256(merged_glb_path),
		"texture_wall": _texture_report(TEXTURE_ROOT + "wall_section_sheet.png"),
		"texture_floor": _texture_report(TEXTURE_ROOT + "floor_sheet.png"),
	}
	var report_path := out_dir.path_join("export_report.json")
	var handle := FileAccess.open(report_path, FileAccess.WRITE)
	handle.store_string(JSON.stringify(report, "  "))
	handle.close()
	print(JSON.stringify(report, "  "))
	quit(0)


func _materials() -> Dictionary:
	var wall_texture := _load_texture(TEXTURE_ROOT + "wall_section_sheet.png")
	var floor_texture := _load_texture(TEXTURE_ROOT + "floor_sheet.png")
	var wall_material := StandardMaterial3D.new()
	wall_material.albedo_texture = wall_texture
	wall_material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	var floor_material := StandardMaterial3D.new()
	floor_material.albedo_texture = floor_texture
	floor_material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	return {"floor": floor_material, "lower": wall_material, "upper": wall_material, "cap": wall_material}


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
		"rgba_bytes": image.get_width() * image.get_height() * 4,
		"file_bytes": _file_size(absolute),
	}


func _file_size(resource_path: String) -> int:
	var file := FileAccess.open(resource_path, FileAccess.READ)
	if file == null:
		return -1
	var size := file.get_length()
	file.close()
	return size


func _write_obj(mesh: ArrayMesh, obj_path: String) -> Dictionary:
	var lines := PackedStringArray()
	lines.append("# Cathedral aligned slot loft (#398) exported for Luanti pilot #409")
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
			# SurfaceTool.commit() can produce non-indexed arrays; emit the
			# vertices in triangle order.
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
		var material := mesh.surface_get_material(surface_index)
		if material is BaseMaterial3D and (material as BaseMaterial3D).albedo_texture != null:
			lines.append("usemtl surface_%d" % surface_index)
			lines.append("mtllib cathedral_loft_aligned.mtl")

	var file := FileAccess.open(obj_path, FileAccess.WRITE)
	if file == null:
		push_error("cannot open %s" % obj_path)
		return {"path": obj_path, "written": false}
	file.store_string("\n".join(lines) + "\n")
	file.close()
	return {
		"path": obj_path,
		"written": true,
		"bytes": _file_size(obj_path),
		"triangles": triangles,
		"surfaces": surfaces,
		"sha256": FileAccess.get_sha256(obj_path),
	}


func _merge_surfaces(mesh: ArrayMesh, material: Material) -> ArrayMesh:
	# One surface, no material: Luanti's glTF loader rejects embedded images
	# ("embedded images are not supported"), and an entity mesh takes its
	# texture from the entity definition instead. UVs are kept, so the engine's
	# texture maps onto the measured atlas coordinates.
	var merged := ArrayMesh.new()
	for surface_index in mesh.get_surface_count():
		merged.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, mesh.surface_get_arrays(surface_index))
		if material != null:
			merged.surface_set_material(merged.get_surface_count() - 1, material)
	return merged


func _write_glb(mesh: ArrayMesh, glb_path: String) -> bool:
	var root := Node3D.new()
	root.name = "CathedralLoftAligned"
	for surface_index in mesh.get_surface_count():
		var instance := MeshInstance3D.new()
		instance.name = "Surface%d" % surface_index
		var single := ArrayMesh.new()
		single.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, mesh.surface_get_arrays(surface_index))
		single.surface_set_material(0, mesh.surface_get_material(surface_index))
		instance.mesh = single
		root.add_child(instance)
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var append_error := document.append_from_scene(root, state)
	if append_error != OK:
		push_error("glTF append failed: %d" % append_error)
		return false
	var write_error := document.write_to_filesystem(state, glb_path)
	if write_error != OK:
		push_error("glTF write failed: %d" % write_error)
		return false
	return true
