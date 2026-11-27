"""Fail loudly when an admitted module is still bound to a superseded version.

Issue #311 rebuilt the strict chain for all twelve admitted modules on catalog
``0.12.0``: module profile (chain 2), T6 overlay (chain 2), surface descriptor
(chain 2), acoustic record (``v0.5.0``) and the strict ``module-metadata``
record (``1.1.0``). Issue #318 rebuilt chain 3 on catalog ``0.14.0`` and added
the wooden-verdure-hall socket module (thirteen modules). This command is the
guard the operator asked for: it does not compare numbers, it compares bindings.
Any newest-name chain file that still names a superseded index, snapshot,
poetics record, profile or acoustic document is reported, and every module
missing its newest chain file is reported.

Usage:
    python3 godot_walk/scripts/module_chain_versions.py check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import module_acoustics_v6 as acoustics
import module_metadata as metadata
import module_profile_t6 as t6_profiles
import module_surface_palette as palette
from backfill_module_profiles import INDEX, expected_profiles
from deterministic_json import ROOT, repo_relative, sha256_file
from library_index import load_json, load_verified_index
from module_profile_t6 import t6_path


def _relative(path: Path, root: Path) -> str:
    return repo_relative(path, root)


def _binding_errors(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    index = load_verified_index(root / INDEX, root)
    current_index = INDEX.as_posix()
    current_snapshot = index["snapshot_sha256"]
    acoustic_document = load_json(root / acoustics.OUTPUT)
    for module in expected_profiles(root):
        label = module.module_id
        expected_poetics = module.record["poetics_ref"]["path"]
        profile_path = module.path
        if not profile_path.is_file():
            errors.append(f"{label}: chain-2 profile missing at {_relative(profile_path, root)}")
            continue
        profile = load_json(profile_path)
        if profile.get("catalog_snapshot_sha256") != current_snapshot:
            errors.append(
                f"{label}: profile is bound to a superseded snapshot "
                f"{profile.get('catalog_snapshot_sha256')}"
            )
        poetics_path = profile.get("poetics_ref", {}).get("path", "")
        if poetics_path != expected_poetics:
            errors.append(
                f"{label}: profile cites superseded poetics {poetics_path}"
            )

        profile_reference = {
            "path": _relative(profile_path, root),
            "sha256": sha256_file(profile_path),
        }
        t6_path_value = t6_path(profile_path)
        if not t6_path_value.is_file():
            errors.append(f"{label}: chain-2 T6 overlay missing")
        else:
            t6 = load_json(t6_path_value)
            if t6.get("base_profile") != profile_reference:
                errors.append(f"{label}: T6 overlay is bound to a superseded profile")
            if t6.get("profile_version") != t6_profiles.PROFILE_VERSION:
                errors.append(
                    f"{label}: T6 overlay carries superseded version "
                    f"{t6.get('profile_version')}"
                )

        descriptor_path_value = palette.descriptor_path(profile_path, root)
        if not descriptor_path_value.is_file():
            errors.append(f"{label}: chain-2 surface descriptor missing")
        else:
            descriptor = load_json(descriptor_path_value)
            if descriptor.get("profile_ref") != profile_reference:
                errors.append(f"{label}: surface descriptor is bound to a superseded profile")
            if descriptor.get("descriptor_version") != palette.DESCRIPTOR_VERSION:
                errors.append(
                    f"{label}: surface descriptor carries superseded version "
                    f"{descriptor.get('descriptor_version')}"
                )

        key = f"{module.module_id}@{module.version}"
        acoustic = acoustic_document.get("modules", {}).get(key)
        if acoustic is None:
            errors.append(f"{label}: acoustic {acoustics.OUTPUT.as_posix()} has no record")
        else:
            if acoustic.get("profile") != profile_reference:
                errors.append(f"{label}: acoustic record is bound to a superseded profile")
            if acoustic.get("poetics", {}).get("path") != expected_poetics:
                errors.append(f"{label}: acoustic record cites superseded poetics")
            carried = acoustic.get("measurement_carry_forward", {})
            if carried.get("values_changed") is not False:
                errors.append(f"{label}: acoustic record does not record a value-preserving carry")

        record_path = metadata._output_path(
            {
                "module_id": module.module_id,
                "profile": profile_path,
                "origin": "authored_kit"
                if profile_path.parent.name == "module_profiles"
                else "source_room",
            },
            root,
        )
        if not record_path.is_file():
            errors.append(f"{label}: strict module metadata missing at {_relative(record_path, root)}")
            continue
        record = load_json(record_path)
        if record.get("metadata_version") != metadata.METADATA_VERSION:
            errors.append(
                f"{label}: strict record carries superseded version "
                f"{record.get('metadata_version')}"
            )
        layers = record.get("source_layers", {})
        expected_layers = {
            "profile": profile_reference,
            "t6": {
                "path": _relative(t6_path_value, root),
                "sha256": sha256_file(t6_path_value),
            },
            "descriptor": {
                "path": _relative(descriptor_path_value, root),
                "sha256": sha256_file(descriptor_path_value),
            },
            "acoustics": {
                "path": acoustics.OUTPUT.as_posix(),
                "sha256": sha256_file(root / acoustics.OUTPUT),
            },
            "poetics": {
                "path": expected_poetics,
                "sha256": sha256_file(root / expected_poetics),
            },
        }
        for layer, reference in expected_layers.items():
            if layers.get(layer) != reference:
                errors.append(
                    f"{label}: strict record layer {layer} is bound to a superseded file"
                )
    if acoustic_document.get("source_index", {}).get("path") != current_index:
        errors.append(
            f"{acoustics.OUTPUT.as_posix()}: acoustic source index is superseded"
        )
    if len(acoustic_document.get("modules", {})) != 13:
        errors.append(
            f"{acoustics.OUTPUT.as_posix()}: expected 13 measured modules, "
            f"found {len(acoustic_document.get('modules', {}))}"
        )
    return errors


def check(root: Path = ROOT) -> list[str]:
    return _binding_errors(root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check",))
    parser.parse_args(argv)
    errors = check()
    print(json.dumps({"valid": not errors, "errors": errors}, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
