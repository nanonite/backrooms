"""Original procedural ambient audio for the #418 Luanti atmosphere demo.

Everything in this module is synthesised from deterministic oscillators,
shaped periodic noise and decaying modal partials.  No reference soundtrack,
sample, recording or third-party audio file is read or copied.  The synthesis
follows the S1 profile from #416 section 5.1 in our own implementation:
a steady sub/low drone (almost mono, no silence, about -30 LUFS) with two
sparse low modal punctuation blooms, plus a short positional hum cue.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy.signal import lfilter, resample_poly

SAMPLE_RATE = 44100
BED_SECONDS = 48.0
CUE_SECONDS = 6.0
BED_TARGET_LUFS = -30.0
CUE_TARGET_LUFS = -20.0

# ITU-R BS.1770 K-weighting biquads at 48 kHz.
K_SHELF_B = np.array([1.53512485958697, -2.69169618940638, 1.19839281085285])
K_SHELF_A = np.array([1.0, -1.69065929318241, 0.73248077421585])
K_HIGHPASS_B = np.array([1.0, -2.0, 1.0])
K_HIGHPASS_A = np.array([1.0, -1.99004745483398, 0.99007225036621])


def _biquad(samples: np.ndarray, b: np.ndarray, a: np.ndarray) -> np.ndarray:
    return lfilter(b / a[0], a / a[0], samples)


def _loudness_lufs(stereo: np.ndarray, sample_rate: int) -> float:
    """Gated BS.1770 integrated loudness for a stereo float array."""
    if sample_rate != 48000:
        ratio = math.gcd(48000, sample_rate)
        stereo = resample_poly(stereo, 48000 // ratio, sample_rate // ratio, axis=0)
        sample_rate = 48000
    weighted = np.zeros_like(stereo)
    for channel in range(stereo.shape[1]):
        filtered = _biquad(stereo[:, channel], K_SHELF_B, K_SHELF_A)
        weighted[:, channel] = _biquad(filtered, K_HIGHPASS_B, K_HIGHPASS_A)
    block = int(0.4 * sample_rate)
    hop = int(0.1 * sample_rate)
    powers = []
    for start in range(0, len(weighted) - block + 1, hop):
        chunk = weighted[start : start + block]
        power = float(np.mean(chunk[:, 0] ** 2) + np.mean(chunk[:, 1] ** 2))
        powers.append(power)
    if not powers:
        return -math.inf
    powers_array = np.asarray(powers)
    absolute = powers_array[powers_array > 10 ** ((-70.0 + 0.691) / 10.0)]
    if len(absolute) == 0:
        return -math.inf
    relative_gate = float(np.mean(absolute)) * 10 ** (-10.0 / 10.0)
    gated = absolute[absolute >= relative_gate]
    return float(-0.691 + 10.0 * math.log10(max(float(np.mean(gated)), 1e-15)))


def _periodic_shaped_noise(
    count: int,
    sample_rate: int,
    rng: np.random.Generator,
    low_hz: float,
    high_hz: float,
    order: int = 4,
) -> np.ndarray:
    """Band-limited noise built in the frequency domain, periodic over count."""
    spectrum = np.fft.rfft(rng.standard_normal(count))
    frequencies = np.fft.rfftfreq(count, 1.0 / sample_rate)
    safe_frequencies = np.maximum(frequencies, 1e-6)
    low = 1.0 / (1.0 + (max(low_hz, 1.0) / safe_frequencies) ** order)
    high = 1.0 / (1.0 + (frequencies / high_hz) ** order)
    envelope = low * high
    envelope[0] = 0.0
    shaped = np.fft.irfft(spectrum * envelope, n=count)
    peak = float(np.max(np.abs(shaped)))
    return shaped / peak if peak > 0 else shaped


def _add_modal_bloom(
    left: np.ndarray,
    right: np.ndarray,
    sample_rate: int,
    start_seconds: float,
    partials: list[tuple[float, float]],
    decay_seconds: float,
    pan: float,
) -> None:
    start = round(start_seconds * sample_rate)
    length = min(round(decay_seconds * 5.0 * sample_rate), len(left) - start)
    if length <= 0:
        return
    t = np.arange(length) / sample_rate
    attack = np.clip(t / 0.08, 0.0, 1.0)
    envelope = attack * np.exp(-t / decay_seconds)
    tone = np.zeros(length)
    for frequency, amplitude in partials:
        tone += amplitude * np.sin(2.0 * math.pi * frequency * t)
    tone *= envelope
    angle = (pan + 1.0) * math.pi * 0.25
    left[start : start + length] += tone * math.cos(angle)
    right[start : start + length] += tone * math.sin(angle)


def synthesize_bed(seed: int = 418) -> tuple[np.ndarray, dict]:
    """Return (stereo float samples at 44100 Hz, synthesis description)."""
    rng = np.random.default_rng(seed)
    count = round(BED_SECONDS * SAMPLE_RATE)
    t = np.arange(count) / SAMPLE_RATE

    def cycles(cycles_per_loop: float) -> float:
        return cycles_per_loop / BED_SECONDS

    # Integer-cycle partials keep the 48 s loop phase-continuous.
    shared = np.zeros(count)
    drone_partials = [
        (cycles(1980.0), 0.34),
        (cycles(2640.0), 0.30),
        (cycles(2622.0), 0.14),
        (cycles(3960.0), 0.16),
        (cycles(5280.0), 0.12),
    ]
    for index, (frequency, amplitude) in enumerate(drone_partials):
        phase = 0.7 * index + 0.25 * math.sin(index)
        shared += amplitude * np.sin(2.0 * math.pi * frequency * t + phase)
    swell = (
        0.74
        + 0.13 * np.sin(2.0 * math.pi * cycles(1.0) * t + 0.2)
        + 0.08 * np.sin(2.0 * math.pi * cycles(3.0) * t + 1.4)
    )
    shared *= swell
    rumble = _periodic_shaped_noise(
        count, SAMPLE_RATE, rng, low_hz=18.0, high_hz=110.0, order=4
    )
    room_tone = _periodic_shaped_noise(
        count, SAMPLE_RATE, rng, low_hz=70.0, high_hz=420.0, order=3
    )
    shared += 0.28 * rumble + 0.035 * room_tone

    # Very small decorrelated side component keeps the bed nearly mono.
    side = _periodic_shaped_noise(
        count, SAMPLE_RATE, rng, low_hz=45.0, high_hz=320.0, order=3
    )
    side *= 0.045 * (0.7 + 0.3 * np.sin(2.0 * math.pi * cycles(2.0) * t))
    left = shared + side
    right = shared - side

    # Two sparse modal blooms (original low harmonic cloud, not a copy).
    bloom_partials = [
        (196.00, 0.52),
        (293.66, 0.30),
        (392.00, 0.18),
        (440.00, 0.10),
        (587.33, 0.05),
    ]
    _add_modal_bloom(
        left, right, SAMPLE_RATE, 17.0, bloom_partials, 0.85, pan=-0.15
    )
    _add_modal_bloom(
        left, right, SAMPLE_RATE, 39.0, bloom_partials, 0.80, pan=0.15
    )

    stereo = np.stack((left, right), axis=1)
    stereo -= stereo.mean(axis=0, keepdims=True)
    lufs = _loudness_lufs(stereo, SAMPLE_RATE)
    gain = 10.0 ** ((BED_TARGET_LUFS - lufs) / 20.0)
    stereo *= gain
    peak = float(np.max(np.abs(stereo)))
    if peak > 0.89:
        stereo *= 0.89 / peak
    description = {
        "synthesis": "integer-cycle low drone + periodic shaped noise + 2 modal blooms",
        "seed": seed,
        "drones_hz": [round(f, 3) for f, _ in drone_partials],
        "bloom_partials_hz": [f for f, _ in bloom_partials],
        "bloom_times_seconds": [17.0, 39.0],
        "target_lufs": BED_TARGET_LUFS,
    }
    return stereo, description


def synthesize_hum_cue(seed: int = 4181) -> tuple[np.ndarray, dict]:
    """Short positional hum rise toward the merge socket (original)."""
    rng = np.random.default_rng(seed)
    count = round(CUE_SECONDS * SAMPLE_RATE)
    t = np.arange(count) / SAMPLE_RATE
    partials = [(147.0, 0.44), (196.0, 0.26), (220.0, 0.18), (294.0, 0.12)]
    tone = np.zeros(count)
    for index, (frequency, amplitude) in enumerate(partials):
        vibrato = 0.35 * np.sin(2.0 * math.pi * 0.37 * t + index)
        tone += amplitude * np.sin(
            2.0 * math.pi * frequency * t + vibrato + index * 0.6
        )
    rise = 0.25 + 0.75 * np.clip(t / (CUE_SECONDS * 0.7), 0.0, 1.0) ** 1.6
    edge = np.ones(count)
    fade_samples = int(0.35 * SAMPLE_RATE)
    edge[:fade_samples] = np.linspace(0.0, 1.0, fade_samples) ** 2
    edge[-fade_samples:] = np.linspace(1.0, 0.0, fade_samples) ** 2
    air = _periodic_shaped_noise(
        count, SAMPLE_RATE, rng, low_hz=100.0, high_hz=900.0, order=3
    )
    mono = (tone * rise + 0.05 * air) * edge
    stereo_for_loudness = np.stack((mono, mono), axis=1)
    lufs = _loudness_lufs(stereo_for_loudness, SAMPLE_RATE)
    mono *= 10.0 ** ((CUE_TARGET_LUFS - lufs) / 20.0)
    peak = float(np.max(np.abs(mono)))
    if peak > 0.85:
        mono *= 0.85 / peak
    description = {
        "synthesis": "slow-rise harmonic hum with periodic air bed and edge fades (mono for positional playback)",
        "seed": seed,
        "partials_hz": [f for f, _ in partials],
        "target_lufs": CUE_TARGET_LUFS,
        "channels_planned": 1,
    }
    return mono, description


def write_wav(path: Path, samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    channels = 1 if clipped.ndim == 1 else clipped.shape[1]
    pcm = np.round(clipped * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm.tobytes())


def encode_ogg(wav_path: Path, ogg_path: Path, quality: int = 4) -> None:
    ogg_path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(wav_path),
            "-c:a",
            "libvorbis",
            "-q:a",
            str(quality),
            str(ogg_path),
        ],
        check=True,
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def analyze_audio(samples: np.ndarray, sample_rate: int = SAMPLE_RATE) -> dict:
    channels = 1 if samples.ndim == 1 else samples.shape[1]
    if channels == 1:
        mono = samples.reshape(-1)
        left = mono
        right = mono
        stereo_for_lufs = np.stack((mono, mono), axis=1)
    else:
        left = samples[:, 0]
        right = samples[:, 1]
        mono = 0.5 * (left + right)
        stereo_for_lufs = samples
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples**2)))
    window = np.hanning(len(mono))
    spectrum = np.abs(np.fft.rfft(mono * window)) ** 2
    frequencies = np.fft.rfftfreq(len(mono), 1.0 / sample_rate)
    total_power = float(spectrum.sum())
    centroid = (
        float((frequencies * spectrum).sum() / total_power)
        if total_power > 0
        else 0.0
    )
    bands = {
        "lt_120_hz": float(spectrum[frequencies < 120.0].sum() / total_power)
        if total_power > 0
        else 0.0,
        "120_500_hz": float(
            spectrum[(frequencies >= 120.0) & (frequencies < 500.0)].sum()
            / total_power
        )
        if total_power > 0
        else 0.0,
        "500_2000_hz": float(
            spectrum[(frequencies >= 500.0) & (frequencies < 2000.0)].sum()
            / total_power
        )
        if total_power > 0
        else 0.0,
        "ge_2000_hz": float(spectrum[frequencies >= 2000.0].sum() / total_power)
        if total_power > 0
        else 0.0,
    }
    correlation = 1.0 if channels == 1 else float(np.corrcoef(left, right)[0, 1])
    side = 0.5 * (left - right)
    mid = 0.5 * (left + right)
    side_fraction = 0.0 if channels == 1 else float(np.mean(side**2) / max(np.mean(mid**2), 1e-18))
    boundary_left = abs(float(left[0] - left[-1]))
    boundary_right = abs(float(right[0] - right[-1]))
    typical_step = float(np.mean(np.abs(np.diff(mono))))
    return {
        "duration_seconds": round(len(samples) / sample_rate, 3),
        "sample_rate_hz": sample_rate,
        "channels": channels,
        "peak_dbfs": round(20.0 * math.log10(max(peak, 1e-12)), 3),
        "rms_dbfs": round(20.0 * math.log10(max(rms, 1e-12)), 3),
        "integrated_lufs": round(_loudness_lufs(stereo_for_lufs, sample_rate), 3),
        "spectral_centroid_hz": round(centroid, 2),
        "band_shares": {key: round(value, 5) for key, value in bands.items()},
        "stereo_correlation": round(correlation, 4),
        "side_to_mid_energy": round(side_fraction, 5),
        "loop_boundary_step": round(max(boundary_left, boundary_right), 6),
        "mean_adjacent_step": round(typical_step, 6),
        "clipping_samples": int(np.sum(np.abs(samples) >= 0.999)),
    }


def generate_all(out_dir: Path) -> dict:
    """Write original WAV/OGG assets and return the audio evidence record."""
    out_dir.mkdir(parents=True, exist_ok=True)
    bed, bed_desc = synthesize_bed()
    cue, cue_desc = synthesize_hum_cue()
    bed_wav = out_dir / "atmo_s1_bed.wav"
    bed_ogg = out_dir / "atmo_s1_bed.ogg"
    cue_wav = out_dir / "atmo_s1_hum_cue.wav"
    cue_ogg = out_dir / "atmo_s1_hum_cue.ogg"
    write_wav(bed_wav, bed)
    write_wav(cue_wav, cue)
    encode_ogg(bed_wav, bed_ogg)
    encode_ogg(cue_wav, cue_ogg)
    return {
        "schema_version": 1,
        "issue": 418,
        "origin": "procedurally synthesised in Python/NumPy; original; no third-party or reference audio read or copied",
        "bed": {
            **bed_desc,
            "wav_sha256": _sha256(bed_wav),
            "ogg_sha256": _sha256(bed_ogg),
            "ogg_bytes": bed_ogg.stat().st_size,
            "metrics": analyze_audio(bed),
        },
        "cue": {
            **cue_desc,
            "wav_sha256": _sha256(cue_wav),
            "ogg_sha256": _sha256(cue_ogg),
            "ogg_bytes": cue_ogg.stat().st_size,
            "metrics": analyze_audio(cue),
        },
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    record = generate_all(args.out_dir)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(
            json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8"
        )
    print(json.dumps(record["bed"]["metrics"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
