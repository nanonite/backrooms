#!/usr/bin/env python3
"""Re-measure every VGGT export under both extrinsic conventions.

For each source (canyon #376, hall #383, cathedral #396) and each of its two
independent samplings, this writes:

* ``measurement/<source>/<sample>_legacy.json``  the original helper
* ``measurement/<source>/<sample>_opencv.json``  the documented convention
* ``measurement/<source>/agreement_legacy.json`` / ``agreement_opencv.json``

The measurement code is the committed ``measure_open_world_vggt.py`` with no
change other than the ``--convention`` flag, so the legacy receipts reproduce
the committed ones and the opencv receipts differ only in the convention.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python scripts/remeasure.py
"""

from __future__ import annotations

import argparse
import contextlib
import io
import sys
from argparse import Namespace
from pathlib import Path

import convention_common as common

MEASURE_MODULE = common.SCRIPTS
if str(MEASURE_MODULE) not in sys.path:
    sys.path.insert(0, str(MEASURE_MODULE))

import measure_open_world_vggt as measure
from vggt_scene_geometry import (
    EXTRINSIC_CONVENTION_LEGACY,
    EXTRINSIC_CONVENTION_OPENCV,
)

CONVENTIONS = (EXTRINSIC_CONVENTION_LEGACY, EXTRINSIC_CONVENTION_OPENCV)
SUFFIX = {
    EXTRINSIC_CONVENTION_LEGACY: "legacy",
    EXTRINSIC_CONVENTION_OPENCV: "opencv",
}


def measurement_path(source: str, sample: str, convention: str) -> Path:
    return common.MEASUREMENT / source / f"{sample}_{SUFFIX[convention]}.json"


def agreement_path(source: str, convention: str) -> Path:
    return common.MEASUREMENT / source / f"agreement_{SUFFIX[convention]}.json"


def run_analyse(source: str, sample: str, convention: str) -> dict:
    export = common.require_export(source, sample)
    out = measurement_path(source, sample, convention)
    out.parent.mkdir(parents=True, exist_ok=True)
    arguments = Namespace(
        export_dir=export,
        out=out,
        label=sample,
        eye_height=measure.DEFAULT_EYE_HEIGHT_M,
        stride=2,
        cell_size=0.25,
        convention=convention,
    )
    with contextlib.redirect_stdout(io.StringIO()):
        record = measure.analyse(arguments)
    return record


def run_agreement(source: str, convention: str) -> dict:
    out = agreement_path(source, convention)
    arguments = Namespace(
        a=measurement_path(source, "A", convention),
        b=measurement_path(source, "B", convention),
        out=out,
    )
    with contextlib.redirect_stdout(io.StringIO()):
        return measure.agreement(arguments)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sources",
        nargs="*",
        choices=sorted(common.SOURCES),
        default=sorted(common.SOURCES),
    )
    arguments = parser.parse_args()
    for source in arguments.sources:
        for convention in CONVENTIONS:
            for sample in ("A", "B"):
                record = run_analyse(source, sample, convention)
                print(
                    f"{source} {sample} {SUFFIX[convention]}: "
                    f"path={record['path']['horizontal_length_metres']:.3f} m "
                    f"waist={record['width']['median_width_metres']:.3f} m"
                )
            run_agreement(source, convention)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
