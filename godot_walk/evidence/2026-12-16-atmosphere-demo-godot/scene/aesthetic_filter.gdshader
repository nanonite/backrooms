shader_type canvas_item;

// #419 screen-space aesthetic pass applied after the PSX renderer.
// Loads the #417 profile 9^3 palette LUT (r-major, packed width=size*size,
// height=size), then adds fitted screen-space fog haze, vignette and grain.
// The profile's fog/vignette/grain scales are explicit prototype tuning from
// scene_plan.json; the profile itself is never modified.

uniform bool filter_enabled = true;
uniform sampler2D screen_texture : hint_screen_texture, filter_nearest, repeat_disable;
uniform sampler2D lut_texture : filter_nearest, repeat_disable;
uniform int lut_size = 9;
uniform vec3 fog_color = vec3(0.5, 0.5, 0.5);
uniform float fog_alpha = 0.0;
uniform float vignette_strength = 0.0;
uniform float vignette_radius = 0.72;
uniform float vignette_softness = 0.45;
uniform float grain_sigma = 0.0;
uniform float grain_seed = 0.0;
uniform float bloom_strength = 0.0;
uniform float bloom_threshold = 0.55;
uniform float bloom_radius_px = 9.0;
uniform vec3 bloom_tint = vec3(1.0, 0.93, 0.82);

vec3 lut_texel(int r, int g, int b) {
	float size = float(lut_size);
	float x = (float(g) * size + float(b) + 0.5) / (size * size);
	float y = (float(r) + 0.5) / size;
	return texture(lut_texture, vec2(x, y)).rgb;
}

vec3 sample_lut(vec3 color) {
	color = clamp(color, vec3(0.0), vec3(1.0));
	float size = float(lut_size);
	vec3 scaled = color * (size - 1.0);
	vec3 lo = floor(scaled);
	vec3 hi = min(lo + 1.0, vec3(size - 1.0));
	vec3 f = scaled - lo;
	int r0 = int(lo.r + 0.5);
	int r1 = int(hi.r + 0.5);
	int g0 = int(lo.g + 0.5);
	int g1 = int(hi.g + 0.5);
	int b0 = int(lo.b + 0.5);
	int b1 = int(hi.b + 0.5);
	vec3 c000 = lut_texel(r0, g0, b0);
	vec3 c001 = lut_texel(r0, g0, b1);
	vec3 c010 = lut_texel(r0, g1, b0);
	vec3 c011 = lut_texel(r0, g1, b1);
	vec3 c100 = lut_texel(r1, g0, b0);
	vec3 c101 = lut_texel(r1, g0, b1);
	vec3 c110 = lut_texel(r1, g1, b0);
	vec3 c111 = lut_texel(r1, g1, b1);
	vec3 c00 = mix(c000, c001, f.b);
	vec3 c01 = mix(c010, c011, f.b);
	vec3 c10 = mix(c100, c101, f.b);
	vec3 c11 = mix(c110, c111, f.b);
	return mix(mix(c00, c01, f.g), mix(c10, c11, f.g), f.r);
}

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void fragment() {
	vec3 color = texture(screen_texture, SCREEN_UV).rgb;
	if (filter_enabled) {
		color = sample_lut(color);
		color = mix(color, fog_color, clamp(fog_alpha, 0.0, 1.0));
		vec2 centered = SCREEN_UV * 2.0 - 1.0;
		float radius = length(centered) / 1.41421356;
		float edge = clamp((radius - vignette_radius) / max(vignette_softness, 0.001), 0.0, 1.0);
		color *= 1.0 - vignette_strength * edge;
		if (grain_sigma > 0.0) {
			float noise = (hash12(FRAGCOORD.xy + grain_seed) - 0.5) * 3.4641016 * grain_sigma;
			color += vec3(noise);
		}
		if (bloom_strength > 0.0) {
			vec3 bloom = vec3(0.0);
			float total = 0.0;
			vec2 step_px = SCREEN_PIXEL_SIZE * bloom_radius_px;
			for (int index = 0; index < 8; index++) {
				float angle = float(index) * 0.78539816;
				vec2 offset = vec2(cos(angle), sin(angle)) * step_px;
				vec3 near_rgb = texture(screen_texture, clamp(SCREEN_UV + offset, vec2(0.0), vec2(1.0))).rgb;
				vec3 far_rgb = texture(screen_texture, clamp(SCREEN_UV + offset * 2.0, vec2(0.0), vec2(1.0))).rgb;
				bloom += max(near_rgb - vec3(bloom_threshold), vec3(0.0));
				bloom += max(far_rgb - vec3(bloom_threshold), vec3(0.0)) * 0.5;
				total += 1.5;
			}
			bloom /= total;
			color += bloom_tint * bloom * bloom_strength;
		}
	}
	COLOR = vec4(clamp(color, vec3(0.0), vec3(1.0)), 1.0);
}
