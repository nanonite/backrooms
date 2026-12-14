#!/usr/bin/env python3
"""Stage 1: isolate sampling, support and fusion on four training views."""

from __future__ import annotations

import dense_common as common
import dense_scoring as scoring
import numpy as np
import stage1_mesh as mesh_tools
import stage1_support as support_tools
import stage1_tsdf as tsdf_tools


def _segment_masks(
    setup: dict, prepared: dict, low: float, high: float
) -> tuple[np.ndarray, np.ndarray]:
    labels = setup["labels"]
    label_mask = (
        labels["wall"]
        & labels["reserved"]
        & (labels["station"] >= low)
        & (labels["station"] < high)
    )
    trial_station = labels["station"][prepared["positions"]]
    trial_mask = (trial_station >= low) & (trial_station < high)
    return label_mask, trial_mask


def _evaluate_arm(
    name: str,
    mesh: dict,
    setup: dict,
    prepared: dict,
    bundle: dict,
    reg: dict,
    adapter: dict,
    tolerance: float,
    label_mask: np.ndarray,
    trial_mask: np.ndarray,
    mesh_for_source=None,
) -> dict:
    evaluation = scoring.evaluate_mesh(
        mesh,
        setup,
        prepared,
        bundle,
        reg,
        adapter,
        tolerance,
        mesh_for_source=mesh_for_source,
    )
    segment = scoring.summarise_scope(evaluation, setup, label_mask, trial_mask)
    full = scoring.summarise_scope(evaluation, setup, None, None)
    return {
        "name": name,
        "segment": segment,
        "full": {
            "bias": full["bias"]["summary"],
            "transfer_all": full["transfer"]["all"],
        },
        "mesh": evaluation["mesh"],
        "_evaluation": evaluation,
    }


def _compact(arm: dict) -> dict:
    return {
        "name": arm["name"],
        "mesh": arm["mesh"],
        "segment_bias": arm["segment"]["bias"]["summary"],
        "segment_bias_bins": arm["segment"]["bias"]["bins"],
        "segment_transfer": arm["segment"]["transfer"],
        "full_bias": arm["full"]["bias"],
        "full_transfer_all": arm["full"]["transfer_all"],
    }


def _mesh_summary(arm: dict) -> dict:
    return arm["mesh"]


def _tsdf_fold_builder(frames: list[dict], support: dict):
    cache: dict[int | None, dict] = {}
    frame_ids = {frame["frame"] for frame in frames}

    def build(exclude: int | None) -> dict:
        key = exclude if exclude in frame_ids else None
        if key not in cache:
            cache[key] = tsdf_tools.fuse_tsdf(frames, support, exclude=key)
        return cache[key]

    def for_source(frame: int) -> dict:
        return build(frame)

    return build, for_source


def run() -> dict:
    bundle = common.load_bundle()
    reg = common.registration(bundle)
    adapter = common.grid_adapter()
    setup = scoring.setup()
    prepared = scoring.prepare_trials(setup, bundle)
    selection = mesh_tools.select_training_views(bundle, reg)
    frame_indices = selection["indices"]
    low, high = selection["segment_station_m"]
    label_mask, trial_mask = _segment_masks(setup, prepared, low, high)
    jump = mesh_tools.training_jump_threshold(
        bundle, reg, selection["training_frame_indices"]
    )
    frames = [
        mesh_tools.load_surface_frame(bundle, reg, index, jump["threshold_m"])
        for index in frame_indices
    ]
    tolerance_stats = support_tools.estimate_axial_tolerance(frames)
    tolerance = tolerance_stats["tolerance_m"]

    # Stage 1.1 sampling comparison.
    raw_stride6_control = mesh_tools.build_depth_mesh(
        frames, stride=6, jump_filter=False
    )
    raw_stride6 = mesh_tools.build_depth_mesh(frames, stride=6, jump_filter=True)
    raw_native = mesh_tools.build_depth_mesh(frames, stride=1, jump_filter=True)
    step1 = {}
    for name, mesh in (
        ("raw_stride6_control", raw_stride6_control),
        ("raw_stride6_filtered", raw_stride6),
        ("raw_native_filtered", raw_native),
    ):
        step1[name] = _evaluate_arm(
            name,
            mesh,
            setup,
            prepared,
            bundle,
            reg,
            adapter,
            tolerance,
            label_mask,
            trial_mask,
        )
    native_vs_six = scoring.advance_gate(
        step1["raw_native_filtered"]["segment"],
        step1["raw_stride6_filtered"]["segment"],
    )
    reference_stride = 1 if native_vs_six["advance"] else 6
    reference_name = (
        "raw_native_filtered" if native_vs_six["advance"] else "raw_stride6_filtered"
    )

    # Stage 1.2 masks and multi-view support at the frozen reference grid.
    support = support_tools.compute_support(frames, reference_stride, tolerance)
    raw_reference = mesh_tools.build_depth_mesh(
        frames, stride=reference_stride, jump_filter=False
    )
    masks_only = support_tools.mesh_from_support(frames, support, mask_only=True)
    support_mesh = support_tools.mesh_from_support(frames, support, mask_only=False)
    step2 = {}
    for name, mesh in (
        ("raw_reference_control", raw_reference),
        ("masks_only", masks_only),
        ("support", support_mesh),
    ):
        step2[name] = _evaluate_arm(
            name,
            mesh,
            setup,
            prepared,
            bundle,
            reg,
            adapter,
            tolerance,
            label_mask,
            trial_mask,
        )
    masks_vs_raw = scoring.advance_gate(
        step2["masks_only"]["segment"],
        step2["raw_reference_control"]["segment"],
    )
    support_vs_raw = scoring.advance_gate(
        step2["support"]["segment"],
        step2["raw_reference_control"]["segment"],
    )

    # Stage 1.3 sparse projective TSDF over supported samples.
    build_tsdf, mesh_for_source = _tsdf_fold_builder(frames, support)
    full_tsdf = build_tsdf(None)
    common.RUNTIME.mkdir(parents=True, exist_ok=True)
    tsdf_derivative = common.RUNTIME / "stage1_tsdf_full.npz"
    np.savez_compressed(
        tsdf_derivative,
        triangles=full_tsdf["triangles"].astype(np.float32),
        supported=full_tsdf["supported"],
        source_masks=full_tsdf["source_masks"],
        spread_m=full_tsdf["spread_m"],
        face_normals=full_tsdf["face_normals"].astype(np.float32),
    )
    step3 = _evaluate_arm(
        "tsdf_2cm_trunc6cm",
        full_tsdf,
        setup,
        prepared,
        bundle,
        reg,
        adapter,
        tolerance,
        label_mask,
        trial_mask,
        mesh_for_source=mesh_for_source,
    )
    tsdf_vs_raw = scoring.advance_gate(
        step3["segment"],
        step2["raw_reference_control"]["segment"],
    )
    tsdf_vs_support = scoring.advance_gate(
        step3["segment"],
        step2["support"]["segment"],
    )
    raw_median = step2["raw_reference_control"]["segment"]["bias"]["summary"].get(
        "median_abs_m", 9.0
    )
    tsdf_median = step3["segment"]["bias"]["summary"].get("median_abs_m", 0.0)
    raw_p95 = step2["raw_reference_control"]["segment"]["bias"]["summary"].get(
        "p95_abs_m", 9.0
    )
    tsdf_p95 = step3["segment"]["bias"]["summary"].get("p95_abs_m", 0.0)
    detail_lost = bool(tsdf_median > raw_median + 0.01 or tsdf_p95 > raw_p95 + 0.02)
    truncation_check = {
        "detail_lost": detail_lost,
        "criterion": "TSDF median_abs worsens >1 cm or p95 worsens >2 cm vs raw",
        "raw_median_abs_m": raw_median,
        "tsdf_median_abs_m": tsdf_median,
        "raw_p95_abs_m": raw_p95,
        "tsdf_p95_abs_m": tsdf_p95,
        "ran_1cm_3cm": False,
        "note": "1/3 cm truncation rerun only required if detail was lost",
    }

    arms = {
        "raw_stride6_control": step1["raw_stride6_control"],
        "raw_stride6_filtered": step1["raw_stride6_filtered"],
        "raw_native_filtered": step1["raw_native_filtered"],
        "raw_reference_control": step2["raw_reference_control"],
        "masks_only": step2["masks_only"],
        "support": step2["support"],
        "tsdf": step3,
    }
    retention = {
        "native_vs_stride6": native_vs_six,
        "masks_vs_raw": masks_vs_raw,
        "support_vs_raw": support_vs_raw,
        "tsdf_vs_raw": tsdf_vs_raw,
        "tsdf_vs_support": tsdf_vs_support,
    }
    best_name = "raw_reference_control"
    for candidate, gate_key in (
        ("tsdf", "tsdf_vs_raw"),
        ("support", "support_vs_raw"),
        ("masks_only", "masks_vs_raw"),
    ):
        if retention[gate_key]["advance"]:
            best_name = candidate
            break
    best = arms[best_name]
    geometry = scoring.geometry_go(best["_evaluation"], setup)
    all_station_bias_kept = _station_bias_kept(arms, setup, label_mask)
    decision = {
        "frozen_reference_stride": reference_stride,
        "frozen_reference_arm": reference_name,
        "retained_filtered_arm": best_name,
        "failed_advance_retains_unfiltered": bool(
            not masks_vs_raw["advance"] and not support_vs_raw["advance"]
        ),
        "all_arms_keep_station_bias": all_station_bias_kept,
        "next_step_if_bias_kept": (
            "training-only shape correction or model comparison before atlas work"
        ),
        "geometry_go_against_0p05m": geometry["geometry_go"],
        "geometry_checks": geometry["checks"],
        "go_no_go": "go" if geometry["geometry_go"] else "no-go",
    }
    payload = {
        "schema_version": 1,
        "issue": 407,
        "stage": "1",
        "status": "sampling, support and TSDF on four training views",
        "labels": {
            "hash": setup["hash"],
            "hash_matches_400": setup["hash"].startswith("14c96555"),
            "reserved_wall": int(
                (setup["labels"]["wall"] & setup["labels"]["reserved"]).sum()
            ),
            "segment_labels": int(label_mask.sum()),
            "segment_trials": int(trial_mask.sum()),
            "all_trials": prepared["count"],
        },
        "selection": selection,
        "segment": {
            "station_bounds_m": [low, high],
            "label_mask_points": int(label_mask.sum()),
            "trial_mask_count": int(trial_mask.sum()),
        },
        "jump_threshold": jump,
        "training_depth_tolerance": tolerance_stats,
        "step1_sampling": {
            "arms": {name: _compact(arm) for name, arm in step1.items()},
            "native_vs_stride6_gate": native_vs_six,
        },
        "support": {
            "parameters": {
                "stride": reference_stride,
                "tolerance_m": tolerance,
                "parallax_min_deg": support_tools.PARALLAX_MIN_DEG,
                "roundtrip_max_px": support_tools.ROUNDTRIP_MAX_PX,
                "near_duplicate_baseline_m": support_tools.NEAR_DUPLICATE_BASELINE_M,
                "confidence_drop_fraction": mesh_tools.CONFIDENCE_DROP_FRACTION,
                "grazing_cos_min": mesh_tools.GRAZING_COS_MIN,
                "jump_threshold_m": jump["threshold_m"],
            },
            "view_clusters": support["view_clusters"],
            "frames": {
                str(key): {
                    "stats": value["stats"],
                    "pairs": value["pairs"],
                }
                for key, value in support["frames"].items()
            },
        },
        "step2_masks_and_support": {
            "arms": {name: _compact(arm) for name, arm in step2.items()},
            "masks_vs_raw_gate": masks_vs_raw,
            "support_vs_raw_gate": support_vs_raw,
        },
        "step3_tsdf": {
            "metadata": full_tsdf["metadata"],
            "derived_mesh_npz": {
                "path": str(tsdf_derivative),
                "per_face_fields": [
                    "source_masks",
                    "spread_m",
                    "face_normals",
                    "supported",
                ],
            },
            "arm": _compact(step3),
            "tsdf_vs_raw_gate": tsdf_vs_raw,
            "tsdf_vs_support_gate": tsdf_vs_support,
            "truncation_check": truncation_check,
        },
        "decision": decision,
        "geometry_go": geometry,
        "operator_approved": False,
    }
    return payload


def _station_bias_kept(arms: dict, setup: dict, label_mask: np.ndarray) -> bool:
    _ = setup, label_mask
    arm_names = ("raw_reference_control", "masks_only", "support", "tsdf")
    per_arm = {}
    for name in arm_names:
        bins = arms[name]["segment"]["bias"]["bins"]["station"]
        per_arm[name] = {
            station: record.get("median_signed_m")
            for station, record in bins.items()
            if record.get("points", 0) > 0 and record.get("median_signed_m") is not None
        }
    station_sets = [
        set(per_arm["raw_reference_control"]),
    ]
    common_stations = set.intersection(*[set(values) for values in per_arm.values()])
    _ = station_sets
    return bool(
        common_stations
        and any(
            abs(per_arm[name][station]) > 0.05
            for station in common_stations
            for name in arm_names
        )
        and all(
            any(abs(per_arm[name][station]) > 0.05 for station in common_stations)
            for name in arm_names
        )
    )


if __name__ == "__main__":
    payload = run()
    common.write_json(common.PROVENANCE / "stage1.json", payload)
    print(
        "STAGE1 "
        f"stride={payload['decision']['frozen_reference_stride']} "
        f"retained={payload['decision']['retained_filtered_arm']} "
        f"go_no_go={payload['decision']['go_no_go']} "
        f"median={payload['step2_masks_and_support']['arms']['raw_reference_control']['segment_bias'].get('median_abs_m')}"
    )
