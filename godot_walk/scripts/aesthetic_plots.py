"""Small dependency-free SVG plots and CSV tables for #417 measurements."""

from __future__ import annotations

import csv
from pathlib import Path

PLOT_WIDTH = 720
PLOT_HEIGHT = 240
LEFT = 52
RIGHT = 14
TOP = 22
BOTTOM = 34
SECTION_COLOURS = ("#d95f5f", "#5fa8d9", "#d9b45f", "#7fd98c", "#b98cd9", "#d98cb4")


def _x(index: int, count: int) -> float:
    span = PLOT_WIDTH - LEFT - RIGHT
    if count <= 1:
        return LEFT
    return LEFT + span * index / (count - 1)


def _y(value: float, low: float, high: float) -> float:
    span = PLOT_HEIGHT - TOP - BOTTOM
    if high <= low:
        return TOP + span / 2.0
    return TOP + span * (1.0 - (value - low) / (high - low))


def _axis_labels(low: float, high: float) -> list[str]:
    lines = []
    for step in range(5):
        value = low + (high - low) * step / 4.0
        y = _y(value, low, high)
        line = f'<line x1="{LEFT}" y1="{y:.1f}" x2="{PLOT_WIDTH - RIGHT}" y2="{y:.1f}" stroke="#e6e6e6" stroke-width="1"/>'
        label = f'<text x="{LEFT - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="9" fill="#555">{value:.3f}</text>'
        lines.extend((line, label))
    return lines


def _section_lines(boundaries: list[int], count: int) -> list[str]:
    lines = []
    for index, boundary in enumerate(boundaries[:-1]):
        x = _x(boundary, count)
        colour = SECTION_COLOURS[index % len(SECTION_COLOURS)]
        line = f'<line x1="{x:.1f}" y1="{TOP}" x2="{x:.1f}" y2="{PLOT_HEIGHT - BOTTOM}" stroke="{colour}" stroke-width="1" stroke-dasharray="3 3"/>'
        lines.append(line)
    return lines


def write_line_plot(
    series: list[dict],
    key: str,
    label: str,
    boundaries: list[int],
    path: Path,
) -> None:
    values = [float(item.get(key, 0.0)) for item in series]
    count = len(values)
    low = min(values) if values else 0.0
    high = max(values) if values else 1.0
    if high - low < 1e-6:
        high = low + 1.0
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{PLOT_WIDTH}" height="{PLOT_HEIGHT}" viewBox="0 0 {PLOT_WIDTH} {PLOT_HEIGHT}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{LEFT}" y="14" font-family="sans-serif" font-size="11" fill="#222">{label}</text>',
        *_axis_labels(low, high),
        *_section_lines(boundaries, count),
        f'<rect x="{LEFT}" y="{TOP}" width="{PLOT_WIDTH - LEFT - RIGHT}" height="{PLOT_HEIGHT - TOP - BOTTOM}" fill="none" stroke="#999"/>',
    ]
    if count >= 2:
        points = " ".join(
            f"{_x(index, count):.1f},{_y(value, low, high):.1f}"
            for index, value in enumerate(values)
        )
        lines.append(
            f'<polyline points="{points}" fill="none" stroke="#1f5f8f" stroke-width="1.4"/>'
        )
    if count >= 1:
        lines.append(
            f'<text x="{PLOT_WIDTH - RIGHT}" y="{PLOT_HEIGHT - 10}" text-anchor="end" font-size="9" fill="#555">t = 0 .. {count - 1} frames</text>'
        )
    lines.append("</svg>")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_palette_sheet(
    palette: dict,
    title: str,
    path: Path,
    row_width: int = 640,
    row_height: int = 42,
) -> None:
    swatches = palette.get("swatches", [])
    height = row_height + 18
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{row_width + 16}" height="{height}" viewBox="0 0 {row_width + 16} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="8" y="13" font-family="sans-serif" font-size="10" fill="#222">{title}</text>',
    ]
    x = 8.0
    total = sum(float(item.get("weight", 0.0)) for item in swatches) or 1.0
    for item in swatches:
        width = row_width * float(item.get("weight", 0.0)) / total
        lines.append(
            f'<rect x="{x:.1f}" y="18" width="{width:.1f}" height="{row_height}" fill="{item.get("hex", "#000000")}" stroke="#333" stroke-width="0.4"/>'
        )
        if width > 28:
            text_colour = "#ffffff" if float(item["oklab"][0]) < 0.6 else "#111111"
            lines.append(
                f'<text x="{x + width / 2:.1f}" y="{18 + row_height / 2 + 3:.1f}" text-anchor="middle" font-family="monospace" font-size="8" fill="{text_colour}">{item.get("hex", "")}</text>'
            )
        x += width
    lines.append("</svg>")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_section_palette_sheet(sections: list[dict], path: Path) -> None:
    row_width = 640
    row_height = 26
    padding = 16
    height = padding + max(1, len(sections)) * (row_height + 14)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{row_width + 100}" height="{height}" viewBox="0 0 {row_width + 100} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    y = padding
    for section in sections:
        lines.append(
            f'<text x="4" y="{y + 14}" font-family="sans-serif" font-size="9" fill="#222">{section["section_id"]} {section["start_seconds"]:.1f}-{section["end_seconds"]:.1f}s</text>'
        )
        x = 86.0
        swatches = section["palette"].get("swatches", [])
        total = sum(float(item["weight"]) for item in swatches) or 1.0
        for item in swatches:
            width = row_width * float(item["weight"]) / total
            lines.append(
                f'<rect x="{x:.1f}" y="{y + 4}" width="{width:.1f}" height="{row_height}" fill="{item["hex"]}" stroke="#333" stroke-width="0.3"/>'
            )
            x += width
        y += row_height + 14
    lines.append("</svg>")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_frame_csv(frames: list[dict], path: Path) -> None:
    fields = [
        "time_seconds", "mean_luma", "mean_linear_luminance", "p05", "p50", "p95",
        "black_fraction", "saturation_mean", "oklab_chroma_mean", "contrast_std",
        "contrast_p95_p5", "cct_kelvin", "warm_cool_index", "vignette_index",
        "outer_to_center_ratio", "grain_sigma", "bloom_halo", "bright_fraction",
        "frame_diff", "dominant_hue_degrees",
    ]
    with Path(path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for frame in frames:
            percentiles = frame.get("luminance_percentiles", {})
            writer.writerow(
                {
                    "time_seconds": frame.get("time_seconds"),
                    "mean_luma": frame.get("mean_luma"),
                    "mean_linear_luminance": frame.get("mean_linear_luminance"),
                    "p05": percentiles.get("p05"),
                    "p50": percentiles.get("p50"),
                    "p95": percentiles.get("p95"),
                    "black_fraction": frame.get("black_fraction"),
                    "saturation_mean": frame.get("saturation_mean"),
                    "oklab_chroma_mean": frame.get("oklab_chroma_mean"),
                    "contrast_std": frame.get("contrast_std"),
                    "contrast_p95_p5": frame.get("contrast_p95_p5"),
                    "cct_kelvin": frame.get("cct", {}).get("cct_kelvin"),
                    "warm_cool_index": frame.get("warm_cool_index"),
                    "vignette_index": frame.get("vignette_index"),
                    "outer_to_center_ratio": frame.get("outer_to_center_ratio"),
                    "grain_sigma": frame.get("grain_sigma"),
                    "bloom_halo": frame.get("bloom_halo"),
                    "bright_fraction": frame.get("bright_fraction"),
                    "frame_diff": frame.get("frame_diff"),
                    "dominant_hue_degrees": frame.get("dominant_hue_degrees"),
                }
            )
