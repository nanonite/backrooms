#!/usr/bin/env python3
"""Verify that a Blender-route export is a canonical, faithful 3DGS PLY.

The Blender add-on writes the reference 3DGS property layout. This module checks
that claim on the bytes, not on the exporter's intent:

* exactly the canonical properties, in the canonical order, all float32;
* 15 SH coefficients (45 ``f_rest_*``), finite values, unit quaternions, alpha in
  (0, 1) after the logit;
* every exported splat position exists in the source (positions are copied
  bit-exactly), and its colour and SH are bit-identical;
* rotation differs only by the source's quaternion length (Blender normalises on
  import), so orientation is compared, not the raw w/x/y/z;
* scale and opacity survive the log/logit float32 round trip within a documented
  tolerance.

No GPU, no Godot, no Blender needed.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "scripts" / "splat_pipeline"))

import splat_ply  # noqa: E402

SCALE_TOLERANCE = 1e-4
LOGIT_TOLERANCE = 1e-2
ROTATION_DOT_TOLERANCE = 1e-6
ALPHA_MIN = 1e-6


class VerificationError(RuntimeError):
    """A check that makes the export unusable by GDGS failed."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_properties(sh_count: int) -> list[str]:
    names = ["x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2"]
    names += ["f_rest_%d" % index for index in range(3 * sh_count)]
    names += ["opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"]
    return names


def load_table(path: Path) -> tuple[list[str], np.ndarray]:
    header = splat_ply.parse_header(path)
    names = list(header.properties)
    table = splat_ply.read_columns(path, tuple(names)).astype(np.float64)
    return names, table


def sh_count(properties: list[str]) -> int:
    """Number of SH coefficients (three ``f_rest_*`` floats each)."""
    rest = sum(1 for name in properties if name.startswith("f_rest_"))
    if rest % 3:
        raise VerificationError("%d f_rest_* properties is not a multiple of 3" % rest)
    return rest // 3


def layout_report(path: Path) -> dict:
    names, table = load_table(path)
    count = sh_count(names)
    expected = canonical_properties(count)
    if names != expected:
        missing = [name for name in expected if name not in names]
        extra = [name for name in names if name not in expected]
        raise VerificationError(
            "%s is not canonical: missing=%s extra=%s order_ok=%s"
            % (path, missing[:8], extra[:8], set(names) == set(expected))
        )
    if count != 15:
        raise VerificationError("%s has %d SH coefficients, expected 15" % (path, count))
    index = {name: position for position, name in enumerate(names)}
    position = np.column_stack([table[:, index[axis]] for axis in ("x", "y", "z")])
    rotation = np.column_stack([table[:, index["rot_%d" % axis]] for axis in range(4)])
    alpha = 1.0 / (1.0 + np.exp(-table[:, index["opacity"]]))
    norms = np.linalg.norm(rotation, axis=1)
    if not np.isfinite(table).all():
        raise VerificationError("%s contains non-finite values" % path)
    if np.any(np.abs(norms - 1.0) > 1e-5):
        raise VerificationError("%s has non-unit quaternions" % path)
    if np.any(alpha <= 0.0) or np.any(alpha >= 1.0):
        raise VerificationError("%s has alpha outside (0, 1)" % path)
    return {
        "path": str(path),
        "sha256": _sha256(path),
        "splat_count": int(table.shape[0]),
        "properties": len(names),
        "sh_coefficients": count,
        "properties_canonical": True,
        "finite": True,
        "rotation_norm_min": float(norms.min()),
        "rotation_norm_max": float(norms.max()),
        "alpha_min": float(alpha.min()),
        "alpha_max": float(alpha.max()),
        "bounds": {
            "min": position.min(axis=0).tolist(),
            "max": position.max(axis=0).tolist(),
        },
    }


def roundtrip_report(source: Path, exported: Path) -> dict:
    """Compare every exported splat with the source row at the same position."""
    source_names, source_table = load_table(source)
    export_names, export_table = load_table(exported)
    source_index = {name: position for position, name in enumerate(source_names)}
    export_index = {name: position for position, name in enumerate(export_names)}

    def positions(table: np.ndarray, index: dict) -> np.ndarray:
        return np.column_stack([table[:, index[axis]] for axis in ("x", "y", "z")]).astype("<f4")

    source_positions = positions(source_table, source_index)
    export_positions = positions(export_table, export_index)
    lookup = {row.tobytes(): position for position, row in enumerate(source_positions)}
    if len(lookup) != source_positions.shape[0]:
        raise VerificationError("source has duplicate positions; exact matching is ambiguous")
    mapped = np.fromiter(
        (lookup.get(row.tobytes(), -1) for row in export_positions),
        dtype=np.int64,
        count=export_positions.shape[0],
    )
    if np.any(mapped < 0):
        raise VerificationError(
            "%d exported positions are not in the source" % int((mapped < 0).sum())
        )

    matched_source = source_table[mapped]
    matched_export = export_table

    def column(table: np.ndarray, index: dict, name: str) -> np.ndarray:
        return table[:, index[name]]

    f_dc_delta = max(
        float(np.abs(column(matched_export, export_index, "f_dc_%d" % channel)
                     - column(matched_source, source_index, "f_dc_%d" % channel)).max())
        for channel in range(3)
    )
    sh_count_value = sh_count(export_names)
    f_rest_delta = 0.0
    for index in range(3 * sh_count_value):
        name = "f_rest_%d" % index
        f_rest_delta = max(
            f_rest_delta,
            float(np.abs(column(matched_export, export_index, name)
                         - column(matched_source, source_index, name)).max()),
        )
    scale_delta = max(
        float(np.abs(column(matched_export, export_index, "scale_%d" % axis)
                     - column(matched_source, source_index, "scale_%d" % axis)).max())
        for axis in range(3)
    )
    source_logit = column(matched_source, source_index, "opacity")
    export_logit = column(matched_export, export_index, "opacity")
    source_alpha = 1.0 / (1.0 + np.exp(-source_logit))
    export_alpha = 1.0 / (1.0 + np.exp(-export_logit))
    alpha_delta = float(np.abs(source_alpha - export_alpha).max())
    unsaturated = source_alpha < 1.0 - 10.0 * ALPHA_MIN
    if unsaturated.any():
        logit_delta = float(np.abs(source_logit - export_logit)[unsaturated].max())
    else:
        logit_delta = 0.0

    source_rotation = np.column_stack(
        [column(matched_source, source_index, "rot_%d" % axis) for axis in range(4)]
    )
    export_rotation = np.column_stack(
        [column(matched_export, export_index, "rot_%d" % axis) for axis in range(4)]
    )
    source_norm = np.maximum(np.linalg.norm(source_rotation, axis=1), 1e-12)
    export_norm = np.maximum(np.linalg.norm(export_rotation, axis=1), 1e-12)
    dot = np.abs(
        np.sum((source_rotation / source_norm[:, None]) * (export_rotation / export_norm[:, None]), axis=1)
    ).clip(0.0, 1.0)
    rotation_error = float((1.0 - dot).max())

    report = {
        "source": str(source),
        "exported": str(exported),
        "exported_count": int(export_positions.shape[0]),
        "positions_exact": True,
        "position_max_abs_delta": float(
            np.abs(
                export_positions.astype(np.float64)
                - matched_source[:, [source_index[a] for a in ("x", "y", "z")]]
            ).max()
        ),
        "f_dc_max_abs_delta": f_dc_delta,
        "f_rest_max_abs_delta": f_rest_delta,
        "scale_log_max_abs_delta": scale_delta,
        "alpha_max_abs_delta": alpha_delta,
        "opacity_logit_max_abs_delta_unsaturated": logit_delta,
        "opacity_saturated_source_count": int((~unsaturated).sum()),
        "rotation_orientation_max_error": rotation_error,
        "rotation_source_norm_min": float(source_norm.min()),
        "rotation_source_norm_max": float(source_norm.max()),
        "tolerances": {
            "scale_log_max_abs_delta": SCALE_TOLERANCE,
            "alpha_max_abs_delta": 10.0 * ALPHA_MIN,
            "opacity_logit_max_abs_delta_unsaturated": LOGIT_TOLERANCE,
            "rotation_orientation_max_error": ROTATION_DOT_TOLERANCE,
        },
    }
    failures = []
    if report["position_max_abs_delta"] != 0.0:
        failures.append("positions are not bit-exact")
    if f_dc_delta != 0.0 or f_rest_delta != 0.0:
        failures.append("colour/SH values changed")
    if scale_delta > SCALE_TOLERANCE:
        failures.append("scale exceeds tolerance")
    if alpha_delta > 10.0 * ALPHA_MIN:
        failures.append("alpha exceeds tolerance")
    if logit_delta > LOGIT_TOLERANCE:
        failures.append("unsaturated opacity exceeds tolerance")
    if rotation_error > ROTATION_DOT_TOLERANCE:
        failures.append("rotation differs in orientation")
    report["failures"] = failures
    report["passed"] = not failures
    if failures:
        raise VerificationError("%s: %s" % (exported, ", ".join(failures)))
    return report


def verify(source: Path, exported: Path) -> dict:
    return {
        "schema": "blender_splat_ply_verification_v1",
        "layout": layout_report(exported),
        "roundtrip": roundtrip_report(source, exported),
    }


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--exported", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    report = verify(args.source, args.exported)
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text)
    print(json.dumps(report["roundtrip"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
