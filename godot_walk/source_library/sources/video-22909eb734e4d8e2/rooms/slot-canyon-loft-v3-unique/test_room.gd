extends SceneTree

# Headless mechanical acceptance for the loft-v3 unique-UV slot-canyon
# candidate (issue 395 on the byte-identical #385 geometry). It proves the scene
# contains one lofted triangle mesh (no box slabs), the mesh follows the
# recorded station profile, the same mesh is the collider, the ring subdivision
# is bounded by the PSX triangle budget, the horizontal-strata field is
# deterministic and matches the spec probe table, the baked ambient occlusion is
# present in every surface colour channel and is multiplied into the unshaded
# nearest-filtered swatches, the walked floor is untouched, the measured widths
# stay inside the declared 13 % band, a capsule can pass every ring centre, the
# unique two-sided UV keeps the two walls in separate atlas halves with the
# declared section-arc spans, and the boundary/floor negative controls can
# detect a missing collider. It does not judge appearance.

const SCENE := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/room.tscn")
const LOFT_MESH := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/loft_mesh.gd")
const SPEC_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/geometry_spec.json"
const BAKE_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/ao_bake.json"
const CAPSULE_RADIUS := 0.3
const CAPSULE_HEIGHT := 1.2
const WAIST_RAY_HEIGHT := 1.0
const UPPER_RAY_HEIGHT := 2.0
const EPSILON := 0.001
const MAX_TRIANGLES := 3000
const MAX_WALL_DIHEDRAL := 70.0
const MAX_LONGITUDINAL_DIHEDRAL := 26.0
const MIN_DISTINCT_U_VALUES := 40
const SCALE_BAND_FRACTION := 0.13
const MIN_HORIZONTAL_GRADIENT_RATIO := 1.4
const MIN_STRATA_AMPLITUDE := 0.02
const MIN_AO_STDDEV := 0.08
const MIN_WARM_TOP_DELTA := 0.03
const MIN_COLOUR := 0.40
const MAX_COLOUR := 2.00
const MIN_LUMINANCE := 0.40

var _failed := false
var _spec: Dictionary = {}
var _spawn := Vector3(0.0, 0.6, -7.0)


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	_spec = _load_spec()
	_assert(not _spec.is_empty(), "geometry spec could not be loaded")
	if _spec.is_empty():
		quit(1)
		return
	_check_spec()
	var room := SCENE.instantiate() as Node3D
	root.add_child(room)
	await _physics_steps(20)
	var player := room.get_node("Player") as CharacterBody3D
	_assert(player != null, "player was not spawned")
	_assert(player.is_on_floor(), "player did not settle onto the loft floor")
	_check_metadata(room)
	_check_single_mesh(room)
	_check_uv_layout(room)
	_check_mesh_metrics(room)
	_check_vertex_ao(room)
	_check_strata_field(room)
	_check_collision(room)
	_check_capsule_sweep(room)
	_check_capsule_lane(room)
	_check_width_band(room)
	_check_overhang_probes(room)
	_check_open_sky(room)
	_check_floor_probes(room)
	_check_collision_negative(room)
	await _check_station_walk(room, player)
	await _check_forward_walk(room, player)
	await _check_lead_traversal(room, player)
	_check_reset(room, player)
	if _failed:
		quit(1)
		return
	print("SLOT_CANYON_LOFT_V3_UNIQUE_TESTS_PASSED")
	quit(0)


func _load_spec() -> Dictionary:
	var file := FileAccess.open(SPEC_PATH, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	if not parsed is Dictionary:
		return {}
	return parsed as Dictionary


func _check_spec() -> void:
	var stations: Array = _spec["stations"]
	var summary: Dictionary = _spec["summary"]
	var path: Dictionary = _spec["authored_path"]
	var loft: Dictionary = _spec["loft"]
	var subdivision: Dictionary = loft["subdivision"]
	var strata: Dictionary = loft["strata"]
	_assert(stations.size() == 20, "station count is not the recorded 20")
	_assert(absf(float(path["sinuosity"]) - 1.282) <= 0.03, "authored sinuosity is outside the recorded tolerance")
	_assert(absf(float(summary["waist_median_m"]) - 3.50) <= 0.05, "waist median is outside the recorded value")
	_assert(absf(float(summary["upper_median_m"]) - 1.40) <= 0.05, "upper median is outside the recorded value")
	_assert(float(summary["authored_wall_height_min_m"]) >= 3.6, "authored wall height is below the visible lower bound")
	_assert(float(path["minimum_nonadjacent_centre_distance_m"]) > 3.5, "corridor centreline self-intersects")
	_assert(int(loft["ring_vertex_count"]) == 25, "ring vertex count is not the subdivided 25")
	_assert(int(loft["ring_count"]) == 60, "ring count is not the bounded 60")
	_assert(int(loft["triangle_count"]) == int(summary["triangle_count"]), "spec triangle counts disagree")
	_assert(int(loft["triangle_count"]) == 2882, "triangle count is not the deterministic 2882")
	_assert(int(loft["triangle_count"]) <= MAX_TRIANGLES, "triangle count exceeds the PSX budget")
	_assert(int(subdivision["wall_vertices_per_side"]) == 11, "wall subdivision is not 11 vertices per side")
	_assert(int(subdivision["lower_segments"]) == 5, "lower-wall subdivision drifted")
	_assert(int(subdivision["waist_to_shoulder_segments"]) == 2, "waist-to-shoulder subdivision drifted")
	_assert(int(subdivision["shoulder_to_rim_segments"]) == 3, "shoulder-to-rim subdivision drifted")
	_assert(int(subdivision["triangle_budget"]) == MAX_TRIANGLES, "subdivision budget is not the PSX budget")
	_assert(int(strata["seed"]) == 380, "strata seed drifted")
	_assert(absf(float(strata["layer_spacing_m"]) - 0.90) <= 0.000001, "strata layer spacing drifted")
	_assert(float(strata["applied_offset_bound_m"]) <= 0.20, "strata offset bound exceeds the declared amplitude")
	_assert(float(strata["applied_offset_bound_m"]) > 0.02, "strata offset is too small to read as relief")
	_assert(float(strata["horizontal_gradient_ratio"]) >= MIN_HORIZONTAL_GRADIENT_RATIO, "strata field is not measurably horizontal")
	for station: Dictionary in stations:
		_assert(
			float(station["upper_width_m"]) < float(station["waist_width_m"]),
			"upper band is not narrower than the waist band at station %d" % int(station["index"]),
		)
	var first: Dictionary = stations[0]
	_spawn = Vector3(float((first["position"] as Array)[0]), 0.6, float((first["position"] as Array)[1]))


func _check_metadata(room: Node3D) -> void:
	_assert(not room.get_meta("registration_accepted"), "registration flag must stay false")
	_assert(not room.get_meta("scale_calibrated"), "scale flag must stay false")
	_assert(not room.get_meta("operator_approved"), "operator approval must stay false")
	_assert(room.get_meta("open_sky"), "room is not declared open-sky")
	_assert(room.get_meta("ceiling") == "none", "room declares a ceiling")
	_assert(room.get_node("PanoramaEnvironment") != null, "panorama environment is missing")
	_assert(room.get_node_or_null("Ceiling") == null, "a ceiling node exists")
	_assert(String(room.get_meta("collision_source")).contains("same loft mesh"), "collision source does not name the loft mesh")
	_assert(int(room.get_meta("mesh_triangle_count")) <= MAX_TRIANGLES, "mesh triangle count is not PSX-scale")
	_assert(String(room.get_meta("subdivision_mode")).contains("subdivision"), "subdivision mode is not recorded")
	_assert(String(room.get_meta("strata_mode")).contains("horizontal-layer"), "strata mode is not recorded")
	_assert(float(room.get_meta("strata_applied_offset_bound_m")) <= 0.20, "metadata strata bound exceeds the declared amplitude")
	_assert(float(room.get_meta("strata_scale_band_fraction")) == SCALE_BAND_FRACTION, "metadata does not keep the 13 % band")
	_assert(not String(room.get_meta("mesh_vertex_hash_sha256")).is_empty(), "mesh vertex hash is missing")
	_assert(not String(room.get_meta("mesh_colour_hash_sha256")).is_empty(), "mesh colour hash is missing")
	_assert(String(room.get_meta("vertex_ao_mode")).contains("ambient occlusion"), "vertex AO mode is not recorded")
	_assert(String(room.get_meta("vertex_ao_method")).contains("Monte Carlo"), "vertex AO method is not recorded")
	_assert(int(room.get_meta("vertex_ao_seed")) == 381, "vertex AO seed drifted")
	_assert(int(room.get_meta("vertex_ao_samples_per_vertex")) >= 64, "vertex AO has too few samples")
	_assert(int(room.get_meta("vertex_ao_sky_samples_per_vertex")) >= 16, "sky visibility has too few samples")
	_assert(float(room.get_meta("vertex_ao_occlusion_floor")) > 0.0, "the occlusion floor is not soft")
	_assert(float(room.get_meta("vertex_ao_ambient_gain")) > 0.0, "the ambient gain is not lifting the bake")
	_assert(room.get_meta("vertex_colour_use_as_albedo"), "vertex colour is not multiplied into the albedo")
	_assert(String(room.get_meta("vertex_colour_space")) == "linear", "vertex colour space is not recorded as linear")


func _check_single_mesh(room: Node3D) -> void:
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(room, meshes)
	_assert(meshes.size() == 1, "expected one loft MeshInstance3D, found %d" % meshes.size())
	if meshes.size() != 1:
		return
	var instance := meshes[0]
	_assert(instance.name == "LoftMesh", "the single mesh is not named LoftMesh")
	_assert(instance.mesh is ArrayMesh, "the loft mesh is not an ArrayMesh")
	var mesh := instance.mesh as ArrayMesh
	_assert(mesh.get_surface_count() == 4, "expected floor/lower/upper/cap surfaces")
	var triangles := 0
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		triangles += vertices.size() / 3
		_assert(not (arrays[Mesh.ARRAY_TEX_UV] as PackedVector2Array).is_empty(), "surface %d has no UVs" % surface)
		var material := mesh.surface_get_material(surface) as StandardMaterial3D
		_assert(material != null, "surface %d has no material" % surface)
		if material != null:
			_assert(material.albedo_texture != null, "surface %d has no swatch texture" % surface)
			_assert(material.texture_filter == BaseMaterial3D.TEXTURE_FILTER_NEAREST, "surface %d is not nearest-filtered" % surface)
			_assert(material.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED, "surface %d is not unshaded" % surface)
	_assert(triangles == int(room.get_meta("mesh_triangle_count")), "mesh triangle count disagrees with metadata")
	_assert(triangles == 2882, "loft mesh is not the 2882-triangle candidate")
	_assert(triangles <= MAX_TRIANGLES, "loft mesh exceeds the PSX triangle budget")
	var top := float((_spec["summary"] as Dictionary)["authored_wall_height_max_m"]) + float((_spec["loft"] as Dictionary)["rim_lip_m"]) + 0.02
	_assert(mesh.get_aabb().end.y <= top, "loft mesh rises above the authored wall height")
	_assert(mesh.get_aabb().position.y >= -0.02, "loft mesh dips below the floor plane")


func _check_uv_layout(room: Node3D) -> void:
	var uv: Dictionary = (_spec["loft"] as Dictionary)["uv"]
	var room_uv_mode := str(room.get_meta("uv_mode", ""))
	_assert(room_uv_mode == str(uv["mode"]), "room UV mode does not match the spec")
	_assert(str(room.get_meta("uv_layout", "")) == "unique_two_sided", "room is not using the unique two-sided layout")
	_assert(int(room.get_meta("uv_wall_variants")) == int(uv["wall_variants"]), "wall variant count is not the spec value")
	_assert(int(room.get_meta("uv_floor_variants")) == int(uv["floor_variants"]), "floor variant count is not the spec value")
	var instance := room.get_node("AuthoredVisuals/LoftMesh") as MeshInstance3D
	var mesh := instance.mesh as ArrayMesh
	var floor_material := mesh.surface_get_material(0) as StandardMaterial3D
	var lower_material := mesh.surface_get_material(1) as StandardMaterial3D
	var upper_material := mesh.surface_get_material(2) as StandardMaterial3D
	_assert(floor_material != null and lower_material != null and upper_material != null, "swatch materials are missing")
	if floor_material == null or lower_material == null or upper_material == null:
		return
	_assert(lower_material.albedo_texture == upper_material.albedo_texture, "lower and upper walls do not share the wall section sheet")
	_assert(lower_material.albedo_texture != floor_material.albedo_texture, "floor and wall share one swatch sheet")
	_assert(lower_material.uv1_scale == Vector3.ONE, "wall swatch UV scale is not one")
	_assert(floor_material.uv1_scale == Vector3.ONE, "floor swatch UV scale is not one")
	var wall_texture := lower_material.albedo_texture
	var floor_texture := floor_material.albedo_texture
	var wall_variant_width := int((uv["wall_variant_px"] as Array)[0])
	var floor_variant_width := int((uv["floor_variant_px"] as Array)[0])
	_assert(wall_texture.get_width() == int(uv["wall_variants"]) * wall_variant_width, "wall sheet width is not the side-split run")
	_assert(floor_texture.get_width() == int(uv["floor_variants"]) * floor_variant_width, "floor sheet width is not the variant run")
	_assert(wall_texture.get_width() == int(uv["wall_sheet_px"][0]), "wall sheet is not the declared atlas width")
	_assert(wall_texture.get_height() == int(uv["wall_sheet_px"][1]), "wall sheet is not the declared atlas height")
	_assert(wall_texture.get_width() >= 2 * wall_variant_width, "wall sheet does not contain both sides")
	_assert(int(uv["wall_variants"]) >= 4, "wall sheet has too few swatch variants")
	_assert(_minimum_channel(wall_texture) > 0, "wall sheet still contains pure-black pixels")
	_assert(_minimum_channel(floor_texture) > 0, "floor sheet still contains pure-black pixels")
	_assert(_sheet_has_warm_upper(wall_texture), "wall sheet has no dark-to-warm vertical blend")
	_check_uv_runs(room, mesh, uv)


func _check_uv_runs(room: Node3D, mesh: ArrayMesh, uv: Dictionary) -> void:
	var floor_uv := mesh.surface_get_arrays(0)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	var lower_uv := mesh.surface_get_arrays(1)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	var upper_uv := mesh.surface_get_arrays(2)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	for values: PackedVector2Array in [floor_uv, lower_uv, upper_uv]:
		_assert(not values.is_empty(), "a corridor surface has no UVs")
		_assert(_distinct_u(values) >= MIN_DISTINCT_U_VALUES, "corridor UVs are not sampled along the path")
	_assert(_range(floor_uv, true).x >= 0.0 and _range(floor_uv, true).y <= 1.0 + EPSILON, "floor u leaves the one-run range")
	# The wall arrays contain both sides.  Every wall u must stay in its own half
	# and each half must be populated, so a fused texture cannot collapse the two
	# walls into one texel.
	var left_count := 0
	var right_count := 0
	var left_max := 0.0
	var right_min := 1.0
	var wall_min := 1.0
	var wall_max := 0.0
	for values: PackedVector2Array in [lower_uv, upper_uv]:
		for value: Vector2 in values:
			_assert(value.x >= -EPSILON and value.x <= 1.0 + EPSILON, "wall u leaves the atlas")
			_assert(value.y >= -EPSILON and value.y <= 1.0 + EPSILON, "wall v leaves the atlas")
			wall_min = minf(wall_min, value.x)
			wall_max = maxf(wall_max, value.x)
			if value.x < 0.5:
				left_count += 1
				left_max = maxf(left_max, value.x)
			else:
				right_count += 1
				right_min = minf(right_min, value.x)
	_assert(left_count > 0 and right_count > 0, "only one wall side is present in the atlas")
	_assert(left_max >= 0.49, "left wall does not reach the shared split boundary")
	_assert(right_min <= 0.51, "right wall does not start at the shared split boundary")
	_assert(wall_min <= 0.002, "left wall does not start at u = 0")
	_assert(wall_max >= 0.998, "right wall does not reach u = 1")
	# The unique v is the real section arc, so the floor edge is 0 and the rim 1.
	var lower_v := _range(lower_uv, false)
	var upper_v := _range(upper_uv, false)
	_assert(lower_v.x >= -EPSILON and lower_v.x <= 0.05, "lower wall v does not start at the floor edge")
	_assert(lower_v.y <= 0.45, "lower wall v rises past the waist section arc")
	_assert(upper_v.x <= 0.45, "upper wall v starts past the waist section arc")
	_assert(upper_v.y >= 0.95, "upper wall v does not reach the rim")
	var floor_v := _range(floor_uv, false)
	_assert(floor_v.x <= 0.2 and floor_v.y >= 0.8, "floor v does not span the floor cross-section")
	_assert(_range(floor_uv, true).y >= 0.99, "floor UV run does not reach the end of the path")
	# The declared spans come from the float64 ring model; the builder computes
	# them again from its float32 mesh.  They must agree to millimetres.
	var u_spans: Dictionary = uv["u_spans_m"]
	var v_spans: Dictionary = uv["v_spans_m"]
	_assert(absf(float(room.get_meta("uv_left_span_m")) - float(u_spans["left"])) <= 0.003, "left u span drifted from the declared span")
	_assert(absf(float(room.get_meta("uv_right_span_m")) - float(u_spans["right"])) <= 0.003, "right u span drifted from the declared span")
	_assert(absf(float(room.get_meta("uv_floor_span_m")) - float(u_spans["floor"])) <= 0.003, "floor u span drifted from the declared span")
	_assert(absf(float(room.get_meta("uv_left_section_span_m")) - float(v_spans["left"])) <= 0.003, "left v span drifted from the declared span")
	_assert(absf(float(room.get_meta("uv_right_section_span_m")) - float(v_spans["right"])) <= 0.003, "right v span drifted from the declared span")
	# Geometry and vertex colours must stay byte-identical to slot-canyon-loft-v2.
	_assert(String(room.get_meta("mesh_vertex_hash_sha256")) == "1f4e47ae7f612ca30a55a60dedfadf60f49fa1f7d9a7b28c857e4966ed4bc9e0", "geometry drifted from slot-canyon-loft-v2")
	_assert(String(room.get_meta("mesh_colour_hash_sha256")) == "05ab517a8092957ec68b52275da96743081958a6de78aee42f18a263b4278608", "vertex colours drifted from slot-canyon-loft-v2")


func _range(values: PackedVector2Array, use_u: bool) -> Vector2:
	var minimum := INF
	var maximum := -INF
	for value: Vector2 in values:
		var candidate := value.x if use_u else value.y
		minimum = minf(minimum, candidate)
		maximum = maxf(maximum, candidate)
	return Vector2(minimum, maximum)


func _distinct_u(values: PackedVector2Array) -> int:
	var seen: Dictionary = {}
	for value: Vector2 in values:
		seen[snappedf(value.x, 0.0001)] = true
	return seen.size()


func _minimum_channel(texture: Texture2D) -> int:
	var image := texture.get_image()
	if image == null or image.is_empty():
		_assert(false, "swatch texture could not be read back")
		return 0
	var data := image.get_data()
	var minimum := 255
	for index in range(0, data.size(), 4):
		minimum = mini(minimum, mini(data[index], mini(data[index + 1], data[index + 2])))
	return minimum


func _sheet_has_warm_upper(texture: Texture2D) -> bool:
	var image := texture.get_image()
	if image == null or image.is_empty():
		return false
	var column := image.get_width() / 4
	var dark_row := int(0.5 / float((_spec["loft"] as Dictionary)["uv"]["wall_section_height_m"]) * image.get_height())
	var warm_row := int(4.0 / float((_spec["loft"] as Dictionary)["uv"]["wall_section_height_m"]) * image.get_height())
	var dark := _luminance(image.get_pixel(column, dark_row))
	var warm := _luminance(image.get_pixel(column, warm_row))
	return warm > dark + 0.04


func _luminance(colour: Color) -> float:
	return 0.2126 * colour.r + 0.7152 * colour.g + 0.0722 * colour.b


func _check_mesh_metrics(room: Node3D) -> void:
	var reported := float(room.get_meta("mesh_max_cross_section_dihedral_degrees"))
	var longitudinal := float(room.get_meta("mesh_max_longitudinal_dihedral_degrees"))
	var floor_wall := float(room.get_meta("mesh_max_floor_wall_dihedral_degrees"))
	_assert(reported <= MAX_WALL_DIHEDRAL, "cross-section dihedral exceeds the smooth-wall bound")
	_assert(longitudinal <= MAX_LONGITUDINAL_DIHEDRAL, "longitudinal dihedral exceeds the smooth-wall bound")
	_assert(floor_wall >= 85.0 and floor_wall <= 95.0, "floor-wall junction is not the intentional right angle")
	var mesh := (room.get_node("AuthoredVisuals/LoftMesh") as MeshInstance3D).mesh as ArrayMesh
	var measured := _max_dihedral(mesh, true)
	# The recomputed wall maximum also sees the lower/upper waist crease and the
	# triangulation diagonals of the now-warped quads, which the section/path
	# metadata does not count.  The displaced waist crease is a local overhang
	# facet, not a box edge, so it gets a wider bound than the section/path
	# metrics while staying below the intentional 90 degree floor-wall junction.
	_assert(measured <= MAX_WALL_DIHEDRAL + 10.0, "recomputed wall dihedral %.2f (waist crease and quad diagonals) exceeds the rock-facet bound" % measured)


func _check_vertex_ao(room: Node3D) -> void:
	var bake := _load_json(BAKE_PATH)
	_assert(not bake.is_empty(), "vertex AO bake could not be loaded")
	if bake.is_empty():
		return
	_assert(int(bake["issue"]) == 395, "vertex AO bake is not the #395 reissue receipt")
	_assert(String(bake["geometry_spec_sha256"]) == FileAccess.get_sha256(SPEC_PATH), "vertex AO bake was made from another spec")
	var stats: Dictionary = bake["stats"]
	var vertex_count := int(bake["vertex_count"])
	_assert(vertex_count == int(room.get_meta("vertex_ao_vertex_count")), "vertex AO count disagrees with metadata")
	_assert(vertex_count == int((_spec["loft"] as Dictionary)["ring_count"]) * int((_spec["loft"] as Dictionary)["ring_vertex_count"]) + 2, "vertex AO count is not the ring grid plus two cap centres")
	_assert(float(stats["ao_min"]) >= 0.0 and float(stats["ao_max"]) <= 1.0, "AO leaves the 0-1 visibility range")
	_assert(float(stats["ao_stddev"]) >= MIN_AO_STDDEV, "AO has almost no spatial variation")
	_assert(float(stats["ao_min"]) < 0.10, "the bake has no strongly occluded vertices")
	_assert(float(stats["ao_max"]) > 0.90, "the bake has no open-sky vertices")
	_assert(float(stats["colour_min"]) >= MIN_COLOUR, "a baked vertex colour is too dark and will read as black")
	_assert(float(stats["colour_max"]) <= MAX_COLOUR, "a baked vertex colour would clip the swatch")
	_assert(float(stats["luminance_min"]) >= MIN_LUMINANCE, "the darkest bake luminance is not a soft occlusion")
	_assert(float(stats["warm_top_delta"]) >= MIN_WARM_TOP_DELTA, "the bake has no warm top-light falloff")
	var vertices: Array = bake["vertices"]
	_assert(vertices.size() == vertex_count, "bake vertex records are incomplete")
	for index in vertices.size():
		var record: Dictionary = vertices[index]
		_assert(int(record["id"]) == index, "bake vertex ids are not dense")
		var colour: Array = record["colour"]
		for channel in 3:
			_assert(float(colour[channel]) >= MIN_COLOUR and float(colour[channel]) <= MAX_COLOUR, "bake colour channel %d is outside the soft range" % channel)
	var mesh := (room.get_node("AuthoredVisuals/LoftMesh") as MeshInstance3D).mesh as ArrayMesh
	var colour_values: Dictionary = {}
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var colours: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
		_assert(not colours.is_empty(), "surface %d has no vertex colours" % surface)
		_assert(colours.size() == (arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).size(), "surface %d colour count does not match its vertices" % surface)
		var material := mesh.surface_get_material(surface) as StandardMaterial3D
		_assert(material != null and material.vertex_color_use_as_albedo, "surface %d does not multiply vertex colour into albedo" % surface)
		for colour: Color in colours:
			colour_values[_colour_key(colour)] = true
	_assert(colour_values.size() >= 64, "the mesh colour channel has too little variation")
	var rebuilt := LOFT_MESH.build(_spec["stations"], _spec["loft"], room.materials, bake)
	var rebuilt_metrics: Dictionary = rebuilt["metrics"]
	_assert(String(rebuilt_metrics["colour_hash_sha256"]) == String(room.get_meta("mesh_colour_hash_sha256")), "the committed mesh colour hash disagrees with a fresh bake build")
	var white := LOFT_MESH.build(_spec["stations"], _spec["loft"], room.materials)
	var white_metrics: Dictionary = white["metrics"]
	_assert(String(white_metrics["colour_hash_sha256"]) != String(rebuilt_metrics["colour_hash_sha256"]), "the bake did not change the colour channel")
	_assert(String(white_metrics["vertex_hash_sha256"]) == String(rebuilt_metrics["vertex_hash_sha256"]), "the bake changed the geometry")
	var lower_ao := _band_ao(vertices, 0.3, 1.5)
	var upper_ao := _band_ao(vertices, 2.5, 4.4)
	_assert(upper_ao > lower_ao + 0.05, "the bake does not brighten toward the open top")


func _band_ao(vertices: Array, minimum: float, maximum: float) -> float:
	var total := 0.0
	var count := 0
	for record: Dictionary in vertices:
		var height := float(record.get("height_m", -1.0))
		if height >= minimum and height <= maximum:
			total += float(record["ao"])
			count += 1
	_assert(count > 0, "an AO height band is empty")
	return total / float(maxi(count, 1))


func _colour_key(colour: Color) -> String:
	return "%d:%d:%d" % [roundi(colour.r * 1000.0), roundi(colour.g * 1000.0), roundi(colour.b * 1000.0)]


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	return parsed if parsed is Dictionary else {}


func _check_strata_field(room: Node3D) -> void:
	var loft: Dictionary = _spec["loft"]
	var strata: Dictionary = loft["strata"]
	var bound := float(strata["applied_offset_bound_m"]) + 0.0005
	var materials: Dictionary = room.materials
	var first := LOFT_MESH.build(_spec["stations"], loft, materials)
	var second := LOFT_MESH.build(_spec["stations"], loft, materials)
	var first_metrics: Dictionary = first["metrics"]
	var second_metrics: Dictionary = second["metrics"]
	_assert(String(first_metrics["vertex_hash_sha256"]) == String(second_metrics["vertex_hash_sha256"]), "two builds of the same spec produced different meshes")
	_assert(String(first_metrics["vertex_hash_sha256"]) == String(room.get_meta("mesh_vertex_hash_sha256")), "room mesh hash disagrees with a fresh build")
	var stats: Dictionary = first_metrics["strata"]
	_assert(int(stats["displaced_point_count"]) > 0, "no wall vertices were displaced")
	_assert(float(stats["max_outward_m"]) <= bound, "outward strata offset exceeds the declared bound")
	_assert(float(stats["max_inward_m"]) <= bound, "inward strata offset exceeds the declared bound")
	_assert(float(stats["max_outward_m"]) >= MIN_STRATA_AMPLITUDE, "outward strata relief is too small to read")
	_assert(float(stats["max_inward_m"]) >= MIN_STRATA_AMPLITUDE, "inward strata relief is too small to read")
	_assert(float(stats["rms_offset_m"]) > 0.005, "strata displacement is nearly flat")
	_assert(float(stats["min_displaced_height_m"]) >= float(strata["floor_blend_m"]) - 0.0001, "a vertex at the feet was displaced; the walked floor must stay flat")
	_assert(float(stats["max_displaced_height_m"]) <= float((_spec["summary"] as Dictionary)["authored_wall_height_max_m"]) + 0.001, "strata displacement rose above the rim")
	for probe: Dictionary in strata["probes"]:
		var expected := float(probe["offset_m"])
		var actual := LOFT_MESH.strata_offset(float(probe["u"]), float(probe["height_m"]), strata)
		_assert(absf(actual - expected) <= 0.000001, "GDScript strata field disagrees with the spec probe at u=%.3f y=%.2f" % [float(probe["u"]), float(probe["height_m"])])
	_check_field_is_horizontal(strata)


func _check_field_is_horizontal(strata: Dictionary) -> void:
	# The emitted relief must vary faster with height than along the path: a
	# horizontal gradient ratio below 1 means the detail is smeared into
	# diagonal stripes instead of stacked strata.
	var step := 0.01
	var vertical := 0.0
	var horizontal := 0.0
	var samples := 0
	for u: float in [0.15, 0.35, 0.55, 0.75, 0.95]:
		for y: float in [0.4, 0.8, 1.2, 2.0, 3.0]:
			var value: float = LOFT_MESH.strata_offset(u, y, strata)
			vertical += absf(float(LOFT_MESH.strata_offset(u, y + step, strata)) - value) / step
			horizontal += absf(float(LOFT_MESH.strata_offset(u + step, y, strata)) - value) / step
			samples += 1
	var ratio := vertical / maxf(horizontal, 0.000001)
	_assert(ratio >= MIN_HORIZONTAL_GRADIENT_RATIO, "strata field is not measurably horizontal (ratio %.2f)" % ratio)


func _check_collision(room: Node3D) -> void:
	var body := room.get_node_or_null("AuthoredBoundaries/LoftCollision") as StaticBody3D
	_assert(body != null, "loft collision body is missing")
	if body == null:
		return
	var shape_node := body.get_node("Collision") as CollisionShape3D
	_assert(shape_node != null, "loft collision shape is missing")
	var shape := shape_node.shape as ConcavePolygonShape3D
	_assert(shape != null, "loft collision is not a concave triangle mesh")
	if shape == null:
		return
	_assert(shape.get_faces().size() / 3 == int(room.get_meta("mesh_triangle_count")), "collision mesh is not the visual mesh")
	_assert(shape.backface_collision, "concave collision is not double-sided")


func _check_capsule_sweep(room: Node3D) -> void:
	# Headless traversal: place the player capsule at every ring centre of the
	# rebuilt loft and prove it does not overlap the displaced walls.  This is
	# the mechanical form of "can the character still walk the slot".
	var loft: Dictionary = _spec["loft"]
	var result := LOFT_MESH.build(_spec["stations"], loft, room.materials)
	var origins: Array = result["metrics"]["ring_origins"]
	_assert(origins.size() == int(loft["ring_count"]) - 2, "capsule sweep does not cover every corridor ring (%d of %d)" % [origins.size(), int(loft["ring_count"]) - 2])
	var shape := CapsuleShape3D.new()
	shape.radius = CAPSULE_RADIUS
	shape.height = CAPSULE_HEIGHT
	var space := room.get_world_3d().direct_space_state
	var player := room.get_node("Player") as CharacterBody3D
	for index in origins.size():
		var origin: Vector3 = origins[index]
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = shape
		query.transform = Transform3D(Basis.IDENTITY, Vector3(origin.x, 0.61, origin.z))
		query.collision_mask = 1
		query.exclude = [player.get_rid()]
		var overlaps := space.intersect_shape(query, 8)
		_assert(overlaps.is_empty(), "capsule overlaps displaced geometry at ring %d" % index)


func _check_capsule_lane(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	var shape := CapsuleShape3D.new()
	shape.radius = CAPSULE_RADIUS
	shape.height = CAPSULE_HEIGHT
	var space := room.get_world_3d().direct_space_state
	var player := room.get_node("Player") as CharacterBody3D
	for station: Dictionary in stations:
		var position := _station_position(station)
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = shape
		query.transform = Transform3D(Basis.IDENTITY, Vector3(position.x, 0.61, position.z))
		query.collision_mask = 1
		query.exclude = [player.get_rid()]
		var overlaps := space.intersect_shape(query, 8)
		_assert(overlaps.is_empty(), "player capsule overlaps a collider at station %d" % int(station["index"]))


func _check_width_band(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	var loft: Dictionary = _spec["loft"]
	var waist_top := float(loft["waist_top_m"])
	var shoulder_base := float(loft["upper_shoulder_m"])
	var waist_max := 0.0
	var upper_max := 0.0
	for station: Dictionary in stations:
		var position := _station_position(station)
		var normal := _station_normal(station)
		var half_waist := float(station["waist_width_m"]) / 2.0
		var half_upper := float(station["upper_width_m"]) / 2.0
		var height := float(station["authored_wall_height_m"])
		var shoulder := minf(shoulder_base, maxf(height - 0.1, waist_top + 0.1))
		var upper_reference := _profile_half_width(UPPER_RAY_HEIGHT, half_waist, half_upper, loft, waist_top, shoulder, height)
		for side: float in [-1.0, 1.0]:
			var waist_start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
			var waist_hit := _ray_hit(room, waist_start, waist_start + normal * side * (half_waist + 2.0))
			_assert(not waist_hit.is_empty(), "waist ray missed the loft wall at station %d" % int(station["index"]))
			if not waist_hit.is_empty():
				var waist_distance := waist_start.distance_to(waist_hit["position"])
				var waist_deviation := absf(waist_distance - half_waist) / maxf(half_waist, 0.000001)
				waist_max = maxf(waist_max, waist_deviation)
				_assert(waist_deviation <= SCALE_BAND_FRACTION, "waist width moved %.2f %% at station %d" % [waist_deviation * 100.0, int(station["index"])])
				_assert(absf(waist_distance - half_waist) <= 0.35, "waist ray distance differs from half-width at station %d" % int(station["index"]))
			var upper_start := Vector3(position.x, UPPER_RAY_HEIGHT, position.z)
			var upper_hit := _ray_hit(room, upper_start, upper_start + normal * side * (half_waist + 2.0))
			_assert(not upper_hit.is_empty(), "upper ray missed the loft wall at station %d" % int(station["index"]))
			if not upper_hit.is_empty():
				var upper_distance := upper_start.distance_to(upper_hit["position"])
				var upper_deviation := absf(upper_distance - upper_reference) / maxf(upper_reference, 0.000001)
				upper_max = maxf(upper_max, upper_deviation)
				_assert(upper_deviation <= SCALE_BAND_FRACTION, "upper width moved %.2f %% at station %d" % [upper_deviation * 100.0, int(station["index"])])
	_assert(waist_max <= SCALE_BAND_FRACTION and upper_max <= SCALE_BAND_FRACTION, "measured width left the 13 % band")


func _profile_half_width(value: float, half_waist: float, half_upper: float, loft: Dictionary, waist_top: float, shoulder: float, height: float) -> float:
	var lip := float(loft["rim_lip_m"])
	var upper_middle := (shoulder + height) / 2.0
	if value <= waist_top:
		return half_waist
	if value <= shoulder:
		return lerpf(half_waist, half_upper, (value - waist_top) / maxf(shoulder - waist_top, 0.000001))
	if value <= upper_middle:
		return lerpf(half_upper, half_upper + lip * 0.5, (value - shoulder) / maxf(upper_middle - shoulder, 0.000001))
	return lerpf(half_upper + lip * 0.5, half_upper + lip, (value - upper_middle) / maxf(height - upper_middle, 0.000001))


func _check_overhang_probes(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for index in [0, 9, 19]:
		var station: Dictionary = stations[index]
		var position := _station_position(station)
		var normal := _station_normal(station)
		var half_waist := float(station["waist_width_m"]) / 2.0
		var half_upper := float(station["upper_width_m"]) / 2.0
		for side: float in [-1.0, 1.0]:
			var start := Vector3(position.x, UPPER_RAY_HEIGHT, position.z)
			var end := start + normal * side * (half_waist + 2.0)
			var hit := _ray_hit(room, start, end)
			_assert(not hit.is_empty(), "the overhang is not part of the collider at station %d" % index)
			if not hit.is_empty():
				var distance := start.distance_to(hit["position"])
				_assert(distance < half_waist, "upper ray passed the waist at station %d" % index)
				_assert(distance >= half_upper - 0.35, "upper ray is narrower than the recorded overhang at station %d" % index)


func _check_open_sky(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for index in [0, 9, 19]:
		var position := _station_position(stations[index])
		var start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
		var end := Vector3(position.x, 12.0, position.z)
		_assert(_ray_hit(room, start, end).is_empty(), "sky ray hit a ceiling at station %d" % index)
	var world := room.get_node_or_null("PanoramaEnvironment") as WorldEnvironment
	_assert(world != null and world.environment != null, "panorama environment is missing")
	if world == null or world.environment == null:
		return
	_assert(world.environment.background_mode == Environment.BG_SKY, "background is not a sky")
	var sky := world.environment.sky
	_assert(sky != null and sky.sky_material is ShaderMaterial, "the sky is not the open-sky shader")
	if sky == null or not (sky.sky_material is ShaderMaterial):
		return
	var material := sky.sky_material as ShaderMaterial
	_assert(material.shader != null and material.shader.resource_path.ends_with("open_sky.gdshader"), "the sky shader is not open_sky.gdshader")
	var open_sky: Dictionary = (_spec["loft"] as Dictionary)["open_sky"]
	var start_degrees := float(material.get_shader_parameter("sky_start_elevation_degrees"))
	var end_degrees := float(material.get_shader_parameter("sky_end_elevation_degrees"))
	_assert(absf(start_degrees - float(open_sky["sky_start_elevation_degrees"])) <= 0.001, "sky start elevation drifted")
	_assert(end_degrees > start_degrees + 4.0, "sky blend is not a smooth band")
	_assert(material.get_shader_parameter("panorama") != null, "the sky shader has no panorama backdrop")
	_assert(room.get_meta("open_sky_treatment") != null, "the open-sky treatment is not recorded")
	_assert(String(room.get_meta("dark_wedge_diagnosis")) == "background panorama rock, not geometry", "the dark-wedge diagnosis is not recorded")


func _check_floor_probes(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for station: Dictionary in stations:
		var position := _station_position(station)
		var start := Vector3(position.x, 3.0, position.z)
		var end := Vector3(position.x, -1.0, position.z)
		_assert(not _ray_hit(room, start, end).is_empty(), "floor ray missed at station %d" % int(station["index"]))


func _check_collision_negative(room: Node3D) -> void:
	var body := room.get_node("AuthoredBoundaries/LoftCollision") as StaticBody3D
	var station: Dictionary = (_spec["stations"] as Array)[0]
	var position := _station_position(station)
	var down_start := Vector3(position.x, 3.0, position.z)
	var down_end := Vector3(position.x, -1.0, position.z)
	var normal := _station_normal(station)
	var side_start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
	var side_end := side_start + normal * 3.0
	_assert(not _ray_hit(room, down_start, down_end).is_empty(), "floor ray missed before the negative control")
	_assert(not _ray_hit(room, side_start, side_end).is_empty(), "wall ray missed before the negative control")
	body.collision_layer = 0
	_assert(_ray_hit(room, down_start, down_end).is_empty(), "missing-floor negative control unexpectedly hit")
	_assert(_ray_hit(room, side_start, side_end).is_empty(), "missing-wall negative control unexpectedly hit")
	body.collision_layer = 1
	_assert(not _ray_hit(room, down_start, down_end).is_empty(), "floor ray did not recover after reset")
	_assert(not _ray_hit(room, side_start, side_end).is_empty(), "wall ray did not recover after reset")


func _check_station_walk(room: Node3D, player: CharacterBody3D) -> void:
	var stations: Array = _spec["stations"]
	for station: Dictionary in stations:
		var position := _station_position(station)
		player.global_position = Vector3(position.x, 0.6, position.z)
		player.velocity = Vector3.ZERO
		await _physics_steps(4)
		_assert(player.is_on_floor(), "teleported player lost floor support at station %d" % int(station["index"]))
	player.global_position = _spawn
	player.velocity = Vector3.ZERO
	await _physics_steps(5)


func _check_forward_walk(room: Node3D, player: CharacterBody3D) -> void:
	var first: Dictionary = (_spec["stations"] as Array)[0]
	var heading := float(first["heading_radians"])
	var direction := Vector3(sin(heading), 0.0, cos(heading))
	var start := player.global_position
	player.rotation.y = heading + PI
	Input.action_press("move_forward")
	await _physics_steps(50)
	Input.action_release("move_forward")
	var travelled := player.global_position - start
	_assert(player.is_on_floor(), "player lost the floor during the forward walk")
	_assert(travelled.dot(direction) > 1.5, "player did not walk forward through the slot")
	_assert(absf(travelled.length()) < 6.0, "player travelled implausibly far")


func _check_lead_traversal(room: Node3D, player: CharacterBody3D) -> void:
	# A longer straight-lead walk on the displaced floor.  The U-turn itself is
	# covered by the station teleport loop and the capsule sweep; a scripted
	# turn is not part of this mechanical check.
	var stations: Array = _spec["stations"]
	var station: Dictionary = stations[2]
	var position := _station_position(station)
	var heading := float(station["heading_radians"])
	var direction := Vector3(sin(heading), 0.0, cos(heading))
	player.global_position = Vector3(position.x, 0.6, position.z)
	player.velocity = Vector3.ZERO
	player.rotation.y = heading + PI
	await _physics_steps(5)
	var start := player.global_position
	Input.action_press("move_forward")
	await _physics_steps(90)
	Input.action_release("move_forward")
	var travelled := player.global_position - start
	_assert(player.is_on_floor(), "player lost the floor during the lead traversal")
	_assert(travelled.dot(direction) > 2.5, "player did not traverse the displaced lead")
	_assert(absf(travelled.length()) < 8.0, "player travelled implausibly far on the lead")


func _check_reset(room: Node3D, player: CharacterBody3D) -> void:
	player.global_position = Vector3(3.0, 0.6, 0.0)
	var event := InputEventKey.new()
	event.pressed = true
	event.keycode = KEY_R
	room.call("_unhandled_key_input", event)
	_assert(player.global_position.distance_to(_spawn) < 0.01, "R reset did not return to the safe spawn")


func _collect_meshes(node: Node, meshes: Array[MeshInstance3D]) -> void:
	if node is MeshInstance3D:
		meshes.append(node as MeshInstance3D)
	for child in node.get_children():
		_collect_meshes(child, meshes)


func _max_dihedral(mesh: ArrayMesh, wall_only: bool) -> float:
	# Recompute the maximum wall-only dihedral from the committed mesh. Floor
	# triangles are left out so the intentional floor-wall right angle cannot
	# dominate the wall smoothness number.
	var edges: Dictionary = {}
	for surface in 3:
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var is_floor := surface == 0
		if wall_only and is_floor:
			continue
		for index in range(0, vertices.size() - 2, 3):
			var triangle: Array[Vector3] = [vertices[index], vertices[index + 1], vertices[index + 2]]
			var normal := (triangle[1] - triangle[0]).cross(triangle[2] - triangle[0]).normalized()
			for corner in 3:
				var key := _edge_key(triangle[corner], triangle[(corner + 1) % 3])
				if not edges.has(key):
					edges[key] = []
				(edges[key] as Array).append(normal)
	var maximum := 0.0
	for key: String in edges:
		var normals: Array = edges[key]
		if normals.size() != 2:
			continue
		maximum = maxf(maximum, rad_to_deg(acos(clampf((normals[0] as Vector3).dot(normals[1] as Vector3), -1.0, 1.0))))
	return maximum


func _edge_key(first: Vector3, second: Vector3) -> String:
	var one := _point_key(first)
	var two := _point_key(second)
	return one + "|" + two if one < two else two + "|" + one


func _point_key(point: Vector3) -> String:
	return "%.4f,%.4f,%.4f" % [point.x, point.y, point.z]


func _station_position(station: Dictionary) -> Vector3:
	var position: Array = station["position"]
	return Vector3(float(position[0]), 0.0, float(position[1]))


func _station_normal(station: Dictionary) -> Vector3:
	var heading := float(station["heading_radians"])
	return Vector3(cos(heading), 0.0, -sin(heading))


func _ray_hit(room: Node3D, start: Vector3, end: Vector3) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(start, end)
	var player := room.get_node_or_null("Player")
	if player != null:
		query.exclude = [player.get_rid()]
	return room.get_world_3d().direct_space_state.intersect_ray(query)


func _physics_steps(count: int) -> void:
	for _index in count:
		await physics_frame


func _assert(condition: bool, message: String) -> void:
	if condition:
		return
	_failed = true
	printerr("SLOT_CANYON_DISPLACE_TEST_FAILURE: ", message)
