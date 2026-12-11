extends SceneTree

# Determinism and regression fixture for issue 395.
#
# It builds the same spec with the #385 builder (slot-canyon-loft-v2) and the
# new #395 builder (slot-canyon-loft-v3-unique) and writes one compact JSON
# receipt:
#
#   * v2 builder + v2 spec  -> the committed swatch baseline;
#   * v3 builder + v2 spec  -> proves the new generator's "swatch" path is
#                              bit-identical to the old generator;
#   * v3 builder + v3 spec  -> proves the unique layout changes only UVs.
#
# Nothing is written into a library room.  The receipt holds hashes and metrics
# only, so it is safe to commit.

const V2_BUILDER := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/loft_mesh.gd")
const V3_BUILDER := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/loft_mesh.gd")
const V2_SPEC := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v2/geometry_spec.json"
const V3_SPEC := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/geometry_spec.json"
const BAKE := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/ao_bake.json"
const SURFACE_NAMES := ["floor", "lower", "upper", "cap"]
const METRIC_KEYS := [
	"triangle_count",
	"corridor_triangle_count",
	"cap_triangle_count",
	"max_dihedral_degrees",
	"max_dihedral_wall_degrees",
	"max_dihedral_longitudinal_degrees",
	"max_dihedral_cross_section_degrees",
	"max_dihedral_floor_wall_degrees",
	"max_ring_height_m",
	"vertex_colour_count",
	"vertex_hash_sha256",
	"colour_hash_sha256",
	"uv_layout",
	"uv_left_span_m",
	"uv_right_span_m",
	"uv_floor_span_m",
	"uv_left_section_span_m",
	"uv_right_section_span_m",
]

var output_path := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	if output_path.is_empty():
		printerr("An --out= path is required")
		quit(2)
		return
	call_deferred("_run")


func _run() -> void:
	var bake := _load_json(BAKE)
	var v2_spec := _load_json(V2_SPEC)
	var v3_spec := _load_json(V3_SPEC)
	if bake.is_empty() or v2_spec.is_empty() or v3_spec.is_empty():
		printerr("Could not load the bake or a spec")
		quit(1)
		return
	var materials := _materials()
	var baseline := _build(V2_BUILDER, v2_spec, materials, bake)
	var replayed := _build(V3_BUILDER, v2_spec, materials, bake)
	var unique := _build(V3_BUILDER, v3_spec, materials, bake)
	var receipt := {
		"schema_version": 1,
		"issue": 395,
		"v2_builder_v2_spec": baseline,
		"v3_builder_v2_spec": replayed,
		"v3_builder_v3_spec": unique,
		"checks": {
			"swatch_uv_identical": _uv_hashes(baseline) == _uv_hashes(replayed),
			"swatch_geometry_identical": _geometry_hashes(baseline) == _geometry_hashes(replayed),
			"swatch_colour_identical": _colour_hashes(baseline) == _colour_hashes(replayed),
			"unique_geometry_identical": _geometry_hashes(baseline) == _geometry_hashes(unique),
			"unique_colour_identical": _colour_hashes(baseline) == _colour_hashes(unique),
			"unique_uv_differs": _uv_hashes(baseline) != _uv_hashes(unique),
			"unique_vertex_hash_identical": String(baseline["metrics"]["vertex_hash_sha256"]) == String(unique["metrics"]["vertex_hash_sha256"]),
			"unique_colour_hash_identical": String(baseline["metrics"]["colour_hash_sha256"]) == String(unique["metrics"]["colour_hash_sha256"]),
			"unique_layout_selected": String(unique["metrics"]["uv_layout"]) == "unique_two_sided",
			"swatch_layout_selected": String(replayed["metrics"]["uv_layout"]) == "swatch",
		},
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
	var checks: Dictionary = receipt["checks"]
	var failed := 0
	for key: String in checks:
		if not bool(checks[key]):
			printerr("CHECK_FAILED: ", key)
			failed += 1
	if failed > 0:
		quit(1)
		return
	print("LAYOUT_COMPARISON_READY: ", output_path)
	quit(0)


func _materials() -> Dictionary:
	var floor_material := StandardMaterial3D.new()
	var wall_material := StandardMaterial3D.new()
	return {"floor": floor_material, "lower": wall_material, "upper": wall_material, "cap": wall_material}


func _build(builder: GDScript, spec: Dictionary, materials: Dictionary, bake: Dictionary) -> Dictionary:
	var result: Dictionary = builder.build(spec["stations"], spec["loft"], materials, bake)
	var mesh: ArrayMesh = result["mesh"]
	var metrics: Dictionary = result["metrics"]
	var surfaces: Array[Dictionary] = []
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
		var colours: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
		var indices: PackedInt32Array = (
			arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		)
		surfaces.append(
			{
				"name": SURFACE_NAMES[surface] if surface < SURFACE_NAMES.size() else "surface_%d" % surface,
				"vertex_count": vertices.size(),
				"triangle_count": vertices.size() / 3,
				"geometry_sha256": _hash_bytes(var_to_bytes(vertices) + var_to_bytes(indices)),
				"uv_sha256": _hash_bytes(var_to_bytes(uvs)),
				"colour_sha256": _hash_bytes(var_to_bytes(colours)),
			}
		)
	var compact: Dictionary = {}
	for key: String in METRIC_KEYS:
		if metrics.has(key):
			compact[key] = metrics[key]
	return {"surfaces": surfaces, "metrics": compact}


func _uv_hashes(receipt: Dictionary) -> String:
	var parts: Array[String] = []
	for surface: Dictionary in receipt["surfaces"]:
		parts.append(String(surface["uv_sha256"]))
	return "|".join(parts)


func _geometry_hashes(receipt: Dictionary) -> String:
	var parts: Array[String] = []
	for surface: Dictionary in receipt["surfaces"]:
		parts.append(String(surface["geometry_sha256"]))
	return "|".join(parts)


func _colour_hashes(receipt: Dictionary) -> String:
	var parts: Array[String] = []
	for surface: Dictionary in receipt["surfaces"]:
		parts.append(String(surface["colour_sha256"]))
	return "|".join(parts)


func _hash_bytes(data: PackedByteArray) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(data)
	return context.finish().hex_encode()


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	if not parsed is Dictionary:
		return {}
	return parsed as Dictionary
