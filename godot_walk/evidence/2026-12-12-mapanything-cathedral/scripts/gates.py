#!/usr/bin/env python3
"""#404: G4, G5, G7 and the oracle on the MapAnything-fitted loft.

The per-station fits from ``fit_loft_ma.py`` are re-posed #398 arms; #398 found
that family opens the waist-to-shoulder crease past the 80 deg bound, so the
same decision rule is applied here: sweep a uniform cross-section scale, keep
the widest ladder arm that still passes G4, and run the gates on it.

The candidate is a *new* room directory under this evidence tree; the library
room, the generator, the catalog and every frozen file stay untouched.  The
gate code is the #398 code, imported and reused:

* G4 (triangles, minimum area, wall dihedral, capsule clearance) - the mesh is
  dumped headless by the same ``dump_loft_mesh.gd`` the other candidates use;
* G5 and the G7 oracle - ``oracle_g7.oracle_arm`` at the same atlas;
* G7 - the full #397 leave-one-out fusion, redirected to this evidence.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python gates.py [--skip-g7] [--scale 1.15]
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess

import ma_common  # isort: skip - sets sys.path for the #398 modules

import alignment_common as common
import evaluate_alignment
import numpy as np
import oracle_g7

SOURCE_ROOM = common.MATCHED_SOURCE / "rooms/cathedral-loft"
TARGET_ROOM = ma_common.EVIDENCE / "rooms/cathedral-ma"
ROOM_SPEC = "geometry_spec_ma_fit.json"
ROOM_SPEC_PATH = (
    "res://evidence/2026-12-12-mapanything-cathedral/rooms/cathedral-ma/" + ROOM_SPEC
)
DUMP_SCRIPT = "res://evidence/2026-12-10-unique-uv-layout/fixture/dump_loft_mesh.gd"
ROOM_SCENE = (
    "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/room.tscn"
)
UNIFORM_LADDER = tuple(round(1.0 + 0.05 * step, 2) for step in range(7))


def uniform_spec(scale: float) -> dict:
    """Base loft with both widths scaled about the measured path; centre locked."""
    spec = common.read_json(common.BASE_SPEC)
    path = common.path_geometry(spec)
    for index, station in enumerate(spec["stations"]):
        waist = float(path["waist"][index]) * scale
        upper = min(float(path["upper"][index]) * scale, waist - 0.15)
        station["waist_width_m"] = round(waist, 4)
        station["upper_width_m"] = round(upper, 4)
        station["floor_width_m"] = round(waist, 4)
    spec["candidate_id"] = (
        f"slot-canyon-cathedral-loft-v1-ma-uniform-{round(scale * 100):d}"
    )
    spec["issue"] = 404
    return spec


def install_room(spec: dict) -> None:
    TARGET_ROOM.mkdir(parents=True, exist_ok=True)
    spec["registration_accepted"] = False
    spec["scale_calibrated"] = False
    spec["operator_approved"] = False
    spec["status"] = "experimental candidate; ring sweep fitted to MapAnything points"
    spec["generation"]["hand_adjustments"] = [
        record
        for record in spec["generation"]["hand_adjustments"]
        if not record.get("reason", "").startswith("#398")
    ]
    spec["generation"]["hand_adjustments"].append(
        {
            "change": "uniform cross-section scale (and, for the per-station arms, per-station scale/centre) fitted to MapAnything points",
            "reason": (
                "#404: the #398 fitter is re-posed on the registered MapAnything "
                "point maps instead of the COLMAP points; cameras and path are "
                "unchanged and only the width scalars come from the new cloud"
            ),
        }
    )
    common.write_json(TARGET_ROOM / ROOM_SPEC, spec)
    for name in ("loft_mesh.gd",):
        (TARGET_ROOM / name).write_text((SOURCE_ROOM / name).read_text())
    room_text = (SOURCE_ROOM / "room.gd").read_text()
    room_text = room_text.replace(
        "# #396 matched-source fusion candidate:",
        "# #404 MapAnything ring-sweep candidate:",
    )
    room_text = room_text.replace(
        'const DEFAULT_SPEC := "res://evidence/2026-12-10-matched-source-fusion/rooms/cathedral-loft/geometry_spec_swatch.json"',
        f'const DEFAULT_SPEC := "{ROOM_SPEC_PATH}"',
    )
    room_text = room_text.replace(
        'set_meta("room_id", "slot_canyon_cathedral_loft_v1")',
        f'set_meta("room_id", "{spec["candidate_id"]}")',
    )
    (TARGET_ROOM / "room.gd").write_text(room_text)
    scene_path = ROOM_SPEC_PATH.replace("geometry_spec_ma_fit.json", "room.tscn")
    (TARGET_ROOM / "room.tscn").write_text(
        "[gd_scene load_steps=2 format=3]\n\n"
        f'[ext_resource type="Script" path="{scene_path.replace("room.tscn", "room.gd")}" id="1_room"]\n\n'
        '[node name="CathedralLoftMapAnything" type="Node3D"]\n'
        'script = ExtResource("1_room")\n'
    )


def read_mesh(path) -> dict:
    return common.read_json(path)


def dump_mesh(output) -> dict:
    output.parent.mkdir(parents=True, exist_ok=True)
    environment = dict(os.environ)
    environment["CATHEDRAL_SPEC"] = ROOM_SPEC_PATH
    completed = subprocess.run(
        [
            "godot4",
            "--headless",
            "--path",
            str(ma_common.ROOT / "godot_walk"),
            "--script",
            DUMP_SCRIPT,
            "--",
            f"--scene={ROOM_SCENE}",
            f"--out={output}",
        ],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(
            f"mesh dump failed ({completed.returncode}): {completed.stderr[-800:]}"
        )
    return common.read_json(output)


def g4(mesh: dict, spec: dict) -> dict:
    full = evaluate_alignment.trimesh_from(mesh, ("floor", "lower", "upper"))
    triangles = full.vertices[full.faces]
    areas = 0.5 * np.linalg.norm(
        np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]),
        axis=1,
    )
    dihedrals = evaluate_alignment.edge_dihedrals(mesh)
    half_waist = min(
        float(station["waist_width_m"]) / 2.0 for station in spec["stations"]
    )
    return {
        "triangle_count": len(full.faces),
        "triangle_budget": 3000,
        "minimum_triangle_area_m2": round(float(areas.min()), 10),
        "wall_dihedral_max_degrees": dihedrals["wall"]["max"],
        "near_180_pairs": dihedrals["all"]["near_180"],
        "minimum_half_width_m": round(half_waist, 4),
        "capsule_clearance_m": round(half_waist - 0.3, 4),
        "pass": bool(
            len(full.faces) <= 3000
            and areas.min() > 1e-8
            and dihedrals["all"]["near_180"] == 0
            and dihedrals["wall"]["max"] <= 80.0
            and half_waist - 0.3 > 0.0
        ),
    }


def sweep_uniform() -> dict:
    records = {}
    for scale in UNIFORM_LADDER:
        spec = uniform_spec(scale)
        install_room(spec)
        mesh_path = common.RUNTIME / f"fields/ma_uniform_{scale:.2f}_mesh.json"
        mesh = dump_mesh(mesh_path)
        record = g4(mesh, spec)
        record["mesh"] = str(mesh_path)
        records[f"{scale:.2f}"] = record
        print(
            f"SWEEP {scale:.2f} dihedral={record['wall_dihedral_max_degrees']} "
            f"pass={record['pass']}"
        )
    return records


def g5_and_oracle(mesh_path) -> dict:
    common.match.ensure_runtime()
    return oracle_g7.oracle_arm(mesh_path, "ma_fit")


def loft_bias(mesh_document: dict) -> dict:
    """The #400 signed-normal instrument applied to the fitted loft itself."""
    import score_surface

    vertices = []
    faces = []
    offset = 0
    for surface in mesh_document["surfaces"]:
        positions = np.array(surface["positions"], dtype=np.float64).reshape(-1, 3)
        indices = np.array(surface["indices"], dtype=np.int64).reshape(-1, 3) + offset
        vertices.append(positions)
        faces.append(indices)
        offset += len(positions)
    vertices = np.concatenate(vertices)
    faces = np.concatenate(faces)
    setup = score_surface.build_labels(geometry_reconstruction())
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
        "population": "the same 2 375 withheld SFM wall labels as #400",
    }


def geometry_reconstruction():
    import geometry_common

    return geometry_common.reconstruction()


def g7(mesh_path) -> dict:
    import leave_one_out_overlap_g7 as fusion

    shutil.copyfile(
        common.FUSION_EVIDENCE / "provenance/atlas_resolution.json",
        common.PROVENANCE / "atlas_resolution.json",
    )
    original = {
        "provenance": common.match.PROVENANCE,
        "evidence": common.match.EVIDENCE,
        "mesh_path": common.match.mesh_path,
    }
    common.match.PROVENANCE = common.PROVENANCE
    common.match.EVIDENCE = common.EVIDENCE
    common.match.mesh_path = lambda: mesh_path
    try:
        status = fusion.main()
    finally:
        common.match.PROVENANCE = original["provenance"]
        common.match.EVIDENCE = original["evidence"]
        common.match.mesh_path = original["mesh_path"]
    written = common.PROVENANCE / "leave_one_out_overlap_g7.json"
    document = json.loads(written.read_text())
    document["issue"] = 404
    document["status"] = "full #397 G7 re-run on the MapAnything-fitted mesh"
    document["armed_mesh"] = str(mesh_path)
    common.write_json(ma_common.PROVENANCE / "g7.json", document)
    written.unlink()
    return {"exit_status": status}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", type=float, default=0.0)
    parser.add_argument("--skip-g7", action="store_true")
    options = parser.parse_args()
    sweep = sweep_uniform()
    passing = [float(scale) for scale, record in sweep.items() if record["pass"]]
    if options.scale:
        chosen = options.scale
    elif passing:
        chosen = max(passing)
    else:
        chosen = UNIFORM_LADDER[0]
    spec = uniform_spec(chosen)
    install_room(spec)
    mesh_path = common.RUNTIME / f"fields/ma_uniform_{chosen:.2f}_mesh.json"
    payload = {
        "schema_version": 1,
        "issue": 404,
        "status": "gates on the MapAnything-fitted loft",
        "uniform_ladder": sweep,
        "widest_passing_scale": max(passing) if passing else None,
        "chosen_scale": chosen,
        "candidate_id": spec["candidate_id"],
        "spec": str(TARGET_ROOM / ROOM_SPEC),
        "mesh": str(mesh_path),
        "g4": sweep[f"{chosen:.2f}"] | {"mesh": str(mesh_path)},
        "g5_oracle": g5_and_oracle(mesh_path),
        "loft_signed_bias": loft_bias(read_mesh(mesh_path)),
    }
    if not options.skip_g7:
        payload["g7"] = g7(mesh_path)
    ma_common.write_json(ma_common.PROVENANCE / "gates.json", payload)
    print(
        "GATES "
        f"scale={chosen} g4={payload['g4']['pass']} "
        f"oracle={payload['g5_oracle']['median_explained']} "
        f"g5_pass={payload['g5_oracle']['g5']['gate_g5_sampled_pass']} "
        f"g7={'skipped' if options.skip_g7 else payload['g7']['exit_status']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
