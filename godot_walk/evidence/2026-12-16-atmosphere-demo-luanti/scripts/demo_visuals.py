"""Procedural node-tile textures and profile second-stage shader for #418.

Surface tiles are authored as neutral/warm concrete bases (our own 16x16 PNGs,
no source imagery) and the #417 aesthetic profile is applied as a client
second-stage colour grade/fog/vignette/grain override, matching the #416
mapping table note that Luanti supports a coarse client shader override rather
than per-node shader graphs.  Lamp tiles carry the warm fixture colour and are
also driven by Luanti node ``light_source`` levels.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
from demo_geometry import MATERIAL_LIGHT_LEVELS
from PIL import Image

TILE_PX = 16

# Base RGB is authored in display sRGB before the profile grade.  Surfaces vary
# by material; lamps are near-white warm tiles so the grade lands them in the
# bright warm palette while their colour comes from the tile itself.
TEXTURE_BASES: dict[str, dict] = {
    "floor": {"rgb": (0.61, 0.57, 0.49), "noise": 0.055, "pattern": "slab"},
    "floor_light": {"rgb": (0.73, 0.68, 0.59), "noise": 0.050, "pattern": "slab"},
    "floor_dark": {"rgb": (0.050, 0.042, 0.034), "noise": 0.012, "pattern": "slab"},
    "wall": {"rgb": (0.69, 0.65, 0.56), "noise": 0.050, "pattern": "panel"},
    "wall_light": {"rgb": (0.81, 0.76, 0.66), "noise": 0.040, "pattern": "panel"},
    "wall_dark": {"rgb": (0.040, 0.033, 0.026), "noise": 0.008, "pattern": "panel"},
    "ceiling": {"rgb": (0.55, 0.52, 0.46), "noise": 0.045, "pattern": "ceiling"},
    "ceiling_light": {"rgb": (0.69, 0.65, 0.58), "noise": 0.040, "pattern": "ceiling"},
    "ceiling_dark": {"rgb": (0.034, 0.029, 0.024), "noise": 0.006, "pattern": "ceiling"},
    "lamp_warm_lit": {"rgb": (1.00, 0.99, 0.87), "noise": 0.008, "pattern": "lamp"},
    "lamp_warm_dim": {"rgb": (0.40, 0.32, 0.22), "noise": 0.012, "pattern": "lamp"},
    "lamp_warm_dead": {"rgb": (0.10, 0.085, 0.07), "noise": 0.010, "pattern": "lamp"},
    "lamp_guide": {"rgb": (1.00, 0.993, 0.88), "noise": 0.004, "pattern": "lamp_bar"},
    "lamp_landmark": {"rgb": (1.00, 0.99, 0.86), "noise": 0.004, "pattern": "lamp_bar"},
    "lamp_threshold": {"rgb": (1.00, 0.995, 0.89), "noise": 0.003, "pattern": "lamp_bar"},
    "lamp_dark": {"rgb": (0.20, 0.16, 0.12), "noise": 0.012, "pattern": "lamp"},
    "lamp_rest": {"rgb": (0.50, 0.42, 0.30), "noise": 0.015, "pattern": "lamp"},
}

MATERIAL_DESCRIPTIONS = {
    "floor": "graded concrete slab floor",
    "floor_light": "graded lighter merge floor",
    "floor_dark": "graded dark alcove floor",
    "wall": "graded concrete panel wall",
    "wall_light": "graded lighter merge wall",
    "wall_dark": "graded dark alcove wall",
    "ceiling": "graded concrete ceiling",
    "ceiling_light": "graded lighter merge ceiling",
    "ceiling_dark": "graded dark alcove ceiling",
    "lamp_warm_lit": "dim warm ceiling fixture (lit variant, level 6)",
    "lamp_warm_dim": "dim warm ceiling fixture (flicker dim variant, level 1)",
    "lamp_warm_dead": "dead ceiling fixture (level 0)",
    "lamp_guide": "warm guide lamp visible from spawn (level 10)",
    "lamp_landmark": "warm landmark bar lamp (level 10)",
    "lamp_threshold": "bright warm threshold niche lamp (level 14)",
    "lamp_dark": "sealed dark-gap ember fixture (level 3)",
    "lamp_rest": "rest alcove dim fixture (level 3)",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pattern_mask(name: str, size: int = TILE_PX) -> np.ndarray:
    mask = np.zeros((size, size), dtype=np.float64)
    yy, xx = np.mgrid[0:size, 0:size]
    if name == "slab":
        mask[0, :] -= 0.055
        mask[-1, :] -= 0.045
        mask[:, 0] -= 0.040
        mask[:, -1] -= 0.040
        mask[(yy == 8) & (xx % 5 == 0)] -= 0.020
        mask += 0.012 * np.cos((xx / (size - 1)) * np.pi)
    elif name == "panel":
        mask[1:3, :] -= 0.035
        mask[9:11, :] -= 0.025
        mask[:, 7] -= 0.040
        tie_holes = ((yy == 4) | (yy == 12)) & ((xx == 3) | (xx == 11))
        mask[tie_holes] -= 0.060
    elif name == "ceiling":
        mask[0, :] -= 0.035
        mask[-1, :] -= 0.035
        mask[:, 0] -= 0.035
        mask[:, -1] -= 0.035
        mask[(yy + xx) % 8 == 0] -= 0.012
    elif name == "lamp":
        frame = (yy == 0) | (yy == size - 1) | (xx == 0) | (xx == size - 1)
        mask[frame] -= 0.14
        mask[1:3, 1:-1] += 0.03
    elif name == "lamp_bar":
        frame = (yy == 0) | (yy == size - 1) | (xx == 0) | (xx == size - 1)
        mask[frame] -= 0.13
        centre = (yy >= 5) & (yy <= 10) & (xx >= 1) & (xx <= size - 2)
        mask[centre] += 0.035
    return mask


def generate_textures(
    out_dir: Path, tuning: dict | None = None
) -> tuple[dict, dict]:
    """Write deterministic 16x16 RGB node tiles and return (materials, files)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tuning = tuning or {}
    material_brightness = float(tuning.get("material_brightness", 1.0))
    noise_scale = float(tuning.get("texture_noise_scale", 1.0))
    files: dict[str, dict] = {}
    materials: dict[str, dict] = {}
    for index, (name, spec) in enumerate(sorted(TEXTURE_BASES.items())):
        rng = np.random.default_rng(4180 + index)
        base = np.asarray(spec["rgb"], dtype=np.float64) * material_brightness
        noise = rng.normal(0.0, spec["noise"] * noise_scale, (TILE_PX, TILE_PX, 1))
        fine = rng.normal(0.0, spec["noise"] * 0.35 * noise_scale, (TILE_PX, TILE_PX, 1))
        mask = _pattern_mask(spec["pattern"])[..., None]
        rgb = np.clip(base[None, None, :] + noise + fine + mask, 0.0, 1.0)
        if spec["pattern"].startswith("lamp"):
            # Keep the warm lamp hue while allowing fine fixture texture noise.
            luminance = rgb.mean(axis=-1, keepdims=True)
            rgb = np.clip(base[None, None, :] * (0.92 + 0.16 * luminance) + mask * 0.5, 0.0, 1.0)
        image = Image.fromarray(
            np.round(rgb * 255.0).astype(np.uint8), mode="RGB"
        )
        tile_file = f"atmo_{name}.png"
        path = out_dir / tile_file
        image.save(path)
        mean_rgb = rgb.reshape(-1, 3).mean(axis=0)
        files[name] = {
            "file": tile_file,
            "sha256": _sha256(path),
            "width": TILE_PX,
            "height": TILE_PX,
            "mean_rgb": [round(float(value), 4) for value in mean_rgb],
            "mean_hex": "#{:02x}{:02x}{:02x}".format(*tuple(round(float(value) * 255.0) for value in mean_rgb)),
            "pattern": spec["pattern"],
            "class": "lamp" if spec["pattern"].startswith("lamp") else "surface",
        }
        light_source = MATERIAL_LIGHT_LEVELS.get(name, 0)
        tier = {
            0: "off",
            1: "flicker_dim",
            3: "dark",
            6: "dim",
            10: "normal",
            14: "bright",
        }[light_source]
        materials[name] = {
            "node": f"atmosphere_demo:{name}",
            "tile": tile_file,
            "light_source": light_source,
            "tier": tier,
            "description": MATERIAL_DESCRIPTIONS.get(name, name),
            "class": files[name]["class"],
        }
    return materials, files


def _glsl_piecewise(inp: list[float], out: list[float]) -> str:
    lines = ["float atmo_tone(float x) {"]
    for index in range(len(inp) - 1):
        a = inp[index]
        b = inp[index + 1]
        oa = out[index]
        ob = out[index + 1]
        condition = "if" if index == 0 else "else if"
        lines.append(
            f"\t{condition} (x <= {b:.8f}) return mix({oa:.8f}, {ob:.8f}, "
            f"(x - {a:.8f}) / {b - a:.8f});"
        )
    lines.append(f"\treturn {out[-1]:.8f};")
    lines.append("}")
    return "\n".join(lines)


def _glsl_grade_block(profile: dict, tuning: dict) -> str:
    grade = profile["grade"]
    tone = grade["tone_curve"]
    fog = profile["fog"]
    vignette = profile["vignette"]
    grain = profile["grain"]
    fog_alpha = 1.0 - float(
        np.exp(-float(fog["density"]) * float(tuning.get("fog_nominal_depth_m", 10.0)))
    )
    fog_alpha *= float(tuning.get("fog_shader_scale", 1.0))
    fog_alpha = max(0.0, min(0.6, fog_alpha))
    strength = float(vignette["strength_0_1"]) * float(tuning.get("vignette_scale", 1.0))
    radius = float(vignette.get("radius", 0.72))
    softness = float(vignette.get("softness", 0.45))
    grain_sigma = float(grain["sigma_luma"]) * float(tuning.get("grain_scale", 1.0))
    fog_color = fog["color_rgb01"]
    return f"""
// ---- ATMO_DEMO_PROFILE_GRADE_BEGIN ----
// Generated from aesthetic_profile_v0.1.0; analytical OKLab grade matching #417 LUT.
vec3 atmo_srgb_to_linear(vec3 c) {{
\tc = clamp(c, 0.0, 1.0);
\tvec3 lower = c / 12.92;
\tvec3 higher = pow((c + 0.055) / 1.055, vec3(2.4));
\treturn mix(lower, higher, step(vec3(0.04045), c));
}}

vec3 atmo_linear_to_srgb(vec3 c) {{
\tc = clamp(c, 0.0, 1.0);
\tvec3 lower = c * 12.92;
\tvec3 higher = 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055;
\treturn mix(lower, higher, step(vec3(0.0031308), c));
}}

vec3 atmo_cbrt(vec3 x) {{
\treturn sign(x) * pow(abs(x), vec3(1.0 / 3.0));
}}

vec3 atmo_rgb_to_oklab(vec3 linear_rgb) {{
\tfloat l = 0.4122214708 * linear_rgb.r + 0.5363325363 * linear_rgb.g + 0.0514459929 * linear_rgb.b;
\tfloat m = 0.2119034982 * linear_rgb.r + 0.6806995451 * linear_rgb.g + 0.1073969566 * linear_rgb.b;
\tfloat s = 0.0883024619 * linear_rgb.r + 0.2817188376 * linear_rgb.g + 0.6299787005 * linear_rgb.b;
\tvec3 lms = atmo_cbrt(vec3(l, m, s));
\treturn vec3(
\t\t0.2104542553 * lms.x + 0.7936177850 * lms.y - 0.0040720468 * lms.z,
\t\t1.9779984951 * lms.x - 2.4285922050 * lms.y + 0.4505937099 * lms.z,
\t\t0.0259040371 * lms.x + 0.7827717662 * lms.y - 0.8086757660 * lms.z
\t);
}}

vec3 atmo_oklab_to_linear(vec3 lab) {{
\tfloat l_ = lab.x + 0.3963377774 * lab.y + 0.2158037573 * lab.z;
\tfloat m_ = lab.x - 0.1055613458 * lab.y - 0.0638541728 * lab.z;
\tfloat s_ = lab.x - 0.0894841775 * lab.y - 1.2914855480 * lab.z;
\tvec3 lms = vec3(l_ * l_ * l_, m_ * m_ * m_, s_ * s_ * s_);
\treturn vec3(
\t\t4.0767416621 * lms.x - 3.3077115913 * lms.y + 0.2309699292 * lms.z,
\t\t-1.2684380046 * lms.x + 2.6097574011 * lms.y - 0.3413193965 * lms.z,
\t\t-0.0041960863 * lms.x - 0.7034186147 * lms.y + 1.7076147010 * lms.z
\t);
}}

{_glsl_piecewise(tone["input_anchors"], tone["output_anchors"])}

vec3 atmo_profile_grade(vec3 rgb) {{
\tvec3 lab = atmo_rgb_to_oklab(atmo_srgb_to_linear(rgb));
\tlab.x = atmo_tone(lab.x);
\tlab.y = lab.y * {float(grade["chroma_gain"]):.8f} + {float(grade["bias_a"]):.8f};
\tlab.z = lab.z * {float(grade["chroma_gain"]):.8f} + {float(grade["bias_b"]):.8f};
\treturn atmo_linear_to_srgb(atmo_oklab_to_linear(lab));
}}

float atmo_hash12(vec2 p) {{
\tvec3 p3 = fract(vec3(p.xyx) * 0.1031);
\tp3 += dot(p3, p3.yzx + 33.33);
\treturn fract((p3.x + p3.y) * p3.z);
}}

vec3 atmo_post_grade(vec3 color, vec2 uv) {{
\tcolor = atmo_profile_grade(clamp(color, 0.0, 1.0));
\tcolor = mix(color, vec3({fog_color[0]:.8f}, {fog_color[1]:.8f}, {fog_color[2]:.8f}), {fog_alpha:.8f});
\tvec2 centered = uv * 2.0 - 1.0;
\tfloat radius = length(centered) / 1.41421356;
\tfloat edge = clamp((radius - {radius:.8f}) / max({softness:.8f}, 0.001), 0.0, 1.0);
\tcolor *= 1.0 - {strength:.8f} * edge;
\tif ({grain_sigma:.8f} > 0.0) {{
\t\tfloat noise = (atmo_hash12(gl_FragCoord.xy + vec2({float(tuning.get("grain_seed", 17.0)):.8f})) - 0.5) * 3.4641016 * {grain_sigma:.8f};
\t\tcolor += vec3(noise);
\t}}
\treturn clamp(color, 0.0, 1.0);
}}
// ---- ATMO_DEMO_PROFILE_GRADE_END ----
"""


def generate_shader(
    engine_shader: Path,
    out_shader: Path,
    profile: dict,
    tuning: dict | None = None,
) -> dict:
    """Write the client second-stage fragment override derived from the profile."""
    tuning = tuning or {}
    source = engine_shader.read_text(encoding="utf-8")
    marker = "\tgl_FragColor = vec4(color.rgb, 1.0); // force full alpha to avoid holes in the image."
    if marker not in source:
        raise ValueError("engine second-stage shader anchor not found")
    if "ATMO_DEMO_PROFILE_GRADE_BEGIN" in source:
        raise ValueError("engine shader already contains the demo grade block")
    grade_block = _glsl_grade_block(profile, tuning)
    injection = (
        "\tcolor.rgb = atmo_post_grade(color.rgb, uv);\n"
        "\tgl_FragColor = vec4(color.rgb, 1.0); // force full alpha to avoid holes in the image.\n"
        "\t// ATMO_DEMO_PROFILE_GRADE_APPLIED\n"
    )
    patched = source.replace(marker, injection)
    anchor = "vec3 applySaturation(vec3 color, float factor)"
    if anchor not in patched:
        raise ValueError("engine shader applySaturation anchor not found")
    patched = patched.replace(anchor, grade_block + "\n" + anchor, 1)
    out_shader.parent.mkdir(parents=True, exist_ok=True)
    out_shader.write_text(patched, encoding="utf-8")
    fog = profile["fog"]
    fog_alpha = 1.0 - float(
        np.exp(-float(fog["density"]) * float(tuning.get("fog_nominal_depth_m", 10.0)))
    ) * 1.0
    fog_alpha = max(0.0, min(0.6, fog_alpha * float(tuning.get("fog_shader_scale", 1.0))))
    return {
        "path": str(out_shader),
        "sha256": _sha256(out_shader),
        "engine_source": str(engine_shader),
        "engine_source_sha256": _sha256(engine_shader),
        "profile_id": profile.get("profile_id"),
        "profile_version": profile.get("profile_version"),
        "grade_params": {
            "tone_input_anchors": profile["grade"]["tone_curve"]["input_anchors"],
            "tone_output_anchors": profile["grade"]["tone_curve"]["output_anchors"],
            "chroma_gain": profile["grade"]["chroma_gain"],
            "bias_a": profile["grade"]["bias_a"],
            "bias_b": profile["grade"]["bias_b"],
            "fog_color_rgb01": fog["color_rgb01"],
            "fog_alpha_screen": round(fog_alpha, 6),
            "vignette_strength": round(
                float(profile["vignette"]["strength_0_1"])
                * float(tuning.get("vignette_scale", 1.0)),
                6,
            ),
            "vignette_radius": profile["vignette"].get("radius", 0.72),
            "vignette_softness": profile["vignette"].get("softness", 0.45),
            "grain_sigma": round(
                float(profile["grain"]["sigma_luma"])
                * float(tuning.get("grain_scale", 1.0)),
                6,
            ),
            "grain_seed": float(tuning.get("grain_seed", 17.0)),
        },
        "note": (
            "Luanti client second-stage shader override via shader_path; same "
            "analytical OKLab grade as the #417 LUT plus profile fog haze, "
            "vignette and grain. No per-node shader parity claimed."
        ),
    }
