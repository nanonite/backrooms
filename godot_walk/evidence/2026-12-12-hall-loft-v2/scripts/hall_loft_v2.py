#!/usr/bin/env python3
"""Shared derivation for the #406 industrial-hall-loft-v2 candidate.

The task is a *new version* of the #383 second-source hall loft.  The #405
audit found that every committed VGGT-derived loft inverted the OpenCV
world-to-camera pose with a transposed rotation, produced corrected receipts
under ``opencv_world_to_camera``, and proposed a convention-fixed hall
replacement.  This module turns those receipts into the room files:

* ``geometry_spec.json`` comes from the **unchanged** #383 generator
  (``generate_general_loft_spec.py``) with only its three measurement inputs
  swapped for the #405 ``*_opencv.json`` receipts;
* ``general_loft_mesh.gd`` is the generic #383 builder, copied byte-for-byte
  (it reads the spec, so it must not diverge);
* ``room.gd``, ``room.tscn`` and ``test_room.gd`` are the v1 files with an
  enumerated set of path/identity replacements plus three v2 provenance
  metadata lines;
* the texture sheets and their manifest are copied from v1 with only the
  manifest's room path rewritten.

Nothing here writes into v1, the catalog or any frozen file.  Every
transformation is reversible and re-derived by ``verify_v2.py`` and the
pytest suite, so the only difference between v1 and v2 is the assembled
station table plus the recorded provenance.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "godot_walk/evidence/2026-12-12-hall-loft-v2"
AUDIT = ROOT / "godot_walk/evidence/2026-12-12-vggt-convention-audit"
GENERALIZE = ROOT / "godot_walk/evidence/2026-12-09-measured-loft-generalize"
GENERATOR_PATH = GENERALIZE / "scripts/generate_general_loft_spec.py"
AUDIT_REPORT = AUDIT / "REPORT.md"
SOURCE_ROOT = ROOT / "godot_walk/source_library/sources/video-ccf9722164a0bdc8"
V1_ROOM = SOURCE_ROOT / "rooms/industrial-hall-loft-v1"
V2_ROOM = SOURCE_ROOT / "rooms/industrial-hall-loft-v2"
MEASUREMENTS = AUDIT / "measurement/hall"
V1_LEDGER = GENERALIZE / "provenance/pinned_hashes.json"
CATALOG = ROOT / "godot_walk/room_catalog/catalog.json"
SOURCE_MANIFEST = SOURCE_ROOT / "source_manifest-v3.json"

V1_ID = "industrial-hall-loft-v1"
V2_ID = "industrial-hall-loft-v2"
V1_ROOM_ID = "industrial_hall_loft_v1"
V2_ROOM_ID = "industrial_hall_loft_v2"
CONVENTION = "opencv_world_to_camera"

RECEIPTS = {
    "a": MEASUREMENTS / "A_opencv.json",
    "b": MEASUREMENTS / "B_opencv.json",
    "agreement": MEASUREMENTS / "agreement_opencv.json",
}
LEGACY_RECEIPTS = {
    "a": GENERALIZE / "measurement/A.json",
    "b": GENERALIZE / "measurement/B.json",
    "agreement": GENERALIZE / "measurement/agreement.json",
}
TEXTURE_FILES = (
    "ceiling_sheet.png",
    "floor_sheet.png",
    "wall_section_sheet.png",
    "swatch_atlas_manifest.json",
)


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def relative(path: Path) -> str:
    return str(Path(path).resolve().relative_to(ROOT))


def import_generator():
    """Load the #383 generator by path, without depending on sys.path order."""
    spec = importlib.util.spec_from_file_location(
        "generate_general_loft_spec_383", GENERATOR_PATH
    )
    if spec is None or spec.loader is None:
        raise SystemExit(f"cannot load the #383 generator: {GENERATOR_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _point_generator_at(
    generator, receipts: dict[str, Path], candidate_id: str
) -> None:
    generator.MEASUREMENT_A = receipts["a"]
    generator.MEASUREMENT_B = receipts["b"]
    generator.AGREEMENT = receipts["agreement"]
    generator.CANDIDATE_ID = candidate_id


def raw_spec(receipts: dict[str, Path], candidate_id: str) -> dict:
    """Run the unmodified #383 spec builder against one receipt set."""
    generator = import_generator()
    _point_generator_at(generator, receipts, candidate_id)
    return generator.build_spec()


def serialise(spec: dict) -> bytes:
    return (json.dumps(spec, indent=2, sort_keys=True) + "\n").encode("utf-8")


def legacy_control_spec() -> bytes:
    """Rebuild the committed v1 spec through the same driver.

    The generator is unchanged; feeding it the committed receipts and the v1
    id must reproduce the v1 spec byte-for-byte.  That proves the driver adds
    no accidental geometry change before the convention swap.
    """
    return serialise(raw_spec(LEGACY_RECEIPTS, V1_ID))


def _rewrite_path_adjustment(spec: dict) -> None:
    sinuosity = float(spec["authored_path"]["sinuosity"])
    for adjustment in spec["generation"]["hand_adjustments"]:
        if adjustment["change"].startswith("path is the measured camera path"):
            adjustment["reason"] = (
                "the measured path is walkable here under the corrected "
                f"convention (sinuosity {sinuosity:.3f}), unlike the canyon, so "
                "no authored replacement was needed"
            )
            return
    raise SystemExit("the generator no longer records the measured-path adjustment")


def build_spec() -> dict:
    """Build the v2 spec: #383 generator, corrected receipts, v2 provenance."""
    spec = raw_spec(RECEIPTS, V2_ID)
    _rewrite_path_adjustment(spec)
    spec["generation"]["pipeline"].insert(
        2,
        "OpenCV world-to-camera extrinsic correction from #405 "
        "(--convention opencv_world_to_camera)",
    )
    spec["generation"]["extrinsic_convention"] = CONVENTION
    spec["derived_from"]["station_source"] = (
        "the 20 sampled camera centres of the #405 convention-corrected "
        "measurement A, projected to XZ and converted with the declared scale"
    )
    spec["version_provenance"] = {
        "issue": 406,
        "room_id": V2_ID,
        "previous_version": V1_ID,
        "supersession_status": "operator_decision_pending",
        "note": (
            "v2 is a new versioned candidate; v1 is byte-unchanged and stays "
            "the operator's reference until an explicit decision"
        ),
        "extrinsic_convention": CONVENTION,
        "convention_audit_issue": 405,
        "convention_audit_report": relative(AUDIT_REPORT),
        "convention_audit_report_sha256": sha256(AUDIT_REPORT),
        "generator": relative(GENERATOR_PATH),
        "generator_sha256": sha256(GENERATOR_PATH),
        "v1_spec_path": relative(V1_ROOM / "geometry_spec.json"),
        "v1_spec_sha256": sha256(V1_ROOM / "geometry_spec.json"),
        "legacy_measurement_receipts": {
            key: {"path": relative(path), "sha256": sha256(path)}
            for key, path in LEGACY_RECEIPTS.items()
        },
        "corrected_measurement_receipts": {
            key: {"path": relative(path), "sha256": sha256(path)}
            for key, path in RECEIPTS.items()
        },
    }
    return spec


ROOM_G_D_PATH_REPLACEMENTS = (
    (
        "rooms/industrial-hall-loft-v1/general_loft_mesh.gd",
        "rooms/industrial-hall-loft-v2/general_loft_mesh.gd",
    ),
    (
        "rooms/industrial-hall-loft-v1/textures/",
        "rooms/industrial-hall-loft-v2/textures/",
    ),
    (
        "rooms/industrial-hall-loft-v1/geometry_spec.json",
        "rooms/industrial-hall-loft-v2/geometry_spec.json",
    ),
    (
        'set_meta("room_id", "industrial_hall_loft_v1")',
        'set_meta("room_id", "industrial_hall_loft_v2")',
    ),
)

V1_MEASUREMENT_BASIS = (
    '\tset_meta("measurement_basis", "#383 VGGT 20-frame waist profile and '
    'camera path of the GoPro hall segment; A sampling")'
)
V2_MEASUREMENT_BASIS = (
    '\tset_meta("measurement_basis", "#406: #405 convention-fixed VGGT '
    "20-frame waist profile and camera path of the GoPro hall segment; A "
    'sampling; OpenCV world-to-camera extrinsics")'
)
V2_METADATA_LINES = (
    '\tset_meta("extrinsic_convention", "opencv_world_to_camera")\n'
    '\tset_meta("version_of", "industrial-hall-loft-v1")\n'
    '\tset_meta("supersession_status", "operator_decision_pending")'
)
V1_ROOM_G_HEADER = "# Second-source measured loft (issue 383): a closed factory hall."
V2_ROOM_G_HEADER = (
    "# Second-source measured loft (issue 383): a closed factory hall.\n"
    "# Version 2 (issue 406): the same segment re-measured with the #405\n"
    "# corrected OpenCV world-to-camera extrinsics.  The geometry, ring sweep,\n"
    "# UVs and strata field are shared with v1; only the station table and the\n"
    "# recorded provenance change."
)


def _replace_once(text: str, old: str, new: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"expected exactly one occurrence of {old!r}, found {count}")
    return text.replace(old, new)


def render_room_gd(v1_text: str) -> str:
    text = v1_text
    for old, new in ROOM_G_D_PATH_REPLACEMENTS:
        text = _replace_once(text, old, new)
    text = _replace_once(text, V1_ROOM_G_HEADER, V2_ROOM_G_HEADER)
    text = _replace_once(text, V1_MEASUREMENT_BASIS, V2_MEASUREMENT_BASIS)
    text = _replace_once(
        text, V2_MEASUREMENT_BASIS, V2_MEASUREMENT_BASIS + "\n" + V2_METADATA_LINES
    )
    return text


V1_TEST_HEADER = (
    "# Headless mechanical acceptance for the #383 second-source hall loft."
)
V2_TEST_HEADER = (
    "# Headless mechanical acceptance for the #406 hall loft v2.  The #383 v1\n"
    "# harness is unchanged apart from the v2 paths and an assertion that the\n"
    "# corrected extrinsic convention is recorded."
)
V1_PASS_LINE = 'print("INDUSTRIAL_HALL_LOFT_TESTS_PASSED")'
V2_PASS_LINE = 'print("INDUSTRIAL_HALL_LOFT_V2_TESTS_PASSED")'
V1_METADATA_ASSERT = (
    '\t_assert(String(room.get_meta("ceiling")).contains("closed"), '
    '"room does not declare a closed ceiling")'
)
V2_METADATA_ASSERT = (
    V1_METADATA_ASSERT
    + "\n"
    + '\t_assert(String(room.get_meta("extrinsic_convention")) == '
    '"opencv_world_to_camera", "v2 must record the corrected convention")'
)


def render_test_room_gd(v1_text: str) -> str:
    text = v1_text
    for old, new in (
        (
            "rooms/industrial-hall-loft-v1/room.tscn",
            "rooms/industrial-hall-loft-v2/room.tscn",
        ),
        (
            "rooms/industrial-hall-loft-v1/general_loft_mesh.gd",
            "rooms/industrial-hall-loft-v2/general_loft_mesh.gd",
        ),
        (
            "rooms/industrial-hall-loft-v1/geometry_spec.json",
            "rooms/industrial-hall-loft-v2/geometry_spec.json",
        ),
    ):
        text = _replace_once(text, old, new)
    text = _replace_once(text, V1_TEST_HEADER, V2_TEST_HEADER)
    text = _replace_once(text, V1_PASS_LINE, V2_PASS_LINE)
    text = _replace_once(text, V1_METADATA_ASSERT, V2_METADATA_ASSERT)
    return text


def render_room_tscn(v1_text: str) -> str:
    text = _replace_once(
        v1_text,
        "rooms/industrial-hall-loft-v1/room.gd",
        "rooms/industrial-hall-loft-v2/room.gd",
    )
    return _replace_once(
        text, 'node name="IndustrialHallLoftV1"', 'node name="IndustrialHallLoftV2"'
    )


def render_swatch_manifest(v1_text: str) -> str:
    return _replace_once_multiple(
        v1_text,
        "rooms/industrial-hall-loft-v1/textures/",
        "rooms/industrial-hall-loft-v2/textures/",
        expected=3,
    )


def _replace_once_multiple(text: str, old: str, new: str, expected: int) -> str:
    count = text.count(old)
    if count != expected:
        raise SystemExit(f"expected {expected} occurrences of {old!r}, found {count}")
    return text.replace(old, new)


def room_files() -> dict[str, bytes]:
    """Return the complete v2 room file set as ``relative name -> bytes``."""
    v1 = {name: (V1_ROOM / name).read_bytes() for name in ("general_loft_mesh.gd",)}
    files = {
        "geometry_spec.json": serialise(build_spec()),
        "general_loft_mesh.gd": v1["general_loft_mesh.gd"],
        "room.gd": render_room_gd(
            (V1_ROOM / "room.gd").read_text(encoding="utf-8")
        ).encode("utf-8"),
        "room.tscn": render_room_tscn(
            (V1_ROOM / "room.tscn").read_text(encoding="utf-8")
        ).encode("utf-8"),
        "test_room.gd": render_test_room_gd(
            (V1_ROOM / "test_room.gd").read_text(encoding="utf-8")
        ).encode("utf-8"),
    }
    for name in TEXTURE_FILES:
        files[f"textures/{name}"] = (V1_ROOM / "textures" / name).read_bytes()
    files["textures/swatch_atlas_manifest.json"] = render_swatch_manifest(
        (V1_ROOM / "textures/swatch_atlas_manifest.json").read_text(encoding="utf-8")
    ).encode("utf-8")
    return files


def write_room(destination: Path = V2_ROOM) -> dict[str, str]:
    hashes = {}
    for name, payload in room_files().items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        hashes[relative(path)] = hashlib.sha256(payload).hexdigest()
    return hashes


GENERATED_SUFFIXES = (".import", ".uid")


def is_import_artifact(path: Path) -> bool:
    """Godot's per-machine import metadata is gitignored, not room content."""
    return path.suffix.lower() in GENERATED_SUFFIXES


def v1_pin_failures() -> list[str]:
    """Compare every pinned v1 room byte with the #383 ledger."""
    ledger = read_json(V1_LEDGER)
    pinned = ledger["candidate"]
    failures = []
    for name, digest in pinned.items():
        path = ROOT / name
        if not path.is_file():
            failures.append(f"missing pinned file: {name}")
        elif sha256(path) != digest:
            failures.append(f"pinned hash changed: {name}")
    for path in sorted(V1_ROOM.rglob("*")):
        if not path.is_file() or is_import_artifact(path):
            continue
        name = relative(path)
        if name not in pinned:
            failures.append(f"unpinned file in v1 room: {name}")
    return failures
