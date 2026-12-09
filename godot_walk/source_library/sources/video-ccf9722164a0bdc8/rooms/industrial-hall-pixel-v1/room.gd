extends Node3D

# Second-source measured loft (issue 383): a closed factory hall, with the
# issue 387 procedural pixel-art detail layer.
#
# The geometry, UVs and collision are identical to industrial-hall-loft-v1; only
# the three swatch sheets differ.  Issue 387 adds a deterministic seeded
# high-frequency layer on top of the unchanged #383 concrete sheets: panel
# seams, cracks, grit, stains, run-off streaks and edge wear, placed by masks
# read from the source's own luminance bands and cavities, quantised to a
# pixel-art palette and ordered-dithered to the compositor's 24 levels.  This
# room has no vertex-AO bake, so no AO ladder is used.  The generator is
# scripts/splat_pipeline/pixel_detail.py; the receipts are in
# textures/pixel_detail_manifest.json.
#
# One continuous triangle mesh is swept from the 20 measured VGGT camera
# stations of the GoPro hall segment.  The same mesh is the collider.  No box
# slabs, no VGGT points, no frozen file, no new source frame.

const PLAYER_SCENE := preload("res://scenes/player.tscn")
const PSX_PRESET := preload("res://scripts/library_psx_preset.gd")
const PSX_EFFECT := preload("res://scripts/psx/psx_post_effect.gd")
const LOFT_MESH := preload("res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/general_loft_mesh.gd")
const PANORAMA_PATH := "res://source_library/sources/video-ccf9722164a0bdc8/hunyuan/attempt-005/panorama/panorama.png"
const TEXTURE_ROOT := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/textures/"
const GEOMETRY_SPEC_PATH := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/geometry_spec.json"
const PIXEL_DETAIL_MANIFEST_PATH := "res://source_library/sources/video-ccf9722164a0bdc8/rooms/industrial-hall-pixel-v1/textures/pixel_detail_manifest.json"
const EYE_HEIGHT_M := 1.10

var player: CharacterBody3D
var materials: Dictionary = {}
var spec: Dictionary = {}
var pixel_detail: Dictionary = {}
var spawn_heading := 0.0
var spawn_position := Vector3.ZERO


func _ready() -> void:
	spec = _load_spec()
	pixel_detail = _load_json(PIXEL_DETAIL_MANIFEST_PATH)
	if spec.is_empty() or pixel_detail.is_empty():
		push_error("Could not load the geometry spec or the pixel detail manifest")
		return
	if not _build_environment() or not _build_materials():
		return
	_set_candidate_metadata()
	_create_scene_groups()
	_build_loft()
	_build_safety_net()
	_spawn_player()
	_apply_psx_profile()


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		push_error("Could not read candidate JSON: %s" % path)
		return {}
	var parsed: Variant = JSON.parse_string(file.get_as_text())
	file.close()
	if not parsed is Dictionary:
		push_error("Could not parse candidate JSON: %s" % path)
		return {}
	return parsed as Dictionary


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
	for group_name in ["AuthoredVisuals", "AuthoredBoundaries", "SafetyNet"]:
		var group := Node3D.new()
		group.name = group_name
		add_child(group)


func _set_candidate_metadata() -> void:
	var summary: Dictionary = spec["summary"]
	var path: Dictionary = spec["authored_path"]
	var loft: Dictionary = spec["loft"]
	var uv: Dictionary = loft["uv"]
	var strata: Dictionary = loft["strata"]
	var first: Dictionary = (spec["stations"] as Array)[0]
	spawn_heading = float(first["heading_radians"])
	var first_position: Array = first["path_position_m"] if first.has("path_position_m") else first["position"]
	spawn_position = Vector3(float(first_position[0]), 0.6, float(first_position[1]))
	set_meta("room_id", "industrial_hall_pixel_v1")
	set_meta("variant_of", "industrial-hall-loft-v1")
	set_meta("candidate_status", "candidate_pending_review")
	set_meta("registration_accepted", false)
	set_meta("scale_calibrated", false)
	set_meta("operator_approved", false)
	set_meta("measurement_basis", "#383 VGGT 20-frame waist profile and camera path of the GoPro hall segment; A sampling")
	set_meta("geometry_spec_path", GEOMETRY_SPEC_PATH)
	set_meta("mesh_kind", "single lofted triangle mesh; closed hall section; no BoxMesh slabs")
	set_meta("profile_mode", "closed_hall")
	set_meta("uv_mode", String(uv["mode"]))
	set_meta("uv_wall_section_height_m", float(uv["wall_section_height_m"]))
	set_meta("uv_floor_cross_section_m", float(uv["floor_cross_section_m"]))
	set_meta("uv_ceiling_cross_section_m", float(uv["ceiling_cross_section_m"]))
	set_meta("loft_ring_vertices", int(loft["ring_vertex_count"]))
	set_meta("loft_ring_count", int(loft["ring_count"]))
	set_meta("strata_mode", String(strata["mode"]))
	set_meta("strata_seed", int(strata["seed"]))
	set_meta("strata_applied_offset_bound_m", float(strata["applied_offset_bound_m"]))
	set_meta("path_length_m", float(path["length_m"]))
	set_meta("path_sinuosity", float(path["sinuosity"]))
	set_meta("waist_median_m", float(summary["waist_median_m"]))
	set_meta("ceiling_height_m", float(summary["ceiling_height_m"]))
	set_meta("eye_height_m", EYE_HEIGHT_M)
	set_meta("pixel_detail_issue", int(pixel_detail["issue"]))
	set_meta("pixel_detail_generator", String(pixel_detail["generator"]))
	set_meta("pixel_detail_manifest_path", PIXEL_DETAIL_MANIFEST_PATH)
	set_meta("pixel_detail_spec_path", String(pixel_detail["spec"]))
	set_meta("pixel_detail_base_room", String(pixel_detail["base_room"]))
	set_meta("pixel_detail_sheets", pixel_detail["sheets"].keys())
	set_meta("pixel_detail_wall_seed", int((pixel_detail["sheets"]["wall_section_sheet.png"] as Dictionary)["seed"]))
	set_meta("pixel_detail_floor_seed", int((pixel_detail["sheets"]["floor_sheet.png"] as Dictionary)["seed"]))
	set_meta("pixel_detail_ceiling_seed", int((pixel_detail["sheets"]["ceiling_sheet.png"] as Dictionary)["seed"]))
	set_meta("pixel_detail_wall_texel_density_px_per_m", float((pixel_detail["sheets"]["wall_section_sheet.png"] as Dictionary)["density"]["texel_density_px_per_m_u"]))
	set_meta("pixel_detail_floor_texel_density_px_per_m", float((pixel_detail["sheets"]["floor_sheet.png"] as Dictionary)["density"]["texel_density_px_per_m_u"]))
	set_meta("pixel_detail_wall_detail_stddev", float((pixel_detail["sheets"]["wall_section_sheet.png"] as Dictionary)["stats"]["detail_stddev"]))
	set_meta("pixel_detail_floor_detail_stddev", float((pixel_detail["sheets"]["floor_sheet.png"] as Dictionary)["stats"]["detail_stddev"]))
	set_meta("pixel_detail_wall_band_correlation", float((pixel_detail["sheets"]["wall_section_sheet.png"] as Dictionary)["stats"]["detail_band_correlation"]))
	set_meta("pixel_detail_compositor", "pixel_size 3, color_levels 24")
	set_meta("pixel_detail_no_new_source_frames", bool(pixel_detail["no_new_source_frames"]))
	set_meta("pixel_detail_no_super_resolution", bool(pixel_detail["no_super_resolution"]))
	set_meta("pixel_detail_geometry_unchanged", true)
	set_meta("pixel_detail_uv_unchanged", true)
	set_meta("open_sky", false)
	set_meta("ceiling", "closed flat ceiling at the declared height")
	set_meta("walk_floor_y", 0.0)
	set_meta("safe_spawn", spawn_position)
	set_meta("walk_envelope", _path_envelope())
	set_meta("collision_source", "same loft mesh as a ConcavePolygonShape3D; no VGGT points")


func _path_envelope() -> Rect2:
	var stations: Array = spec["stations"]
	var min_x := INF
	var max_x := -INF
	var min_z := INF
	var max_z := -INF
	for station: Dictionary in stations:
		var position: Array = station["path_position_m"]
		var half_width := float(station["waist_half_width_m"])
		min_x = minf(min_x, float(position[0]) - half_width)
		max_x = maxf(max_x, float(position[0]) + half_width)
		min_z = minf(min_z, float(position[1]) - half_width)
		max_z = maxf(max_z, float(position[1]) + half_width)
	return Rect2(min_x, min_z, max_x - min_x, max_z - min_z)


func _build_environment() -> bool:
	var panorama := _load_texture(PANORAMA_PATH)
	if panorama == null:
		return false
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.62, 0.62, 0.60)
	environment.ambient_light_energy = 0.95
	var sky_material := PanoramaSkyMaterial.new()
	sky_material.panorama = panorama
	var sky := Sky.new()
	sky.sky_material = sky_material
	environment.sky = sky
	var world := WorldEnvironment.new()
	world.name = "PanoramaEnvironment"
	world.environment = environment
	add_child(world)
	var skylight := DirectionalLight3D.new()
	skylight.name = "Skylight"
	skylight.light_color = Color(1.0, 0.93, 0.82)
	skylight.rotation = Vector3(deg_to_rad(-62.0), deg_to_rad(-32.0), 0.0)
	skylight.light_energy = 1.0
	add_child(skylight)
	return true


func _build_materials() -> bool:
	var wall_sheet := _load_texture(TEXTURE_ROOT + "wall_section_sheet.png")
	var floor_sheet := _load_texture(TEXTURE_ROOT + "floor_sheet.png")
	var ceiling_sheet := _load_texture(TEXTURE_ROOT + "ceiling_sheet.png")
	if wall_sheet == null or floor_sheet == null or ceiling_sheet == null:
		return false
	materials.floor = _texture_material(floor_sheet)
	materials.lower = _texture_material(wall_sheet)
	materials.upper = materials.lower
	materials.ceiling = _texture_material(ceiling_sheet)
	materials.cap = materials.lower
	return true


func _build_loft() -> void:
	var result := LOFT_MESH.build(spec["stations"], spec["loft"], materials)
	var mesh: ArrayMesh = result["mesh"]
	var metrics: Dictionary = result["metrics"]
	var strata: Dictionary = metrics["strata"]
	var visual := MeshInstance3D.new()
	visual.name = "LoftMesh"
	visual.mesh = mesh
	get_node("AuthoredVisuals").add_child(visual)
	var body := StaticBody3D.new()
	body.name = "LoftCollision"
	body.set_meta("collision_source", "same loft mesh")
	body.set_meta("triangle_count", int(metrics["triangle_count"]))
	get_node("AuthoredBoundaries").add_child(body)
	var collision := CollisionShape3D.new()
	collision.name = "Collision"
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(result["faces"])
	collision.shape = shape
	body.add_child(collision)
	set_meta("mesh_triangle_count", int(metrics["triangle_count"]))
	set_meta("mesh_corridor_triangle_count", int(metrics["corridor_triangle_count"]))
	set_meta("mesh_cap_triangle_count", int(metrics["cap_triangle_count"]))
	set_meta("mesh_max_dihedral_degrees", float(metrics["max_dihedral_degrees"]))
	set_meta("mesh_max_cross_section_dihedral_degrees", float(metrics["max_cross_section_dihedral_degrees"]))
	set_meta("mesh_max_longitudinal_dihedral_degrees", float(metrics["max_longitudinal_dihedral_degrees"]))
	set_meta("mesh_max_floor_wall_dihedral_degrees", float(metrics["max_floor_wall_dihedral_degrees"]))
	set_meta("mesh_max_wall_ceiling_dihedral_degrees", float(metrics["max_wall_ceiling_dihedral_degrees"]))
	set_meta("mesh_surface_count", mesh.get_surface_count())
	set_meta("mesh_bounds", metrics["bounds"])
	set_meta("mesh_vertex_hash_sha256", String(metrics["vertex_hash_sha256"]))
	set_meta("mesh_strata_displaced_points", int(strata["displaced_point_count"]))
	set_meta("mesh_strata_max_outward_m", float(strata["max_outward_m"]))
	set_meta("mesh_strata_max_inward_m", float(strata["max_inward_m"]))
	set_meta("mesh_strata_rms_offset_m", float(strata["rms_offset_m"]))
	set_meta("collision_triangle_count", (shape.get_faces().size()) / 3)


func _build_safety_net() -> void:
	var envelope := _path_envelope()
	var centre := Vector3(envelope.get_center().x, -3.1, envelope.get_center().y)
	var size := Vector3(envelope.size.x + 4.0, 0.12, envelope.size.y + 4.0)
	var body := StaticBody3D.new()
	body.name = "SafetyNet"
	body.position = centre
	get_node("SafetyNet").add_child(body)
	var collision := CollisionShape3D.new()
	collision.name = "Collision"
	var shape := BoxShape3D.new()
	shape.size = size
	collision.shape = shape
	body.add_child(collision)
	body.set_meta("collision_source", "safety net below the loft; not the walkable floor")


func _spawn_player() -> void:
	player = PLAYER_SCENE.instantiate() as CharacterBody3D
	player.name = "Player"
	player.position = spawn_position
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


func _texture_material(texture: Texture2D) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_texture = texture
	material.uv1_scale = Vector3.ONE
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
		player.global_position = spawn_position
		player.velocity = Vector3.ZERO
		player.rotation = Vector3(0.0, spawn_heading + PI, 0.0)
		player.get_node("Head").rotation = Vector3.ZERO
		print("Industrial hall loft reset to safe spawn")
