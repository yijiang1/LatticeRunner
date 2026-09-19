#!/usr/bin/env python3
"""Fit bright and faint column candidates in the 22-slice Fig. 5b phase stack.

This is a peak-position fit to the mean projection, not chemical assignment or
a validated oxygen-doublet fit. The existing game level remains an illustrative model.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import tifffile

from extract_atomic_columns import detect_columns, estimate_spacing, robust_scale


def modeled_sites() -> list[tuple[float, float, str]]:
    """Mirror the geometry in index.html's niobateInterface()."""
    sites = []
    for row in range(6):
        offset = 0.16 if row % 2 else 0.0
        for col in range(26):
            substrate = col < 7
            element = ("Sc" if row % 2 else "Dy") if substrate else ("Nb" if row % 2 else "Na")
            sites.append((col + offset, row + 0.035 * np.sin(col * 0.7 + row), element))
            if col < 25 and col % 2 == 0:
                sites.append((col + offset + 0.5, row + (-0.06 if row % 2 else 0.06), "O"))
    return sites


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("output/fig5b-fit"))
    parser.add_argument("--threshold-sigma", type=float, default=3.2)
    args = parser.parse_args()

    with tifffile.TiffFile(args.input) as tif:
        raw = tif.asarray()
        axes = tif.series[0].axes
    if raw.ndim != 3 or axes != "IYX":
        raise ValueError(f"expected IYX phase stack, got shape {raw.shape}, axes {axes}")
    image = raw.astype(np.float32).mean(axis=0)
    normalized, _, _ = robust_scale(image)
    spacing = estimate_spacing(normalized)
    peaks, _ = detect_columns(normalized, spacing, args.threshold_sigma)
    if not peaks:
        raise RuntimeError("no peaks fitted")
    # Smaller-scale filtering resolves lower-contrast sites between dominant
    # columns. Require a repeat detection in both independently averaged stack
    # halves, then exclude anything close to a dominant-column fit.
    faint_candidates, _ = detect_columns(normalized, spacing * 0.71, 1.0)
    half_fits = [detect_columns(robust_scale(half.mean(axis=0))[0], spacing * 0.71, 1.0)[0]
                 for half in (raw[:len(raw) // 2].astype(np.float32),
                              raw[len(raw) // 2:].astype(np.float32))]
    bright_xy = np.array([(p["x_px"], p["y_px"]) for p in peaks])
    half_xy = [np.array([(p["x_px"], p["y_px"]) for p in fit]) for fit in half_fits]
    faint = []
    for candidate in faint_candidates:
        xy = np.array([candidate["x_px"], candidate["y_px"]])
        if np.min(np.sum((bright_xy - xy) ** 2, axis=1)) < 11 ** 2:
            continue
        if any(len(points) == 0 or np.min(np.sum((points - xy) ** 2, axis=1)) > 3 ** 2
               for points in half_xy):
            continue
        faint.append(candidate)
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)

    fields = ["id", "x_px", "y_px", "peak", "response", "fit_residual_rms", "localization_uncertainty_px"]
    with (output / "bright_column_coordinates.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for index, peak in enumerate(peaks):
            writer.writerow({field: index if field == "id" else peak[field] for field in fields})
    with (output / "all_candidate_coordinates.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["contrast_group", *fields])
        writer.writeheader()
        for group, collection in (("bright", peaks), ("faint_candidate", faint)):
            for index, peak in enumerate(collection):
                writer.writerow({"contrast_group": group,
                                 **{field: index if field == "id" else peak[field] for field in fields}})

    meta = {
        "source": args.input.name,
        "stack_shape_IYX": list(raw.shape),
        "fit_image": "arithmetic mean of all 22 slices, robustly intensity-scaled",
        "coordinate_convention": "upper-left origin, x right, y down; subpixel source pixels",
        "fitted_bright_peaks": len(peaks),
        "faint_candidate_peaks": len(faint),
        "estimated_peak_spacing_px": spacing,
        "threshold_sigma": args.threshold_sigma,
        "faint_detection": "smaller-scale 1.0-sigma candidate fit, matched within 3 px in both independent 11-slice means; excluded within 11 px of a bright peak",
        "chemical_assignment": "none; faint sites are candidates, not validated oxygen-column or split-doublet fits",
        "game_map": "illustrative and independent of this fit",
    }
    (output / "fit_metadata.json").write_text(json.dumps(meta, indent=2) + "\n")

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig = plt.figure(figsize=(11, 10), constrained_layout=True)
    grid = fig.add_gridspec(2, 1, height_ratios=[1.0, 0.42])
    ax = fig.add_subplot(grid[0])
    ax.imshow(normalized, cmap="gray", origin="upper", vmin=0, vmax=0.65)
    ax.scatter([p["x_px"] for p in peaks], [p["y_px"] for p in peaks], s=19,
               facecolors="none", edgecolors="#ff6257", linewidths=0.65, label="bright maxima")
    ax.scatter([p["x_px"] for p in faint], [p["y_px"] for p in faint], s=14,
               facecolors="none", edgecolors="#39c9ec", linewidths=0.65, label="faint candidates")
    ax.set(xlim=(0, image.shape[1]), ylim=(image.shape[0], 0),
           xlabel="x (source pixels)", ylabel="y (source pixels)",
           title=f"Fig. 5b stack mean: {len(peaks)} bright + {len(faint)} faint candidates")
    ax.legend(loc="lower left", framealpha=0.85)

    ax2 = fig.add_subplot(grid[1])
    colors = {"Dy": "#7b4ab5", "Sc": "#35a6a4", "Na": "#e69b18", "Nb": "#386ac7", "O": "#e76063"}
    sites = modeled_sites()
    for element in ("Dy", "Sc", "Na", "Nb", "O"):
        xy = np.array([(x, y) for x, y, e in sites if e == element])
        ax2.scatter(xy[:, 0], xy[:, 1], s=35 if element != "O" else 16,
                    c=colors[element], label=element, alpha=0.9)
    ax2.axvline(6.75, color="0.35", linestyle="--", linewidth=1)
    ax2.set(xlim=(-0.5, 26), ylim=(5.5, -0.5), aspect="equal",
            xlabel="game x (arbitrary lattice units)", ylabel="game y (arbitrary lattice units)",
            title=f"Current game map: {len(sites)} illustrative sites; not fitted")
    ax2.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.19), frameon=False)
    fig.savefig(output / "fit_vs_game.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    # A local view is needed to judge whether the extra rings land on faint
    # contrast rather than on the tails of the dominant peaks.
    x0, x1, y0, y1 = 280, 680, 270, 670
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.4), constrained_layout=True)
    for axis, title in zip(axes, ("Stack mean · contrast enhanced", "Two-pass fitted centers")):
        axis.imshow(normalized, cmap="gray", origin="upper", vmin=0, vmax=0.55)
        axis.set(xlim=(x0, x1), ylim=(y1, y0), xlabel="x (source pixels)",
                 ylabel="y (source pixels)", title=title)
    axes[1].scatter([p["x_px"] for p in peaks], [p["y_px"] for p in peaks], s=43,
                    facecolors="none", edgecolors="#ff6257", linewidths=0.9,
                    label="bright")
    axes[1].scatter([p["x_px"] for p in faint], [p["y_px"] for p in faint], s=31,
                    facecolors="none", edgecolors="#39c9ec", linewidths=0.9,
                    label="faint candidate")
    axes[1].legend(loc="lower left", framealpha=0.85)
    fig.savefig(output / "faint_fit_detail.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    x0, x1, y0, y1 = 700, 1150, 100, 550
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.4), constrained_layout=True)
    for axis, title in zip(axes, ("Stack mean · contrast enhanced", "Conservative peak fit")):
        axis.imshow(normalized, cmap="gray", origin="upper", vmin=0, vmax=0.65)
        axis.set(xlim=(x0, x1), ylim=(y1, y0), xlabel="x (source pixels)",
                 ylabel="y (source pixels)", title=title)
    for collection, size, color, label in ((peaks, 40, "#ff6257", "bright"),
                                            (faint, 29, "#39c9ec", "faint candidate")):
        axes[1].scatter([p["x_px"] for p in collection], [p["y_px"] for p in collection],
                        s=size, facecolors="none", edgecolors=color, linewidths=0.85, label=label)
    axes[1].legend(loc="lower left", framealpha=0.85)
    fig.savefig(output / "right_field_detail.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"Fitted {len(peaks)} bright maxima and {len(faint)} faint candidates from {raw.shape[0]} slices")
    print(f"Wrote {output / 'all_candidate_coordinates.csv'} and {output / 'fit_vs_game.png'}")


if __name__ == "__main__":
    main()
