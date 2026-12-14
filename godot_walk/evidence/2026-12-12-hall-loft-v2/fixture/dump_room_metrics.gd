extends SceneTree

# Headless G4 mesh receipt for the #406 hall loft v2 (and its v1 control).
# Read-only: the builder and textures are loaded from the committed room, and
# the receipt is written outside the library.  Parameters keep the same script
# usable for v1 and v2 so the two receipts are directly comparable.
#
# Usage:
#   godot4 --headless --path godot_walk \
#     --script res://evidence/2026-12-12-hall-loft-v2/fixture/dump_room_metrics.gd \
#     -- --spec=res://...json --builder=res://.../general_loft_mesh.gd \
#     --textures=res://.../textures/ --room-id=industrial-hall-loft-v2 \
#     --out=/abs/metrics.json

const SURFACES := ["floor", "lower", "upper", "ceiling", "cap"]

var spec_path := ""
var builder_path := ""
var texture_root := ""
var room_id := ""
var output_path := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--spec="):
			spec_path = argument.trim_prefix("--spec=")
		elif argument.begins_with("--builder="):
			builder_path = argument.trim_prefix("--builder=")
		elif argument.begins_with("--textures="):
			texture_root = argument.trim_prefix("--textures=")
		elif argument.begins_with("--room-id="):
			room_id = argument.trim_prefix("--room-id=")
		elif argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	if (
		spec_path.is_empty()
		or builder_path.is_empty()
		or texture_root.is_empty()
		or room_id.is_empty()
		or output_path.is_empty()
	):
		printerr("--spec=, --builder=, --textures=, --room-id= and --out= are required")
		quit(2)
		return
	call_deferred("_run")


func _run() -> void:
	var spec := _load_json(spec_path)
	var builder: GDScript = load(builder_path) as GDScript
	if builder == null:
		printerr("Could not load builder: ", builder_path)
		quit(1)
		return
	var result: Dictionary = builder.build(spec["stations"], spec["loft"], _materials())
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
	var waist := _waist_values(spec["stations"])
	var waist_min := 0.0
	if not waist.is_empty():
		waist_min = waist.min()
	var receipt := {
		"schema_version": 1,
		"issue": 406,
		"room_id": room_id,
		"spec": spec_path,
		"builder": builder_path,
		"textures": texture_root,
		"candidate_id": String(spec["candidate_id"]),
		"extrinsic_convention": String(
			spec.get("generation", {}).get("extrinsic_convention", "unknown")
		),
		"station_count": (spec["stations"] as Array).size(),
		"samples_per_station_interval": int(
			spec["loft"]["samples_per_station_interval"]
		),
		"triangle_count": int(metrics["triangle_count"]),
		"corridor_triangle_count": int(metrics["corridor_triangle_count"]),
		"cap_triangle_count": int(metrics["cap_triangle_count"]),
		"ring_count": int(metrics["ring_count"]),
		"ring_vertex_count": int(metrics["ring_vertex_count"]),
		"surface_count": mesh.get_surface_count(),
		"face_vertex_count": faces.size(),
		"surfaces": surface_records,
		"bounds": metrics["bounds"],
		"max_dihedral_degrees": float(metrics["max_dihedral_degrees"]),
		"max_cross_section_dihedral_degrees": float(
			metrics["max_cross_section_dihedral_degrees"]
		),
		"max_longitudinal_dihedral_degrees": float(
			metrics["max_longitudinal_dihedral_degrees"]
		),
		"max_floor_wall_dihedral_degrees": float(
			metrics["max_floor_wall_dihedral_degrees"]
		),
		"max_wall_ceiling_dihedral_degrees": float(
			metrics["max_wall_ceiling_dihedral_degrees"]
		),
		"strata": metrics["strata"],
		"vertex_hash_sha256": String(metrics["vertex_hash_sha256"]),
		"waist_min_m": waist_min,
		"waist_median_m": _median(waist),
		"capsule_clearance_m": 0.0 if waist.is_empty() else waist_min / 2.0 - 0.30,
	}
	var absolute := ProjectSettings.globalize_path(output_path)
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		printerr("Could not write metrics: ", output_path)
		quit(1)
		return
	file.store_string(JSON.stringify(receipt, "  ") + "\n")
	file.close()
	print(
		"DUMPED_ROOM_METRICS: %s triangles=%d ring_vertices=%d waist_min=%.4f "
		% [room_id, receipt["triangle_count"], receipt["ring_vertex_count"], waist_min]
	)
	quit(0)


func _waist_values(stations: Array) -> Array[float]:
	var values: Array[float] = []
	for station: Dictionary in stations:
		if station.has("waist_width_m"):
			values.append(float(station["waist_width_m"]))
		elif station.has("waist_half_width_m"):
			values.append(2.0 * float(station["waist_half_width_m"]))
	return values


func _median(values: Array[float]) -> float:
	if values.is_empty():
		return 0.0
	var ordered := values.duplicate()
	ordered.sort()
	var middle := ordered.size() / 2
	if ordered.size() % 2 == 1:
		return ordered[middle]
	return 0.5 * (ordered[middle - 1] + ordered[middle])


func _materials() -> Dictionary:
	var materials := {}
	for surface in SURFACES:
		var file_name := "wall_section_sheet.png"
		if surface == "floor":
			file_name = "floor_sheet.png"
		elif surface == "ceiling":
			file_name = "ceiling_sheet.png"
		var image := Image.load_from_file(
			ProjectSettings.globalize_path(texture_root + file_name)
		)
		var material := StandardMaterial3D.new()
		material.albedo_texture = ImageTexture.create_from_image(image)
		materials[surface] = material
	return materials


func _load_json(path: String) -> Dictionary:
	var text := FileAccess.get_file_as_string(path)
	if text.is_empty():
		printerr("Could not read spec: ", path)
		quit(1)
		return {}
	return JSON.parse_string(text) as Dictionary
