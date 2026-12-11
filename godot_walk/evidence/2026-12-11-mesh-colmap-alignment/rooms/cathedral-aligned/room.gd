extends Node3D

# #398 aligned Cathedral candidate: a slot loft built from the Cathedral
# Gorge 1080p clip's own VGGT stations.  The scene is deliberately lean; the
# same script serves the swatch baseline and the fused arm, selected by the
# CATHEDRAL_SPEC and CATHEDRAL_TEXTURE_ROOT environment variables so no
# third-party derivative texture is ever committed inside this directory.
#
# Geometry is one continuous mesh, also used as the collider.  No catalog
# entry, no layout_eligible flag and no frozen file are touched.

const PLAYER_SCENE := preload("res://scenes/player.tscn")
const PSX_PRESET := preload("res://scripts/library_psx_preset.gd")
const PSX_EFFECT := preload("res://scripts/psx/psx_post_effect.gd")
const LOFT_MESH := preload("res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/loft_mesh.gd")
const DEFAULT_SPEC := "res://evidence/2026-12-11-mesh-colmap-alignment/rooms/cathedral-aligned/geometry_spec_aligned.json"
const DEFAULT_TEXTURE_ROOT := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-loft-v3-unique/textures/"
const EYE_HEIGHT_M := 1.10

var player: CharacterBody3D
var materials: Dictionary = {}
var spec: Dictionary = {}
var texture_root := DEFAULT_TEXTURE_ROOT
var spawn_heading := 0.0
var spawn_position := Vector3.ZERO


func _ready() -> void:
	var spec_path := OS.get_environment("CATHEDRAL_SPEC")
	if spec_path.is_empty():
		spec_path = DEFAULT_SPEC
	var override_root := OS.get_environment("CATHEDRAL_TEXTURE_ROOT")
	if not override_root.is_empty():
		texture_root = override_root
	spec = _load_json(spec_path)
	if spec.is_empty():
		return
	if not _build_environment() or not _build_materials():
		return
	_create_scene_groups()
	_build_loft()
	_build_safety_net()
	_spawn_player()
	_apply_psx_profile()
	set_meta("room_id", "slot-canyon-cathedral-loft-v1-aligned-115")
	set_meta("candidate_status", "experimental_pending_review")
	set_meta("registration_accepted", false)
	set_meta("scale_calibrated", false)
	set_meta("operator_approved", false)
	set_meta("uv_layout", String(spec["loft"]["uv"]["uv_layout"]))
	set_meta("geometry_spec_path", spec_path)
	set_meta("texture_root", texture_root)
	set_meta("eye_height_m", EYE_HEIGHT_M)


func _load_json(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		# An absolute runtime path is not always visible through FileAccess.
		var image_path := ProjectSettings.globalize_path(path)
		file = FileAccess.open(image_path, FileAccess.READ)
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


func _build_environment() -> bool:
	var environment := Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color(0.56, 0.61, 0.72)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.58, 0.42, 0.33)
	environment.ambient_light_energy = 0.85
	var world := WorldEnvironment.new()
	world.name = "WorldEnvironment"
	world.environment = environment
	add_child(world)
	var key_light := DirectionalLight3D.new()
	key_light.name = "SlotSunlight"
	key_light.light_color = Color(1.0, 0.76, 0.48)
	key_light.rotation = Vector3(deg_to_rad(-72.0), deg_to_rad(24.0), 0.0)
	key_light.light_energy = 1.15
	add_child(key_light)
	return true


func _build_materials() -> bool:
	var wall_sheet := _load_texture(texture_root + "wall_section_sheet.png")
	var floor_sheet := _load_texture(texture_root + "floor_sheet.png")
	if wall_sheet == null or floor_sheet == null:
		return false
	materials.floor = _texture_material(floor_sheet)
	materials.lower = _texture_material(wall_sheet)
	materials.upper = materials.lower
	materials.cap = materials.lower
	return true


func _build_loft() -> void:
	var result := LOFT_MESH.build(spec["stations"], spec["loft"], materials, {})
	var mesh: ArrayMesh = result["mesh"]
	var metrics: Dictionary = result["metrics"]
	var visual := MeshInstance3D.new()
	visual.name = "LoftMesh"
	visual.mesh = mesh
	get_node("AuthoredVisuals").add_child(visual)
	var body := StaticBody3D.new()
	body.name = "LoftCollision"
	get_node("AuthoredBoundaries").add_child(body)
	var collision := CollisionShape3D.new()
	collision.name = "Collision"
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(result["faces"])
	collision.shape = shape
	body.add_child(collision)
	set_meta("mesh_triangle_count", int(metrics["triangle_count"]))
	set_meta("mesh_max_dihedral_degrees", float(metrics["max_dihedral_degrees"]))
	set_meta("mesh_max_cross_section_dihedral_degrees", float(metrics["max_dihedral_cross_section_degrees"]))
	set_meta("loft_ring_count", int(spec["loft"]["ring_count"]))
	set_meta("loft_ring_vertices", 25)
	set_meta("uv_wall_section_height_m", float(spec["loft"]["uv"]["wall_section_height_m"]))
	set_meta("uv_floor_cross_section_m", float(spec["loft"]["uv"]["floor_cross_section_m"]))
	set_meta("mesh_vertex_hash_sha256", String(metrics["vertex_hash_sha256"]))
	if metrics.has("uv_left_span_m"):
		set_meta("uv_left_span_m", float(metrics["uv_left_span_m"]))
		set_meta("uv_right_span_m", float(metrics["uv_right_span_m"]))
		set_meta("uv_floor_span_m", float(metrics["uv_floor_span_m"]))
		set_meta("uv_left_section_span_m", float(metrics["uv_left_section_span_m"]))
		set_meta("uv_right_section_span_m", float(metrics["uv_right_section_span_m"]))


func _build_safety_net() -> void:
	var station: Dictionary = (spec["stations"] as Array)[0]
	var position := Vector3(float(station["position"][0]), -3.1, float(station["position"][1]))
	var body := StaticBody3D.new()
	body.name = "SafetyNet"
	body.position = position
	get_node("SafetyNet").add_child(body)
	var collision := CollisionShape3D.new()
	collision.name = "Collision"
	var shape := BoxShape3D.new()
	shape.size = Vector3(14.0, 0.12, 24.0)
	collision.shape = shape
	body.add_child(collision)


func _spawn_player() -> void:
	var station: Dictionary = (spec["stations"] as Array)[0]
	spawn_heading = float(station["heading_radians"])
	spawn_position = Vector3(float(station["position"][0]), 0.6, float(station["position"][1]))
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
	$WorldEnvironment.compositor = compositor
	PSX_PRESET.new().configure(self)
	set_meta("psx_profile_id", "library-psx-ursc-1.5-native-compositor")


func _texture_material(texture: Texture2D) -> StandardMaterial3D:
	var material := StandardMaterial3D.new()
	material.albedo_texture = texture
	material.uv1_scale = Vector3.ONE
	material.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	material.texture_repeat = true
	material.roughness = 1.0
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.vertex_color_use_as_albedo = false
	return material


func _load_texture(resource_path: String) -> Texture2D:
	var absolute := ProjectSettings.globalize_path(resource_path)
	var image := Image.load_from_file(absolute)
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
