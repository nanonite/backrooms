extends SceneTree

# Dump one loft spec's authored mesh metrics with a chosen library mesh builder.
# Read-only: the builder is loaded from the committed library room and the spec
# is a committed spec or a #405 candidate.  Nothing is written into the library
# room, catalog or frozen files.
#
# Usage:
#   godot4 --headless --path godot_walk \
#     --script res://evidence/2026-12-12-vggt-convention-audit/fixture/dump_loft_metrics.gd \
#     -- --spec=res://...json --builder=res://.../loft_mesh.gd --out=/abs/metrics.json

var spec_path := ""
var builder_path := ""
var output_path := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--spec="):
			spec_path = argument.trim_prefix("--spec=")
		elif argument.begins_with("--builder="):
			builder_path = argument.trim_prefix("--builder=")
		elif argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	if spec_path.is_empty() or builder_path.is_empty() or output_path.is_empty():
		printerr("--spec=, --builder= and --out= are required")
		quit(2)
		return
	call_deferred("_run")


func _run() -> void:
	var text := FileAccess.get_file_as_string(spec_path)
	if text.is_empty():
		printerr("Could not read spec: ", spec_path)
		quit(1)
		return
	var parsed: Variant = JSON.parse_string(text)
	if parsed == null or typeof(parsed) != TYPE_DICTIONARY:
		printerr("Spec is not a JSON object: ", spec_path)
		quit(1)
		return
	var spec: Dictionary = parsed
	var builder: GDScript = load(builder_path) as GDScript
	if builder == null:
		printerr("Could not load builder: ", builder_path)
		quit(1)
		return
	var materials := {}
	for key in ["floor", "lower", "upper", "ceiling", "cap"]:
		var material := StandardMaterial3D.new()
		material.resource_name = key
		materials[key] = material
	var result: Dictionary = builder.build(spec["stations"], spec["loft"], materials)
	var metrics: Dictionary = result["metrics"]
	var stations: Array = spec["stations"]
	var waist_min := INF
	var waist_values: Array[float] = []
	for station: Dictionary in stations:
		var waist := 0.0
		if station.has("waist_width_m"):
			waist = float(station["waist_width_m"])
		elif station.has("waist_half_width_m"):
			waist = 2.0 * float(station["waist_half_width_m"])
		else:
			continue
		waist_values.append(waist)
		waist_min = minf(waist_min, waist)
	var receipt := {
		"schema_version": 1,
		"issue": 405,
		"spec": spec_path,
		"builder": builder_path,
		"triangle_count": int(metrics["triangle_count"]),
		"ring_count": int(metrics.get("ring_count", 0)),
		"ring_vertex_count": int(metrics.get("ring_vertex_count", 0)),
		"max_dihedral_degrees": float(metrics.get("max_dihedral_degrees", 0.0)),
		"max_dihedral_floor_wall_degrees": float(
			metrics.get(
				"max_dihedral_floor_wall_degrees",
				metrics.get("max_floor_wall_dihedral_degrees", 0.0),
			)
		),
		"max_dihedral_wall_ceiling_degrees": float(
			metrics.get("max_wall_ceiling_dihedral_degrees", 0.0)
		),
		"strata": metrics.get("strata", {}),
		"station_count": stations.size(),
		"waist_min_m": 0.0 if waist_min == INF else waist_min,
		"waist_median_m": _median(waist_values),
		"capsule_clearance_m": 0.0 if waist_min == INF else waist_min / 2.0 - 0.30,
	}
	var absolute := ProjectSettings.globalize_path(output_path)
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		printerr("Could not write metrics: ", output_path)
		quit(1)
		return
	file.store_string(JSON.stringify(receipt) + "\n")
	file.close()
	print(
		"DUMPED_LOFT_METRICS: triangles=%d waist_min=%.4f max_dihedral=%.3f"
		% [receipt["triangle_count"], receipt["waist_min_m"], receipt["max_dihedral_degrees"]]
	)
	quit(0)


func _median(values: Array[float]) -> float:
	if values.is_empty():
		return 0.0
	var ordered := values.duplicate()
	ordered.sort()
	var middle := ordered.size() / 2
	if ordered.size() % 2 == 1:
		return ordered[middle]
	return 0.5 * (ordered[middle - 1] + ordered[middle])
