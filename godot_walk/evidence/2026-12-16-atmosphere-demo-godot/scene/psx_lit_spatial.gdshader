shader_type spatial;
render_mode cull_disabled, diffuse_lambert, specular_disabled;

// #419 opt-in lit PSX spatial shader for the generated atmosphere demo rooms.
// Mirrors the URSC PSX controls (coarse vertex snap, affine texture mapping,
// nearest texture filtering) on top of a standard lit spatial material so the
// generated rooms receive real OmniLight3D/SpotLight3D lighting and fog.
// It lives under this evidence scene and never replaces the frozen library
// material language.

uniform vec3 albedo_color : source_color = vec3(1.0);
uniform sampler2D albedo_texture : source_color, filter_nearest, repeat_enable;
uniform vec2 uv_scale = vec2(1.0);
uniform bool use_texture = true;
uniform bool emissive = false;
uniform vec3 emission_color : source_color = vec3(1.0);
uniform float emission_energy = 0.0;
uniform bool vertex_snap = true;
uniform vec2 snap_resolution = vec2(320.0, 240.0);
uniform bool affine_mapping = true;

varying float position_w;

void vertex() {
	UV = UV * uv_scale;
	vec4 clip = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	if (vertex_snap && clip.w > 0.0) {
		vec2 ndc = clip.xy / clip.w;
		ndc = floor(snap_resolution * ndc) / snap_resolution;
		clip.xy = ndc * clip.w;
	}
	POSITION = clip;
	position_w = clip.w;
	if (affine_mapping) {
		UV *= abs(clip.w);
	}
}

void fragment() {
	vec3 base = albedo_color;
	if (use_texture) {
		vec2 uv = affine_mapping ? UV / abs(position_w) : UV;
		base *= texture(albedo_texture, uv).rgb;
	}
	ALBEDO = base;
	ROUGHNESS = 1.0;
	METALLIC = 0.0;
	SPECULAR = 0.0;
	if (emissive) {
		EMISSION = emission_color * base * emission_energy;
	}
}
