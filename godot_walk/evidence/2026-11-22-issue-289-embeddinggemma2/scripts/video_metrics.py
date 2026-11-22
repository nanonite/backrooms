#!/usr/bin/env python3
"""Compare whole-video embeddings with frame means, room centroids and text anchors."""

from __future__ import annotations

import itertools
import json

import numpy as np
from metrics_common import cosine, load_json, load_modules, module_centroid, style_key
from spike_common import EVIDENCE_DIR, save_json

EXPECTED_STYLE = {
    "antelope-000s": "slot-canyon-courtyard",
    "antelope-020s": "slot-canyon-courtyard",
    "verdure-300s": "wooden-verdure-hall",
}


def comparison(
    items: list[dict], modules: list[dict], anchors: list[dict]
) -> list[dict]:
    rows = []
    for item in items:
        vector = np.asarray(item["vector"])
        frame_mean = np.asarray(item["mean_frame_vector"])
        ranked = sorted(
            (
                (module["module_id"], cosine(vector, module_centroid(module)))
                for module in modules
            ),
            key=lambda pair: pair[1],
            reverse=True,
        )
        anchor_ranked = sorted(
            (
                (anchor["key"], cosine(vector, np.asarray(anchor["vector"])))
                for anchor in anchors
            ),
            key=lambda pair: pair[1],
            reverse=True,
        )
        expected = EXPECTED_STYLE.get(item["id"])
        expected_rank = next(
            (
                index + 1
                for index, (key, _) in enumerate(ranked)
                if expected and style_key(key.split("__")[-1]) == expected
            ),
            None,
        )
        rows.append(
            {
                "id": item["id"],
                "clip_path": item["clip_path"],
                "video_vs_mean_frame_cosine": round(cosine(vector, frame_mean), 5),
                "nearest_module": ranked[0][0],
                "nearest_module_cosine": round(ranked[0][1], 5),
                "expected_style": expected,
                "expected_style_rank": expected_rank,
                "top1_text_anchor": anchor_ranked[0][0],
                "top1_text_anchor_cosine": round(anchor_ranked[0][1], 5),
                "module_scores": {key: round(value, 5) for key, value in ranked[:4]},
            }
        )
    return rows


def pairwise(items: list[dict]) -> list[dict]:
    return [
        {
            "left": left["id"],
            "right": right["id"],
            "cosine_distance": round(
                1.0 - cosine(np.asarray(left["vector"]), np.asarray(right["vector"])), 5
            ),
        }
        for left, right in itertools.combinations(items, 2)
    ]


def main() -> None:
    payload = load_json(EVIDENCE_DIR / "results" / "video_embeddings.v1.json")
    anchors = load_json(EVIDENCE_DIR / "results" / "text_anchors.v1.json")[
        "room_anchors"
    ]
    modules = load_modules()
    items = payload["items"]
    rows = comparison(items, modules, anchors)
    payload_out = {
        "schema_version": 1,
        "videos": len(items),
        "mean_video_vs_frame_cosine": round(
            float(np.mean([row["video_vs_mean_frame_cosine"] for row in rows])), 5
        ),
        "expected_style_top1": sum(
            1
            for row in rows
            if row["expected_style"] and row["expected_style_rank"] == 1
        ),
        "expected_style_videos": sum(1 for row in rows if row["expected_style"]),
        "per_video": rows,
        "pairwise": pairwise(items),
    }
    save_json(EVIDENCE_DIR / "results" / "video_comparison.json", payload_out)
    print(
        json.dumps(
            {
                key: payload_out[key]
                for key in (
                    "videos",
                    "mean_video_vs_frame_cosine",
                    "expected_style_top1",
                    "expected_style_videos",
                )
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
