extends CanvasLayer

## #417 prototype overlay: loads a versioned aesthetic profile JSON, uploads its
## LUT as a runtime ImageTexture and draws a full-screen pass after the PSX scene.

const SHADER := preload("res://evidence/2026-12-16-aesthetic-capture/prototype/godot/aesthetic_filter.gdshader")
const NOMINAL_FOG_DEPTH_M := 10.0

var material: ShaderMaterial
var color_rect: ColorRect
var profile_id := ""
var profile_version := ""
var loaded := false


func configure(profile_path: String) -> bool:
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(profile_path))
	if not parsed is Dictionary:
		push_error("Cannot read aesthetic profile: %s" % profile_path)
		return false
	var profile: Dictionary = parsed
	profile_id = str(profile.get("profile_id", ""))
	profile_version = str(profile.get("profile_version", ""))
	material = ShaderMaterial.new()
	material.shader = SHADER
	material.set_shader_parameter("lut_texture", _build_lut_texture(profile["lut"]))
	material.set_shader_parameter("lut_size", int(profile["lut"]["size"]))
	_apply_post_parameters(profile)
	layer = 100
	add_child(_make_backbuffer())
	color_rect = ColorRect.new()
	color_rect.name = "AestheticFilterRect"
	color_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	color_rect.material = material
	add_child(color_rect)
	color_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	loaded = true
	return true


func _apply_post_parameters(profile: Dictionary) -> void:
	var fog: Dictionary = profile.get("fog", {})
	var fog_color: Array = fog.get("color_rgb01", [0.0, 0.0, 0.0])
	var density := float(fog.get("density", 0.0))
	material.set_shader_parameter("fog_color", Vector3(fog_color[0], fog_color[1], fog_color[2]))
	material.set_shader_parameter("fog_alpha", 1.0 - exp(-density * NOMINAL_FOG_DEPTH_M))
	var vignette: Dictionary = profile.get("vignette", {})
	material.set_shader_parameter("vignette_strength", float(vignette.get("strength_0_1", 0.0)))
	material.set_shader_parameter("vignette_radius", float(vignette.get("radius", 0.72)))
	material.set_shader_parameter("vignette_softness", float(vignette.get("softness", 0.45)))
	material.set_shader_parameter("grain_sigma", float(profile.get("grain", {}).get("sigma_luma", 0.0)))
	material.set_shader_parameter("grain_seed", 17.0)


func _make_backbuffer() -> BackBufferCopy:
	var copy := BackBufferCopy.new()
	copy.name = "AestheticScreenCopy"
	copy.copy_mode = BackBufferCopy.COPY_MODE_VIEWPORT
	return copy


func _build_lut_texture(lut: Dictionary) -> ImageTexture:
	var size := int(lut["size"])
	var values: Array = lut["values"]
	var image := Image.create(size * size, size, false, Image.FORMAT_RGB8)
	for r in size:
		for g in size:
			for b in size:
				var index := (r * size * size + g * size + b) * 3
				var colour := Color(float(values[index]), float(values[index + 1]), float(values[index + 2]), 1.0)
				image.set_pixel(g * size + b, r, colour)
	return ImageTexture.create_from_image(image)


func set_filter_enabled(enabled: bool) -> void:
	if material != null:
		material.set_shader_parameter("filter_enabled", enabled)
	if color_rect != null:
		color_rect.visible = enabled
