"""Plot the MoGe panorama cross-section against the #376 VGGT bands."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BANDS = ("floor", "waist", "upper")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measurement", type=Path, required=True)
    parser.add_argument("--csv", type=Path, required=True)
    parser.add_argument("--vggt-measure", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    measurement = json.loads(args.measurement.read_text(encoding="utf-8"))
    vggt = [json.loads(path.read_text(encoding="utf-8")) for path in args.vggt_measure]
    rows = list(csv.DictReader(args.csv.open(encoding="utf-8")))

    figure, (curve_axis, bar_axis) = plt.subplots(1, 2, figsize=(11, 4.2))
    for band in BANDS:
        points = [row for row in rows if row["band"] == band]
        curve_axis.plot(
            [float(row["axis_deg"]) for row in points],
            [float(row["width_m"]) for row in points],
            label=f"MoGe {band} band",
            linewidth=1.4,
        )
    curve_axis.axvline(0.0, color="k", linestyle=":", linewidth=1)
    curve_axis.annotate(
        "ERP centre = seed view",
        xy=(0.0, curve_axis.get_ylim()[1]),
        xytext=(8.0, curve_axis.get_ylim()[1] * 0.96),
        fontsize=8,
    )
    curve_axis.set_xlabel(
        "assumed path azimuth (deg, 0 = ERP centre; width at axis+90)"
    )
    curve_axis.set_ylabel("left + right wall span (m)")
    curve_axis.set_title("MoGe depth shell: width vs assumed path axis")
    curve_axis.grid(alpha=0.25)
    curve_axis.legend(fontsize=8)

    x = range(len(BANDS))
    moge_centre = [
        next(
            float(row["width_m"])
            for row in rows
            if row["band"] == band and float(row["axis_deg"]) == 0.0
        )
        for band in BANDS
    ]
    vggt_median = [
        float(vggt[0]["width_bands"][band]["median_width_metres"]) for band in BANDS
    ]
    vggt_station0 = [
        float(vggt[0]["width_bands"][band]["per_frame_width_metres"][0])
        for band in BANDS
    ]
    width = 0.26
    bar_axis.bar(
        [value - width for value in x], moge_centre, width, label="MoGe at ERP centre"
    )
    bar_axis.bar(x, vggt_median, width, label="#376 VGGT median (A)")
    bar_axis.bar(
        [value + width for value in x], vggt_station0, width, label="#376 station 0"
    )
    bar_axis.set_xticks(list(x), BANDS)
    bar_axis.set_ylabel("width (m)")
    bar_axis.set_title("Width bands: MoGe panorama vs VGGT video")
    bar_axis.grid(alpha=0.25, axis="y")
    bar_axis.legend(fontsize=8)

    figure.suptitle(
        "MoGe v1 on the 512x256 Hunyuan canyon panorama — "
        f"waist min {measurement['bands']['waist']['width_min_m']:.2f} m, "
        f"declared {measurement['scale']['metres_per_unit']:.2f} m/unit",
        fontsize=9,
    )
    figure.tight_layout()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(args.out, dpi=130)
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
