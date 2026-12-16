"""Over-time curves and flicker/grain temporal estimates for #417."""

from __future__ import annotations

import numpy as np

MIN_FLICKER_HZ = 0.4
MOVING_WINDOW_SECONDS = 0.5


def _moving_average(values: np.ndarray, window: int) -> np.ndarray:
    window = max(1, int(window))
    if window <= 1 or len(values) < window:
        return np.full_like(values, float(values.mean()) if len(values) else 0.0)
    kernel = np.ones(window, dtype=np.float64) / window
    padded = np.pad(values, (window // 2, window - 1 - window // 2), mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def _flicker_estimate(values: np.ndarray, fps: float) -> dict[str, float | None]:
    if len(values) < 4 or fps <= 0:
        return {
            "flicker_index": 0.0,
            "flicker_peak_hz": None,
            "flicker_amplitude_ratio": 0.0,
        }
    window = max(3, round(fps * MOVING_WINDOW_SECONDS) | 1)
    residual = values - _moving_average(values, window)
    mean = max(float(np.mean(values)), 1e-6)
    index = float(np.std(residual) / mean)
    freqs = np.fft.rfftfreq(len(residual), d=1.0 / fps)
    spectrum = np.abs(np.fft.rfft(residual))
    band = (freqs >= MIN_FLICKER_HZ) & (freqs <= fps / 2.0 + 1e-9)
    peak_hz = None
    amplitude = 0.0
    if np.any(band) and len(residual) > 0:
        indices = np.where(band)[0]
        peak = int(indices[int(np.argmax(spectrum[indices]))])
        peak_hz = round(float(freqs[peak]), 3)
        amplitude = float(2.0 * spectrum[peak] / len(residual) / mean)
    return {
        "flicker_index": round(index, 5),
        "flicker_peak_hz": peak_hz,
        "flicker_amplitude_ratio": round(amplitude, 5),
    }


def temporal_summary(frames: list[dict], fps: float) -> dict:
    if not frames:
        return {"frames": 0, "flicker": _flicker_estimate(np.zeros(0), fps)}
    luma = np.asarray([float(frame["mean_luma"]) for frame in frames])
    saturation = np.asarray([float(frame["saturation_mean"]) for frame in frames])
    contrast = np.asarray([float(frame["contrast_std"]) for frame in frames])
    dark = np.asarray([float(frame["black_fraction"]) for frame in frames])
    return {
        "frames": len(frames),
        "fps": fps,
        "luma_mean": round(float(luma.mean()), 5),
        "luma_std": round(float(luma.std()), 5),
        "luma_min": round(float(luma.min()), 5),
        "luma_max": round(float(luma.max()), 5),
        "saturation_mean": round(float(saturation.mean()), 5),
        "contrast_mean": round(float(contrast.mean()), 5),
        "black_fraction_mean": round(float(dark.mean()), 5),
        "flicker": _flicker_estimate(luma, fps),
        "series": [
            {
                "time_seconds": round(index / fps, 3),
                "mean_luma": round(float(luma[index]), 5),
                "saturation_mean": round(float(saturation[index]), 5),
                "contrast_std": round(float(contrast[index]), 5),
                "black_fraction": round(float(dark[index]), 5),
            }
            for index in range(len(frames))
        ],
    }
