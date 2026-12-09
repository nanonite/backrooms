extends Node3D

# Lofted slot-canyon candidate with bounded subdivision, horizontal-strata
# displacement, baked per-vertex ambient occlusion (issue 381), the #385
# sampling/colour fixes (isotropic wall/floor UV run, measured sandstone grade,
# open sky above the rim) and the #387 procedural pixel-art detail layer.
#
# The geometry, UVs, collision and vertex-AO bake are identical to
# slot-canyon-loft-v2; only the two swatch sheets differ. Issue 387 adds a
# deterministic seeded high-frequency layer on top of the unchanged #385 graded
# sheets: strata ticks, cracks, grit, stains, run-off streaks and edge wear,
# placed by masks read from the source's own luminance bands and cavities plus
# the bake's per-height ambient occlusion, quantised to a pixel-art palette and
# ordered-dithered to the compositor's 24 levels. The generator is
# scripts/splat_pipeline/pixel_detail.py; the receipts are in
# textures/pixel_detail_manifest.json. One continuous triangle mesh is swept
# from the 20 #376 stations; the same mesh is the collider. No box slabs, no
# VGGT points, no frozen file, no new source frame.

const PLAYER_SCENE := preload("res://scenes/player.tscn")
const PSX_PRESET := preload("res://scripts/library_psx_preset.gd")
const PSX_EFFECT := preload("res://scripts/psx/psx_post_effect.gd")
const LOFT_MESH := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/loft_mesh.gd")
const PANORAMA_PATH := "res://source_library/sources/video-22909eb734e4d8e2/hunyuan/attempt-001/panorama/panorama.png"
const TEXTURE_ROOT := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/textures/"
const GEOMETRY_SPEC_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/geometry_spec.json"
const AO_BAKE_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/ao_bake.json"
const SKY_SHADER_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/shaders/open_sky.gdshader"
const PIXEL_DETAIL_MANIFEST_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-pixel-v1/textures/pixel_detail_manifest.json"
const EYE_HEIGHT_M := 1.10

var player: CharacterBody3D
var materials: Dictionary = {}
var spec: Dictionary = {}
var ao_bake: Dictionary = {}
var pixel_detail: Dictionary = {}
var spawn_heading := 0.0
var spawn_position := Vector3(0.0, 0.6, -7.0)


func _ready() -> void:
	spec = _load_spec()
	ao_bake = _load_json(AO_BAKE_PATH)
	pixel_detail = _load_json(PIXEL_DETAIL_MANIFEST_PATH)
	if spec.is_empty() or ao_bake.is_empty() or pixel_detail.is_empty():
		push_error("Could not load the geometry spec, the AO bake or the pixel detail manifest")
		return
	if not _build_environment() or not _build_materials():
		return
	_set_candidate_metadata()
	_create_scene_groups()
	_build_loft()
	_build_safety_net()
	_spawn_player()
	_apply_psx_profile()


func _load_spec() -> Dictionary:
	return _load_json(GEOMETRY_SPEC_PATH)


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
	var subdivision: Dictionary = loft["subdivision"]
	var vertex_ao: Dictionary = loft["vertex_ao"]
	var ao_stats: Dictionary = ao_bake["stats"]
	var first: Dictionary = (spec["stations"] as Array)[0]
	spawn_heading = float(first["heading_radians"])
	spawn_position = Vector3(float((first["position"] as Array)[0]), 0.6, float((first["position"] as Array)[1]))
	set_meta("room_id", "slot_canyon_pixel_v1")
	set_meta("baseline_room_id", "slot_canyon_measured_v1")
	set_meta("variant_of", "slot-canyon-loft-v2")
	set_meta("candidate_status", "candidate_pending_review")
	set_meta("registration_accepted", false)
	set_meta("scale_calibrated", false)
	set_meta("operator_approved", false)
	set_meta("measurement_basis", "#376 VGGT 20-frame width, height and open-sky profile; A sampling, stations shared with #377/#379")
	set_meta("geometry_spec_path", GEOMETRY_SPEC_PATH)
	set_meta("mesh_kind", "single lofted triangle mesh with bounded wall subdivision, strata displacement and baked vertex AO; no BoxMesh slabs")
	set_meta("uv_mode", String(uv["mode"]))
	set_meta("uv_wall_section_height_m", float(uv["wall_section_height_m"]))
	set_meta("uv_floor_cross_section_m", float(uv["floor_cross_section_m"]))
	set_meta("uv_wall_uv_period_m", float(uv["u_repeat_period_m"]))
	set_meta("uv_wall_cell_world_m", float(uv["wall_cell_world_m"]))
	set_meta("uv_wall_source_px_per_metre", float(uv["wall_source_px_per_metre"]))
	set_meta("uv_vertical_variant_shift", float(uv["vertical_variant_shift"]))
	set_meta("uv_floor_lateral_mirror_repeat", int(uv["floor_lateral_mirror_repeat"]))
	set_meta("uv_wall_variants", int(uv["wall_variants"]))
	set_meta("uv_floor_variants", int(uv["floor_variants"]))
	set_meta("uv_texture_filter", String(uv["texture_filter"]))
	set_meta("loft_ring_vertices", int(loft["ring_vertex_count"]))
	set_meta("loft_ring_count", int(loft["ring_count"]))
	set_meta("subdivision_mode", String(subdivision["mode"]))
	set_meta("subdivision_wall_vertices_per_side", int(subdivision["wall_vertices_per_side"]))
	set_meta("subdivision_triangle_budget", int(subdivision["triangle_budget"]))
	set_meta("strata_mode", String(strata["mode"]))
	set_meta("strata_seed", int(strata["seed"]))
	set_meta("strata_layer_spacing_m", float(strata["layer_spacing_m"]))
	set_meta("strata_layer_amplitude_m", float(strata["layer_amplitude_m"]))
	set_meta("strata_grain_amplitude_m", float(strata["grain_amplitude_m"]))
	set_meta("strata_fine_amplitude_m", float(strata["fine_amplitude_m"]))
	set_meta("strata_applied_offset_bound_m", float(strata["applied_offset_bound_m"]))
	set_meta("strata_scale_band_fraction", float(strata["scale_band_fraction"]))
	set_meta("strata_horizontal_gradient_ratio", float(strata["horizontal_gradient_ratio"]))
	set_meta("vertex_ao_mode", String(vertex_ao["mode"]))
	set_meta("vertex_ao_bake_path", AO_BAKE_PATH)
	set_meta("vertex_ao_method", String(vertex_ao["bake_method"]))
	set_meta("vertex_ao_seed", int(vertex_ao["seed"]))
	set_meta("vertex_ao_samples_per_vertex", int(vertex_ao["ao_samples_per_vertex"]))
	set_meta("vertex_ao_sky_samples_per_vertex", int(vertex_ao["sky_samples_per_vertex"]))
	set_meta("vertex_ao_occlusion_floor", float(vertex_ao["occlusion_floor"]))
	set_meta("vertex_ao_ambient_floor", float(vertex_ao["ambient_floor"]))
	set_meta("vertex_ao_ambient_gain", float(vertex_ao["ambient_gain"]))
	set_meta("vertex_ao_colour_min", float(ao_stats["colour_min"]))
	set_meta("vertex_ao_colour_max", float(ao_stats["colour_max"]))
	set_meta("vertex_ao_colour_mean", float(ao_stats["colour_mean"]))
	set_meta("vertex_ao_ao_min", float(ao_stats["ao_min"]))
	set_meta("vertex_ao_ao_max", float(ao_stats["ao_max"]))
	set_meta("vertex_ao_ao_mean", float(ao_stats["ao_mean"]))
	set_meta("vertex_ao_ao_stddev", float(ao_stats["ao_stddev"]))
	set_meta("vertex_ao_sky_mean", float(ao_stats["sky_mean"]))
	set_meta("vertex_ao_warm_top_delta", float(ao_stats["warm_top_delta"]))
	set_meta("vertex_ao_vertex_count", int(ao_bake["vertex_count"]))
	set_meta("vertex_colour_use_as_albedo", true)
	set_meta("vertex_colour_space", "linear")
	set_meta("path_length_m", float(path["length_m"]))
	set_meta("path_sinuosity", float(path["sinuosity"]))
	set_meta("recorded_sinuosity", float((spec["measurement"] as Dictionary)["recorded_sinuosity"]))
	set_meta("waist_median_m", float(summary["waist_median_m"]))
	set_meta("upper_median_m", float(summary["upper_median_m"]))
	set_meta("authored_wall_height_min_m", float(summary["authored_wall_height_min_m"]))
	set_meta("visible_wall_height_lower_bound_m", 3.6)
	set_meta("pixel_detail_issue", int(pixel_detail["issue"]))
	set_meta("pixel_detail_generator", String(pixel_detail["generator"]))
	set_meta("pixel_detail_manifest_path", PIXEL_DETAIL_MANIFEST_PATH)
	set_meta("pixel_detail_spec_path", String(pixel_detail["spec"]))
	set_meta("pixel_detail_base_room", String(pixel_detail["base_room"]))
	set_meta("pixel_detail_sheets", pixel_detail["sheets"].keys())
	set_meta("pixel_detail_wall_seed", int((pixel_detail["sheets"]["wall_section_sheet.png"] as Dictionary)["seed"]))
	set_meta("pixel_detail_floor_seed", int((pixel_detail["sheets"]["floor_sheet.png"] as Dictionary)["seed"]))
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
	set_meta("open_sky", true)
	set_meta("ceiling", "none")
	set_meta("open_sky_treatment", "custom sky shader: panorama backdrop below 10 degrees, lit warm-to-blue sky above 24 degrees")
	set_meta("open_sky_shader_path", SKY_SHADER_PATH)
	set_meta("dark_wedge_diagnosis", "background panorama rock, not geometry")
	set_meta("horizontal_streak_fix", "isotropic source sampling and a shared vertical variant alignment")
	set_meta("colour_grade_fix", "per-channel affine grade matched to the panorama rock pixels")
	set_meta("end_cap_decision", "kept unchanged; not visible from the matched poses")
	set_meta("eye_height_m", EYE_HEIGHT_M)
	set_meta("footprint", "authored curved slot corridor; not representable by the frozen v3 orthogonal polygon contract")
	set_meta("frozen_contract_compliance", "outside v3 by design; standalone walk candidate only")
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
	var shader := load(SKY_SHADER_PATH) as Shader
	if shader == null:
		push_error("Could not load the open-sky shader: %s" % SKY_SHADER_PATH)
		return false
	var open_sky: Dictionary = spec["loft"]["open_sky"]
	var sky_material := ShaderMaterial.new()
	sky_material.shader = shader
	sky_material.set_shader_parameter("panorama", panorama)
	sky_material.set_shader_parameter("sky_start_elevation_degrees", float(open_sky["sky_start_elevation_degrees"]))
	sky_material.set_shader_parameter("sky_end_elevation_degrees", float(open_sky["sky_end_elevation_degrees"]))
	sky_material.set_shader_parameter("horizon_sky_colour", _colour(open_sky["horizon_sky_colour_srgb"]))
	sky_material.set_shader_parameter("zenith_sky_colour", _colour(open_sky["zenith_sky_colour_srgb"]))
	set_meta("open_sky_shader_applied", true)
	var environment := Environment.new()
	environment.background_mode = Environment.BG_SKY
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.58, 0.40, 0.31)
	environment.ambient_light_energy = 0.85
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


func _colour(values: Array) -> Color:
	return Color(float(values[0]), float(values[1]), float(values[2]), 1.0)


func _build_materials() -> bool:
	var wall_sheet := _load_texture(TEXTURE_ROOT + "wall_section_sheet.png")
	var floor_sheet := _load_texture(TEXTURE_ROOT + "floor_sheet.png")
	if wall_sheet == null or floor_sheet == null:
		return false
	materials.floor = _texture_material(floor_sheet)
	materials.lower = _texture_material(wall_sheet)
	materials.upper = materials.lower
	return true


func _build_loft() -> void:
	var result := LOFT_MESH.build(spec["stations"], spec["loft"], materials, ao_bake)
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
	set_meta("mesh_max_wall_dihedral_degrees", float(metrics["max_dihedral_wall_degrees"]))
	set_meta("mesh_max_longitudinal_dihedral_degrees", float(metrics["max_dihedral_longitudinal_degrees"]))
	set_meta("mesh_max_cross_section_dihedral_degrees", float(metrics["max_dihedral_cross_section_degrees"]))
	set_meta("mesh_max_floor_wall_dihedral_degrees", float(metrics["max_dihedral_floor_wall_degrees"]))
	set_meta("mesh_surface_count", mesh.get_surface_count())
	set_meta("mesh_max_height_m", float(metrics["max_ring_height_m"]))
	set_meta("mesh_bounds", metrics["bounds"])
	set_meta("mesh_vertex_hash_sha256", String(metrics["vertex_hash_sha256"]))
	set_meta("mesh_colour_hash_sha256", String(metrics["colour_hash_sha256"]))
	set_meta("mesh_vertex_colour_count", int(metrics["vertex_colour_count"]))
	set_meta("mesh_strata_displaced_points", int(strata["displaced_point_count"]))
	set_meta("mesh_strata_max_outward_m", float(strata["max_outward_m"]))
	set_meta("mesh_strata_max_inward_m", float(strata["max_inward_m"]))
	set_meta("mesh_strata_rms_offset_m", float(strata["rms_offset_m"]))
	set_meta("mesh_strata_min_height_m", float(strata["min_displaced_height_m"]))
	set_meta("mesh_strata_max_height_m", float(strata["max_displaced_height_m"]))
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
	material.texture_repeat = true
	material.roughness = 1.0
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	# The baked AO/warm-light multiplier lives in ARRAY_COLOR.  The swatch
	# albedo is the #385 graded sheet and is multiplied per vertex.  The wall u
	# run repeats every 7.2 m so the source stays isotropic; Godot repeats it
	# because texture_repeat is on.
	material.vertex_color_use_as_albedo = true
	material.vertex_color_is_srgb = false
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
		print("Displaced slot canyon reset to safe spawn")
