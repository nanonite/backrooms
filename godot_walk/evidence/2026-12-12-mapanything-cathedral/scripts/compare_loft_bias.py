#!/usr/bin/env python3
"""#404: the same signed-normal instrument on both lofts and the raw surface.

Two face definitions are reported because they answer different questions:

* **named-wall** - #400's own path: the loft generator's ``lower``/``upper``
  surfaces become the candidate wall.  This reproduces #400's published
  baseline and is the like-for-like comparison with 0.446 m;
* **radial** - the classifier used for the MapAnything surface (radial distance
  and radial normal), applied to the same lofts, so the raw surface and the
  lofts are scored by one face rule.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python compare_loft_bias.py
"""

from __future__ import annotations

import ma_common  # isort: skip - sets sys.path

import alignment_common as common
import geometry_common as geometry
import geometry_replacement as replacement
import numpy as np
import score_surface

BASELINE_MESH = (
    ma_common.RUNTIME.parent
    / "matched-source-fusion/derived/fields/cathedral_colmap_mesh.json"
)
FITTED_MESH = common.RUNTIME / "fields/ma_uniform_1.15_mesh.json"


def named_wall_bias(mesh_path, setup: dict) -> dict:
    """#400's face set: the generator's lower/upper surfaces."""
    mesh = geometry.mesh_arrays(mesh_path)
    frame = geometry.wall_face_frame(mesh, setup["path"], setup["labels"]["up"])
    mask = setup["labels"]["wall"] & setup["labels"]["reserved"]
    bias = geometry.signed_wall_bias(
        setup["points"], setup["labels"], mesh, frame, mask
    )
    return {
        "summary": replacement.summarise(bias["signed_m"][mask]),
        "wall_triangles": len(mesh["wall_faces"]),
    }


def radial_wall_bias(mesh_path, setup: dict) -> dict:
    """The MapAnything surface's face rule, applied to the loft."""
    document = ma_common.read_json(mesh_path)
    vertices = []
    faces = []
    offset = 0
    for surface in document["surfaces"]:
        positions = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
        indices = np.array(surface["indices"], dtype=np.int64).reshape(-1, 3) + offset
        vertices.append(positions)
        faces.append(indices)
        offset += len(positions)
    vertices = np.concatenate(vertices)
    faces = np.concatenate(faces)
    classified = score_surface.classify_faces(
        vertices[faces], setup["path"], setup["labels"]["up"]
    )
    score = score_surface.score_bias(
        {"vertices": vertices, "faces": faces},
        classified,
        setup["labels"],
        setup["points"],
    )
    return {
        "summary": score["summary"],
        "wall_triangles": int(classified["wall"].sum()),
    }


def main() -> int:
    setup = score_surface.build_labels(geometry.reconstruction())
    surface = ma_common.read_json(ma_common.PROVENANCE / "surface.json")
    payload = {
        "schema_version": 1,
        "issue": 404,
        "status": "signed normal bias on the same 2 375 withheld labels",
        "instrument": "#400: nearest same-side wall face, signed toward the path",
        "published_400_baseline": {
            "median_signed_m": -0.1166,
            "median_abs_m": 0.4464,
            "p95_abs_m": 1.1133,
        },
        "arms": {
            "baseline_loft_396_named_wall": named_wall_bias(BASELINE_MESH, setup),
            "baseline_loft_396_radial": radial_wall_bias(BASELINE_MESH, setup),
            "fitted_loft_uniform_1.15_named_wall": named_wall_bias(FITTED_MESH, setup),
            "fitted_loft_uniform_1.15_radial": radial_wall_bias(FITTED_MESH, setup),
            "mapanything_raw_surface_radial": {
                "summary": surface["signed_wall_bias"]["summary"],
                "wall_triangles": surface["candidate"]["wall_triangles"],
            },
        },
        "operator_approved": False,
    }
    ma_common.write_json(ma_common.PROVENANCE / "loft_bias_comparison.json", payload)
    for name, record in payload["arms"].items():
        print(
            f"ARM {name}: signed={record['summary']['median_signed_m']} "
            f"abs={record['summary']['median_abs_m']} "
            f"p95={record['summary']['p95_abs_m']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
