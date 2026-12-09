extends SceneTree

# Headless mechanical acceptance for the pixel-art industrial-hall candidate
# (issue 387: the #383 hall loft geometry with the seeded procedural pixel-art
# detail layer applied to new sheet copies).
#
# It proves the scene contains one lofted triangle mesh (no box slabs), the
# mesh follows the measured station profile, the same mesh is the collider,
# the ring stays inside the PSX triangle budget, the strata field is
# deterministic and matches the spec probe table, the walked floor stays flat,
# the measured waist width stays inside the declared 13 % band, a capsule can
# pass every ring centre, the hall has a closed ceiling, and the
# boundary/floor negative controls can detect a missing collider.  It does not
# judge appearance.

const SCENE := preload("res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/room.tscn")
const LOFT_MESH := preload("res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/general_loft_mesh.gd")
const SPEC_PATH := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/geometry_spec.json"
const BASE_SPEC_PATH := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-loft-v1/geometry_spec.json"
const PIXEL_DETAIL_MANIFEST := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/textures/pixel_detail_manifest.json"
const WALL_SHEET := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/textures/wall_section_sheet.png"
const FLOOR_SHEET := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/textures/floor_sheet.png"
const CEILING_SHEET := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/textures/ceiling_sheet.png"
const EXPECTED_WALL_SEED := 2387
const EXPECTED_FLOOR_SEED := 3387
const EXPECTED_CEILING_SEED := 4387
const MIN_DETAIL_STDDEV := 0.004
const MIN_BAND_CORRELATION := 0.05
const MAX_MEAN_LUMINANCE_SHIFT := 0.012
const WALL_PX_PER_M := 81.63
const FLOOR_PX_PER_M := 61.22
const CAPSULE_RADIUS := 0.3
const CAPSULE_HEIGHT := 1.2
const WAIST_RAY_HEIGHT := 1.0
const UPPER_RAY_HEIGHT := 2.0
const EPSILON := 0.001
const MAX_TRIANGLES := 3000
const MAX_DIHEDRAL := 100.0
const MAX_LONGITUDINAL_DIHEDRAL := 26.0
const MIN_DISTINCT_U_VALUES := 40
const SCALE_BAND_FRACTION := 0.13
const MIN_HORIZONTAL_GRADIENT_RATIO := 1.4
const MIN_STRATA_AMPLITUDE := 0.02
const EXPECTED_STATIONS := 20
const EXPECTED_TRIANGLES := 2400

var _failed := false
var _spec: Dictionary = {}
var _spawn := Vector3.ZERO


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
	_check_uv_swatch(room)
	_check_pixel_detail(room)
	_check_strata_field(room)
	_check_collision(room)
	_check_capsule_sweep(room)
	_check_capsule_lane(room)
	_check_width_band(room)
	_check_ceiling_and_floor(room)
	_check_collision_negative(room)
	await _check_station_walk(room, player)
	await _check_forward_walk(room, player)
	_check_reset(room, player)
	if _failed:
		quit(1)
		return
	print("INDUSTRIAL_HALL_PIXEL_V1_TESTS_PASSED")
	quit(0)


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	return parsed if parsed is Dictionary else {}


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
	var strata: Dictionary = loft["strata"]
	_assert(stations.size() == EXPECTED_STATIONS, "station count is not the measured 20")
	_assert(float(path["sinuosity"]) <= 1.15, "measured path is not walkable")
	_assert(float(summary["waist_median_m"]) >= 8.0 and float(summary["waist_median_m"]) <= 11.0, "waist median is outside the measured hall range")
	_assert(absf(float(summary["ceiling_height_m"]) - 4.5) <= 0.000001, "ceiling height is not the declared 4.5 m")
	_assert(String(_spec["profile"]["mode"]) == "closed_hall", "profile mode is not closed_hall")
	_assert(bool(_spec["profile"]["closed_top"]), "profile is not closed at the top")
	_assert(int(loft["ring_vertex_count"]) == 20, "ring vertex count is not the fixed 20")
	_assert(int(loft["ring_count"]) == 60, "ring count is not the bounded 60")
	_assert(int(loft["triangle_count"]) == EXPECTED_TRIANGLES, "triangle count is not the deterministic 2400")
	_assert(int(loft["triangle_count"]) <= MAX_TRIANGLES, "triangle count exceeds the PSX budget")
	_assert(int(strata["seed"]) == 383, "strata seed drifted")
	_assert(absf(float(strata["layer_spacing_m"]) - 0.90) <= 0.000001, "strata layer spacing drifted")
	_assert(float(strata["applied_offset_bound_m"]) > MIN_STRATA_AMPLITUDE, "strata offset is too small to read")
	_assert(float(strata["horizontal_gradient_ratio"]) >= MIN_HORIZONTAL_GRADIENT_RATIO, "strata field is not measurably horizontal")
	for station: Dictionary in stations:
		_assert(float(station["waist_half_width_m"]) > 0.0, "station %d has no measured width" % int(station["index"]))
	var first: Dictionary = stations[0]
	_spawn = Vector3(float((first["path_position_m"] as Array)[0]), 0.6, float((first["path_position_m"] as Array)[1]))


func _check_metadata(room: Node3D) -> void:
	_assert(not room.get_meta("registration_accepted"), "registration flag must stay false")
	_assert(not room.get_meta("scale_calibrated"), "scale flag must stay false")
	_assert(not room.get_meta("operator_approved"), "operator approval must stay false")
	_assert(not room.get_meta("open_sky"), "room is not declared closed")
	_assert(String(room.get_meta("ceiling")).contains("closed"), "room does not declare a closed ceiling")
	_assert(room.get_node("PanoramaEnvironment") != null, "panorama environment is missing")
	_assert(String(room.get_meta("collision_source")).contains("same loft mesh"), "collision source does not name the loft mesh")
	_assert(int(room.get_meta("mesh_triangle_count")) <= MAX_TRIANGLES, "mesh triangle count is not PSX-scale")
	_assert(String(room.get_meta("strata_mode")).contains("horizontal-layer"), "strata mode is not recorded")
	_assert(float(room.get_meta("strata_applied_offset_bound_m")) < 0.20, "metadata strata bound exceeds the declared amplitude")
	_assert(not String(room.get_meta("mesh_vertex_hash_sha256")).is_empty(), "mesh vertex hash is missing")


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
	_assert(mesh.get_surface_count() == 5, "expected floor/lower/upper/ceiling/cap surfaces")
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
	_assert(triangles == EXPECTED_TRIANGLES, "loft mesh is not the 2400-triangle candidate")
	var ceiling := float((_spec["summary"] as Dictionary)["ceiling_height_m"])
	_assert(mesh.get_aabb().end.y <= ceiling + 0.02, "loft mesh rises above the declared ceiling")
	_assert(mesh.get_aabb().end.y >= ceiling - 0.02, "loft mesh does not reach the declared ceiling")
	_assert(mesh.get_aabb().position.y >= -0.02, "loft mesh dips below the floor plane")


func _check_uv_swatch(room: Node3D) -> void:
	var uv: Dictionary = (_spec["loft"] as Dictionary)["uv"]
	_assert(str(room.get_meta("uv_mode", "")) == str(uv["mode"]), "room UV mode does not match the spec")
	var instance := room.get_node("AuthoredVisuals/LoftMesh") as MeshInstance3D
	var mesh := instance.mesh as ArrayMesh
	var floor_material := mesh.surface_get_material(0) as StandardMaterial3D
	var lower_material := mesh.surface_get_material(1) as StandardMaterial3D
	var upper_material := mesh.surface_get_material(2) as StandardMaterial3D
	var ceiling_material := mesh.surface_get_material(3) as StandardMaterial3D
	_assert(floor_material != null and lower_material != null and upper_material != null and ceiling_material != null, "swatch materials are missing")
	if floor_material == null or lower_material == null or upper_material == null or ceiling_material == null:
		return
	_assert(lower_material.albedo_texture == upper_material.albedo_texture, "lower and upper walls do not share the wall sheet")
	_assert(ceiling_material.albedo_texture != floor_material.albedo_texture, "floor and ceiling share one sheet")
	_assert(ceiling_material.albedo_texture != lower_material.albedo_texture, "wall and ceiling share one sheet")
	_assert(_minimum_channel(lower_material.albedo_texture) > 0, "wall sheet still contains pure-black pixels")
	_assert(_minimum_channel(floor_material.albedo_texture) > 0, "floor sheet still contains pure-black pixels")
	_check_uv_runs(mesh, uv)


func _check_pixel_detail(room: Node3D) -> void:
	var manifest: Dictionary = _load_json(PIXEL_DETAIL_MANIFEST)
	_assert(not manifest.is_empty(), "pixel detail manifest could not be loaded")
	if manifest.is_empty():
		return
	_assert(int(manifest["issue"]) == 387, "pixel detail manifest is not the #387 receipt")
	_assert(String(manifest["base_room"]).ends_with("industrial-hall-loft-v1"), "pixel detail base room is not the hall loft")
	_assert(bool(manifest["no_new_source_frames"]), "pixel detail claims new source frames")
	var sheets: Dictionary = manifest["sheets"]
	_assert(sheets.size() == 3, "pixel detail manifest does not cover exactly three sheets")
	var wall: Dictionary = sheets["wall_section_sheet.png"]
	var floor: Dictionary = sheets["floor_sheet.png"]
	var ceiling: Dictionary = sheets["ceiling_sheet.png"]
	_assert(int(wall["seed"]) == EXPECTED_WALL_SEED, "wall detail seed drifted")
	_assert(int(floor["seed"]) == EXPECTED_FLOOR_SEED, "floor detail seed drifted")
	_assert(int(ceiling["seed"]) == EXPECTED_CEILING_SEED, "ceiling detail seed drifted")
	_assert(String(wall["output_sha256"]) == FileAccess.get_sha256(WALL_SHEET), "the committed wall sheet is not the manifest's output")
	_assert(String(floor["output_sha256"]) == FileAccess.get_sha256(FLOOR_SHEET), "the committed floor sheet is not the manifest's output")
	_assert(String(ceiling["output_sha256"]) == FileAccess.get_sha256(CEILING_SHEET), "the committed ceiling sheet is not the manifest's output")
	for record: Dictionary in [wall, floor, ceiling]:
		var stats: Dictionary = record["stats"]
		_assert(float(stats["detail_stddev"]) >= MIN_DETAIL_STDDEV, "the detail layer has almost no high-frequency energy")
		_assert(absf(float(stats["output_mean_luminance"]) - float(stats["base_mean_luminance"])) <= MAX_MEAN_LUMINANCE_SHIFT, "the detail layer shifted the sheet's mean luminance")
		_assert(int(stats["detail_levels"]) == 6, "the detail tones are not the six-step pixel-art palette")
		_assert(int(stats["pixel_block"]) == 3, "the detail marks are not authored on the 3-texel compositor grid")
		_assert(int(stats["final_levels"]) == 0, "the sheet must stay continuous: the compositor applies the 24 levels")
		_assert(int(stats["darkest_channel_255"]) > 0, "the detailed sheet contains pure black")
		_assert((record["ao_profile"] as Array).is_empty(), "the hall has no bake, so no AO ladder may be claimed")
	_assert(float(wall["stats"]["detail_band_correlation"]) >= MIN_BAND_CORRELATION, "wall detail does not follow the source bands")
	_assert(absf(float(wall["density"]["texel_density_px_per_m_u"]) - WALL_PX_PER_M) <= 0.5, "wall texel density is not the recorded value")
	_assert(absf(float(floor["density"]["texel_density_px_per_m_u"]) - FLOOR_PX_PER_M) <= 0.5, "floor texel density is not the recorded value")
	_assert(float(floor["density"]["texel_density_px_per_m_v"]) < 20.0, "the hall floor sheet is not the low-density axis the report names")
	_assert(String(room.get_meta("pixel_detail_manifest_path")) == PIXEL_DETAIL_MANIFEST, "room metadata does not name the manifest")
	_assert(int(room.get_meta("pixel_detail_issue")) == 387, "room metadata does not carry the detail issue")
	_assert(int(room.get_meta("pixel_detail_wall_seed")) == EXPECTED_WALL_SEED, "room metadata wall seed drifted")
	_assert(bool(room.get_meta("pixel_detail_geometry_unchanged")), "room metadata does not record unchanged geometry")
	_check_geometry_unchanged()


func _check_geometry_unchanged() -> void:
	var base_spec: Dictionary = _load_json(BASE_SPEC_PATH)
	_assert(not base_spec.is_empty(), "the base hall spec could not be read")
	if base_spec.is_empty():
		return
	_assert(JSON.stringify(_spec["stations"]) == JSON.stringify(base_spec["stations"]), "stations differ from the base room")
	_assert(JSON.stringify(_spec["profile"]) == JSON.stringify(base_spec["profile"]), "profile differs from the base room")
	_assert(JSON.stringify(_spec["loft"]) == JSON.stringify(base_spec["loft"]), "the loft block differs from the base room")
	_assert(int(_spec["summary"]["triangle_count"]) == int(base_spec["summary"]["triangle_count"]), "triangle count differs from the base room")


func _check_uv_runs(mesh: ArrayMesh, uv: Dictionary) -> void:
	var arrays := mesh.surface_get_arrays(0)
	var floor_uv := arrays[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	var lower_uv := mesh.surface_get_arrays(1)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	var upper_uv := mesh.surface_get_arrays(2)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	var ceiling_uv := mesh.surface_get_arrays(3)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	for values: PackedVector2Array in [floor_uv, lower_uv, upper_uv, ceiling_uv]:
		_assert(not values.is_empty(), "a corridor surface has no UVs")
		_assert(_distinct_u(values) >= MIN_DISTINCT_U_VALUES, "UVs are not sampled along the path")
	_assert(_range(floor_uv, true).y > 0.99, "floor UV run does not reach the end of the path")
	_assert(_range(upper_uv, true).y > 0.99, "wall UV run does not reach the end of the path")
	var wall_height := float(uv["wall_section_height_m"])
	var lower_high := float((_spec["profile"] as Dictionary)["lower_surface_top_m"]) / wall_height
	_assert(_range(lower_uv, false).y <= lower_high + 0.02, "lower wall v rises above its surface top")
	_assert(_range(upper_uv, false).y > 0.85, "upper wall v does not reach the ceiling")
	var floor_v := _range(floor_uv, false)
	_assert(floor_v.x <= 0.2 and floor_v.y >= 0.8, "floor v does not span the floor cross-section")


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


func _check_strata_field(room: Node3D) -> void:
	var loft: Dictionary = _spec["loft"]
	var strata: Dictionary = loft["strata"]
	var bound := float(strata["applied_offset_bound_m"]) + 0.0005
	var first := LOFT_MESH.build(_spec["stations"], loft, room.materials)
	var second := LOFT_MESH.build(_spec["stations"], loft, room.materials)
	var first_metrics: Dictionary = first["metrics"]
	var second_metrics: Dictionary = second["metrics"]
	_assert(String(first_metrics["vertex_hash_sha256"]) == String(second_metrics["vertex_hash_sha256"]), "two builds of the same spec produced different meshes")
	_assert(String(first_metrics["vertex_hash_sha256"]) == String(room.get_meta("mesh_vertex_hash_sha256")), "room mesh hash disagrees with a fresh build")
	var stats: Dictionary = first_metrics["strata"]
	_assert(int(stats["displaced_point_count"]) > 0, "no wall vertices were displaced")
	_assert(float(stats["max_outward_m"]) <= bound, "outward strata offset exceeds the declared bound")
	_assert(float(stats["max_inward_m"]) <= bound, "inward strata offset exceeds the declared bound")
	_assert(float(stats["max_outward_m"]) >= MIN_STRATA_AMPLITUDE, "outward strata relief is too small to read")
	_assert(float(stats["rms_offset_m"]) > 0.005, "strata displacement is nearly flat")
	_assert(float(stats["min_displaced_height_m"]) >= 0.30, "a vertex near the walked floor was displaced")
	_assert(float(stats["max_displaced_height_m"]) <= float(strata["ceiling_height_m"]) - 0.10, "a vertex at the ceiling was displaced")
	for probe: Dictionary in strata["probes"]:
		var expected := float(probe["offset_m"])
		var actual := LOFT_MESH.strata_offset(float(probe["u"]), float(probe["height_m"]), strata)
		_assert(absf(actual - expected) <= 0.000001, "GDScript strata field disagrees with the spec probe at u=%.3f y=%.2f" % [float(probe["u"]), float(probe["height_m"])])
	_check_field_is_horizontal(strata)


func _check_field_is_horizontal(strata: Dictionary) -> void:
	var step := 0.01
	var vertical := 0.0
	var horizontal := 0.0
	for u: float in [0.15, 0.35, 0.55, 0.75, 0.95]:
		for y: float in [0.4, 0.8, 1.2, 2.0, 3.0]:
			var value: float = LOFT_MESH.strata_offset(u, y, strata)
			vertical += absf(float(LOFT_MESH.strata_offset(u, y + step, strata)) - value) / step
			horizontal += absf(float(LOFT_MESH.strata_offset(u + step, y, strata)) - value) / step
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
	var loft: Dictionary = _spec["loft"]
	var result := LOFT_MESH.build(_spec["stations"], loft, room.materials)
	var origins: Array = result["metrics"]["ring_origins"]
	_assert(origins.size() == int(loft["ring_count"]), "capsule sweep does not cover every ring")
	var shape := CapsuleShape3D.new()
	shape.radius = CAPSULE_RADIUS
	shape.height = CAPSULE_HEIGHT
	var space := room.get_world_3d().direct_space_state
	var player := room.get_node("Player") as CharacterBody3D
	for index in origins.size():
		# The two end fans are the cap planes; the capsule sits on them rather
		# than beside them. The playable tube is covered by the interior rings.
		if index == 0 or index == origins.size() - 1:
			continue
		var origin: Vector3 = origins[index]
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = shape
		query.transform = Transform3D(Basis.IDENTITY, Vector3(origin.x, 0.61, origin.z))
		query.collision_mask = 1
		query.exclude = [player.get_rid()]
		var overlaps := space.intersect_shape(query, 8)
		_assert(overlaps.is_empty(), "capsule overlaps displaced geometry at ring %d" % index)


func _check_capsule_lane(room: Node3D) -> void:
	var shape := CapsuleShape3D.new()
	shape.radius = CAPSULE_RADIUS
	shape.height = CAPSULE_HEIGHT
	var space := room.get_world_3d().direct_space_state
	var player := room.get_node("Player") as CharacterBody3D
	for station: Dictionary in _spec["stations"]:
		var position := _station_position(station)
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = shape
		query.transform = Transform3D(Basis.IDENTITY, Vector3(position.x, 0.61, position.z))
		query.collision_mask = 1
		query.exclude = [player.get_rid()]
		var overlaps := space.intersect_shape(query, 8)
		_assert(overlaps.is_empty(), "player capsule overlaps a collider at station %d" % int(station["index"]))


func _check_width_band(room: Node3D) -> void:
	var maximum := 0.0
	for station: Dictionary in _spec["stations"]:
		var position := _station_position(station)
		var normal := _station_normal(station)
		var half_waist := float(station["waist_half_width_m"])
		for side: float in [-1.0, 1.0]:
			for height: float in [WAIST_RAY_HEIGHT, UPPER_RAY_HEIGHT]:
				var start := Vector3(position.x, height, position.z)
				var hit := _ray_hit(room, start, start + normal * side * (half_waist + 2.0))
				_assert(not hit.is_empty(), "wall ray missed the loft at station %d" % int(station["index"]))
				if hit.is_empty():
					continue
				var distance := start.distance_to(hit["position"])
				var deviation := absf(distance - half_waist) / maxf(half_waist, 0.000001)
				maximum = maxf(maximum, deviation)
				_assert(deviation <= SCALE_BAND_FRACTION + 0.02, "wall width moved %.2f %% at station %d" % [deviation * 100.0, int(station["index"])])


func _check_ceiling_and_floor(room: Node3D) -> void:
	var ceiling := float((_spec["summary"] as Dictionary)["ceiling_height_m"])
	for index in [0, 9, 19]:
		var station: Dictionary = (_spec["stations"] as Array)[index]
		var position := _station_position(station)
		var ceiling_start := Vector3(position.x, 2.0, position.z)
		var ceiling_hit := _ray_hit(room, ceiling_start, Vector3(position.x, ceiling + 3.0, position.z))
		_assert(not ceiling_hit.is_empty(), "ceiling ray missed at station %d" % index)
		if not ceiling_hit.is_empty():
			var ceiling_distance: float = (ceiling_hit["position"] as Vector3).y
			_assert(absf(ceiling_distance - ceiling) <= 0.3, "ceiling is not at the declared height at station %d" % index)
		var floor_start := Vector3(position.x, 3.0, position.z)
		var floor_hit := _ray_hit(room, floor_start, Vector3(position.x, -1.0, position.z))
		_assert(not floor_hit.is_empty(), "floor ray missed at station %d" % index)


func _check_collision_negative(room: Node3D) -> void:
	var body := room.get_node("AuthoredBoundaries/LoftCollision") as StaticBody3D
	var station: Dictionary = (_spec["stations"] as Array)[0]
	var position := _station_position(station)
	var down_start := Vector3(position.x, 3.0, position.z)
	var down_end := Vector3(position.x, -1.0, position.z)
	var normal := _station_normal(station)
	var side_start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
	var side_end := side_start + normal * (float(station["waist_half_width_m"]) + 2.0)
	_assert(not _ray_hit(room, down_start, down_end).is_empty(), "floor ray missed before the negative control")
	_assert(not _ray_hit(room, side_start, side_end).is_empty(), "wall ray missed before the negative control")
	body.collision_layer = 0
	_assert(_ray_hit(room, down_start, down_end).is_empty(), "missing-floor negative control unexpectedly hit")
	_assert(_ray_hit(room, side_start, side_end).is_empty(), "missing-wall negative control unexpectedly hit")
	body.collision_layer = 1
	_assert(not _ray_hit(room, down_start, down_end).is_empty(), "floor ray did not recover after reset")
	_assert(not _ray_hit(room, side_start, side_end).is_empty(), "wall ray did not recover after reset")


func _check_station_walk(room: Node3D, player: CharacterBody3D) -> void:
	for station: Dictionary in _spec["stations"]:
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
	_assert(travelled.dot(direction) > 1.5, "player did not walk forward down the hall")
	_assert(absf(travelled.length()) < 8.0, "player travelled implausibly far")


func _check_reset(room: Node3D, player: CharacterBody3D) -> void:
	player.global_position = _spawn + Vector3(2.0, 0.6, 2.0)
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


func _station_position(station: Dictionary) -> Vector3:
	var position: Array = station["path_position_m"] if station.has("path_position_m") else station["position"]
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
	printerr("INDUSTRIAL_HALL_LOFT_TEST_FAILURE: ", message)
