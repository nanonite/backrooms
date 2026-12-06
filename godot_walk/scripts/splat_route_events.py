"""Append-only ledger events for the dual-route splat stage (#351).

``route.json`` is the machine-readable record; these events make the same run
visible to the source ledger without rewriting its history. Every helper goes
through :func:`register_video_sources.append_event`, which holds the source lock,
continues the sequence number and fsyncs before returning.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from register_video_sources import append_event
from video_source_library import ROOT

AUTHORIZED_EVENT = "splat_route_authorized"
STARTED_EVENT = "splat_route_started"
RESULT_EVENT = "splat_route_result"
CANDIDATE_BUILT_EVENT = "splat_room_candidate_built"
GODOT_VERIFIED_EVENT = "splat_godot_verified"

EXECUTION_GUARD_POLICY = {
    "min_ram_gib": 32.0,
    "min_free_vram_gib": 8.0,
    "dtype": "bf16",
    "depth_chunk": 4,
    "one_gpu_process_at_a_time": True,
    "stop_instead_of_retry_on_memory_shortfall": True,
}


def record_authorized(
    source_id: str,
    *,
    run_id: str,
    frame_set_sha256: str,
    routes: Sequence[str],
    guard_receipt: str,
    guard_receipt_sha256: str,
    root: Path = ROOT,
) -> None:
    append_event(
        source_id,
        AUTHORIZED_EVENT,
        {
            "run_id": run_id,
            "issue": "351",
            "routes": list(routes),
            "frame_set_sha256": frame_set_sha256,
            "guard_policy": dict(EXECUTION_GUARD_POLICY),
            "guard_receipt": guard_receipt,
            "guard_receipt_sha256": guard_receipt_sha256,
        },
        root,
    )


def record_started(
    source_id: str,
    *,
    run_id: str,
    route: str,
    frame_set_sha256: str,
    frames: int,
    guard_receipt: str,
    guard_receipt_sha256: str,
    root: Path = ROOT,
) -> None:
    append_event(
        source_id,
        STARTED_EVENT,
        {
            "run_id": run_id,
            "route": route,
            "frames": frames,
            "frame_set_sha256": frame_set_sha256,
            "guard_receipt": guard_receipt,
            "guard_receipt_sha256": guard_receipt_sha256,
        },
        root,
    )


def record_result(
    source_id: str,
    *,
    run_id: str,
    route: dict[str, Any],
    root: Path = ROOT,
) -> None:
    """Append the compact outcome of one route; the full record stays on disk."""
    evaluation = route.get("eval") or {}
    aggregate = evaluation.get("aggregate") or {}
    groups = evaluation.get("groups") or {}
    append_event(
        source_id,
        RESULT_EVENT,
        {
            "run_id": run_id,
            "route": route.get("route"),
            "status": route.get("status"),
            "registration_count": route.get("registered_frames"),
            "extracted_frames": route.get("extracted_frames"),
            "registration_fraction": route.get("registration_fraction"),
            "points3D": route.get("points3d"),
            "reprojection_error_px": route.get("reprojection_error_px"),
            "psnr": aggregate.get("psnr"),
            "ssim": aggregate.get("ssim"),
            "near": groups.get("near"),
            "far": groups.get("far"),
            "gaussian_count": route.get("gaussian_count"),
            "elapsed_seconds": route.get("elapsed_seconds"),
            "scene_ply": route.get("scene_ply"),
            "sparse_model": route.get("sparse_model"),
            "dataparser_transforms": route.get("dataparser_transforms"),
            "skip_reason": route.get("skip_reason"),
        },
        root,
    )


def record_candidate_built(
    source_id: str,
    *,
    run_id: str,
    candidate: dict[str, Any],
    root: Path = ROOT,
) -> None:
    """Append the staged-scene receipt for one route (#352).

    Kept to the identities an operator needs to find the candidate again: the
    scene name, the staged scene path, the alignment/collision/traversal/scene
    manifest hashes and the route. The full record stays in the evidence dir.
    """
    append_event(
        source_id,
        CANDIDATE_BUILT_EVENT,
        {
            "run_id": run_id,
            "issue": "352",
            "candidate_id": candidate.get("candidate_id"),
            "route": candidate.get("route"),
            "clip": candidate.get("clip"),
            "scene_path": candidate.get("scene_path"),
            "alignment_manifest_sha256": candidate.get("alignment_manifest_sha256"),
            "collision_glb_sha256": candidate.get("collision_glb_sha256"),
            "traversal_manifest_sha256": candidate.get("traversal_manifest_sha256"),
            "scene_manifest_sha256": candidate.get("scene_manifest_sha256"),
        },
        root,
    )


def record_godot_verified(
    source_id: str,
    *,
    run_id: str,
    candidate: dict[str, Any],
    verification: dict[str, Any],
    root: Path = ROOT,
) -> None:
    """Append the Godot-end verdict for one route (#352)."""
    append_event(
        source_id,
        GODOT_VERIFIED_EVENT,
        {
            "run_id": run_id,
            "issue": "352",
            "candidate_id": candidate.get("candidate_id"),
            "route": candidate.get("route"),
            "loads": verification.get("loads"),
            "collision_passed": verification.get("collision_passed"),
            "traversal_passed": verification.get("traversal_passed"),
            "outcome": verification.get("outcome"),
            "splat_count": verification.get("splat_count"),
            "frames_per_second": verification.get("frames_per_second"),
            "video_memory_bytes": verification.get("video_memory_bytes"),
            "render_capture_sha256": verification.get("render_capture_sha256"),
            "capture_manifest": verification.get("capture_manifest"),
            "failed_checks": verification.get("failed_checks", []),
            "engine_version": verification.get("engine_version"),
        },
        root,
    )
