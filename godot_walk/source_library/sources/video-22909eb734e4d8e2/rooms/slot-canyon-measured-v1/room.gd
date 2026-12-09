extends Node3D

# Measured slot-canyon candidate (issue 377). The corridor cross-sections are
# driven by the #376 VGGT measurement profile; the centreline is authored and
# extends the recorded path sinuosity into a walkable 20 m curve. Collision is
# built from the authored waist/floor geometry only. No VGGT point cloud is
# used for collision, and no frozen room contract or catalog file is read.

const PLAYER_SCENE := preload("res://scenes/player.tscn")
const PSX_PRESET := preload("res://scripts/library_psx_preset.gd")
const PSX_EFFECT := preload("res://scripts/psx/psx_post_effect.gd")
const PANORAMA_PATH := "res://source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png"
const TEXTURE_ROOT := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-courtyard-v1/textures/"
const GEOMETRY_SPEC_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-measured-v1/geometry_spec.json"
const SPAWN := Vector3(0.0, 0.6, -7.0)
const EYE_HEIGHT_M := 1.10
const COLLISION_EPSILON := 0.001

var player: CharacterBody3D
var materials: Dictionary = {}
var spec: Dictionary = {}
var spawn_heading := 0.0


func _ready() -> void:
	spec = _load_spec()
	if spec.is_empty() or not _build_environment() or not _build_materials():
		return
	_set_candidate_metadata()
	_create_scene_groups()
	_build_corridor()
	_build_safety_net()
	_spawn_player()
	_apply_psx_profile()


func _load_spec() -> Dictionary:
	var file := FileAccess.open(GEOMETRY_SPEC_PATH, FileAccess.READ)
	if file == null:
		push_error("Could not read geometry spec: %s" % GEOMETRY_SPEC_PATH)
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	if not parsed is Dictionary:
		push_error("Could not parse geometry spec: %s" % GEOMETRY_SPEC_PATH)
		return {}
	return parsed as Dictionary


func _create_scene_groups() -> void:
	for group_name in ["AuthoredVisuals", "AuthoredBoundaries", "AuthoredObstacles", "SafetyNet"]:
		var group := Node3D.new()
		group.name = group_name
		add_child(group)


func _set_candidate_metadata() -> void:
	var summary: Dictionary = spec["summary"]
	var path: Dictionary = spec["authored_path"]
	spawn_heading = float((spec["stations"][0] as Dictionary)["heading_radians"])
	set_meta("room_id", "slot_canyon_measured_v1")
	set_meta("baseline_room_id", "slot_canyon_courtyard_v1")
	set_meta("variant_of", "")
	set_meta("candidate_status", "candidate_pending_review")
	set_meta("registration_accepted", false)
	set_meta("scale_calibrated", false)
	set_meta("operator_approved", false)
	set_meta("measurement_basis", "#376 VGGT 20-frame width, height and open-sky profile; A sampling")
	set_meta("geometry_spec_path", GEOMETRY_SPEC_PATH)
	set_meta("path_length_m", float(path["length_m"]))
	set_meta("path_sinuosity", float(path["sinuosity"]))
	set_meta("recorded_sinuosity", float((spec["measurement"] as Dictionary)["recorded_sinuosity"]))
	set_meta("waist_median_m", float(summary["waist_median_m"]))
	set_meta("upper_median_m", float(summary["upper_median_m"]))
	set_meta("authored_wall_height_min_m", float(summary["authored_wall_height_min_m"]))
	set_meta("visible_wall_height_lower_bound_m", 3.6)
	set_meta("open_sky", true)
	set_meta("ceiling", "none")
	set_meta("eye_height_m", EYE_HEIGHT_M)
	set_meta("footprint", "authored curved slot corridor; not representable by the frozen v3 orthogonal polygon contract")
	set_meta("frozen_contract_compliance", "outside v3 by design; standalone walk candidate only")
	set_meta("walk_floor_y", 0.0)
	set_meta("safe_spawn", SPAWN)
	set_meta("walk_envelope", _path_envelope())
	set_meta("collision_source", "authored floor and waist-band walls; no VGGT points")


func _path_envelope() -> Rect2:
	var stations: Array = spec["stations"]
	var min_x := INF
	var max_x := -INF
	var min_z := INF
	var max_z := -INF
	for station: Dictionary in stations:
		var position: Array = station["position"]
		var waist := float(station["waist_width_m"])
		min_x = minf(min_x, float(position[0]) - waist)
		max_x = maxf(max_x, float(position[0]) + waist)
		min_z = minf(min_z, float(position[1]) - waist)
		max_z = maxf(max_z, float(position[1]) + waist)
	return Rect2(min_x, min_z, max_x - min_x, max_z - min_z)


func _build_environment() -> bool:
	var panorama := _load_texture(PANORAMA_PATH)
	if panorama == null:
		return false
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.58, 0.40, 0.31)
	environment.ambient_light_energy = 0.85
	var sky_material := PanoramaSkyMaterial.new()
	sky_material.panorama = panorama
	var sky := Sky.new()
	sky.sky_material = sky_material
	environment.sky = sky
	var world := WorldEnvironment.new()
	world.name = "PanoramaEnvironment"
	world.environment = environment
	add_child(world)
	var key_light := DirectionalLight3D.new()
	key_light.name = "SlotSunlight"
	key_light.light_color = Color(1.0, 0.74, 0.45)
	key_light.rotation = Vector3(deg_to_rad(-78.0), deg_to_rad(18.0), 0.0)
	key_light.light_energy = 1.1
	add_child(key_light)
	return true


func _build_materials() -> bool:
	var dark_wall := _load_texture(TEXTURE_ROOT + "wall_strata_dark.png")
	var warm_wall := _load_texture(TEXTURE_ROOT + "wall_strata_warm.png")
	var floor_texture := _load_texture(TEXTURE_ROOT + "sandy_floor.png")
	if dark_wall == null or warm_wall == null or floor_texture == null:
		return false
	materials.wall_dark = _texture_material(dark_wall, Vector3(2.2, 1.5, 2.2))
	materials.wall_warm = _texture_material(warm_wall, Vector3(2.2, 1.5, 2.2))
	materials.floor = _texture_material(floor_texture, Vector3(3.0, 1.0, 3.0))
	return true


func _build_corridor() -> void:
	var stations: Array = spec["stations"]
	var sections: Dictionary = spec["authored_sections"]
	var thickness := float(sections["wall_thickness_m"])
	var overlap := float(sections["wall_end_overlap_m"])
	var lower_top := float(sections["lower_band_top_m"])
	var mid_top := float(sections["mid_band_top_m"])
	var floor_thickness := float(sections["floor_thickness_m"])
	var floor_margin := float(sections["floor_margin_m"])
	for index in stations.size() - 1:
		var first: Dictionary = stations[index]
		var second: Dictionary = stations[index + 1]
		var start := _station_position(first)
		var finish := _station_position(second)
		var delta := finish - start
		var segment_length := delta.length()
		if segment_length <= COLLISION_EPSILON:
			push_error("Degenerate geometry segment %d" % index)
			continue
		var heading := atan2(delta.x, delta.z)
		var normal := Vector3(cos(heading), 0.0, -sin(heading))
		var middle := (start + finish) / 2.0
		var floor_width := maxf(float(first["floor_width_m"]), float(second["floor_width_m"])) + floor_margin
		var waist_width := maxf(float(first["waist_width_m"]), float(second["waist_width_m"]))
		var upper_width := maxf(float(first["upper_width_m"]), float(second["upper_width_m"]))
		var mid_width := (waist_width + upper_width) / 2.0
		var wall_height := maxf(float(first["authored_wall_height_m"]), float(second["authored_wall_height_m"]))
		var length := segment_length + overlap
		_add_floor_segment(index, middle, floor_width, floor_thickness, length, heading)
		for side: float in [-1.0, 1.0]:
			var side_tag := "R" if side > 0.0 else "L"
			_add_wall_band(index, side_tag, side, middle, normal, heading, "Lower", 0.0, lower_top, thickness, length, waist_width, materials.wall_dark, true)
			_add_wall_band(index, side_tag, side, middle, normal, heading, "Mid", lower_top, mid_top - lower_top, thickness, length, mid_width, materials.wall_warm, false)
			_add_wall_band(index, side_tag, side, middle, normal, heading, "Upper", mid_top, wall_height - mid_top, thickness, length, upper_width, materials.wall_dark, false)
	_build_corner_fillers(stations, thickness, lower_top, mid_top)
	_build_end_caps(stations, thickness)


func _build_corner_fillers(stations: Array, thickness: float, lower_top: float, mid_top: float) -> void:
	var filler := thickness * 3.0
	for index in range(1, stations.size() - 1):
		var station: Dictionary = stations[index]
		var position := _station_position(station)
		var heading := float(station["heading_radians"])
		var normal := Vector3(cos(heading), 0.0, -sin(heading))
		var waist := _neighbour_max(stations, index, "waist_width_m")
		var upper := _neighbour_max(stations, index, "upper_width_m")
		var mid := (waist + upper) / 2.0
		var height := _neighbour_max(stations, index, "authored_wall_height_m")
		for side: float in [-1.0, 1.0]:
			var side_tag := "R" if side > 0.0 else "L"
			_add_corner_filler("Lower", index, side_tag, side, position, normal, heading, waist, 0.0, lower_top, thickness, filler, true)
			_add_corner_filler("Mid", index, side_tag, side, position, normal, heading, mid, lower_top, mid_top - lower_top, thickness, filler, false)
			_add_corner_filler("Upper", index, side_tag, side, position, normal, heading, upper, mid_top, height - mid_top, thickness, filler, false)


func _neighbour_max(stations: Array, index: int, key: String) -> float:
	var value := float((stations[index] as Dictionary)[key])
	if index > 0:
		value = maxf(value, float((stations[index - 1] as Dictionary)[key]))
	if index < stations.size() - 1:
		value = maxf(value, float((stations[index + 1] as Dictionary)[key]))
	return value


func _add_corner_filler(
	band_name: String,
	index: int,
	side_tag: String,
	side: float,
	position: Vector3,
	normal: Vector3,
	heading: float,
	width: float,
	bottom: float,
	height: float,
	thickness: float,
	filler: float,
	collides: bool,
) -> void:
	var offset := normal * side * (width / 2.0 + thickness / 2.0)
	var center := Vector3(position.x + offset.x, bottom + height / 2.0, position.z + offset.z)
	var size := Vector3(filler, height, filler)
	var label := "WallJoint%s%02d%s" % [band_name, index, side_tag]
	_add_oriented_box(label + "Visual", center, size, heading, materials.wall_dark if band_name != "Mid" else materials.wall_warm, "AuthoredVisuals")
	if collides:
		_add_oriented_collision(label, center, size, heading, "AuthoredBoundaries")


func _build_end_caps(stations: Array, thickness: float) -> void:
	var first: Dictionary = stations[0]
	var last: Dictionary = stations[stations.size() - 1]
	_add_cap("StartCap", first, thickness, -1.0)
	_add_cap("EndCap", last, thickness, 1.0)
	# The open sky already supplies the bright end of the slot; an authored
	# emissive billboard was removed because it read as a flat yellow sheet at
	# the exit in the paired captures.


func _add_cap(label: String, station: Dictionary, thickness: float, direction_sign: float) -> void:
	var position := _station_position(station)
	var heading := float(station["heading_radians"])
	var direction := Vector3(sin(heading), 0.0, cos(heading)) * direction_sign
	var width := float(station["waist_width_m"]) + 2.0 * thickness
	var height := float(station["authored_wall_height_m"])
	var center := position + direction * (thickness / 2.0 + 0.35) + Vector3(0.0, height / 2.0, 0.0)
	_add_oriented_box("%sVisual" % label, center, Vector3(width, height, thickness), heading, materials.wall_dark, "AuthoredVisuals")
	_add_oriented_collision("%sCollision" % label, center, Vector3(width, height, thickness), heading, "AuthoredBoundaries")


func _add_floor_segment(index: int, middle: Vector3, width: float, thickness: float, length: float, heading: float) -> void:
	var center := Vector3(middle.x, -thickness / 2.0, middle.z)
	var size := Vector3(width, thickness, length)
	_add_oriented_box("FloorSegment%02dVisual" % index, center, size, heading, materials.floor, "AuthoredVisuals")
	_add_oriented_collision("FloorSegment%02dCollision" % index, center, size, heading, "AuthoredBoundaries")


func _add_wall_band(
	index: int,
	side_tag: String,
	side: float,
	middle: Vector3,
	normal: Vector3,
	heading: float,
	band_name: String,
	bottom: float,
	height: float,
	thickness: float,
	length: float,
	width: float,
	material: Material,
	collides: bool,
) -> void:
	var offset := normal * side * (width / 2.0 + thickness / 2.0)
	var center := Vector3(middle.x + offset.x, bottom + height / 2.0, middle.z + offset.z)
	var size := Vector3(thickness, height, length)
	var label := "Wall%s%02d%s" % [band_name, index, side_tag]
	_add_oriented_box(label + "Visual", center, size, heading, material, "AuthoredVisuals")
	if collides:
		_add_oriented_collision(label, center, size, heading, "AuthoredBoundaries")


func _build_safety_net() -> void:
	var envelope := _path_envelope()
	var center := Vector3(envelope.get_center().x, -3.1, envelope.get_center().y)
	var size := Vector3(envelope.size.x + 4.0, 0.12, envelope.size.y + 4.0)
	_add_collision_box("SafetyNet", center, size, "SafetyNet")


func _station_position(station: Dictionary) -> Vector3:
	var position: Array = station["position"]
	return Vector3(float(position[0]), 0.0, float(position[1]))


func _spawn_player() -> void:
	player = PLAYER_SCENE.instantiate() as CharacterBody3D
	player.name = "Player"
	player.position = SPAWN
	player.rotation.y = spawn_heading + PI
	add_child(player)


func _apply_psx_profile() -> void:
	var compositor := Compositor.new()
	var effect = PSX_EFFECT.new()
	effect.pixel_size = 3
	effect.color_levels = 24
	compositor.compositor_effects = [effect]
	$PanoramaEnvironment.compositor = compositor
	PSX_PRESET.new().configure(self)
	set_meta("psx_profile_id", "library-psx-ursc-1.5-native-compositor")
	set_meta("operator_approved", false)


func _add_oriented_box(label: String, center: Vector3, size: Vector3, heading: float, material: Material, visual_parent_name: String) -> MeshInstance3D:
	var visual := MeshInstance3D.new()
	visual.name = label
	visual.position = center
	visual.rotation.y = heading
	var mesh := BoxMesh.new()
	mesh.size = size
	visual.mesh = mesh
	visual.material_override = material
	get_node(visual_parent_name).add_child(visual)
	return visual


func _add_collision_box(label: String, center: Vector3, size: Vector3, parent_name: String) -> void:
	var body := StaticBody3D.new()
	body.name = label
	body.position = center
	get_node(parent_name).add_child(body)
	var collision := CollisionShape3D.new()
	collision.name = "Collision"
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)


func _add_oriented_collision(label: String, center: Vector3, size: Vector3, heading: float, parent_name: String) -> void:
	var body := StaticBody3D.new()
	body.name = label
	body.position = center
	body.rotation.y = heading
	get_node(parent_name).add_child(body)
	var collision := CollisionShape3D.new()
	collision.name = "Collision"
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)


func _texture_material(texture: Texture2D, uv_scale: Vector3) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_texture = texture
	material.uv1_scale = uv_scale
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	material.roughness = 1.0
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return material


func _load_texture(resource_path: String) -> Texture2D:
	var image := Image.load_from_file(ProjectSettings.globalize_path(resource_path))
	if image == null or image.is_empty():
		push_error("Could not read candidate image resource: %s" % resource_path)
		return null
	return ImageTexture.create_from_image(image)


func _unhandled_key_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_R:
		player.global_position = SPAWN
		player.velocity = Vector3.ZERO
		player.rotation = Vector3(0.0, spawn_heading + PI, 0.0)
		player.get_node("Head").rotation = Vector3.ZERO
		print("Measured slot canyon reset to safe spawn")
