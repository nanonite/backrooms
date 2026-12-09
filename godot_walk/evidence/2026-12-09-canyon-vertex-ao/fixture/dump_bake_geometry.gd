extends SceneTree

# Headless geometry dump for the #381 vertex-AO bake. It builds the committed
# loft exactly as the room builder does (same spec, same subdivision, same
# strata displacement), writes one unique vertex record per loft grid id and
# every triangle id, and pins the spec and mesh hashes. The Python bake script
# traces this geometry; it does not re-implement the GDScript loft.

const DEFAULT_SPEC := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/geometry_spec.json"
const LOFT_MESH := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/loft_mesh.gd")

var spec_path := DEFAULT_SPEC
var output_path := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--spec="):
			spec_path = argument.trim_prefix("--spec=")
		elif argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	if output_path.is_empty():
		printerr("An --out= path is required")
		quit(2)
		return
	call_deferred("_run")


func _run() -> void:
	var spec := _load_json(spec_path)
	if spec.is_empty():
		printerr("Could not load geometry spec: ", spec_path)
		quit(1)
		return
	var materials := {
		"floor": StandardMaterial3D.new(),
		"lower": StandardMaterial3D.new(),
		"upper": StandardMaterial3D.new(),
	}
	var result := LOFT_MESH.build(spec["stations"], spec["loft"], materials)
	var bake: Dictionary = result["bake_geometry"]
	var metrics: Dictionary = result["metrics"]
	var receipt := {
		"schema_version": 1,
		"issue": 381,
		"candidate": "slot-canyon-vertex-ao-v1",
		"geometry_spec": spec_path,
		"geometry_spec_sha256": FileAccess.get_sha256(spec_path),
		"mesh_vertex_hash_sha256": metrics["vertex_hash_sha256"],
		"mesh_colour_hash_sha256": metrics["colour_hash_sha256"],
		"triangle_count": int(metrics["triangle_count"]),
		"ring_count": int(bake["ring_count"]),
		"ring_vertex_count": int(bake["ring_vertex_count"]),
		"vertex_count": int(bake["vertex_count"]),
		"cap_centre_ids": bake["cap_centre_ids"],
		"vertices": bake["vertices"],
		"triangles": bake["triangles"],
	}
	var absolute := ProjectSettings.globalize_path(output_path)
	DirAccess.make_dir_recursive_absolute(absolute.get_base_dir())
	var file := FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		printerr("Could not write bake geometry: ", output_path)
		quit(1)
		return
	file.store_string(JSON.stringify(receipt, "\t") + "\n")
	file.close()
	print(
		"BAKE_GEOMETRY_READY: vertices=%d triangles=%d spec_sha=%s" %
		[int(bake["vertex_count"]), int(metrics["triangle_count"]), String(receipt["geometry_spec_sha256"]).substr(0, 12)]
	)
	quit(0)


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	return parsed if parsed is Dictionary else {}
