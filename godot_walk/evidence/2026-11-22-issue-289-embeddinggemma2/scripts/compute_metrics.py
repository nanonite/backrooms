#!/usr/bin/env python3
"""Nearest-neighbour, centroid, text-anchor and drift metrics for issue 289."""

from __future__ import annotations

import json

import numpy as np
from metrics_common import (
    auc,
    centroid,
    cosine,
    load_json,
    load_modules,
    module_centroid,
    module_vectors,
    style_key,
    unit,
)
from spike_common import EVIDENCE_DIR, save_json


def nearest_neighbours(modules: list[dict]) -> dict:
    rows = []
    for module in modules:
        for capture in module["captures"]:
            scored = []
            for other in modules:
                for candidate in other["captures"]:
                    if candidate["path"] == capture["path"]:
                        continue
                    scored.append(
                        {
                            "path": candidate["path"],
                            "module_id": other["module_id"],
                            "same_module": other["module_id"] == module["module_id"],
                            "cosine": round(
                                cosine(
                                    np.asarray(capture["vector"]),
                                    np.asarray(candidate["vector"]),
                                ),
                                5,
                            ),
                        }
                    )
            scored.sort(key=lambda row: row["cosine"], reverse=True)
            rows.append(
                {
                    "module_id": module["module_id"],
                    "path": capture["path"],
                    "top5": scored[:5],
                    "nearest_same_module": scored[0]["same_module"],
                }
            )
    same = sum(1 for row in rows if row["nearest_same_module"])
    return {
        "schema_version": 1,
        "images": len(rows),
        "nearest_same_module_count": same,
        "nearest_same_module_rate": round(same / len(rows), 4) if rows else None,
        "per_image": rows,
    }


def centroid_metrics(modules: list[dict]) -> dict:
    centroids = np.stack([module_centroid(module) for module in modules])
    matrix = np.clip(centroids @ centroids.T, -1.0, 1.0)
    nearest = []
    for index, module in enumerate(modules):
        order = np.argsort(-matrix[index])
        others = [int(position) for position in order if int(position) != index]
        nearest.append(
            {
                "module_id": module["module_id"],
                "label": module["label"],
                "nearest_other_module": modules[others[0]]["module_id"],
                "nearest_other_cosine": round(float(matrix[index, others[0]]), 5),
            }
        )
    leave_one_out = []
    for index, module in enumerate(modules):
        for capture in module["captures"]:
            vector = unit(np.asarray(capture["vector"]))
            scores = [
                (float(vector @ centroids[other]), other)
                for other in range(len(modules))
                if other != index
            ]
            scores.sort(reverse=True)
            top1 = modules[scores[0][1]]["module_id"]
            leave_one_out.append(
                {
                    "path": capture["path"],
                    "true_module": module["module_id"],
                    "top1_module": top1,
                    "top1_correct": top1 == module["module_id"],
                    "top3_correct": module["module_id"]
                    in [modules[item[1]]["module_id"] for item in scores[:3]],
                }
            )
    return {
        "schema_version": 1,
        "module_ids": [module["module_id"] for module in modules],
        "cosine_matrix": [[round(float(value), 5) for value in row] for row in matrix],
        "nearest_other": nearest,
        "leave_one_out_top1_accuracy": round(
            sum(row["top1_correct"] for row in leave_one_out) / len(leave_one_out), 4
        ),
        "leave_one_out_top3_accuracy": round(
            sum(row["top3_correct"] for row in leave_one_out) / len(leave_one_out), 4
        ),
        "leave_one_out": leave_one_out,
    }


def style_metrics(modules: list[dict]) -> dict:
    styles = sorted({style_key(module["room"]) for module in modules})
    items = [
        (
            style_key(module["room"]),
            capture["path"],
            unit(np.asarray(capture["vector"])),
        )
        for module in modules
        for capture in module["captures"]
    ]
    rows = []
    for index, (own, path, vector) in enumerate(items):
        scores = []
        for style in styles:
            peers = [
                other
                for other_index, (other_style, _other_path, other) in enumerate(items)
                if other_index != index and other_style == style
            ]
            if peers:
                scores.append((style, float(vector @ centroid(np.stack(peers)))))
        scores.sort(key=lambda pair: pair[1], reverse=True)
        rows.append(
            {
                "path": path,
                "true_style": own,
                "top1_style": scores[0][0],
                "top1_correct": scores[0][0] == own,
                "top3_correct": own in [style for style, _ in scores[:3]],
                "margin": round(scores[0][1] - scores[1][1], 5),
            }
        )
    nearest_style = []
    for module in modules:
        for capture in module["captures"]:
            vector = unit(np.asarray(capture["vector"]))
            best = max(
                (float(vector @ np.asarray(other["vector"])), other)
                for other_module in modules
                for other in other_module["captures"]
                if other["path"] != capture["path"]
            )
            nearest_style.append(
                style_key(best[1]["path"].split("/rooms/")[-1].split("/")[0])
                == style_key(module["room"])
            )
    return {
        "styles": styles,
        "leave_one_image_out_style_top1_accuracy": round(
            sum(row["top1_correct"] for row in rows) / len(rows), 4
        ),
        "leave_one_image_out_style_top3_accuracy": round(
            sum(row["top3_correct"] for row in rows) / len(rows), 4
        ),
        "mean_top1_minus_top2_margin": round(
            float(np.mean([row["margin"] for row in rows])), 5
        ),
        "nearest_image_same_style_rate": round(
            sum(nearest_style) / len(nearest_style), 4
        ),
        "per_image": rows,
    }


def quality_separation(modules: list[dict]) -> dict:
    accepted = [module for module in modules if module["label"] != "pending_review"]
    operator_only = [
        module for module in modules if module["label"] == "operator_accepted"
    ]
    pending = [module for module in modules if module["label"] == "pending_review"]
    output = {}
    for name, positive in (
        ("accepted_including_task_designated", accepted),
        ("operator_accepted_only", operator_only),
    ):
        pos_centroids = np.stack([module_centroid(module) for module in positive])
        neg_centroids = np.stack([module_centroid(module) for module in pending])
        module_scores, module_labels = [], []
        for module in modules:
            vector = module_centroid(module)
            pos = [
                float(vector @ value)
                for index, value in enumerate(pos_centroids)
                if positive[index]["module_id"] != module["module_id"]
            ]
            neg = [
                float(vector @ value)
                for index, value in enumerate(neg_centroids)
                if pending[index]["module_id"] != module["module_id"]
            ]
            if not pos or not neg:
                continue
            module_scores.append(max(pos) - max(neg))
            module_labels.append(0 if module["label"] == "pending_review" else 1)
        image_scores, image_labels = [], []
        for module in modules:
            for capture in module["captures"]:
                vector = unit(np.asarray(capture["vector"]))
                pos = [
                    float(vector @ value)
                    for index, value in enumerate(pos_centroids)
                    if positive[index]["module_id"] != module["module_id"]
                ]
                neg = [
                    float(vector @ value)
                    for index, value in enumerate(neg_centroids)
                    if pending[index]["module_id"] != module["module_id"]
                ]
                if not pos or not neg:
                    continue
                image_scores.append(max(pos) - max(neg))
                image_labels.append(0 if module["label"] == "pending_review" else 1)
        output[name] = {
            "positive_modules": [module["module_id"] for module in positive],
            "negative_modules": [module["module_id"] for module in pending],
            "image_level_auc": round(
                auc(np.asarray(image_scores), np.asarray(image_labels)), 4
            ),
            "module_level_auc": round(
                auc(np.asarray(module_scores), np.asarray(module_labels)), 4
            ),
        }
    output["caveat"] = (
        "Pending rooms are mostly socket variants or later variants of accepted rooms, not operator-rejected rooms. "
        "This AUC measures variant-vs-reference separation, not aesthetic quality."
    )
    return {"schema_version": 1, **output}


def text_anchor_metrics(modules: list[dict]) -> dict:
    anchors = load_json(EVIDENCE_DIR / "results" / "text_anchors.v1.json")
    room_anchors = anchors["room_anchors"]
    aesthetic = anchors["aesthetic_anchors"]
    per_module, per_image = [], []
    for module in modules:
        vector = module_centroid(module)
        scores = [
            (key, float(vector @ np.asarray(anchor["vector"])))
            for key, anchor in ((anchor["key"], anchor) for anchor in room_anchors)
        ]
        scores.sort(key=lambda item: item[1], reverse=True)
        per_module.append(
            {
                "module_id": module["module_id"],
                "expected_style": style_key(module["room"]),
                "top1_style": scores[0][0],
                "top1_correct": scores[0][0] == style_key(module["room"]),
                "scores": {key: round(value, 5) for key, value in scores},
            }
        )
        for capture in module["captures"]:
            image = unit(np.asarray(capture["vector"]))
            image_scores = sorted(
                (
                    (anchor["key"], float(image @ np.asarray(anchor["vector"])))
                    for anchor in room_anchors
                ),
                key=lambda item: item[1],
                reverse=True,
            )
            per_image.append(
                {
                    "path": capture["path"],
                    "top1_style": image_scores[0][0],
                    "top1_correct": image_scores[0][0] == style_key(module["room"]),
                }
            )
    aesthetic_rows = []
    for anchor in aesthetic:
        values = {
            module["module_id"]: round(
                float(module_centroid(module) @ np.asarray(anchor["vector"])), 5
            )
            for module in modules
        }
        accepted = [
            value
            for module in modules
            if module["label"] != "pending_review"
            for value in [values[module["module_id"]]]
        ]
        pending = [
            values[module["module_id"]]
            for module in modules
            if module["label"] == "pending_review"
        ]
        aesthetic_rows.append(
            {
                "key": anchor["key"],
                "text": anchor["text"],
                "per_module": values,
                "accepted_mean": round(float(np.mean(accepted)), 5),
                "pending_mean": round(float(np.mean(pending)), 5),
                "accepted_minus_pending": round(
                    float(np.mean(accepted) - np.mean(pending)), 5
                ),
            }
        )
    cross_modal = []
    for module in modules:
        text = unit(np.asarray(module["module_text_vector"]))
        scores = sorted(
            (
                (other["module_id"], float(text @ module_centroid(other)))
                for other in modules
            ),
            key=lambda item: item[1],
            reverse=True,
        )
        cross_modal.append(
            {
                "module_id": module["module_id"],
                "rank_of_own_centroid": 1
                + [item[0] for item in scores].index(module["module_id"]),
                "top1_module": scores[0][0],
                "top1_correct": scores[0][0] == module["module_id"],
                "own_cosine": round(dict(scores)[module["module_id"]], 5),
            }
        )
    return {
        "schema_version": 1,
        "module_anchor_top1_accuracy": round(
            sum(row["top1_correct"] for row in per_module) / len(per_module), 4
        ),
        "image_anchor_top1_accuracy": round(
            sum(row["top1_correct"] for row in per_image) / len(per_image), 4
        ),
        "per_module": per_module,
        "per_image_summary": {
            "images": len(per_image),
            "correct": sum(row["top1_correct"] for row in per_image),
        },
        "aesthetic_anchors": aesthetic_rows,
        "module_text_cross_modal_top1_accuracy": round(
            sum(row["top1_correct"] for row in cross_modal) / len(cross_modal), 4
        ),
        "module_text_cross_modal": cross_modal,
    }


def drift_metrics(modules: list[dict]) -> dict:
    by_room = {module["room"]: module for module in modules}
    family = [
        "slot-canyon-courtyard-v1",
        "slot-canyon-courtyard-v2",
        "slot-canyon-courtyard-v3",
    ]
    pairs = {}
    for left, right in (
        ("slot-canyon-courtyard-v1", "slot-canyon-courtyard-v2"),
        ("slot-canyon-courtyard-v2", "slot-canyon-courtyard-v3"),
        ("slot-canyon-courtyard-v1", "slot-canyon-courtyard-v3"),
    ):
        pairs[f"{left} -> {right}"] = matched_drift(by_room[left], by_room[right])
    dispersions = {room: within_dispersion(by_room[room]) for room in family}
    v2 = module_centroid(by_room["slot-canyon-courtyard-v2"])
    cross = [
        1.0 - float(v2 @ module_centroid(module))
        for module in modules
        if module["room"] not in family
    ]
    cross_mean = float(np.mean(cross)) if cross else float("nan")
    v2_v3 = pairs["slot-canyon-courtyard-v2 -> slot-canyon-courtyard-v3"][
        "mean_cosine_distance"
    ]
    return {
        "schema_version": 1,
        "matched_pose_drift": pairs,
        "within_module_mean_pairwise_distance": dispersions,
        "cross_room_distance_from_v2": {
            "mean": round(cross_mean, 5),
            "min": round(float(np.min(cross)), 5),
            "max": round(float(np.max(cross)), 5),
        },
        "normalized_v2_to_v3_drift": round(v2_v3 / cross_mean, 4)
        if cross_mean
        else None,
        "interpretation": "1 - cosine; normalised drift is the v2->v3 matched-pose mean divided by the mean v2-to-other-room centroid distance.",
    }


def matched_drift(left: dict, right: dict) -> dict:
    right_by_name = {
        capture["path"].split("/")[-1]: capture for capture in right["captures"]
    }
    rows = []
    for capture in left["captures"]:
        name = capture["path"].split("/")[-1]
        if name not in right_by_name:
            continue
        other = right_by_name[name]
        distance = 1.0 - cosine(
            np.asarray(capture["vector"]), np.asarray(other["vector"])
        )
        rows.append({"pose": name, "cosine_distance": round(distance, 5)})
    values = [row["cosine_distance"] for row in rows]
    return {
        "matched_poses": len(rows),
        "mean_cosine_distance": round(float(np.mean(values)), 5) if values else None,
        "max_cosine_distance": round(float(np.max(values)), 5) if values else None,
        "per_pose": rows,
    }


def within_dispersion(module: dict) -> float:
    vectors = module_vectors(module)
    distances = [
        1.0 - cosine(vectors[i], vectors[j])
        for i in range(len(vectors))
        for j in range(i + 1, len(vectors))
    ]
    return round(float(np.mean(distances)), 5) if distances else float("nan")


def main() -> None:
    modules = load_modules()
    results = {
        "nearest_neighbours": nearest_neighbours(modules),
        "centroids": centroid_metrics(modules),
        "styles": style_metrics(modules),
        "quality_separation": quality_separation(modules),
        "text_anchors": text_anchor_metrics(modules),
        "drift": drift_metrics(modules),
    }
    for name, payload in results.items():
        save_json(EVIDENCE_DIR / "results" / f"{name}.json", payload)
    print(
        json.dumps(
            {
                name: {
                    key: value
                    for key, value in payload.items()
                    if key
                    not in {"per_image", "leave_one_out", "per_module", "cosine_matrix"}
                }
                for name, payload in results.items()
            },
            indent=2,
        )[:4000]
    )


if __name__ == "__main__":
    main()
