"""Build and check additive chain-4 T6 descriptors for the 15 admitted modules."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import template_validate as tv
from backfill_module_profiles import expected_profiles
from deterministic_json import (
    ROOT,
    canonical_bytes,
    repo_relative,
    sha256_file,
    write_deterministic,
)

PROFILE_VERSION = "module-profile-t6-0.3.0"
PROBE_RESULTS = Path("godot_walk/evidence/2026-11-11-issue-216/module_acoustics_probe_results.json")
EXTENSION_PROBE_RESULTS = Path(
    "godot_walk/evidence/2026-11-25-issue-308/"
    "module_acoustics_probe_results_chevron_v2.json"
)
WOODEN_PROBE_RESULTS = Path(
    "godot_walk/evidence/2026-11-27-issue-318/"
    "module_acoustics_probe_results_wooden.json"
)
CHEVRON_CORRIDOR_PROBE_RESULTS = Path(
    "godot_walk/evidence/2026-11-27-issue-317-chevron-pair/"
    "module_acoustics_probe_corridor.json"
)
CHEVRON_CROSS_PROBE_RESULTS = Path(
    "godot_walk/evidence/2026-11-27-issue-317-chevron-pair/"
    "module_acoustics_probe_cross.json"
)
PROBE_RESULTS_PATHS = (
    PROBE_RESULTS,
    EXTENSION_PROBE_RESULTS,
    WOODEN_PROBE_RESULTS,
    CHEVRON_CORRIDOR_PROBE_RESULTS,
    CHEVRON_CROSS_PROBE_RESULTS,
)
REVIEW_STATUS = "agent_proposed_draft_pending_operator_review"
PROBE_CEILING_NOTE = "Issue 216 headless probe; up-ray result is capped by the profile ceiling hint"
EXTENSION_PROBE_CEILING_NOTE = (
    "Issue 308 headless probe; same room-acoustic-probe 205 sample method as issue 216; "
    "up-ray result is capped by the profile ceiling hint"
)
WOODEN_PROBE_CEILING_NOTE = (
    "Issue 318 headless probe; same room-acoustic-probe 205 sample method as issue 216; "
    "up-ray result is capped by the profile ceiling hint"
)

# These are taste drafts grounded in accepted poetics and source descriptions.
# They do not claim operator or vision-model review.
DRAFTS: dict[str, dict[str, Any]] = {
    "godot_early_pocket_pass_through_v1": {"role": "through", "semantic": ["carpeted", "repetitive"], "sightline": ["occluded"], "mood": [0.20, 0.10, 0.25, 0.75, 0.10], "tags": ["quiet", "familiar"]},
    "godot_early_pocket_single_west_v1": {"role": "terminal", "semantic": ["carpeted", "single_socket"], "sightline": ["occluded"], "mood": [0.25, 0.15, 0.20, 0.70, 0.10], "tags": ["quiet", "enclosed"]},
    "godot_early_pocket_three_way_v1": {"role": "branch", "semantic": ["carpeted", "multi_socket"], "sightline": ["occluded"], "mood": [0.30, 0.15, 0.30, 0.65, 0.10], "tags": ["quiet", "choice"]},
    "godot_later_bay_column_bounded_v1": {"role": "terminal", "semantic": ["columns", "bounded"], "sightline": ["occluded"], "mood": [0.35, 0.20, 0.35, 0.60, 0.20], "tags": ["ordered", "interrupted_view"]},
    "godot_source_textured_large_room_hall_end_v1": {"role": "terminal", "semantic": ["large_room", "hall_opening", "columns"], "sightline": ["threshold_glimpse"], "mood": [0.40, 0.25, 0.55, 0.45, 0.25], "tags": ["spacious", "anticipatory"]},
    "godot_source_textured_large_room_v1": {"role": "terminal", "semantic": ["large_room", "hall_opening", "columns"], "sightline": ["threshold_glimpse"], "mood": [0.40, 0.25, 0.55, 0.45, 0.25], "tags": ["spacious", "anticipatory"]},
    "video_b9161c467ed2d30a_bill_viola_single_room_v1": {"role": "terminal", "semantic": ["domestic", "lit_vignette", "standalone"], "sightline": ["focused_view"], "mood": [0.45, 0.60, 0.65, 0.35, 0.75], "tags": ["intimate", "uncanny"]},
    "video_ccf9722164a0bdc8_debris_window_rock_room_v1": {"role": "terminal", "semantic": ["debris", "window_strip", "standalone"], "sightline": ["threshold_glimpse"], "mood": [0.75, 0.65, 0.60, 0.15, 0.80], "tags": ["unstable", "exposed"]},
    "video_ccf9722164a0bdc8_debris_window_rock_north_socket_v1": {"role": "terminal", "semantic": ["debris", "window_strip"], "sightline": ["threshold_glimpse"], "mood": [0.75, 0.65, 0.60, 0.15, 0.80], "tags": ["unstable", "exposed"]},
    "godot_gopro_industrial_hall_frame1097_v1": {"role": "terminal", "semantic": ["industrial_hall", "columns", "clerestory"], "sightline": ["long_view"], "mood": [0.55, 0.40, 0.55, 0.35, 0.45], "tags": ["monumental", "distant_light"]},
    "godot_gopro_industrial_hall_south_socket_v1": {"role": "terminal", "semantic": ["industrial_hall", "columns", "clerestory"], "sightline": ["long_view"], "mood": [0.55, 0.40, 0.55, 0.35, 0.45], "tags": ["monumental", "distant_light"]},
    "video_102caf53423018b7_chevron_corridor_v2_north_south_socket_v1": {"role": "through", "semantic": ["chevron_wall", "carpeted", "twin_socket"], "sightline": ["long_view"], "mood": [0.35, 0.30, 0.45, 0.55, 0.20], "tags": ["repetitive", "liminal"]},
}

STYLE_SEMANTIC = {
    "ceiling_slats": "ceiling_slats",
    "dark_carpet": "carpeted",
    "red_carpet": "carpeted",
    "sash_windows": "sash_windows",
    "synthetic_verdure": "synthetic_verdure",
    "wood_panelled_walls": "wood_panelled",
    "wooden_chairs": "wooden_chairs",
}


def derive_draft(poetics: dict[str, Any]) -> dict[str, Any]:
    """Derive a deterministic T6 taste draft from accepted, evidence-based poetics.

    #169 asks for automated, evidence-based classification. The two aesthetic
    axes and the accepted style tags are the evidence; the mapping below is a
    documented heuristic, not an operator or vision-model review. Mood scores
    stay labelled ``agent_proposed_draft_pending_operator_review`` by the schema.
    """
    block = poetics.get("poetics") or {}
    tags = [str(tag) for tag in block.get("style_tags", [])]
    apollonian = float(block.get("apollonian") or 0.5)
    dionysian = float(block.get("dionysian") or 0.5)
    socket_count = len(poetics.get("ports", {}).get("tested_sockets", [])) + len(
        poetics.get("ports", {}).get("untested_sockets", [])
    )
    aspect = float((poetics.get("shape") or {}).get("aspect") or 1.0)
    semantic = [STYLE_SEMANTIC.get(tag, tag) for tag in tags]
    if socket_count >= 2:
        role = "through"
    elif socket_count == 1:
        role = "terminal"
    else:
        role = "branch" if "multi_socket" in semantic else "terminal"
    if aspect >= 1.2:
        sightline = ["long_view"]
    elif "sash_windows" in semantic:
        sightline = ["threshold_glimpse"]
    else:
        sightline = ["focused_view"]
    mood = [
        round(0.20 + 0.40 * dionysian, 2),
        round(0.15 + 0.25 * dionysian, 2),
        round(0.30 + 0.40 * (1.0 - apollonian), 2),
        round(0.40 + 0.40 * apollonian, 2),
        round(0.10 + 0.60 * dionysian, 2),
    ]
    draft_tags = []
    if apollonian >= 0.6:
        draft_tags.append("ordered")
    if dionysian >= 0.4:
        draft_tags.append("unstable")
    if "synthetic_verdure" in semantic:
        draft_tags.append("synthetic")
    if not draft_tags:
        draft_tags.append("quiet")
    return {
        "role": role,
        "semantic": semantic,
        "sightline": sightline,
        "mood": mood,
        "tags": draft_tags,
    }


def _measurements(root: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    """Resolve each measured probe record and the file that carries it."""
    resolved: dict[str, tuple[Path, dict[str, Any]]] = {}
    for relative in PROBE_RESULTS_PATHS:
        document = json.loads((root / relative).read_text(encoding="utf-8"))
        for key, record in document["modules"].items():
            if key in resolved:
                raise ValueError(f"{key}: probe record is duplicated")
            resolved[key] = (relative, record)
    return resolved


def t6_path(base_path: Path) -> Path:
    if base_path.name.startswith("module_profile_v") and base_path.suffix == ".json":
        version = base_path.stem.removeprefix("module_profile_v")
        return base_path.with_name(f"module_profile_t6_v{version}.json")
    module_id = base_path.stem.rsplit("-v", 1)[0]
    version = base_path.stem.rsplit("-v", 1)[-1]
    return base_path.with_name(f"{module_id}-t6-v{version}.json")


def build_records(root: Path = ROOT) -> list[tuple[Path, dict[str, Any]]]:
    """Derive current-chain T6 files from current profiles and measurements."""
    measurements = _measurements(root)
    return [
        _record_for_profile(item.path, item.module_id, item.version, measurements, root)
        for item in expected_profiles(root)
    ]


def build_record_for_profile(
    profile_path: Path, root: Path = ROOT
) -> tuple[Path, dict[str, Any]]:
    """Derive one T6 file from the given profile, whatever chain token it carries."""
    measurements = _measurements(root)
    base = json.loads(profile_path.read_text(encoding="utf-8"))
    return _record_for_profile(
        profile_path, base["module_id"], base["version"], measurements, root
    )


def _record_for_profile(
    profile_path: Path,
    module_id: str,
    version: int,
    measurements: dict[str, tuple[Path, dict[str, Any]]],
    root: Path,
) -> tuple[Path, dict[str, Any]]:
    base = json.loads(profile_path.read_text(encoding="utf-8"))
    source = base["poetics_ref"]["path"]
    source_document = json.loads((root / source).read_text(encoding="utf-8"))
    draft = DRAFTS.get(module_id) or derive_draft(source_document)
    base_source = repo_relative(profile_path, root)
    poetics = base["shape"]
    key = f"{module_id}@{version}"
    probe_path, probe = measurements[key]
    probe_note = (
        EXTENSION_PROBE_CEILING_NOTE
        if probe_path == EXTENSION_PROBE_RESULTS
        else WOODEN_PROBE_CEILING_NOTE
        if probe_path == WOODEN_PROBE_RESULTS
        else PROBE_CEILING_NOTE
    )
    authored = lambda key, poetics=poetics, base_source=base_source: {
        "value": poetics[key],
        "status": "authored",
        "basis_status": "authored",
        "source": f"{base_source}#/shape/{key}",
    }
    measured_height = probe["metrics"]["ceiling_height_m"]
    exits = []
    for exit_record in base["exits"]:
        copied = dict(exit_record)
        copied["provenance"] = f"{source}; accepted ports and library index socket data"
        exits.append(copied)
    record = {
        "schema_version": 1,
        "profile_version": PROFILE_VERSION,
        "module_id": module_id,
        "base_profile": {"path": repo_relative(profile_path, root), "sha256": sha256_file(profile_path)},
        "template_ref": {"version": "generation-template-0.1.0", "path": "docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md", "sha256": sha256_file(root / "docs/GENERATIVE_MAP_TEMPLATE_PROPOSAL.md")},
        "ceiling_volume": {
            "ceiling_min_m": authored("ceiling_min_m"),
            "ceiling_max_m": authored("ceiling_max_m"),
            "ceiling_height_m": {
                "value": measured_height,
                "status": "measured",
                "basis_status": "measured",
                "tolerance": 0.000001,
                "source": f"{probe_path.as_posix()}#/modules/{key}/metrics/ceiling_height_m; {probe_note}",
            },
            "ceiling_kind": {
                "value": "beam_grid" if "beam" in " ".join(source_document["poetics"]["style_tags"]) or "grid_and_lamps" in source_document["poetics"]["style_tags"] else "unknown",
                "status": "authored",
                "basis_status": "authored",
                "source": f"{source}#/poetics/style_tags; ceiling-kind interpretation is a draft",
            },
            "volume_nominal_m3": {
                "value": base["shape"]["volume_nominal_m3"],
                "status": "derived",
                "basis_status": "authored",
                "derivation": "footprint area x authored maximum ceiling; nominal envelope heuristic",
                "source": f"{base_source}#/shape/area_m2; {base_source}#/shape/ceiling_max_m; authored inputs",
            },
            "volume_measured_m3": {
                "value": None,
                "status": "unmeasured",
                "basis_status": "unmeasured",
                "source": "No committed per-module volume measurement exists",
            },
        },
        "exits": exits,
        "roles": {"review_status": REVIEW_STATUS, "map_role": base["roles"]["map_role"], "form_role": base["roles"]["form_role"], "semantic_tags": draft["semantic"], "circulation_role": draft["role"], "sightline_tags": draft["sightline"]},
        "mood": {"review_status": REVIEW_STATUS, "tension": draft["mood"][0], "dread": draft["mood"][1], "curiosity": draft["mood"][2], "safety": draft["mood"][3], "anomaly": draft["mood"][4], "tags": draft["tags"], "evidence": [{"path": source, "sha256": sha256_file(root / source)}]},
    }
    return t6_path(profile_path), record


def validate_record(record: dict[str, Any], root: Path = ROOT) -> list[str]:
    return tv.module_profile_t6_errors(record, root)


def check(root: Path = ROOT) -> list[str]:
    errors = []
    expected = build_records(root)
    expected_paths = {path for path, _ in expected}
    existing = set(tv.module_profile_t6_paths(root))
    for path in sorted(expected_paths - existing):
        errors.append(f"{repo_relative(path, root)}: missing T6 sidecar")
    for path in sorted(existing - expected_paths):
        errors.append(f"{repo_relative(path, root)}: unexpected T6 sidecar")
    for path, draft in expected:
        if not path.is_file():
            continue
        try:
            actual = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            errors.append(f"{repo_relative(path, root)}: cannot read: {error}")
            continue
        errors.extend(f"{repo_relative(path, root)}: {error}" for error in validate_record(actual, root))
        if actual.get("base_profile") != draft["base_profile"] or actual.get("module_id") != draft["module_id"]:
            errors.append(f"{repo_relative(path, root)}: frozen base profile identity changed")
    return errors


def build(root: Path = ROOT) -> list[dict[str, str]]:
    results = []
    for path, record in build_records(root):
        status = write_deterministic(path, canonical_bytes(record))
        results.append({"path": repo_relative(path, root), "status": status})
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("build", "check"))
    args = parser.parse_args(argv)
    if args.command == "build":
        print(json.dumps(build(), indent=2))
        return 0
    errors = check()
    print(json.dumps({"valid": not errors, "errors": errors}, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
