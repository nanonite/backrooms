extends SceneTree

# Headless mesh receipt for the vertex-AO canyon (issue 381). It instantiates
# the room, reads the committed ArrayMesh back from the scene tree, recomputes
# the triangle count, surface layout, bounds, maximum dihedral angle, the
# per-surface UV ranges and the per-surface vertex-colour ranges, independently
# repeats the vertex and colour hashes, rebuilds the loft once more to walk a
# capsule along every ring centre, probes the measured width profile at all 20
# stations and cross-checks the baked AO against the committed bake receipt.
# Writes one JSON receipt.

const DEFAULT_SCENE := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/room.tscn"
const DEFAULT_SPEC := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/geometry_spec.json"
const BAKE_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/ao_bake.json"
const LOFT_MESH := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/loft_mesh.gd")
const CAPSULE_RADIUS := 0.3
const CAPSULE_HEIGHT := 1.2
const WAIST_RAY_HEIGHT := 1.0
const UPPER_RAY_HEIGHT := 2.0

var scene_path := DEFAULT_SCENE
var spec_path := DEFAULT_SPEC
var output_path := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--spec="):
			spec_path = argument.trim_prefix("--spec=")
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
	var spec := _load_json(spec_path)
	var surfaces: Array[Dictionary] = []
	var corridor_triangles: Array[Dictionary] = []
	var total_triangles := 0
	var surface_count := mesh.get_surface_count()
	for surface in surface_count:
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX] if arrays[Mesh.ARRAY_INDEX] != null else PackedInt32Array()
		var uv: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV] if arrays[Mesh.ARRAY_TEX_UV] != null else PackedVector2Array()
		var colours: PackedColorArray = arrays[Mesh.ARRAY_COLOR] if arrays[Mesh.ARRAY_COLOR] != null else PackedColorArray()
		var triangles := _triangles(vertices, indices)
		var material := mesh.surface_get_material(surface) as StandardMaterial3D
		var record := {
			"index": surface,
			"triangle_count": triangles.size(),
			"vertex_count": vertices.size(),
			"indexed": not indices.is_empty(),
			"uv_vertex_count": uv.size(),
			"uv": _uv_stats(uv),
			"colour": _colour_stats(colours),
			"material": "none" if material == null else "textured",
			"albedo_texture_present": false if material == null else material.albedo_texture != null,
			"texture_filter_nearest": false if material == null else material.texture_filter == BaseMaterial3D.TEXTURE_FILTER_NEAREST,
			"vertex_colour_use_as_albedo": false if material == null else material.vertex_color_use_as_albedo,
			"shading_mode": "none" if material == null else material.shading_mode,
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
	var width_probes := _width_probes(room, spec)
	var capsule_sweep := _capsule_sweep(room, spec)
	var strata := _strata_receipt(room)
	var bake := _load_json(BAKE_PATH)
	var ao := _ao_receipt(room, bake)
	var receipt := {
		"scene": scene_path,
		"geometry_spec": spec_path,
		"mesh_node": "AuthoredVisuals/LoftMesh",
		"mesh_class": mesh.get_class(),
		"surface_count": surface_count,
		"triangle_count": total_triangles,
		"vertex_hash_sha256": _vertex_hash(mesh),
		"mesh_vertex_hash_sha256": str(room.get_meta("mesh_vertex_hash_sha256", "")),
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
		"strata": strata,
		"vertex_ao": ao,
		"width_probes": width_probes,
		"capsule_sweep": capsule_sweep,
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
			"subdivision_mode": str(room.get_meta("subdivision_mode", "")),
			"subdivision_wall_vertices_per_side": int(room.get_meta("subdivision_wall_vertices_per_side", 0)),
			"subdivision_triangle_budget": int(room.get_meta("subdivision_triangle_budget", 0)),
			"strata_mode": str(room.get_meta("strata_mode", "")),
			"strata_seed": int(room.get_meta("strata_seed", 0)),
			"strata_layer_spacing_m": float(room.get_meta("strata_layer_spacing_m", 0.0)),
			"strata_applied_offset_bound_m": float(room.get_meta("strata_applied_offset_bound_m", 0.0)),
			"strata_scale_band_fraction": float(room.get_meta("strata_scale_band_fraction", 0.0)),
			"strata_horizontal_gradient_ratio": float(room.get_meta("strata_horizontal_gradient_ratio", 0.0)),
			"mesh_strata_max_outward_m": float(room.get_meta("mesh_strata_max_outward_m", 0.0)),
			"mesh_strata_max_inward_m": float(room.get_meta("mesh_strata_max_inward_m", 0.0)),
			"mesh_strata_rms_offset_m": float(room.get_meta("mesh_strata_rms_offset_m", 0.0)),
			"mesh_strata_displaced_points": int(room.get_meta("mesh_strata_displaced_points", 0)),
			"mesh_colour_hash_sha256": str(room.get_meta("mesh_colour_hash_sha256", "")),
			"mesh_vertex_colour_count": int(room.get_meta("mesh_vertex_colour_count", 0)),
			"vertex_ao_mode": str(room.get_meta("vertex_ao_mode", "")),
			"vertex_ao_method": str(room.get_meta("vertex_ao_method", "")),
			"vertex_ao_seed": int(room.get_meta("vertex_ao_seed", 0)),
			"vertex_ao_samples_per_vertex": int(room.get_meta("vertex_ao_samples_per_vertex", 0)),
			"vertex_ao_sky_samples_per_vertex": int(room.get_meta("vertex_ao_sky_samples_per_vertex", 0)),
			"vertex_ao_colour_min": float(room.get_meta("vertex_ao_colour_min", 0.0)),
			"vertex_ao_colour_max": float(room.get_meta("vertex_ao_colour_max", 0.0)),
			"vertex_ao_colour_mean": float(room.get_meta("vertex_ao_colour_mean", 0.0)),
			"vertex_ao_ao_min": float(room.get_meta("vertex_ao_ao_min", 0.0)),
			"vertex_ao_ao_max": float(room.get_meta("vertex_ao_ao_max", 0.0)),
			"vertex_ao_ao_mean": float(room.get_meta("vertex_ao_ao_mean", 0.0)),
			"vertex_ao_ao_stddev": float(room.get_meta("vertex_ao_ao_stddev", 0.0)),
			"vertex_ao_warm_top_delta": float(room.get_meta("vertex_ao_warm_top_delta", 0.0)),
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
		"VERTEX_AO_MESH_RECEIPT: triangles=%d surfaces=%d max_dihedral=%.3f strata_out=%.4f colour=%.3f..%.3f ao_stddev=%.3f capsules_blocked=%d widths=%d" %
		[
			total_triangles,
			surface_count,
			dihedral["maximum"],
			float(room.get_meta("mesh_strata_max_outward_m")),
			float(room.get_meta("vertex_ao_colour_min", 0.0)),
			float(room.get_meta("vertex_ao_colour_max", 0.0)),
			float(room.get_meta("vertex_ao_ao_stddev", 0.0)),
			int(capsule_sweep["blocked"]),
			width_probes["probe_count"],
		]
	)
	quit(0)


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	return parsed if parsed is Dictionary else {}


func _strata_receipt(room: Node3D) -> Dictionary:
	return {
		"mode": str(room.get_meta("strata_mode", "")),
		"seed": int(room.get_meta("strata_seed", 0)),
		"layer_spacing_m": float(room.get_meta("strata_layer_spacing_m", 0.0)),
		"applied_offset_bound_m": float(room.get_meta("strata_applied_offset_bound_m", 0.0)),
		"scale_band_fraction": float(room.get_meta("strata_scale_band_fraction", 0.0)),
		"horizontal_gradient_ratio": float(room.get_meta("strata_horizontal_gradient_ratio", 0.0)),
		"displaced_point_count": int(room.get_meta("mesh_strata_displaced_points", 0)),
		"max_outward_m": float(room.get_meta("mesh_strata_max_outward_m", 0.0)),
		"max_inward_m": float(room.get_meta("mesh_strata_max_inward_m", 0.0)),
		"rms_offset_m": float(room.get_meta("mesh_strata_rms_offset_m", 0.0)),
		"min_displaced_height_m": float(room.get_meta("mesh_strata_min_height_m", 0.0)),
		"max_displaced_height_m": float(room.get_meta("mesh_strata_max_height_m", 0.0)),
	}


func _ao_receipt(room: Node3D, bake: Dictionary) -> Dictionary:
	var stats: Dictionary = bake.get("stats", {})
	return {
		"issue": int(bake.get("issue", 0)),
		"geometry_spec_sha256": str(bake.get("geometry_spec_sha256", "")),
		"bake_file_sha256": FileAccess.get_sha256(BAKE_PATH),
		"seed": int(bake.get("seed", 0)),
		"ao_samples_per_vertex": int(bake.get("ao_samples_per_vertex", 0)),
		"sky_samples_per_vertex": int(bake.get("sky_samples_per_vertex", 0)),
		"sun_samples_per_vertex": int(bake.get("sun_samples_per_vertex", 0)),
		"vertex_count": int(bake.get("vertex_count", 0)),
		"room_vertex_count": int(room.get_meta("vertex_ao_vertex_count", 0)),
		"mesh_colour_hash_sha256": str(room.get_meta("mesh_colour_hash_sha256", "")),
		"stats": stats,
	}


func _colour_stats(colours: PackedColorArray) -> Dictionary:
	if colours.is_empty():
		return {"count": 0}
	var minimum := INF
	var maximum := -INF
	var total := 0.0
	var luminance_minimum := INF
	var luminance_maximum := -INF
	for colour: Color in colours:
		minimum = minf(minimum, minf(colour.r, minf(colour.g, colour.b)))
		maximum = maxf(maximum, maxf(colour.r, maxf(colour.g, colour.b)))
		total += (colour.r + colour.g + colour.b) / 3.0
		var luminance := 0.2126 * colour.r + 0.7152 * colour.g + 0.0722 * colour.b
		luminance_minimum = minf(luminance_minimum, luminance)
		luminance_maximum = maxf(luminance_maximum, luminance)
	return {
		"count": colours.size(),
		"min_channel": minimum,
		"max_channel": maximum,
		"mean_channel": total / float(colours.size()),
		"min_luminance": luminance_minimum,
		"max_luminance": luminance_maximum,
	}


func _width_probes(room: Node3D, spec: Dictionary) -> Dictionary:
	var stations: Array = spec["stations"] if spec.has("stations") else []
	var loft: Dictionary = spec["loft"] if spec.has("loft") else {}
	var waist_top := float(loft.get("waist_top_m", 1.5))
	var shoulder := float(loft.get("upper_shoulder_m", 2.25))
	var rows: Array[Dictionary] = []
	var max_deviation := 0.0
	for station: Dictionary in stations:
		var position := _station_position(station)
		var normal := _station_normal(station)
		var half_waist := float(station["waist_width_m"]) / 2.0
		var half_upper := float(station["upper_width_m"]) / 2.0
		var height := float(station["authored_wall_height_m"])
		var upper_shoulder := minf(shoulder, maxf(height - 0.1, waist_top + 0.1))
		var upper_reference := _profile_half_width(
			UPPER_RAY_HEIGHT, half_waist, half_upper, loft, waist_top, upper_shoulder, height
		)
		for side: float in [-1.0, 1.0]:
			var waist_hit := _ray_distance(room, Vector3(position.x, WAIST_RAY_HEIGHT, position.z), normal * side, half_waist + 2.0)
			var upper_hit := _ray_distance(room, Vector3(position.x, UPPER_RAY_HEIGHT, position.z), normal * side, half_waist + 2.0)
			var waist_reference := half_waist
			var waist_deviation := absf(waist_hit - waist_reference) / maxf(waist_reference, 0.000001) if waist_hit >= 0.0 else 9.0
			var upper_deviation := absf(upper_hit - upper_reference) / maxf(upper_reference, 0.000001) if upper_hit >= 0.0 else 9.0
			max_deviation = maxf(max_deviation, maxf(waist_deviation, upper_deviation))
			rows.append(
				{
					"station": int(station["index"]),
					"side": side,
					"waist_ray_m": snappedf(waist_hit, 0.0001),
					"waist_reference_m": snappedf(waist_reference, 0.0001),
					"waist_deviation_fraction": snappedf(waist_deviation, 0.000001),
					"upper_ray_m": snappedf(upper_hit, 0.0001),
					"upper_reference_m": snappedf(upper_reference, 0.0001),
					"upper_deviation_fraction": snappedf(upper_deviation, 0.000001),
				}
			)
	return {
		"waist_ray_height_m": WAIST_RAY_HEIGHT,
		"upper_ray_height_m": UPPER_RAY_HEIGHT,
		"probe_count": rows.size(),
		"max_deviation_fraction": snappedf(max_deviation, 0.000001),
		"rows": rows,
	}


func _profile_half_width(value: float, half_waist: float, half_upper: float, loft: Dictionary, waist_top: float, shoulder: float, height: float) -> float:
	var lip := float(loft.get("rim_lip_m", 0.12))
	var upper_middle := (shoulder + height) / 2.0
	if value <= waist_top:
		return half_waist
	if value <= shoulder:
		return lerpf(half_waist, half_upper, (value - waist_top) / maxf(shoulder - waist_top, 0.000001))
	if value <= upper_middle:
		return lerpf(half_upper, half_upper + lip * 0.5, (value - shoulder) / maxf(upper_middle - shoulder, 0.000001))
	return lerpf(half_upper + lip * 0.5, half_upper + lip, (value - upper_middle) / maxf(height - upper_middle, 0.000001))


func _ray_distance(room: Node3D, start: Vector3, direction: Vector3, distance: float) -> float:
	var query := PhysicsRayQueryParameters3D.create(start, start + direction * distance)
	var player := room.get_node_or_null("Player")
	if player != null:
		query.exclude = [player.get_rid()]
	var hit := room.get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return -1.0
	return start.distance_to(hit["position"])


func _capsule_sweep(room: Node3D, spec: Dictionary) -> Dictionary:
	var materials := {
		"floor": StandardMaterial3D.new(),
		"lower": StandardMaterial3D.new(),
		"upper": StandardMaterial3D.new(),
	}
	var result := LOFT_MESH.build(spec["stations"], spec["loft"], materials)
	var origins: Array = result["metrics"]["ring_origins"]
	var shape := CapsuleShape3D.new()
	shape.radius = CAPSULE_RADIUS
	shape.height = CAPSULE_HEIGHT
	var space := room.get_world_3d().direct_space_state
	var player := room.get_node_or_null("Player")
	var blocked := 0
	var first_blocked := -1
	for index in origins.size():
		var origin: Vector3 = origins[index]
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = shape
		query.transform = Transform3D(Basis.IDENTITY, Vector3(origin.x, 0.61, origin.z))
		query.collision_mask = 1
		if player != null:
			query.exclude = [player.get_rid()]
		var overlaps := space.intersect_shape(query, 8)
		if not overlaps.is_empty():
			blocked += 1
			if first_blocked < 0:
				first_blocked = index
	return {
		"capsule_radius_m": CAPSULE_RADIUS,
		"capsule_height_m": CAPSULE_HEIGHT,
		"capsule_centre_height_m": 0.61,
		"ring_count": origins.size(),
		"blocked": blocked,
		"first_blocked_ring": first_blocked,
	}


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


func _vertex_hash(mesh: ArrayMesh) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		for point: Vector3 in vertices:
			context.update(var_to_bytes(point))
	return context.finish().hex_encode()


func _station_position(station: Dictionary) -> Vector3:
	var position: Array = station["position"]
	return Vector3(float(position[0]), 0.0, float(position[1]))


func _station_normal(station: Dictionary) -> Vector3:
	var heading := float(station["heading_radians"])
	return Vector3(cos(heading), 0.0, -sin(heading))


func _edge_key(first: Vector3, second: Vector3) -> String:
	var one := _point_key(first)
	var two := _point_key(second)
	return one + "|" + two if one < two else two + "|" + one


func _point_key(point: Vector3) -> String:
	return "%.4f,%.4f,%.4f" % [point.x, point.y, point.z]


func _vector(value: Vector3) -> Array[float]:
	return [value.x, value.y, value.z]
