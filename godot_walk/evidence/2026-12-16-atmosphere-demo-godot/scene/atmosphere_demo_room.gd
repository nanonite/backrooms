extends Node3D

## #419 Godot PSX atmosphere demo scene (step 2 after #418 Luanti prototype).
##
## Generated lit rooms rebuilding the same deterministic funnel section
## (same rooms, lamps, flicker seeds, views, original ambient bed and hum cue),
## rendered with the opt-in lit PSX shader + PsxPostEffect compositor, the
## #417 aesthetic profile overlay/fog, Godot audio buses and a camera
## flashlight.  Lives under the evidence directory, never in the library.

const PLAYER_SCENE := preload("res://scenes/player.tscn")
const PSX_EFFECT := preload("res://scripts/psx/psx_post_effect.gd")
const OVERLAY := preload("res://evidence/2026-12-16-atmosphere-demo-godot/scene/aesthetic_filter_overlay.gd")
const PSX_SHADER := preload("res://evidence/2026-12-16-atmosphere-demo-godot/scene/psx_lit_spatial.gdshader")
const PROFILE_PATH := "res://evidence/2026-12-16-aesthetic-capture/profile/aesthetic_profile_v0.1.0.json"
const CEILING_Y := 3.0
const SPAWN_ORIGIN_Y := 0.62
const FLICKER_STEP_SECONDS := 0.125
const FLICKER_STEPS := 32
const FLASH_UPDATE_SECONDS := 0.1
const FLASH_FORWARD_OFFSET_M := 1.8

var plan: Dictionary = {}
var tuning: Dictionary = {}
var profile: Dictionary = {}
var textures: Dictionary = {}
var base_dir := ""
var materials: Dictionary = {}
var lamp_records: Array[Dictionary] = []
var flicker_lookup: Dictionary = {}
var player: CharacterBody3D
var camera: Camera3D
var flashlight: SpotLight3D
var world_environment: WorldEnvironment
var psx_effect
var overlay
var ambient_player: AudioStreamPlayer
var cue_player: AudioStreamPlayer3D
var bed_stream
var cue_stream
var audio_info: Dictionary = {}
var errors: Array[String] = []

var elapsed := 0.0
var flicker_time := 0.0
var last_flicker_step := -1
var flicker_events := 0
var flicker_swaps := 0
var flicker_by_lamp: Dictionary = {}
var flash_timer := 0.0
var flash_enabled := true
var flash_placements := 0
var flash_current: Dictionary = {}
var flash_last_cell := ""
var cue_timer := 0.0
var cue_first_played := false
var cue_plays := 0
var cue_events: Array[Dictionary] = []


func _ready() -> void:
	base_dir = str(get_script().resource_path).get_base_dir()
	_load_data()
	_set_scene_metadata()
	_build_environment()
	_build_materials()
	_build_geometry()
	_build_lamps()
	_build_player()
	_build_audio()
	_build_overlay()
	flash_enabled = bool(tuning.get("flashlight_enabled_default", true))
	if flashlight != null:
		flashlight.light_energy = float(tuning["flashlight_energy"]) if flash_enabled else 0.0
		flashlight.visible = flash_enabled
	set_process(true)


func _load_data() -> void:
	plan = _parse_json(FileAccess.get_file_as_string(base_dir.path_join("scene_plan.json")), "scene_plan.json")
	tuning = plan.get("tuning", {})
	textures = _parse_json(FileAccess.get_file_as_string(base_dir.path_join("textures.json")), "textures.json")
	profile = _parse_json(FileAccess.get_file_as_string(PROFILE_PATH), "profile")


func _parse_json(text: String, label: String) -> Dictionary:
	var parsed: Variant = JSON.parse_string(text)
	if not parsed is Dictionary:
		errors.append("cannot parse %s" % label)
		push_error("cannot parse %s" % label)
		return {}
	return parsed


func _set_scene_metadata() -> void:
	name = "AtmosphereDemoGodot"
	set_meta("room_id", "atmosphere_demo_godot_s1_threshold")
	set_meta("issue", 419)
	set_meta("rebuilds_issue", 418)
	set_meta("plan_sha256", plan.get("plan_sha256", ""))
	set_meta("profile_id", plan.get("profile_id", ""))
	set_meta("operator_approved", false)
	set_meta("catalog_entry", false)


func _build_environment() -> void:
	var fog_color := Color.html(str(plan["fog"]["color_hex"]))
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = fog_color
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color.html(str(tuning.get("ambient_color_hex", "#716d69")))
	env.ambient_light_energy = float(tuning.get("ambient_energy", 0.1))
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	env.tonemap_exposure = 1.0
	if bool(tuning.get("fog_enabled", true)):
		env.fog_enabled = true
		env.fog_light_color = fog_color
		env.fog_light_energy = float(tuning.get("fog_light_energy", 1.0))
		env.fog_density = float(plan["fog"]["density"]) * float(tuning.get("fog_density_scale", 1.0))
		env.fog_sky_affect = 0.0
		env.fog_aerial_perspective = 0.0
	if bool(tuning.get("glow_enabled", true)):
		env.glow_enabled = true
		env.glow_intensity = float(tuning.get("glow_intensity", 0.5))
		env.glow_bloom = float(tuning.get("glow_bloom", 0.0))
		env.glow_hdr_threshold = float(tuning.get("glow_hdr_threshold", 1.0))
		env.glow_hdr_scale = float(tuning.get("glow_hdr_scale", 2.0))
		env.glow_strength = 1.0
	world_environment = WorldEnvironment.new()
	world_environment.name = "WorldEnvironment"
	world_environment.environment = env
	add_child(world_environment)
	var compositor := Compositor.new()
	psx_effect = PSX_EFFECT.new()
	psx_effect.pixel_size = int(tuning.get("psx_pixel_size", 3))
	psx_effect.color_levels = int(tuning.get("psx_color_levels", 24))
	psx_effect.dither_strength = float(tuning.get("psx_dither_strength", 1.0))
	compositor.compositor_effects = [psx_effect]
	world_environment.compositor = compositor


func _build_materials() -> void:
	var snap: Array = tuning.get("snap_resolution", [320, 240])
	var snap_vec := Vector2(float(snap[0]), float(snap[1]))
	for mat_name: String in plan["materials"]:
		var record: Dictionary = plan["materials"][mat_name]
		var texture_record: Dictionary = textures[mat_name]
		var image := Image.create(
			int(texture_record["width"]), int(texture_record["height"]), false, Image.FORMAT_RGB8
		)
		var pixels: Array = texture_record["pixels"]
		var width := int(texture_record["width"])
		for index in pixels.size():
			var pixel: Array = pixels[index]
			image.set_pixel(
				index % width,
				int(index / width),
				Color(float(pixel[0]) / 255.0, float(pixel[1]) / 255.0, float(pixel[2]) / 255.0, 1.0)
			)
		var texture := ImageTexture.create_from_image(image)
		var material := ShaderMaterial.new()
		material.shader = PSX_SHADER
		material.set_shader_parameter("albedo_color", Color(1.0, 1.0, 1.0, 1.0))
		material.set_shader_parameter("albedo_texture", texture)
		material.set_shader_parameter("use_texture", true)
		material.set_shader_parameter("uv_scale", Vector2(1.0, 1.0))
		material.set_shader_parameter("vertex_snap", bool(tuning.get("vertex_snap", true)))
		material.set_shader_parameter("snap_resolution", snap_vec)
		material.set_shader_parameter("affine_mapping", bool(tuning.get("affine_mapping", true)))
		var is_lamp := str(record.get("class", "surface")) == "lamp"
		material.set_shader_parameter("emissive", is_lamp)
		if is_lamp:
			var level := int(record.get("light_source", 0))
			var emission_energy := _level_tuning("emission_energy_by_level", level) * float(
				tuning.get("emission_energy_scale", 1.0)
			)
			material.set_shader_parameter("emission_color", Color(1.0, 1.0, 1.0, 1.0))
			material.set_shader_parameter("emission_energy", emission_energy)
		materials[mat_name] = material


func _level_tuning(table_name: String, level: int) -> float:
	var table: Dictionary = tuning.get(table_name, {})
	return float(table.get(str(level), 0.0))


func _lamp_energy(level: int, role: String = "") -> float:
	var base := _level_tuning("light_energy_by_level", level) * float(
		tuning.get("light_energy_scale", 1.0)
	)
	var role_scales: Dictionary = tuning.get("role_energy_scale", {})
	return base * float(role_scales.get(role, 1.0))


func _lamp_range(level: int) -> float:
	return _level_tuning("light_range_by_level", level) * float(tuning.get("light_range_scale", 1.0))


func _build_geometry() -> void:
	var root_geometry := Node3D.new()
	root_geometry.name = "Geometry"
	add_child(root_geometry)
	var groups: Dictionary = {}
	var collision_faces := PackedVector3Array()
	var lamp_cells: Dictionary = {}
	for lamp: Dictionary in plan["lights"]:
		var lx := int(lamp["position"][0])
		var lz := int(lamp["position"][2])
		lamp_cells["%d,%d" % [lx, lz]] = true
	var ceiling_y := CEILING_Y
	for cell: Array in plan["cells"]:
		var x := int(cell[0])
		var z := int(cell[1])
		var room_id := str(cell[2])
		var layer := int(plan["room_layers"][room_id])
		var floor_mat := str(cell[3])
		var ceiling_mat := str(cell[4])
		_add_quad(
			groups, collision_faces, layer, floor_mat,
			Vector3(x, 0.0, z), Vector3(x, 0.0, z + 1.0), Vector3(x + 1.0, 0.0, z + 1.0),
			Vector3(x + 1.0, 0.0, z), Vector3.UP,
			Vector2(x, z), Vector2(x, z + 1.0), Vector2(x + 1.0, z + 1.0), Vector2(x + 1.0, z)
		)
		if not lamp_cells.has("%d,%d" % [x, z]):
			_add_quad(
				groups, collision_faces, layer, ceiling_mat,
				Vector3(x, ceiling_y, z), Vector3(x + 1.0, ceiling_y, z),
				Vector3(x + 1.0, ceiling_y, z + 1.0), Vector3(x, ceiling_y, z + 1.0),
				Vector3.DOWN,
				Vector2(x, z), Vector2(x + 1.0, z), Vector2(x + 1.0, z + 1.0), Vector2(x, z + 1.0)
			)
	for face: Array in plan["wall_faces"]:
		var x := int(face[0])
		var z := int(face[1])
		var side := int(face[2])
		var room_id := str(face[3])
		var wall_mat := str(face[4])
		var layer := int(plan["room_layers"][room_id])
		_add_wall_face(groups, collision_faces, layer, wall_mat, x, z, side)
	for key: String in groups:
		var group: Dictionary = groups[key]
		var mesh := ArrayMesh.new()
		var arrays := []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = group["verts"]
		arrays[Mesh.ARRAY_NORMAL] = group["normals"]
		arrays[Mesh.ARRAY_TEX_UV] = group["uvs"]
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
		var instance := MeshInstance3D.new()
		instance.name = "Mesh_%s" % key.replace(":", "_").replace("-", "_")
		instance.mesh = mesh
		instance.material_override = materials[str(group["material"])]
		instance.layers = 1 << int(group["layer"])
		root_geometry.add_child(instance)
	var body := StaticBody3D.new()
	body.name = "Collision"
	add_child(body)
	var collision := CollisionShape3D.new()
	collision.name = "CollisionShape"
	var concave := ConcavePolygonShape3D.new()
	concave.set_faces(collision_faces)
	concave.backface_collision = true
	collision.shape = concave
	body.add_child(collision)


func _acquire_group(groups: Dictionary, layer: int, material: String) -> Dictionary:
	var key := "%d:%s" % [layer, material]
	if not groups.has(key):
		groups[key] = {
			"layer": layer,
			"material": material,
			"verts": PackedVector3Array(),
			"normals": PackedVector3Array(),
			"uvs": PackedVector2Array(),
		}
	return groups[key]


func _add_quad(
	groups: Dictionary, collision_faces: PackedVector3Array, layer: int, material: String,
	p0: Vector3, p1: Vector3, p2: Vector3, p3: Vector3, normal: Vector3,
	uv0: Vector2, uv1: Vector2, uv2: Vector2, uv3: Vector2
) -> void:
	var group := _acquire_group(groups, layer, material)
	var verts: PackedVector3Array = group["verts"]
	var normals: PackedVector3Array = group["normals"]
	var uvs: PackedVector2Array = group["uvs"]
	for vertex_index in [0, 2, 1, 0, 3, 2]:
		var p: Vector3 = [p0, p1, p2, p3][vertex_index]
		var uv: Vector2 = [uv0, uv1, uv2, uv3][vertex_index]
		verts.append(p)
		normals.append(normal)
		uvs.append(uv)
	group["verts"] = verts
	group["normals"] = normals
	group["uvs"] = uvs
	for p: Vector3 in [p0, p2, p1, p0, p3, p2]:
		collision_faces.append(p)


func _add_wall_face(
	groups: Dictionary, collision_faces: PackedVector3Array, layer: int, material: String,
	x: int, z: int, side: int
) -> void:
	var fx := float(x)
	var fz := float(z)
	match side:
		0:
			_add_quad(
				groups, collision_faces, layer, material,
				Vector3(fx, 0.0, fz), Vector3(fx + 1.0, 0.0, fz),
				Vector3(fx + 1.0, CEILING_Y, fz), Vector3(fx, CEILING_Y, fz),
				Vector3(0.0, 0.0, 1.0),
				Vector2(fx, 0.0), Vector2(fx + 1.0, 0.0), Vector2(fx + 1.0, CEILING_Y), Vector2(fx, CEILING_Y)
			)
		1:
			_add_quad(
				groups, collision_faces, layer, material,
				Vector3(fx + 1.0, 0.0, fz), Vector3(fx + 1.0, 0.0, fz + 1.0),
				Vector3(fx + 1.0, CEILING_Y, fz + 1.0), Vector3(fx + 1.0, CEILING_Y, fz),
				Vector3(-1.0, 0.0, 0.0),
				Vector2(fz, 0.0), Vector2(fz + 1.0, 0.0), Vector2(fz + 1.0, CEILING_Y), Vector2(fz, CEILING_Y)
			)
		2:
			_add_quad(
				groups, collision_faces, layer, material,
				Vector3(fx + 1.0, 0.0, fz + 1.0), Vector3(fx, 0.0, fz + 1.0),
				Vector3(fx, CEILING_Y, fz + 1.0), Vector3(fx + 1.0, CEILING_Y, fz + 1.0),
				Vector3(0.0, 0.0, -1.0),
				Vector2(fx + 1.0, 0.0), Vector2(fx, 0.0), Vector2(fx, CEILING_Y), Vector2(fx + 1.0, CEILING_Y)
			)
		3:
			_add_quad(
				groups, collision_faces, layer, material,
				Vector3(fx, 0.0, fz + 1.0), Vector3(fx, 0.0, fz),
				Vector3(fx, CEILING_Y, fz), Vector3(fx, CEILING_Y, fz + 1.0),
				Vector3(1.0, 0.0, 0.0),
				Vector2(fz + 1.0, 0.0), Vector2(fz, 0.0), Vector2(fz, CEILING_Y), Vector2(fz + 1.0, CEILING_Y)
			)


func _build_lamps() -> void:
	var lights_root := Node3D.new()
	lights_root.name = "Lights"
	add_child(lights_root)
	var fixtures_root := Node3D.new()
	fixtures_root.name = "Fixtures"
	add_child(fixtures_root)
	var color_blend := float(tuning.get("light_color_blend", 0.0))
	for lamp: Dictionary in plan["lights"]:
		var x := float(lamp["position"][0])
		var z := float(lamp["position"][2])
		var layer := int(lamp["layer"])
		var material_name := str(lamp["material"])
		var mesh_instance := MeshInstance3D.new()
		mesh_instance.name = "Lamp_%s" % str(lamp["id"])
		var box := BoxMesh.new()
		box.size = Vector3(0.98, 0.02, 0.98)
		mesh_instance.mesh = box
		mesh_instance.position = Vector3(x + 0.5, CEILING_Y - 0.011, z + 0.5)
		mesh_instance.material_override = materials[material_name]
		mesh_instance.layers = 1 << layer
		fixtures_root.add_child(mesh_instance)
		var light := OmniLight3D.new()
		light.name = "OmniLamp_%s" % str(lamp["id"])
		light.position = Vector3(x + 0.5, CEILING_Y - 0.16, z + 0.5)
		var color := Color.html(str(lamp["color_hex"]))
		light.light_color = color.lerp(Color(1.0, 1.0, 1.0, 1.0), color_blend)
		var level := int(lamp["light_source"])
		light.light_energy = _lamp_energy(level, str(lamp["role"]))
		light.omni_range = _lamp_range(level)
		light.omni_attenuation = float(tuning.get("omni_attenuation", 1.5))
		light.light_specular = 0.0
		light.shadow_enabled = false
		light.light_cull_mask = int(lamp.get("cull_mask", 1 << layer))
		lights_root.add_child(light)
		var record := {
			"id": str(lamp["id"]),
			"position": lamp["position"],
			"layer": layer,
			"material": material_name,
			"role": str(lamp["role"]),
			"tier": str(lamp["tier"]),
			"light_source": level,
			"color_hex": str(lamp["color_hex"]),
			"color_temp_k": int(lamp["color_temp_k"]),
			"flicker": bool(lamp["flicker"]),
			"seed_id": lamp.get("flicker_seed_id"),
			"pattern": lamp.get("flicker_pattern", []),
			"dim_material": lamp.get("flicker_dim_material", "lamp_warm_dim"),
			"mesh": mesh_instance,
			"light": light,
			"current": material_name,
			"dim_count": 0,
			"lit_count": 0,
		}
		lamp_records.append(record)
		flicker_lookup[str(lamp["id"])] = record
		if bool(lamp["flicker"]):
			flicker_by_lamp[str(lamp["id"])] = {
				"dim_swaps": 0,
				"lit_swaps": 0,
				"current": material_name,
			}


func _build_player() -> void:
	player = PLAYER_SCENE.instantiate() as CharacterBody3D
	player.name = "Player"
	add_child(player)
	var spawn: Dictionary = plan["spawn"]
	var origin: Array = spawn["player_origin_godot"]
	player.global_position = Vector3(float(origin[0]), SPAWN_ORIGIN_Y, float(origin[2]))
	player.rotation.y = float(spawn.get("yaw_godot", -PI / 2.0))
	player.velocity = Vector3.ZERO
	var head := player.get_node("Head") as Node3D
	camera = player.get_node("Head/Camera3D") as Camera3D
	camera.fov = float(tuning.get("fov", 75.0))
	camera.current = true
	var eye: Array = spawn["eye_godot"]
	var target: Array = spawn["target_godot"]
	var eye_vec := Vector3(float(eye[0]), float(eye[1]), float(eye[2]))
	var target_vec := Vector3(float(target[0]), float(target[1]), float(target[2]))
	var to_target := target_vec - eye_vec
	var horizontal := Vector2(to_target.x, to_target.z).length()
	var pitch := atan2(to_target.y, max(horizontal, 0.0001))
	head.rotation.x = pitch
	camera.rotation = Vector3.ZERO
	flashlight = SpotLight3D.new()
	flashlight.name = "Flashlight"
	flashlight.position = Vector3(0.0, -0.04, 0.0)
	flashlight.light_color = Color.html("#fff1d6")
	flashlight.light_energy = float(tuning.get("flashlight_energy", 6.0))
	flashlight.spot_range = float(tuning.get("flashlight_range", 18.0))
	flashlight.spot_angle = float(tuning.get("flashlight_angle_deg", 30.0))
	flashlight.spot_attenuation = float(tuning.get("flashlight_attenuation", 1.2))
	flashlight.spot_angle_attenuation = 1.0
	flashlight.light_specular = 0.0
	flashlight.shadow_enabled = bool(tuning.get("flashlight_shadows", true))
	flashlight.light_cull_mask = 0xFFFFF
	camera.add_child(flashlight)


func _ensure_bus(bus_name: String) -> int:
	var index := AudioServer.get_bus_index(bus_name)
	if index != -1:
		return index
	AudioServer.add_bus()
	index = AudioServer.bus_count - 1
	AudioServer.set_bus_name(index, bus_name)
	AudioServer.set_bus_send(index, "Master")
	return index


func _load_ogg(relative_path: String):
	var res_path := base_dir.path_join(relative_path)
	var absolute := ProjectSettings.globalize_path(res_path)
	var stream: AudioStream = AudioStreamOggVorbis.load_from_file(absolute)
	if stream == null:
		errors.append("cannot load audio stream %s" % res_path)
		push_error("cannot load audio stream %s" % res_path)
	return stream


func _build_audio() -> void:
	var ambient_bus := _ensure_bus("Ambient")
	var cue_bus := _ensure_bus("Cue")
	AudioServer.set_bus_send(ambient_bus, "Master")
	AudioServer.set_bus_send(cue_bus, "Master")
	if AudioServer.get_bus_effect_count(cue_bus) == 0:
		var reverb := AudioEffectReverb.new()
		reverb.room_size = float(tuning.get("reverb_room_size", 0.48))
		reverb.damping = float(tuning.get("reverb_damping", 0.6))
		reverb.wet = float(tuning.get("reverb_wet", 0.32))
		reverb.dry = 1.0
		reverb.predelay_msec = float(tuning.get("reverb_predelay_msec", 18.0))
		AudioServer.add_bus_effect(cue_bus, reverb)
	var audio_root := Node3D.new()
	audio_root.name = "Audio"
	add_child(audio_root)
	var sound: Dictionary = plan["sound"]
	var bed_spec: Dictionary = sound["ambient_bed"]
	bed_stream = _load_ogg(str(bed_spec["file"]))
	ambient_player = AudioStreamPlayer.new()
	ambient_player.name = "AmbientBed"
	ambient_player.bus = "Ambient"
	ambient_player.volume_db = float(tuning.get("sound_bed_gain_db", 0.0))
	if bed_stream != null:
		if bed_stream is AudioStreamOggVorbis:
			bed_stream.loop = true
		ambient_player.stream = bed_stream
	audio_root.add_child(ambient_player)
	if bed_stream != null:
		ambient_player.play()
	var cue_spec: Dictionary = sound["cues"][0]
	cue_stream = _load_ogg(str(cue_spec["file"]))
	cue_player = AudioStreamPlayer3D.new()
	cue_player.name = "HumCue"
	cue_player.bus = "Cue"
	cue_player.volume_db = float(tuning.get("cue_gain_db", -8.0))
	cue_player.max_distance = float(tuning.get("cue_max_distance_m", 48.0))
	cue_player.unit_size = float(tuning.get("cue_unit_size", 4.0))
	var cue_pos: Array = cue_spec.get("godot_position", [11.0, 1.0, 0.0])
	cue_player.position = Vector3(float(cue_pos[0]), float(cue_pos[1]), float(cue_pos[2]))
	if cue_stream != null:
		if cue_stream is AudioStreamOggVorbis:
			cue_stream.loop = false
		cue_player.stream = cue_stream
	audio_root.add_child(cue_player)
	var buses := []
	for index in AudioServer.bus_count:
		var effects := []
		for effect_index in AudioServer.get_bus_effect_count(index):
			var effect := AudioServer.get_bus_effect(index, effect_index)
			effects.append(effect.get_class())
		buses.append({
			"index": index,
			"name": AudioServer.get_bus_name(index),
			"send": AudioServer.get_bus_send(index),
			"effects": effects,
		})
	audio_info = {
		"buses": buses,
		"ambient_bus": "Ambient",
		"cue_bus": "Cue",
		"ambient_bus_effects": AudioServer.get_bus_effect_count(ambient_bus),
		"cue_bus_effects": AudioServer.get_bus_effect_count(cue_bus),
		"cue_reverb": {
			"room_size": float(tuning.get("reverb_room_size", 0.48)),
			"damping": float(tuning.get("reverb_damping", 0.6)),
			"wet": float(tuning.get("reverb_wet", 0.32)),
			"dry": 1.0,
			"predelay_msec": float(tuning.get("reverb_predelay_msec", 18.0)),
		},
		"bed": {
			"file": str(bed_spec["file"]),
			"bus": "Ambient",
			"stream_loaded": bed_stream != null,
			"length_seconds": bed_stream.get_length() if bed_stream != null else 0.0,
			"volume_db": ambient_player.volume_db,
			"playing": ambient_player.playing,
			"loop": true,
			"sha256": str(bed_spec.get("sha256", "")),
		},
		"cue": {
			"file": str(cue_spec["file"]),
			"bus": "Cue",
			"stream_loaded": cue_stream != null,
			"length_seconds": cue_stream.get_length() if cue_stream != null else 0.0,
			"volume_db": cue_player.volume_db,
			"max_distance": cue_player.max_distance,
			"unit_size": cue_player.unit_size,
			"position": [cue_player.position.x, cue_player.position.y, cue_player.position.z],
			"interval_seconds": float(tuning.get("cue_interval_seconds", 14.0)),
			"initial_delay_seconds": float(tuning.get("cue_initial_delay_seconds", 1.5)),
			"sha256": str(cue_spec.get("sha256", "")),
		},
		"mix_rate": AudioServer.get_mix_rate(),
	}


func _build_overlay() -> void:
	overlay = OVERLAY.new()
	overlay.name = "AestheticFilterOverlay"
	add_child(overlay)
	if not overlay.configure(PROFILE_PATH, tuning):
		errors.append("overlay configure failed")


func _process(delta: float) -> void:
	elapsed += delta
	_update_flicker(delta)
	_update_flashlight(delta)
	_update_cues(delta)


func _update_flicker(delta: float) -> void:
	if lamp_records.is_empty():
		return
	flicker_time += delta
	var step := int(floor(flicker_time / FLICKER_STEP_SECONDS)) % FLICKER_STEPS
	if step == last_flicker_step:
		return
	last_flicker_step = step
	flicker_events += 1
	for record: Dictionary in lamp_records:
		if not bool(record["flicker"]):
			continue
		var pattern: Array = record["pattern"]
		var want_dim := int(pattern[step]) == 1
		var want_material := str(record["dim_material"]) if want_dim else str(record["material"])
		if str(record["current"]) == want_material:
			continue
		record["current"] = want_material
		var mesh_instance := record["mesh"] as MeshInstance3D
		mesh_instance.material_override = materials[want_material]
		var level := int(plan["materials"][want_material]["light_source"])
		var light := record["light"] as OmniLight3D
		light.light_energy = _lamp_energy(level, str(record["role"]))
		flicker_swaps += 1
		if want_dim:
			record["dim_count"] = int(record["dim_count"]) + 1
		else:
			record["lit_count"] = int(record["lit_count"]) + 1
		var lamp_id := str(record["id"])
		flicker_by_lamp[lamp_id] = {
			"dim_swaps": int(record["dim_count"]),
			"lit_swaps": int(record["lit_count"]),
			"current": want_material,
		}


func _update_flashlight(delta: float) -> void:
	flash_timer += delta
	if flash_timer < FLASH_UPDATE_SECONDS:
		return
	flash_timer = 0.0
	if not flash_enabled or camera == null:
		return
	var forward := -camera.global_transform.basis.z
	var ahead := camera.global_position + forward * FLASH_FORWARD_OFFSET_M
	var cell_key := "%d,%d,%d" % [roundi(ahead.x), roundi(ahead.y), roundi(ahead.z)]
	if cell_key == flash_last_cell:
		return
	flash_last_cell = cell_key
	flash_placements += 1
	flash_current = {
		"x": roundi(ahead.x),
		"y": roundi(ahead.y) + 1,
		"z": roundi(ahead.z),
		"godot_y": roundi(ahead.y),
	}


func _update_cues(delta: float) -> void:
	if cue_stream == null or cue_player == null:
		return
	var initial_delay := float(tuning.get("cue_initial_delay_seconds", 1.5))
	var interval := float(tuning.get("cue_interval_seconds", 14.0))
	if not cue_first_played:
		if elapsed >= initial_delay:
			_play_cue()
			cue_first_played = true
			cue_timer = 0.0
		return
	cue_timer += delta
	if cue_timer >= interval:
		cue_timer = 0.0
		_play_cue()


func _play_cue() -> void:
	cue_player.play()
	cue_plays += 1
	if cue_events.size() < 24:
		cue_events.append({
			"cue_id": "s1_to_merge_hum",
			"t": roundf(elapsed * 1000.0) / 1000.0,
			"pos": [cue_player.position.x, cue_player.position.y, cue_player.position.z],
			"ok": cue_stream != null,
			"playing": cue_player.playing,
			"bus": "Cue",
			"volume_db": cue_player.volume_db,
		})


func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey):
		return
	var key := event as InputEventKey
	if not key.pressed or key.echo:
		return
	if key.keycode == KEY_F or key.physical_keycode == KEY_F:
		toggle_flashlight()
	elif key.keycode == KEY_R or key.physical_keycode == KEY_R:
		reset_player()


func toggle_flashlight() -> void:
	flash_enabled = not flash_enabled
	if flashlight != null:
		flashlight.visible = flash_enabled
		flashlight.light_energy = float(tuning.get("flashlight_energy", 6.0)) if flash_enabled else 0.0


func reset_player() -> void:
	if player == null:
		return
	var spawn: Dictionary = plan["spawn"]
	var origin: Array = spawn["player_origin_godot"]
	player.global_position = Vector3(float(origin[0]), SPAWN_ORIGIN_Y, float(origin[2]))
	player.velocity = Vector3.ZERO
	player.rotation.y = float(spawn.get("yaw_godot", -PI / 2.0))
	var head := player.get_node("Head") as Node3D
	head.rotation.x = 0.0


func get_runtime_metrics() -> Dictionary:
	return {
		"engine": "godot",
		"godot_version": str(Engine.get_version_info().get("string", "")),
		"renderer": {
			"adapter": RenderingServer.get_video_adapter_name(),
			"vendor": RenderingServer.get_video_adapter_vendor(),
			"driver": RenderingServer.get_current_rendering_driver_name(),
			"method": RenderingServer.get_current_rendering_method(),
		},
		"audio": {
			"buses": audio_info.get("buses", []),
			"ambient_bus": audio_info.get("ambient_bus", ""),
			"cue_bus": audio_info.get("cue_bus", ""),
			"ambient_bus_effects": audio_info.get("ambient_bus_effects", 0),
			"cue_bus_effects": audio_info.get("cue_bus_effects", 0),
			"cue_reverb": audio_info.get("cue_reverb", {}),
			"bed": audio_info.get("bed", {}),
			"cue": audio_info.get("cue", {}),
			"mix_rate": audio_info.get("mix_rate", 0.0),
			"cue_plays": cue_plays,
			"cue_events": cue_events,
		},
		"flicker": {
			"lamps": flicker_by_lamp.size(),
			"swaps": flicker_swaps,
			"steps": FLICKER_STEPS,
			"step_seconds": FLICKER_STEP_SECONDS,
			"events": flicker_events,
			"last_step": last_flicker_step,
			"by_lamp": flicker_by_lamp,
		},
		"flashlight": {
			"enabled_default": bool(tuning.get("flashlight_enabled_default", true)),
			"states": {"player": flash_enabled},
			"placements": flash_placements,
			"current": flash_current,
			"light_energy": float(tuning.get("flashlight_energy", 6.0)),
			"range": float(tuning.get("flashlight_range", 18.0)),
			"angle_deg": float(tuning.get("flashlight_angle_deg", 30.0)),
			"shadows": bool(tuning.get("flashlight_shadows", true)),
			"implementation": "SpotLight3D on the player camera",
		},
		"plan": {
			"scene_id": plan.get("scene_id"),
			"plan_sha256": plan.get("plan_sha256"),
			"profile_id": plan.get("profile_id"),
			"profile_version": plan.get("profile_version"),
			"profile_sha256": plan.get("profile_sha256"),
			"rooms": (plan.get("rooms", []) as Array).size(),
			"cells": (plan.get("cells", []) as Array).size(),
			"wall_faces": (plan.get("wall_faces", []) as Array).size(),
			"lamps": lamp_records.size(),
			"views": (plan.get("views", []) as Array).size(),
		},
		"overlay": {
			"loaded": overlay.loaded if overlay != null else false,
			"profile_id": overlay.profile_id if overlay != null else "",
			"profile_version": overlay.profile_version if overlay != null else "",
			"applied": overlay.applied if overlay != null else {},
		},
		"environment": {
			"fog_enabled": world_environment.environment.fog_enabled if world_environment != null else false,
			"fog_color": plan.get("fog", {}).get("color_hex"),
			"fog_density": world_environment.environment.fog_density if world_environment != null else 0.0,
			"ambient_energy": float(tuning.get("ambient_energy", 0.1)),
			"glow_enabled": world_environment.environment.glow_enabled if world_environment != null else false,
			"psx_pixel_size": int(tuning.get("psx_pixel_size", 3)),
			"psx_color_levels": int(tuning.get("psx_color_levels", 24)),
		},
		"errors": errors,
	}
