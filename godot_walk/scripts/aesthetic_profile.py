"""Fit and apply the versioned #417 aesthetic profile proposal.

The profile maps arbitrary library-room colour into the measured reference
palette through a 9^3 sRGB LUT (OKLab tone curve + chroma gain + tint bias)
and records fitted fog, grain and vignette parameters.  Nothing here edits a
library room, catalog, project setting or frozen file.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from aesthetic_capture import summarize_frames
from aesthetic_lut import build_lut, canonical_grid_stats, sample_lut
from aesthetic_oklab import rgb_to_hex, srgb_to_linear, srgb_to_oklab
from PIL import Image

PROFILE_SCHEMA_VERSION = 1
PROFILE_VERSION = "0.1.0"
LUT_SIZE = 9
NOMINAL_FOG_DEPTH_M = 10.0
GRAIN_NORM_SIGMA = 0.05


def _luma_to_oklab_l(values: list[float]) -> np.ndarray:
    array = np.asarray(values, dtype=np.float64)
    neutral = np.stack((array, array, array), axis=-1)
    return srgb_to_oklab(neutral)[..., 0]


def _tone_curve(percentiles: dict) -> dict:
    input_luma = [0.0, 0.05, 0.25, 0.50, 0.75, 0.95, 1.0]
    output_luma = [0.0] + [float(percentiles.get(key, 0.0)) for key in ("p05", "p25", "p50", "p75", "p95")] + [1.0]
    output_luma = np.clip(np.maximum.accumulate(output_luma), 0.0, 1.0)
    output_luma[0], output_luma[-1] = 0.0, 1.0
    input_l = np.clip(np.maximum.accumulate(_luma_to_oklab_l(input_luma)), 0.0, 1.0)
    output_l = np.clip(np.maximum.accumulate(_luma_to_oklab_l(output_luma.tolist())), 0.0, 1.0)
    input_l[0], input_l[-1] = 0.0, 1.0
    output_l[0], output_l[-1] = 0.0, 1.0
    return {
        "domain": "OKLab L; anchors converted from display-luma percentiles",
        "input_luma_anchors": input_luma,
        "output_luma_anchors": [round(float(value), 5) for value in output_luma],
        "input_anchors": [round(float(value), 5) for value in input_l],
        "output_anchors": [round(float(value), 5) for value in output_l],
        "interpolation": "monotone_piecewise_linear",
    }


def _palette_mean_ab(palette: dict) -> tuple[float, float]:
    swatches = palette.get("swatches", [])
    total = sum(float(item.get("weight", 0.0)) for item in swatches)
    if total <= 0.0:
        return 0.0, 0.0
    a = sum(float(item["oklab"][1]) * float(item["weight"]) for item in swatches) / total
    b = sum(float(item["oklab"][2]) * float(item["weight"]) for item in swatches) / total
    return a, b


def _fit_fog(summary: dict) -> dict:
    haze = np.asarray(summary.get("haze_rgb", [0.0, 0.0, 0.0]), dtype=float)
    ratio = float(summary.get("outer_to_center_ratio") or 1.0)
    vignette = float(summary.get("vignette_index") or 0.0)
    if 0.0 < ratio < 1.0:
        depth = -math.log(max(ratio, 0.05))
        basis = "outer/center radial falloff"
    else:
        depth = 0.5 * vignette
        basis = "vignette-index fallback (content edges brighter than center)"
    density = float(np.clip(depth / NOMINAL_FOG_DEPTH_M, 0.0, 0.15))
    return {
        "color_hex": rgb_to_hex(haze),
        "color_rgb01": [round(float(value), 5) for value in np.clip(haze, 0.0, 1.0)],
        "color_linear": [round(float(value), 5) for value in srgb_to_linear(np.clip(haze, 0.0, 1.0))],
        "density": round(density, 5),
        "fit": {
            "measured_outer_to_center_ratio": round(ratio, 5),
            "measured_vignette_index": round(vignette, 5),
            "optical_depth": round(depth, 5),
            "assumed_depth_m": NOMINAL_FOG_DEPTH_M,
            "basis": basis,
            "formula": "density = clamp(optical_depth / assumed_depth, 0, 0.15); depth=-ln(ratio) if ratio<1 else 0.5*vignette_index",
        },
    }


def _fit_grain_vignette(summary: dict) -> tuple[dict, dict]:
    sigma = float(summary.get("grain_sigma") or 0.0)
    grain = {
        "sigma_luma": round(sigma, 5),
        "intensity_0_1": round(float(np.clip(sigma / GRAIN_NORM_SIGMA, 0.0, 1.0)), 5),
        "mode": "screen_space_gaussian_luma",
    }
    strength = float(summary.get("vignette_index") or 0.0)
    vignette = {
        "strength_0_1": round(float(np.clip(strength, 0.0, 0.9)), 5),
        "radius": 0.72,
        "softness": 0.45,
        "fit_vignette_index": round(strength, 5),
        "fit_radial_slope": summary.get("radial_slope"),
    }
    return grain, vignette


def fit_profile(
    metrics: dict,
    profile_id: str,
    source_label: str,
    created: str = "2026-12-16",
    max_black_fraction: float | None = None,
) -> dict:
    summary = metrics["summary"]
    frame_filter = {"max_black_fraction": None, "selected_frames": len(metrics.get("frames", []))}
    if max_black_fraction is not None and metrics.get("frames"):
        selected = [
            frame for frame in metrics["frames"]
            if float(frame.get("black_fraction", 0.0)) <= max_black_fraction
        ]
        if selected:
            summary = summarize_frames(selected)
            frame_filter = {
                "max_black_fraction": max_black_fraction,
                "selected_frames": len(selected),
                "total_frames": len(metrics["frames"]),
                "basis": "exclude mostly-black title/transition frames from the fit",
            }
    palette = summary["global_palette"]
    canonical = canonical_grid_stats(LUT_SIZE)
    target_chroma = float(summary.get("oklab_chroma_mean") or 0.0)
    gain = float(np.clip(target_chroma / max(canonical["mean_chroma"], 1e-6), 0.05, 1.5))
    mean_a, mean_b = _palette_mean_ab(palette)
    grade = {
        "space": "OKLab",
        "chroma_gain": round(gain, 5),
        "bias_a": round(float(np.clip(mean_a, -0.06, 0.06)), 5),
        "bias_b": round(float(np.clip(mean_b, -0.06, 0.06)), 5),
        "target_chroma_mean": round(target_chroma, 5),
        "canonical_grid_mean_chroma": round(canonical["mean_chroma"], 5),
        "fit_formula": "chroma_gain = target_chroma_mean / canonical_grid_mean_chroma",
    }
    tone = _tone_curve(summary.get("luminance_percentiles", {}))
    fog = _fit_fog(summary)
    grain, vignette = _fit_grain_vignette(summary)
    source = metrics.get("source", {})
    return {
        "schema_version": PROFILE_SCHEMA_VERSION,
        "profile_id": profile_id,
        "profile_version": PROFILE_VERSION,
        "review_status": "proposed",
        "created": created,
        "provenance": {
            "kind": "agent-fit",
            "source": source_label,
            "measurement_label": metrics.get("label"),
            "measurement_tool_version": metrics.get("tool_version"),
            "source_video_sha256": source.get("sha256", ""),
            "frames_analyzed": len(metrics.get("frames", [])),
            "frame_filter": frame_filter,
            "notes": "Fit to reference-game measurements; no game frame or asset is stored.",
        },
        "palette": {
            "method": "OKLab k-means",
            "swatches": palette.get("swatches", []),
        },
        "grade": {"tone_curve": tone, **grade},
        "lut": build_lut(LUT_SIZE, tone, grade),
        "fog": fog,
        "grain": grain,
        "vignette": vignette,
        "bloom_estimate": {
            "measured_halo": summary.get("bloom_halo"),
            "bright_fraction": summary.get("bright_fraction"),
            "applied_in_prototype": False,
            "note": "measured only; prototype applies LUT/tone/fog/grain/vignette",
        },
        "section_overrides": [
            {
                "section_id": section["section_id"],
                "start_seconds": section["start_seconds"],
                "end_seconds": section["end_seconds"],
                "dominant_hue_degrees": section.get("dominant_hue_degrees"),
                "dominant_hue_shift_degrees": section.get("dominant_hue_shift_degrees"),
                "mean_luma": section.get("mean_luma"),
                "cct_kelvin_median": section.get("cct_kelvin_median"),
                "warm_cool_index": section.get("warm_cool_index"),
                "saturation_mean": section.get("saturation_mean"),
                "oklab_chroma_mean": section.get("oklab_chroma_mean"),
                "vignette_index": section.get("vignette_index"),
                "outer_to_center_ratio": section.get("outer_to_center_ratio"),
                "grain_sigma": section.get("grain_sigma"),
                "bloom_halo": section.get("bloom_halo"),
                "palette": section.get("palette", {}).get("swatches", []),
            }
            for section in metrics.get("sections", [])
        ],
        "atmosphere_mapping_proposal": {
            "light": "map mean_luma/tone_curve to light.level_tier + intensity_0_1",
            "fog": "fog.color_hex/color_rgb01 and fog.density to environment fog; section override wins",
            "palette": "apply lut to surface albedo as a post-ingest material pass, not baked asset replacement",
            "grain_vignette": "psx post-process presentation parameters; per-section override allowed",
        },
    }


def apply_profile_to_rgb01(
    rgb01: np.ndarray,
    profile: dict,
    vignette: bool = True,
    grain: bool = False,
    seed: int = 417,
) -> np.ndarray:
    """Apply the fitted LUT plus optional screen vignette/grain (Python control)."""
    graded = sample_lut(rgb01, profile["lut"])
    if vignette:
        height, width = graded.shape[:2]
        y = np.linspace(-1.0, 1.0, height)[:, None]
        x = np.linspace(-1.0, 1.0, width)[None, :]
        radius = np.sqrt(x * x + y * y) / math.sqrt(2.0)
        params = profile["vignette"]
        edge = np.clip((radius - params["radius"]) / max(params["softness"], 1e-3), 0.0, 1.0)
        factor = 1.0 - params["strength_0_1"] * edge
        graded = np.clip(graded * factor[..., None], 0.0, 1.0)
    if grain and float(profile["grain"]["sigma_luma"]) > 0.0:
        rng = np.random.default_rng(seed)
        noise = rng.normal(0.0, float(profile["grain"]["sigma_luma"]), graded.shape[:2])
        graded = np.clip(graded + noise[..., None], 0.0, 1.0)
    return graded


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    fit = sub.add_parser("fit")
    fit.add_argument("--metrics", type=Path, required=True)
    fit.add_argument("--out", type=Path, required=True)
    fit.add_argument("--profile-id", default="aesthetic_profile_v0_1_0")
    fit.add_argument("--source-label", required=True)
    fit.add_argument("--created", default="2026-12-16")
    fit.add_argument("--max-black-fraction", type=float, default=None)
    apply = sub.add_parser("apply-image")
    apply.add_argument("--profile", type=Path, required=True)
    apply.add_argument("--image", type=Path, required=True)
    apply.add_argument("--out", type=Path, required=True)
    apply.add_argument("--no-vignette", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    if args.command == "fit":
        metrics = json.loads(args.metrics.read_text(encoding="utf-8"))
        profile = fit_profile(
            metrics, args.profile_id, args.source_label, args.created,
            max_black_fraction=args.max_black_fraction,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(profile, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {args.out} profile={args.profile_id}")
        return 0
    profile = json.loads(args.profile.read_text(encoding="utf-8"))
    rgb01 = np.asarray(Image.open(args.image).convert("RGB"), dtype=np.float64) / 255.0
    result = apply_profile_to_rgb01(rgb01, profile, vignette=not args.no_vignette)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(np.round(result * 255.0), 0, 255).astype(np.uint8), mode="RGB").save(args.out)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
