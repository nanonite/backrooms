#!/usr/bin/env python3
"""Shared helpers for the EmbeddingGemma 2 feasibility spike (issue 289)."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
EVIDENCE_DIR = Path(__file__).resolve().parents[1]
MODEL_ID = "google/embeddinggemma-2"
GIBIBYTE = 1024**3


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def save_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def rel(path: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(REPO_ROOT))
    except ValueError:
        return str(resolved)


def image_metadata(path: Path) -> dict:
    from PIL import Image

    with Image.open(path) as image:
        width, height = image.size
        mode = image.mode
    return {"width": width, "height": height, "mode": mode}


def _headroom_fraction() -> float:
    sys.path.insert(0, str(REPO_ROOT / "scripts" / "splat_pipeline"))
    from resource_budget import VRAM_HEADROOM_FRACTION

    return VRAM_HEADROOM_FRACTION


def vram_guard(required_gib: float = 4.0) -> dict:
    """Refuse GPU work when the measured free VRAM cannot carry it plus headroom."""
    import torch

    if not torch.cuda.is_available():
        raise SystemExit("GUARD REFUSED: CUDA is not available")
    free_bytes, total_bytes = torch.cuda.mem_get_info()
    headroom = _headroom_fraction()
    budget_bytes = int(free_bytes * (1.0 - headroom))
    receipt = {
        "device": torch.cuda.get_device_name(0),
        "total_vram_gib": round(total_bytes / GIBIBYTE, 3),
        "free_vram_gib": round(free_bytes / GIBIBYTE, 3),
        "headroom_fraction": headroom,
        "usable_vram_gib": round(budget_bytes / GIBIBYTE, 3),
        "required_vram_gib": required_gib,
        "checked_at_utc": utc_now(),
    }
    if budget_bytes < required_gib * GIBIBYTE:
        receipt["verdict"] = "refused"
        raise SystemExit(f"GUARD REFUSED: {json.dumps(receipt)}")
    receipt["verdict"] = "pass"
    return receipt


def load_model():
    import torch
    from sentence_transformers import SentenceTransformer

    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float32
    model = SentenceTransformer(
        MODEL_ID,
        device="cuda",
        model_kwargs={"torch_dtype": dtype},
    )
    return model


def embed(model, payload, **kwargs):
    import numpy as np

    vector = model.encode(payload, normalize_embeddings=True, **kwargs)
    return np.asarray(vector, dtype=np.float32).reshape(-1)
