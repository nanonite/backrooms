#!/usr/bin/env python3
"""Measure one #418 Luanti capture pass with the #417 metrics and report gaps.

Stages the view PNGs in tour order into a runtime frames directory, runs the
unchanged #417 tool godot_walk/scripts/aesthetic_capture.py on it (same OKLab
palette, luminance percentiles/curve, chroma, CCT, vignette, grain, bloom),
then compares the pass summary with the #417 content-frame reference targets
and writes the distance table and largest-gap ranking.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parents[1]
AESTHETIC_CAPTURE = REPO / "godot_walk/scripts/aesthetic_capture.py"
RUNTIME = Path("/mnt/sharedOs/backrooms-track-a-runtime/luanti")

VIEW_ORDER = [
    "spawn_entry",
    "entry_look_north",
    "entry_look_south",
    "lane_a_dim",
    "crosslink_ab",
    "landmark_b",
    "lane_c_loop",
    "rest_alcove_c",
    "lane_c_east",
    "merge_m1",
    "merge_look_back",
    "walk_end",
]

# #417 content-frame fit targets (REPORT.md section 3, frames with
# black_fraction <= 0.5; profile provenance frame_filter).
REFERENCE_CONTENT_TARGETS = {
    "mean_luma": 0.2150,
    "mean_linear_luminance": 0.10479,
    "luminance_p05": 0.05894,
    "luminance_p25": 0.09000,
    "luminance_p50": 0.14319,
    "luminance_p75": 0.29278,
    "luminance_p95": 0.62285,
    "black_fraction": 0.165,
    "saturation_mean": 0.294,
    "oklab_chroma_mean": 0.01433,
    "contrast_std": 0.190,
    "contrast_p95_p5": 0.564,
    "cct_kelvin_median": 5023.3,
    "warm_cool_index": 0.110,
    "vignette_index": 0.252,
    "outer_to_center_ratio": 1.331,
    "grain_sigma": 0.01494,
    "bloom_halo": 0.250,
    "bright_fraction": 0.0689,
    "haze_rgb": [0.4417, 0.4267, 0.4113],
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_views_tsv(path: Path) -> list[dict]:
    records = []
    if not path.is_file():
        return records
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            records.append(
                {
                    "label": parts[0],
                    "path": parts[1],
                    "timestamp": float(parts[2]),
                }
            )
    return records


def _flatten_summary(payload: dict) -> dict:
    summary = payload["summary"]
    frames = payload["frames"]
    linear_luminance = [
        float(frame["mean_linear_luminance"]) for frame in frames if frame.get("mean_linear_luminance") is not None
    ]
    values = {
        "mean_luma": summary.get("mean_luma"),
        "mean_linear_luminance": round(sum(linear_luminance) / len(linear_luminance), 5)
        if linear_luminance
        else None,
        "saturation_mean": summary.get("saturation_mean"),
        "oklab_chroma_mean": summary.get("oklab_chroma_mean"),
        "oklab_chroma_p90": summary.get("oklab_chroma_p90"),
        "contrast_std": summary.get("contrast_std"),
        "contrast_p95_p5": summary.get("contrast_p95_p5"),
        "cct_kelvin_median": summary.get("cct_kelvin_median"),
        "warm_cool_index": summary.get("warm_cool_index"),
        "haze_rgb": summary.get("haze_rgb"),
        "vignette_index": summary.get("vignette_index"),
        "outer_to_center_ratio": summary.get("outer_to_center_ratio"),
        "radial_slope": summary.get("radial_slope"),
        "grain_sigma": summary.get("grain_sigma"),
        "bloom_halo": summary.get("bloom_halo"),
        "bright_fraction": summary.get("bright_fraction"),
        "black_fraction": summary.get("black_fraction"),
        "white_clip_fraction": summary.get("white_clip_fraction"),
    }
    percentiles = summary.get("luminance_percentiles", {})
    for key in ("p05", "p25", "p50", "p75", "p95"):
        values[f"luminance_{key}"] = percentiles.get(key)
    return values


def compute_distances(ours: dict, targets: dict) -> dict:
    distances = {}
    for key, target in targets.items():
        value = ours.get(key)
        if value is None:
            distances[key] = {"ours": None, "target": target, "abs_distance": None, "relative": None}
            continue
        if isinstance(target, list):
            if not isinstance(value, list) or len(value) != len(target):
                distances[key] = {"ours": value, "target": target, "abs_distance": None, "relative": None}
                continue
            abs_distance = max(abs(float(a) - float(b)) for a, b in zip(value, target))
            target_norm = sum(float(b) for b in target) / len(target)
            distances[key] = {
                "ours": value,
                "target": target,
                "abs_distance": round(abs_distance, 5),
                "relative": round(abs_distance / max(target_norm, 1e-9), 5),
            }
        else:
            abs_distance = abs(float(value) - float(target))
            distances[key] = {
                "ours": round(float(value), 5),
                "target": round(float(target), 5),
                "signed_delta": round(float(value) - float(target), 5),
                "abs_distance": round(abs_distance, 5),
                "relative": round(abs_distance / max(abs(float(target)), 1e-9), 5),
            }
    ranked = sorted(
        (
            {
                "metric": key,
                "ours": item["ours"],
                "target": item["target"],
                "abs_distance": item["abs_distance"],
                "relative": item["relative"],
            }
            for key, item in distances.items()
            if item["relative"] is not None
        ),
        key=lambda item: item["relative"],
        reverse=True,
    )
    return {"per_metric": distances, "largest_gaps": ranked}


def measure_tag(tag: str, out_root: Path) -> dict:
    RUNTIME / "screenshots" / "atmosphere_capture" / tag
    tsv = RUNTIME / "logs" / f"atmosphere_capture_{tag}_views.tsv"
    views = parse_views_tsv(tsv)
    if not views:
        raise RuntimeError(f"no capture TSV found: {tsv}")
    ordered = []
    by_label = {record["label"]: record for record in views}
    for label in VIEW_ORDER:
        if label in by_label:
            ordered.append(by_label[label])
    for record in views:
        if record["label"] not in VIEW_ORDER:
            ordered.append(record)
    staging = RUNTIME / "logs" / f"atmosphere_measure_{tag}" / "frames"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True, exist_ok=True)
    frame_records = []
    for index, record in enumerate(ordered):
        source = Path(record["path"])
        if not source.is_absolute():
            source = RUNTIME / source
        if not source.is_file():
            raise RuntimeError(f"missing capture for {record['label']}: {source}")
        target = staging / f"{index:02d}_{record['label']}.png"
        shutil.copy2(source, target)
        frame_records.append(
            {
                "index": index,
                "label": record["label"],
                "source_runtime_path": str(source),
                "staged_path": str(target),
                "sha256": sha256_file(source),
                "height_width": None,
                "timestamp": record["timestamp"],
            }
        )
    out_dir = out_root / tag
    out_dir.mkdir(parents=True, exist_ok=True)
    completed = subprocess.run(
        [
            sys.executable,
            str(AESTHETIC_CAPTURE),
            "--frames-dir",
            str(staging),
            "--out",
            str(out_dir),
            "--fps",
            "1.0",
            "--palette-k",
            "10",
            "--fixed-interval",
            "1.0",
            "--min-section-seconds",
            "1.0",
            "--label",
            f"luanti-atmosphere-demo-{tag}",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads((out_dir / "metrics.json").read_text(encoding="utf-8"))
    ours = _flatten_summary(payload)
    distances = compute_distances(ours, REFERENCE_CONTENT_TARGETS)
    server_metrics_path = RUNTIME / "logs" / f"atmosphere_capture_{tag}_server_metrics.json"
    server_metrics = (
        json.loads(server_metrics_path.read_text(encoding="utf-8"))
        if server_metrics_path.is_file()
        else None
    )
    renderer_text = ""
    renderer_path = RUNTIME / "logs" / f"atmosphere_{tag}_renderer.txt"
    if renderer_path.is_file():
        renderer_text = renderer_path.read_text(encoding="utf-8", errors="replace")
    vram_files = {}
    for suffix in ("before", "during", "after"):
        path = RUNTIME / "logs" / f"atmosphere_{tag}_vram_{suffix}.txt"
        if path.is_file():
            vram_files[suffix] = path.read_text(encoding="utf-8", errors="replace").strip()
    summary = {
        "schema_version": 1,
        "issue": 418,
        "tag": tag,
        "captured_frames": frame_records,
        "tool": {
            "script": "godot_walk/scripts/aesthetic_capture.py",
            "measurement_tool_version": payload.get("tool_version"),
            "combined_stdout": completed.stdout.strip(),
            "metrics_json_sha256": sha256_file(out_dir / "metrics.json"),
            "frames_csv_sha256": sha256_file(out_dir / "frames.csv"),
        },
        "ours_summary": ours,
        "reference_targets": REFERENCE_CONTENT_TARGETS,
        "reference_targets_source": (
            "godot_walk/evidence/2026-12-16-aesthetic-capture/REPORT.md section 3 "
            "content-frame fit (475 frames with black_fraction <= 0.5)"
        ),
        "distances": distances,
        "per_view": {
            frame.get("frame_index", index): {
                "label": frame_records[index]["label"] if index < len(frame_records) else None,
                "mean_luma": frame.get("mean_luma"),
                "cct_kelvin": (frame.get("cct") or {}).get("cct_kelvin"),
                "oklab_chroma_mean": frame.get("oklab_chroma_mean"),
                "saturation_mean": frame.get("saturation_mean"),
                "vignette_index": frame.get("vignette_index"),
                "grain_sigma": frame.get("grain_sigma"),
                "haze_hex": frame.get("haze_hex"),
                "black_fraction": frame.get("black_fraction"),
            }
            for index, frame in enumerate(payload.get("frames", []))
        },
        "server_metrics_path": str(server_metrics_path) if server_metrics is not None else None,
        "server_metrics_sha256": sha256_file(server_metrics_path) if server_metrics is not None else None,
        "server_metrics": server_metrics,
        "renderer": renderer_text.strip(),
        "vram_records": vram_files,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--out-root", type=Path, default=EVIDENCE / "measurements")
    args = parser.parse_args()
    summary = measure_tag(args.tag, args.out_root)
    print(
        json.dumps(
            {
                "tag": args.tag,
                "mean_luma": summary["ours_summary"]["mean_luma"],
                "largest_gaps": summary["distances"]["largest_gaps"][:8],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
