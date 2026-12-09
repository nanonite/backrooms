shader_type sky;

// #385 open-sky treatment for the slot canyon.
//
// The room is a measured no-ceiling slot, but its background was a camera
// centred equirectangular panorama of a *closed* canyon: above the mesh rim the
// panorama showed its own dark canyon wall, which read as a dark wedge hanging
// over the spawn view.  This shader keeps the panorama as the horizon backdrop
// (below 10 degrees elevation) and blends to a lit warm-to-blue sky above 24
// degrees, so the open top reads as sky.  It cannot hide geometry: every rim
// the camera sees is still a mesh triangle.

uniform sampler2D panorama : source_color, filter_linear, repeat_enable;
uniform float sky_start_elevation_degrees = 10.0;
uniform float sky_end_elevation_degrees = 24.0;
uniform vec3 horizon_sky_colour : source_color = vec3(0.93, 0.86, 0.78);
uniform vec3 zenith_sky_colour : source_color = vec3(0.52, 0.68, 0.84);

void sky() {
	vec3 panorama_colour = texture(panorama, SKY_COORDS).rgb;
	float elevation = asin(clamp(EYEDIR.y, -1.0, 1.0));
	float start = radians(sky_start_elevation_degrees);
	float finish = max(radians(sky_end_elevation_degrees), start + 0.0001);
	float blend = smoothstep(start, finish, elevation);
	float zenith_mix = smoothstep(start, radians(75.0), elevation);
	vec3 sky_colour = mix(horizon_sky_colour, zenith_sky_colour, zenith_mix);
	COLOR = mix(panorama_colour, sky_colour, blend);
}
