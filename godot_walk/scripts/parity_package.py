"""Assemble #373's versioned operator walk package from saved receipts.

The package is a directory a reviewer can hand to an operator without reading
the pipeline source: launch command, controls and reset, asset hashes and
provenance, alignment and scale status, spawn and eye height, shell and
traversal receipts (including probe skips), and the matched A/B captures. This
module only reads receipts and writes JSON; it never writes a catalog entry,
changes a room, or runs a pipeline stage.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_SCHEMA = "operator_walk_package_v1"
PACKAGE_VERSION = "1.0.0"
EYE_HEIGHT_M = 1.10
HEAD_OFFSET_M = 0.50
SPEED_MPS = 4.0

PROBE_LINE = re.compile(
    r"probe (?P<name>\w+): ran (?P<ran>[\d.]+) m, stopped (?P<stopped>[\d.]+) m "
    r"from the planned face at \[(?P<face>[^\]]+)\] \(tolerance (?P<tolerance>[\d.]+) m\)"
)
SKIP_LINE = re.compile(r"SKIP \[probe (?P<name>\w+)\]: (?P<reason>.+)")
ROUTE_LINE = re.compile(
    r"(?P<name>route_outbound|route_inbound|boundary_out|boundary_back): "
    r"\d+ legs, (?P<metres>[\d.]+) m, floor support (?P<support>[\d.]+)%"
)
OK_LINE = "OK: traversal verified"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def record(path: Path) -> dict[str, Any]:
    path = Path(path)
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
    }


def load(path: Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text())


def canonical_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(canonical).hexdigest()


def as_built_section(log_text: str) -> str:
    """Return only the good-scene block; the negative cases repeat the probes."""
    marker = "== as_built"
    start = log_text.find(marker)
    if start == -1:
        return log_text
    block = log_text[start + len(marker):]
    end = block.find("\n== ")
    return block if end == -1 else block[:end]


def traversal_facts(log_text: str) -> dict[str, Any]:
    """Pull the measured route, floor support and probe outcomes out of a log."""
    facts: dict[str, Any] = {
        "passed": OK_LINE in log_text,
        "routes": {},
        "probes": [],
        "probe_skips": [],
    }
    section = as_built_section(log_text)
    for match in ROUTE_LINE.finditer(section):
        facts["routes"][match.group("name")] = {
            "metres": float(match.group("metres")),
            "floor_support_pct": float(match.group("support")),
        }
    for match in PROBE_LINE.finditer(section):
        facts["probes"].append(
            {
                "name": match.group("name"),
                "travel_m": float(match.group("ran")),
                "stop_error_m": float(match.group("stopped")),
                "planned_face_m": [
                    float(value) for value in match.group("face").split(",")
                ],
                "tolerance_m": float(match.group("tolerance")),
            }
        )
    for match in SKIP_LINE.finditer(section):
        facts["probe_skips"].append(
            {"name": match.group("name"), "reason": match.group("reason").strip()}
        )
    return facts


def _route_provenance(route_record_path: Path, verification: dict, scene_manifest: dict) -> dict:
    provenance: dict[str, Any] = {
        "route_record": str(route_record_path),
        "route_record_sha256": sha256_file(route_record_path) if route_record_path.is_file() else "",
        "source_sha256": verification.get("source_sha256", ""),
        "scene_ply_sha256": verification.get("scene_ply_sha256", ""),
        "gaussian_count": verification.get("gaussian_count"),
        "source_video": scene_manifest.get("source_video", ""),
        "source_video_sha256": scene_manifest.get("source_video_sha256", ""),
    }
    if not route_record_path.is_file():
        return provenance
    route = load(route_record_path)
    selected = route.get("routes", [{}])[0]
    sparse = selected.get("sparse_model", "")
    provenance.update(
        {
            "seed": selected.get("seed"),
            "train_steps": selected.get("train", {}).get("steps"),
            "train_seconds": selected.get("train", {}).get("seconds"),
            "sparse_model": sparse,
            "sparse_model_sha256": route.get("input_evidence", {})
            .get("labels", {})
            .get("vggt", {})
            .get("sparse_sha256", {}),
            "frame_set_sha256": route.get("frame_set", {}).get("frame_set_sha256", ""),
            "frame_count": route.get("frame_set", {}).get("count"),
            "route_label": route.get("route_label", ""),
        }
    )
    return provenance


def route_package(
    label: str,
    route_evidence: Path,
    asset_dir: Path,
    scene_res: str,
    capture_manifests: list[Path],
    log_path: Path | None = None,
) -> dict[str, Any]:
    alignment = load(route_evidence / "alignment_manifest.json")
    traversal = load(route_evidence / "traversal_manifest.json")
    verification = load(route_evidence / "verification.json")
    scene_manifest = load(route_evidence / "scene_manifest.json")
    log_path = Path(log_path) if log_path is not None else route_evidence / "traversal_run.log"
    log_text = log_path.read_text()
    facts = traversal_facts(log_text)

    scene_name = alignment["scene_id"]
    spawn = traversal["spawn"]
    player_origin = [float(value) for value in spawn["player_origin_m"]]
    floor_surface = float(spawn["floor_surface_m"])
    eye_height = player_origin[1] + HEAD_OFFSET_M
    collision = asset_dir / "collision" / f"{scene_name}.collision.glb"
    route_record_path = Path(verification.get("route_record", ""))
    scale_reference = alignment.get("scale_reference", {})
    cameras = alignment.get("cameras", {})

    return {
        "label": label,
        "candidate_identity": verification.get("scene_ply_sha256", ""),
        "scene": {
            "res_path": scene_res,
            "asset_dir": str(asset_dir),
            "scene_file": record(asset_dir / f"{scene_name}.tscn"),
        },
        "assets": {
            "splat": record(asset_dir / "scene.ply"),
            "collision": record(collision),
            "alignment_manifest": record(asset_dir / "alignment_manifest.json"),
            "traversal_manifest": record(asset_dir / "traversal_manifest.json"),
            "scene_manifest": record(asset_dir / "scene_manifest.json"),
            "splat_count": alignment.get("splat_bounds", {}).get("splat_count"),
        },
        "provenance": _route_provenance(route_record_path, verification, scene_manifest),
        "alignment": {
            "metres_per_unit": alignment["ply_to_world"]["metres_per_unit"],
            "height_axis": alignment["ply_to_world"]["up_axis"],
            "floor_m": alignment["collider"]["floor_height"],
            "ceiling_m": alignment["collider"]["ceiling_height"],
            "clear_height_m": round(
                float(alignment["collider"]["ceiling_height"])
                - float(alignment["collider"]["floor_height"]),
                4,
            ),
            "walls_measured": scene_manifest.get("walls_measured", False),
            "scale_kind": scale_reference.get("kind"),
            "scale_quantity": scale_reference.get("quantity"),
            "scale_raw_units": scale_reference.get("raw_units"),
            "scale_target_metres": scale_reference.get("target_metres"),
            "scale_reason": scale_reference.get("reason", ""),
            "camera_count": cameras.get("count"),
            "camera_world_min": cameras.get("world_min"),
            "camera_world_max": cameras.get("world_max"),
            "camera_height_min_m": cameras.get("height_min_m"),
            "camera_height_max_m": cameras.get("height_max_m"),
        },
        "spawn": {
            "marker_m": spawn["marker_m"],
            "player_origin_m": player_origin,
            "floor_surface_m": floor_surface,
            "eye_height_m": round(eye_height, 6),
            "eye_above_floor_m": round(eye_height - floor_surface, 6),
            "heading": (
                "the staged Player carries an identity rotation, so its first view "
                "faces world -Z, across the reconstructed lane; the operator must "
                "turn about 90 degrees to look along it"
            ),
        },
        "traversal": {
            "passed": facts["passed"],
            "fact_source": str(log_path),
            "routes": facts["routes"],
            "probes": facts["probes"],
            "probe_skips": facts["probe_skips"],
            "plan_probe_notes": traversal.get("probe_notes", {}),
            "probe_stop_measure": traversal.get("probe_stop_measure", "two_dimensional"),
        },
        "captures": [record(path) for path in capture_manifests],
    }


def package_document(
    routes: dict[str, dict[str, Any]],
    *,
    generated_at_utc: str,
    captures_root: str,
    pose_record: dict[str, Any],
) -> dict[str, Any]:
    document: dict[str, Any] = {
        "schema": PACKAGE_SCHEMA,
        "package_version": PACKAGE_VERSION,
        "issue": 373,
        "generated_at_utc": generated_at_utc,
        "review_state": "operator_decision_pending",
        "scope": (
            "step 1 only: matched captures and a standalone walk package; no repair, "
            "no retraining, no hybrid, no cleanup and no #369"
        ),
        "eye_height_m": EYE_HEIGHT_M,
        "captures_root": captures_root,
        "poses": pose_record,
        "launch": {
            "command_template": (
                "godot4 --path godot_walk --rendering-driver vulkan "
                "--resolution 1920x1080 {scene_res}"
            ),
            "note": (
                "the staged assets are local to this workspace and are ignored by git; "
                "verify the hashes in this package before walking"
            ),
        },
        "controls": {
            "move": "W A S D",
            "look": "mouse",
            "release_mouse": "Esc",
            "recapture_mouse": "click",
            "walk_speed_mps": SPEED_MPS,
            "jump": "none implemented in the production player",
            "reset": (
                "no in-scene reset key: quit the process and relaunch to respawn at "
                "the traversal spawn marker"
            ),
        },
        "review_route": (
            "spawn, turn both ways, walk out and back along the lane, hug a wall, "
            "try the north opening, then compare against the library-room captures"
        ),
        "operator_decision": {
            "status": "pending",
            "write_here": "record the decision against the candidate_identity hashes",
        },
        "routes": routes,
    }
    document["content_sha256"] = canonical_sha256(document)
    return document


def hashes_document(paths: list[Path]) -> dict[str, Any]:
    entries = {}
    for path in sorted(set(paths)):
        if path.is_file():
            entries[str(path)] = sha256_file(path)
    return {
        "schema": "parity_package_hashes_v1",
        "algorithm": "sha256",
        "files": entries,
        "content_sha256": canonical_sha256(entries),
    }
