extends SceneTree

# Headless mechanical acceptance for the arc-length-UV lofted slot-canyon
# candidate (issue 379). It proves the scene contains one lofted triangle mesh
# (no box slabs), the mesh follows the recorded station profile, the same mesh
# is the collider, the ring shape is smooth by the reported dihedral metrics,
# the slot is open to the sky, the wall/floor UVs are one continuous
# path-arc-length / ring-section run, the swatch sheets are non-repeating,
# nearest-filtered and free of pure black, and the boundary/floor negative
# controls can detect a missing collider. It does not judge appearance.

const SCENE := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/room.tscn")
const SPEC_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/geometry_spec.json"
const TEXTURE_ROOT := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-uv-v1/textures/"
const CAPSULE_RADIUS := 0.3
const CAPSULE_HEIGHT := 1.2
const WAIST_RAY_HEIGHT := 1.0
const UPPER_RAY_HEIGHT := 2.0
const EPSILON := 0.001
const MAX_TRIANGLES := 3000
const MAX_WALL_DIHEDRAL := 70.0
const MAX_LONGITUDINAL_DIHEDRAL := 26.0
const MIN_DISTINCT_U_VALUES := 40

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
	_check_uv_swatch(room)
	_check_mesh_metrics(room)
	_check_collision(room)
	_check_capsule_lane(room)
	_check_width_probes(room)
	_check_overhang_probes(room)
	_check_open_sky(room)
	_check_floor_probes(room)
	_check_collision_negative(room)
	await _check_station_walk(room, player)
	await _check_forward_walk(room, player)
	_check_reset(room, player)
	if _failed:
		quit(1)
		return
	print("SLOT_CANYON_LOFT_TESTS_PASSED")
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
	_assert(stations.size() == 20, "station count is not the recorded 20")
	_assert(absf(float(path["sinuosity"]) - 1.282) <= 0.03, "authored sinuosity is outside the recorded tolerance")
	_assert(absf(float(summary["waist_median_m"]) - 3.50) <= 0.05, "waist median is outside the recorded value")
	_assert(absf(float(summary["upper_median_m"]) - 1.40) <= 0.05, "upper median is outside the recorded value")
	_assert(float(summary["authored_wall_height_min_m"]) >= 3.6, "authored wall height is below the visible lower bound")
	_assert(float(path["minimum_nonadjacent_centre_distance_m"]) > 3.5, "corridor centreline self-intersects")
	_assert(int(loft["ring_vertex_count"]) >= 8 and int(loft["ring_vertex_count"]) <= 16, "ring vertex count is outside 8-16")
	_assert(int(loft["ring_count"]) > stations.size(), "stations were not interpolated")
	_assert(int(loft["triangle_count"]) == int(summary["triangle_count"]), "spec triangle counts disagree")
	_assert(int(loft["triangle_count"]) <= MAX_TRIANGLES, "triangle count exceeds the PSX budget")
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
	_assert(triangles == int(room.get_meta("mesh_triangle_count")), "mesh triangle count disagrees with metadata")
	_assert(triangles <= MAX_TRIANGLES, "loft mesh exceeds the PSX triangle budget")
	var top := float((_spec["summary"] as Dictionary)["authored_wall_height_max_m"]) + float((_spec["loft"] as Dictionary)["rim_lip_m"]) + 0.02
	_assert(mesh.get_aabb().end.y <= top, "loft mesh rises above the authored wall height")
	_assert(mesh.get_aabb().position.y >= -0.02, "loft mesh dips below the floor plane")


func _check_uv_swatch(room: Node3D) -> void:
	var uv: Dictionary = (_spec["loft"] as Dictionary)["uv"]
	var room_uv_mode := str(room.get_meta("uv_mode", ""))
	_assert(room_uv_mode == str(uv["mode"]), "room UV mode does not match the spec")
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
	_assert(wall_texture.get_width() == int(uv["wall_variants"]) * wall_variant_width, "wall sheet width is not the variant run")
	_assert(floor_texture.get_width() == int(uv["floor_variants"]) * floor_variant_width, "floor sheet width is not the variant run")
	_assert(wall_texture.get_width() >= 2 * wall_variant_width, "wall sheet does not contain multiple variants")
	_assert(int(uv["wall_variants"]) >= 4, "wall sheet has too few swatch variants")
	_assert(_minimum_channel(wall_texture) > 0, "wall sheet still contains pure-black pixels")
	_assert(_minimum_channel(floor_texture) > 0, "floor sheet still contains pure-black pixels")
	_assert(_sheet_has_warm_upper(wall_texture), "wall sheet has no dark-to-warm vertical blend")
	_check_uv_runs(mesh, uv)


func _check_uv_runs(mesh: ArrayMesh, uv: Dictionary) -> void:
	var floor_uv := mesh.surface_get_arrays(0)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	var lower_uv := mesh.surface_get_arrays(1)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	var upper_uv := mesh.surface_get_arrays(2)[Mesh.ARRAY_TEX_UV] as PackedVector2Array
	for values: PackedVector2Array in [floor_uv, lower_uv, upper_uv]:
		_assert(not values.is_empty(), "a corridor surface has no UVs")
		_assert(_distinct_u(values) >= MIN_DISTINCT_U_VALUES, "corridor UVs are not sampled along the path")
	_assert(_range(floor_uv, true).x >= 0.0 and _range(floor_uv, true).y <= 1.0 + EPSILON, "floor u leaves the one-run range")
	_assert(_range(lower_uv, true).x >= 0.0 and _range(lower_uv, true).y <= 1.0 + EPSILON, "lower wall u leaves the one-run range")
	_assert(_range(upper_uv, true).x >= 0.0 and _range(upper_uv, true).y <= 1.0 + EPSILON, "upper wall u leaves the one-run range")
	_assert(_range(floor_uv, true).y > 0.99, "floor UV run does not reach the end of the path")
	_assert(_range(upper_uv, true).y > 0.99, "wall UV run does not reach the end of the path")
	var waist_v := 1.5 / float(uv["wall_section_height_m"])
	_assert(_range(lower_uv, false).x >= 0.0, "lower wall v starts below the floor")
	_assert(_range(lower_uv, false).y <= waist_v + 0.02, "lower wall v rises above the waist")
	_assert(_range(upper_uv, false).x >= waist_v - 0.02, "upper wall v starts below the waist")
	_assert(_range(upper_uv, false).y > 0.85, "upper wall v does not reach the rim")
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


func _sheet_has_warm_upper(texture: Texture2D) -> bool:
	var image := texture.get_image()
	if image == null or image.is_empty():
		return false
	var column := image.get_width() / 2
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
	_assert(absf(measured - reported) <= 0.5, "recomputed cross-section dihedral %.2f disagrees with metadata %.2f" % [measured, reported])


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


func _check_width_probes(room: Node3D) -> void:
	var stations: Array = _spec["stations"]
	for index in [0, 9, 19]:
		var station: Dictionary = stations[index]
		var position := _station_position(station)
		var normal := _station_normal(station)
		var half_waist := float(station["waist_width_m"]) / 2.0
		for side: float in [-1.0, 1.0]:
			var start := Vector3(position.x, WAIST_RAY_HEIGHT, position.z)
			var end := start + normal * side * (half_waist + 2.0)
			var hit := _ray_hit(room, start, end)
			_assert(not hit.is_empty(), "waist ray missed the loft wall at station %d" % index)
			if not hit.is_empty():
				var distance := start.distance_to(hit["position"])
				_assert(
					absf(distance - half_waist) <= 0.35,
					"waist ray distance %.2f differs from half-width %.2f at station %d" % [distance, half_waist, index],
				)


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
	printerr("SLOT_CANYON_LOFT_TEST_FAILURE: ", message)
