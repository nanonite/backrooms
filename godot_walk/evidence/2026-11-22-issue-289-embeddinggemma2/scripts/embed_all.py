#!/usr/bin/env python3
"""Embed capture images, module text, room anchors, audio and video for issue 289."""

from __future__ import annotations

import json

import numpy as np
from spike_common import (
    EVIDENCE_DIR,
    GIBIBYTE,
    MODEL_ID,
    REPO_ROOT,
    embed,
    load_model,
    save_json,
    utc_now,
    vram_guard,
)

ANCHORS = [
    (
        "slot-canyon-courtyard",
        "a sunlit slot canyon with orange sandstone walls and a narrow strip of sky",
    ),
    (
        "wooden-verdure-hall",
        "a wooden hall with tall sash windows and green foliage outside",
    ),
    (
        "industrial-hall-panorama",
        "an industrial hall with rows of roof skylights and concrete columns",
    ),
    (
        "nested-light-corridor",
        "a nested corridor with lit wall panels and repeated portal frames",
    ),
    (
        "snow-garden-courtyard",
        "a snow-covered garden courtyard with a stone bench and bare trees",
    ),
    (
        "chevron-corridor",
        "a red chevron-patterned corridor with a drop ceiling and fluorescent lights",
    ),
    (
        "chevron-cross-corridor",
        "a red chevron-patterned cross corridor with ceiling light panels",
    ),
    ("debris-window-rock-room", "a rock room with debris and a bright window opening"),
]
AESTHETIC_ANCHORS = [
    ("warm_natural_cinematic", "warm natural cinematic light on stone and wood"),
    ("flat_blocky_game_texture", "flat blocky low-resolution video game texture"),
    ("bright_sterile_fluorescent", "bright sterile fluorescent interior"),
    ("dark_claustrophobic", "dark claustrophobic enclosed space"),
    ("outdoor_open_sky", "outdoor scene with open sky and daylight"),
    (
        "repetitive_industrial",
        "repetitive industrial structure with columns and roof panels",
    ),
]


def module_vector(model, capture: dict) -> np.ndarray:
    return embed(model, {"image": str(REPO_ROOT / capture["path"])})


def text_vectors(model, texts: list[str]) -> np.ndarray:
    try:
        matrix = model.encode(
            texts, prompt_name="Classification", normalize_embeddings=True
        )
    except (KeyError, ValueError):
        matrix = model.encode(texts, normalize_embeddings=True)
    return np.asarray(matrix, dtype=np.float32)


def write_module(model, module: dict) -> dict:
    vectors = [module_vector(model, capture) for capture in module["captures"]]
    text_vector = text_vectors(model, [module["module_text"]])[0]
    payload = {
        "schema_version": 1,
        "created_at_utc": utc_now(),
        "model_id": MODEL_ID,
        "module_id": module["module_id"],
        "source_id": module["source_id"],
        "room": module["room"],
        "label": module["label"],
        "acceptance_evidence": module["acceptance_evidence"],
        "module_text": module["module_text"],
        "module_text_vector": [round(float(value), 7) for value in text_vector],
        "captures": [
            {**capture, "vector": [round(float(value), 7) for value in vector]}
            for capture, vector in zip(module["captures"], vectors)
        ],
    }
    save_json(EVIDENCE_DIR / "embeddings" / f"{module['module_id']}.v1.json", payload)
    return payload


def embed_named(
    model, records: list[dict], key: str, field: str = "path"
) -> list[dict]:
    output = []
    for record in records:
        vector = embed(model, {key: str(REPO_ROOT / record[field])})
        output.append(
            {**record, "vector": [round(float(value), 7) for value in vector]}
        )
    return output


def guard_receipt(model) -> dict:
    import torch

    free_bytes, total_bytes = torch.cuda.mem_get_info()
    receipt = {
        "free_after_load_gib": round(free_bytes / GIBIBYTE, 3),
        "total_vram_gib": round(total_bytes / GIBIBYTE, 3),
        "headroom_after_load_fraction": round(free_bytes / total_bytes, 3),
        "parameters_millions": round(
            sum(p.numel() for p in model.parameters()) / 1e6, 3
        ),
        "dtype": str(next(model.parameters()).dtype),
        "checked_at_utc": utc_now(),
        "verdict": "pass" if free_bytes >= total_bytes * 0.20 else "refused",
    }
    return receipt


def main() -> None:
    manifest = json.loads((EVIDENCE_DIR / "manifest.json").read_text(encoding="utf-8"))
    before = vram_guard(required_gib=4.0)
    model = load_model()
    after = guard_receipt(model)
    save_json(
        EVIDENCE_DIR / "resource" / "guard_receipt.json",
        {"schema_version": 1, "before_load": before, "after_load": after},
    )
    if after["verdict"] != "pass":
        raise SystemExit(f"GUARD REFUSED after load: {json.dumps(after)}")

    modules = [write_module(model, module) for module in manifest["modules"]]
    anchors = text_vectors(model, [anchor for _, anchor in ANCHORS])
    aesthetics = text_vectors(model, [anchor for _, anchor in AESTHETIC_ANCHORS])
    save_json(
        EVIDENCE_DIR / "results" / "text_anchors.v1.json",
        {
            "schema_version": 1,
            "model_id": MODEL_ID,
            "room_anchors": [
                {
                    "key": key,
                    "text": text,
                    "vector": [round(float(v), 7) for v in vector],
                }
                for (key, text), vector in zip(ANCHORS, anchors)
            ],
            "aesthetic_anchors": [
                {
                    "key": key,
                    "text": text,
                    "vector": [round(float(v), 7) for v in vector],
                }
                for (key, text), vector in zip(AESTHETIC_ANCHORS, aesthetics)
            ],
        },
    )
    save_json(
        EVIDENCE_DIR / "results" / "audio_embeddings.v1.json",
        {
            "schema_version": 1,
            "model_id": MODEL_ID,
            "items": embed_named(model, manifest["audio"], "audio"),
        },
    )
    save_json(
        EVIDENCE_DIR / "results" / "video_embeddings.v1.json",
        {
            "schema_version": 1,
            "model_id": MODEL_ID,
            "items": embed_named(model, manifest["videos"], "video", field="clip_path"),
        },
    )
    save_json(
        EVIDENCE_DIR / "results" / "spectrogram_embeddings.v1.json",
        {
            "schema_version": 1,
            "model_id": MODEL_ID,
            "items": embed_named(model, manifest["spectrograms"], "image"),
        },
    )
    print(
        json.dumps(
            {
                "modules": len(modules),
                "images": sum(len(module["captures"]) for module in modules),
                "audio": len(manifest["audio"]),
                "videos": len(manifest["videos"]),
                "spectrograms": len(manifest["spectrograms"]),
                "vram_after": after["free_after_load_gib"],
            }
        )
    )


if __name__ == "__main__":
    main()
