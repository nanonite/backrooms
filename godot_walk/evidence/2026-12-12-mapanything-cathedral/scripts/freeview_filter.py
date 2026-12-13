#!/usr/bin/env python3
"""#404: does the existing local FreeView reproduction change the Cathedral set?

The paper's filter is training-free, so this is exactly the #346 local
reproduction - consensus reference, per-collection Otsu thresholds, dual-cue
AND rejection - applied to the 20 Cathedral sample-A frames.  There are no
distractors in a contiguous clip, so every rejection is a false rejection and
the only question is whether the retained set changes.

Feature extraction needs torch, transformers and VGGT; it runs in the isolated
uv venv (which has the same VGGT checkpoint and the cached DINOv2 weights).
The decision step is CPU-only and runs in the project Python.

Run:
    ~/anaconda3/envs/nerfstudio/bin/python freeview_filter.py [--force]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import ma_common  # isort: skip - sets sys.path

import numpy as np

FREEVIEW_DIR = ma_common.RUNTIME / "freeview"
MANIFEST = FREEVIEW_DIR / "manifest_cathedral_a.json"
FEATURES = FREEVIEW_DIR / "features_cathedral_a.npz"
FREEVIEW_OUTPUT = FREEVIEW_DIR / "freeview_cathedral_a.json"
ROBUST_OUTPUT = FREEVIEW_DIR / "robust_cathedral_a.json"
RUNNER = ma_common.ROOT / "godot_walk/scripts/run_freeview_vggt_pilot.py"
VGGT_ROOT = Path.home() / "vggt"
VGGT_MODEL = Path.home() / ".cache/torch/hub/checkpoints/model.pt"
DINO_DIR = (
    Path.home()
    / ".cache/huggingface/hub/models--facebook--dinov2-base"
    / "snapshots/f9e44c814b77203eaa57a6bdbbd535f21ede1415"
)
#: Sample A's five reserved evaluation frames (evalnear/evalfar groups).
EVALUATION_FRAMES = {
    "frame_15_idx1123.png",
    "frame_16_idx1131.png",
    "frame_17_idx1139.png",
    "frame_18_idx1147.png",
    "frame_19_idx1155.png",
}


def write_manifest() -> dict:
    names = sorted(path.name for path in ma_common.FRAMES_DIR.glob("*.png"))
    payload = {
        "schema_version": 1,
        "collection": "cathedral sample A (20 frames, 1080p, indices 1005-1155 step 8)",
        "entries": [{"name": name, "role": "scene"} for name in names],
    }
    FREEVIEW_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def run(command: list[str]) -> None:
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(
            f"command failed ({completed.returncode}): {' '.join(command)}\n"
            f"{completed.stderr[-1200:]}"
        )


def ensure_features() -> None:
    if FEATURES.is_file():
        return
    run(
        [
            str(ma_common.VENV_PYTHON),
            "-I",
            str(RUNNER),
            "features",
            "--images-dir",
            str(ma_common.FRAMES_DIR),
            "--manifest",
            str(MANIFEST),
            "--vggt-root",
            str(VGGT_ROOT),
            "--model-path",
            str(VGGT_MODEL),
            "--dino-model-dir",
            str(DINO_DIR),
            "--output",
            str(FEATURES),
        ]
    )


def evaluate(algorithm: str, output: Path, threshold: float | None) -> dict:
    if not output.is_file():
        command = [
            sys.executable,
            "-I",
            str(RUNNER),
            "evaluate",
            "--features",
            str(FEATURES),
            "--algorithm",
            algorithm,
            "--output",
            str(output),
        ]
        if threshold is not None:
            command += ["--threshold", str(threshold)]
        run(command)
    return json.loads(output.read_text())


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    options = parser.parse_args(arguments)
    if options.force:
        for path in (FEATURES, FREEVIEW_OUTPUT, ROBUST_OUTPUT):
            path.unlink(missing_ok=True)
    manifest = write_manifest()
    ensure_features()
    freeview = evaluate("freeview", FREEVIEW_OUTPUT, None)
    robust = evaluate("robust", ROBUST_OUTPUT, 0.4)

    rejected = list(freeview["rejected_frame_ids"])
    retained = [entry["name"] for entry in manifest["entries"]]
    retained = [name for name in retained if name not in rejected]
    with np.load(FEATURES, allow_pickle=False) as bundle:
        reference = str(bundle["reference_frame_id"][0])
        elapsed = float(bundle["elapsed_seconds"][0])
        peak = float(bundle["peak_vram_mib"][0])
    payload = {
        "schema_version": 1,
        "issue": 404,
        "status": "FreeView-style filter on the Cathedral frame set",
        "implementation": {
            "runner": str(RUNNER.relative_to(ma_common.ROOT)),
            "algorithm": "consensus reference + per-collection Otsu + dual-cue AND",
            "untouched": True,
        },
        "collection": {
            "frames": len(manifest["entries"]),
            "distractors": 0,
            "source": "cathedral sample A chrono frames 1005-1155 step 8",
        },
        "reference_frame": reference,
        "freeview": {
            "appearance_threshold": freeview["appearance_threshold"],
            "geometry_threshold": freeview["geometry_threshold"],
            "k": freeview["k"],
            "retained": retained,
            "retained_count": len(retained),
            "rejected": rejected,
            "rejected_count": len(rejected),
            "set_changed": bool(rejected),
            "rejected_are_reserved_evaluation_frames": set(rejected)
            <= EVALUATION_FRAMES,
            "reserved_evaluation_frames": sorted(EVALUATION_FRAMES),
            "scores": {
                view["frame_id"]: {
                    "appearance_relevance": round(view["appearance_relevance"], 4),
                    "geometry_relevance": round(view["geometry_relevance"], 4),
                    "decision": view["decision"],
                }
                for view in freeview["views"]
            },
        },
        "robust_fixed_0p4": {
            "retained_count": robust["metrics"]["scene_kept"],
            "rejected": robust["rejected_frame_ids"],
            "set_changed": bool(robust["rejected_frame_ids"]),
            "scores": {
                view["frame_id"]: {
                    "robust_score": round(view["robust_score"], 4),
                    "decision": view["decision"],
                }
                for view in robust["views"]
            },
        },
        "runtime": {
            "feature_seconds": round(elapsed, 2),
            "peak_vram_mib": round(peak, 1),
            "dtype": "bf16",
            "input_count": len(manifest["entries"]),
        },
        "operator_approved": False,
    }
    ma_common.write_json(ma_common.PROVENANCE / "freeview.json", payload)
    print(
        "FREEVIEW "
        f"retained={len(retained)}/{len(manifest['entries'])} "
        f"rejected={rejected} set_changed={payload['freeview']['set_changed']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
