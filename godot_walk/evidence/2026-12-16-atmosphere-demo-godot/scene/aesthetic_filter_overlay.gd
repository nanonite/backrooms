extends CanvasLayer

## #419 overlay: loads the versioned #417 aesthetic profile JSON, uploads its
## LUT as a runtime ImageTexture and draws a full-screen pass after the PSX
## scene.  All deviations from the fitted profile are explicit tuning scales
## from scene_plan.json (the profile file itself is unchanged).

const SHADER := preload("res://evidence/2026-12-16-atmosphere-demo-godot/scene/aesthetic_filter.gdshader")

var material: ShaderMaterial
var color_rect: ColorRect
var profile_id := ""
var profile_version := ""
var profile_sha256 := ""
var loaded := false
var applied := {}


func configure(profile_path: String, tuning: Dictionary) -> bool:
	var text := FileAccess.get_file_as_string(profile_path)
	var parsed: Variant = JSON.parse_string(text)
	if not parsed is Dictionary:
		push_error("Cannot read aesthetic profile: %s" % profile_path)
		return false
	var profile: Dictionary = parsed
	profile_id = str(profile.get("profile_id", ""))
	profile_version = str(profile.get("profile_version", ""))
	profile_sha256 = text.sha256_text()
	material = ShaderMaterial.new()
	material.shader = SHADER
	material.set_shader_parameter("lut_texture", _build_lut_texture(profile["lut"]))
	material.set_shader_parameter("lut_size", int(profile["lut"]["size"]))
	_apply_post_parameters(profile, tuning)
	layer = 100
	add_child(_make_backbuffer())
	color_rect = ColorRect.new()
	color_rect.name = "AestheticFilterRect"
	color_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	color_rect.material = material
	add_child(color_rect)
	color_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var enabled := bool(tuning.get("filter_enabled", true))
	set_filter_enabled(enabled)
	loaded = true
	return true


func _apply_post_parameters(profile: Dictionary, tuning: Dictionary) -> void:
	var fog: Dictionary = profile.get("fog", {})
	var fog_color: Array = fog.get("color_rgb01", [0.0, 0.0, 0.0])
	var density := float(fog.get("density", 0.0))
	var nominal_depth := float(tuning.get("fog_nominal_depth_m", 10.0))
	var fog_scale := float(tuning.get("fog_shader_scale", 1.0))
	var fog_alpha: float = clamp((1.0 - exp(-density * nominal_depth)) * fog_scale, 0.0, 1.0)
	material.set_shader_parameter("fog_color", Vector3(fog_color[0], fog_color[1], fog_color[2]))
	material.set_shader_parameter("fog_alpha", fog_alpha)
	var vignette: Dictionary = profile.get("vignette", {})
	var vignette_scale := float(tuning.get("vignette_scale", 1.0))
	var vignette_strength := float(vignette.get("strength_0_1", 0.0)) * vignette_scale
	material.set_shader_parameter("vignette_strength", vignette_strength)
	material.set_shader_parameter("vignette_radius", float(vignette.get("radius", 0.72)))
	material.set_shader_parameter("vignette_softness", float(vignette.get("softness", 0.45)))
	var grain_scale := float(tuning.get("grain_scale", 1.0))
	var grain_sigma := float(profile.get("grain", {}).get("sigma_luma", 0.0)) * grain_scale
	material.set_shader_parameter("grain_sigma", grain_sigma)
	material.set_shader_parameter("grain_seed", float(tuning.get("grain_seed", 17.0)))
	var bloom_strength := float(tuning.get("bloom_strength", 0.0))
	var bloom_threshold := float(tuning.get("bloom_threshold", 0.55))
	var bloom_radius := float(tuning.get("bloom_radius_px", 9.0))
	var bloom_tint := Color.html(str(tuning.get("bloom_tint_hex", "#ffedd1")))
	material.set_shader_parameter("bloom_strength", bloom_strength)
	material.set_shader_parameter("bloom_threshold", bloom_threshold)
	material.set_shader_parameter("bloom_radius_px", bloom_radius)
	material.set_shader_parameter("bloom_tint", Vector3(bloom_tint.r, bloom_tint.g, bloom_tint.b))
	applied = {
		"bloom_strength": bloom_strength,
		"bloom_threshold": bloom_threshold,
		"bloom_radius_px": bloom_radius,
		"fog_color": fog_color,
		"fog_alpha": fog_alpha,
		"fog_shader_scale": fog_scale,
		"vignette_strength": vignette_strength,
		"vignette_scale": vignette_scale,
		"vignette_radius": float(vignette.get("radius", 0.72)),
		"vignette_softness": float(vignette.get("softness", 0.45)),
		"grain_sigma": grain_sigma,
		"grain_scale": grain_scale,
		"grain_seed": float(tuning.get("grain_seed", 17.0)),
	}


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
