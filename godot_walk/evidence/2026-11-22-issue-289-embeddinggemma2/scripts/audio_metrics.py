#!/usr/bin/env python3
"""Compare audio embeddings with numeric and ffmpeg-spectrogram acoustics (#276/#280)."""

from __future__ import annotations

import itertools
import json

import numpy as np
from metrics_common import cosine, load_json, spearman, unit
from spike_common import EVIDENCE_DIR, REPO_ROOT, save_json

DUPLICATE_PAIRS = [
    ("walk-1", "walk-2"),
    ("walk-final-a", "walk-final-b"),
    ("walk-reverb-on-1", "walk-reverb-on-2"),
    ("walk-reverb-off-1", "walk-reverb-off-2"),
    ("synthetic-1", "spectrogram-280-a"),
    ("spectrogram-280-a", "spectrogram-280-b"),
    ("spectrogram-280-b", "spectrogram-280-final"),
]


def audio_records() -> dict:
    payload = load_json(EVIDENCE_DIR / "results" / "audio_embeddings.v1.json")
    return {item["id"]: item for item in payload["items"]}


def log_spectrum(path: str) -> np.ndarray:
    import soundfile as sf

    samples, _sample_rate = sf.read(str(REPO_ROOT / path), always_2d=True)
    mono = samples.mean(axis=1).astype(np.float64)
    frame, hop = 1024, 512
    if len(mono) < frame:
        mono = np.pad(mono, (0, frame - len(mono)))
    count = 1 + (len(mono) - frame) // hop
    window = np.hanning(frame)
    spectra = np.empty((count, frame // 2 + 1))
    for index in range(count):
        chunk = mono[index * hop : index * hop + frame] * window
        spectra[index] = np.abs(np.fft.rfft(chunk))
    average = np.log1p(spectra).mean(axis=0)
    return unit(average)


def measurement_vector(record: dict) -> np.ndarray | None:
    measurement = record.get("measurement") or {}
    keys = ("peak_dbfs", "rms_dbfs", "spectral_centroid_hz")
    if not all(isinstance(measurement.get(key), (int, float)) for key in keys):
        return None
    return np.asarray(
        [
            measurement["peak_dbfs"],
            measurement["rms_dbfs"],
            measurement["spectral_centroid_hz"] / 1000.0,
        ],
        dtype=float,
    )


def zscore_vectors(records: dict) -> dict:
    vectors = {key: measurement_vector(record) for key, record in records.items()}
    available = np.stack([value for value in vectors.values() if value is not None])
    mean = available.mean(axis=0)
    std = available.std(axis=0) + 1e-9
    return {
        key: (value - mean) / std if value is not None else None
        for key, value in vectors.items()
    }


def pairwise(records: dict) -> list[dict]:
    spectra = {key: log_spectrum(record["path"]) for key, record in records.items()}
    measurements = zscore_vectors(records)
    vectors = {key: np.asarray(record["vector"]) for key, record in records.items()}
    rows = []
    for left, right in itertools.combinations(sorted(records), 2):
        embed_distance = 1.0 - cosine(vectors[left], vectors[right])
        spectral_distance = 1.0 - cosine(spectra[left], spectra[right])
        m_left, m_right = measurements[left], measurements[right]
        measurement_distance = (
            float(np.linalg.norm(m_left - m_right))
            if m_left is not None and m_right is not None
            else None
        )
        rows.append(
            {
                "left": left,
                "right": right,
                "embedding_cosine_distance": round(embed_distance, 5),
                "log_spectrum_cosine_distance": round(spectral_distance, 5),
                "measurement_euclidean_distance": round(measurement_distance, 5)
                if measurement_distance is not None
                else None,
            }
        )
    return rows


def focus(rows: list[dict], left: str, right: str) -> dict | None:
    for row in rows:
        if {row["left"], row["right"]} == {left, right}:
            return {
                key: row[key]
                for key in (
                    "embedding_cosine_distance",
                    "log_spectrum_cosine_distance",
                    "measurement_euclidean_distance",
                )
            }
    return None


def summarise_pairs(rows: list[dict]) -> dict:
    reverb = [
        row
        for row in rows
        if "walk-reverb-on" in row["left"] + row["right"]
        and "walk-reverb-off" in row["left"] + row["right"]
    ]
    synthetic_walk = [
        row
        for row in rows
        if "synthetic" in row["left"] + row["right"]
        and "walk" in row["left"] + row["right"]
    ]
    return {
        "duplicate_pairs": {
            f"{left} vs {right}": focus(rows, left, right)
            for left, right in DUPLICATE_PAIRS
        },
        "reverb_on_vs_off": {
            "pairs": len(reverb),
            "mean_embedding_distance": round(
                float(np.mean([row["embedding_cosine_distance"] for row in reverb])), 5
            ),
            "mean_log_spectrum_distance": round(
                float(np.mean([row["log_spectrum_cosine_distance"] for row in reverb])),
                5,
            ),
        },
        "synthetic_vs_walk": {
            "pairs": len(synthetic_walk),
            "mean_embedding_distance": round(
                float(
                    np.mean(
                        [row["embedding_cosine_distance"] for row in synthetic_walk]
                    )
                ),
                5,
            ),
            "mean_log_spectrum_distance": round(
                float(
                    np.mean(
                        [row["log_spectrum_cosine_distance"] for row in synthetic_walk]
                    )
                ),
                5,
            ),
        },
    }


def spectrogram_comparison(records: dict) -> dict:
    payload = load_json(EVIDENCE_DIR / "results" / "spectrogram_embeddings.v1.json")
    images = {item["path"]: np.asarray(item["vector"]) for item in payload["items"]}
    rows = []
    for left, right in itertools.combinations(sorted(images), 2):
        stem_left = left.split("/")[-1].replace("_spectrogram.png", "")
        stem_right = right.split("/")[-1].replace("_spectrogram.png", "")
        audio_left = records.get(stem_left)
        audio_right = records.get(stem_right)
        rows.append(
            {
                "left": stem_left,
                "right": stem_right,
                "spectrogram_image_cosine_distance": round(
                    1.0 - cosine(images[left], images[right]), 5
                ),
                "audio_embedding_cosine_distance": round(
                    1.0
                    - cosine(
                        np.asarray(audio_left["vector"]),
                        np.asarray(audio_right["vector"]),
                    ),
                    5,
                )
                if audio_left and audio_right
                else None,
            }
        )
    return {"pairs": rows}


def main() -> None:
    records = audio_records()
    rows = pairwise(records)
    embedding = np.asarray([row["embedding_cosine_distance"] for row in rows])
    spectral = np.asarray([row["log_spectrum_cosine_distance"] for row in rows])
    measured_rows = [
        row for row in rows if row["measurement_euclidean_distance"] is not None
    ]
    payload = {
        "schema_version": 1,
        "items": len(records),
        "pairs": len(rows),
        "spearman_embedding_vs_log_spectrum": round(spearman(embedding, spectral), 4),
        "spearman_embedding_vs_measurement": round(
            spearman(
                np.asarray([row["embedding_cosine_distance"] for row in measured_rows]),
                np.asarray(
                    [row["measurement_euclidean_distance"] for row in measured_rows]
                ),
            ),
            4,
        ),
        "spearman_log_spectrum_vs_measurement": round(
            spearman(
                np.asarray(
                    [row["log_spectrum_cosine_distance"] for row in measured_rows]
                ),
                np.asarray(
                    [row["measurement_euclidean_distance"] for row in measured_rows]
                ),
            ),
            4,
        ),
        "summary": summarise_pairs(rows),
        "spectrogram_images": spectrogram_comparison(records),
        "pairs_table": rows,
    }
    save_json(EVIDENCE_DIR / "results" / "audio_comparison.json", payload)
    print(
        json.dumps(
            {
                key: payload[key]
                for key in (
                    "items",
                    "pairs",
                    "spearman_embedding_vs_log_spectrum",
                    "spearman_embedding_vs_measurement",
                    "spearman_log_spectrum_vs_measurement",
                    "summary",
                )
            },
            indent=2,
        )[:3500]
    )


if __name__ == "__main__":
    main()
