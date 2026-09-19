#!/usr/bin/env python3
"""Prototype strong-column subtraction on one Fig. 5b phase slice.

The output is a diagnostic candidate map, not a validated atom assignment.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import tifffile
from scipy.ndimage import gaussian_filter

from extract_atomic_columns import detect_columns, estimate_spacing, robust_scale


def right_field_lattice_seeds(peaks: list[dict]) -> list[tuple[float, float, str]]:
    """Propose edge and cell-center sites from the dense cation lattice."""
    points = np.array([(p["x_px"], p["y_px"]) for p in peaks
                       if 680 < p["x_px"] < 1160 and 80 < p["y_px"] < 570])
    seeds = []
    for i, a in enumerate(points):
        for d in points[i + 1:] - a:
            dx, dy = abs(d[0]), abs(d[1])
            if 25 < dx < 37 and dy < 4:
                kind = "edge_x"
            elif 25 < dy < 37 and dx < 4:
                kind = "edge_y"
            elif 25 < dx < 37 and 25 < dy < 37:
                kind = "cell_center"
            else:
                continue
            center = a + d / 2
            if not (700 < center[0] < 1150 and 100 < center[1] < 550):
                continue
            if any(old_kind == kind and np.hypot(center[0] - x, center[1] - y) < 5
                   for x, y, old_kind in seeds):
                continue
            seeds.append((float(center[0]), float(center[1]), kind))
    return seeds


def fit_seeded_sites(image: np.ndarray, residual: np.ndarray,
                     seeds: list[tuple[float, float, str]]) -> list[dict]:
    """Find a nearby broad positive feature; keep unsupported sites explicit."""
    smooth = gaussian_filter(residual, 1.4)
    fitted = []
    for x0, y0, kind in seeds:
        ix, iy = int(round(x0)), int(round(y0))
        patch = smooth[iy - 5:iy + 6, ix - 5:ix + 6]
        yy, xx = np.mgrid[-5:6, -5:6]
        # A lattice seed is not by itself a detection. The center must have
        # positive local contrast after subtracting the stronger columns.
        ring = patch[(xx * xx + yy * yy >= 16)]
        background = float(np.median(ring))
        dy, dx = np.unravel_index(np.argmax(patch), patch.shape)
        x, y = ix + dx - 5, iy + dy - 5
        contrast = float(patch[dy, dx] - background)
        supported = contrast > 0.045 and np.hypot(x - x0, y - y0) < 6
        fitted.append({"x_px": float(x if supported else x0),
                       "y_px": float(y if supported else y0), "kind": kind,
                       "status": "measured_candidate" if supported else "lattice_only",
                       "local_contrast": contrast})
    return fitted


def subtract_strong(image: np.ndarray, peaks: list[dict]) -> np.ndarray:
    residual = image.copy()
    yy, xx = np.mgrid[-13:14, -13:14]
    rr = xx * xx + yy * yy
    center_mask = rr <= 9 ** 2
    ring_mask = (rr >= 10 ** 2) & (rr <= 13 ** 2)
    sigmas = np.arange(2.5, 7.01, 0.5)
    for peak in peaks:
        x, y = peak["x_px"], peak["y_px"]
        px, py = int(round(x)), int(round(y))
        if not (13 <= px < image.shape[1] - 13 and 13 <= py < image.shape[0] - 13):
            continue
        patch = image[py - 13:py + 14, px - 13:px + 14]
        background = np.median(patch[ring_mask])
        data = patch[center_mask] - background
        best_error = np.inf
        best = None
        for sigma in sigmas:
            g = np.exp(-((xx + px - x) ** 2 + (yy + py - y) ** 2) / (2 * sigma ** 2))
            core = g[center_mask]
            amplitude = max(0.0, float(np.dot(data, core) / np.dot(core, core)))
            error = np.mean((data - amplitude * core) ** 2)
            if error < best_error:
                best_error, best = error, amplitude * g
        residual[py - 13:py + 14, px - 13:px + 14] -= best
    return residual


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--slice-index", type=int, default=11)
    parser.add_argument("--output-dir", type=Path, default=Path("output/fig5b-single-slice"))
    args = parser.parse_args()
    stack = tifffile.imread(args.input)
    if stack.ndim != 3 or not 0 <= args.slice_index < len(stack):
        raise ValueError(f"invalid slice index {args.slice_index} for shape {stack.shape}")
    image, _, _ = robust_scale(stack[args.slice_index].astype(float))
    spacing = estimate_spacing(image)
    strong, _ = detect_columns(image, spacing, 3.2)
    residual = subtract_strong(image, strong)
    seeds = right_field_lattice_seeds(strong)
    weak = fit_seeded_sites(image, residual, seeds)
    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    with (output / "candidate_coordinates.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["group", "x_px", "y_px", "status", "local_contrast"])
        for p in strong:
            writer.writerow(["strong", p["x_px"], p["y_px"], "measured_candidate", p["response"]])
        for p in weak:
            writer.writerow([p["kind"], p["x_px"], p["y_px"], p["status"], p["local_contrast"]])
    x0, x1, y0, y1 = 700, 1150, 100, 550
    fig, axes = plt.subplots(1, 3, figsize=(14, 5), constrained_layout=True)
    axes[0].imshow(image, cmap="gray", origin="upper", vmin=0, vmax=0.7)
    axes[0].set_title(f"Slice {args.slice_index}: original")
    axes[1].imshow(residual, cmap="gray", origin="upper", vmin=0, vmax=0.42)
    axes[1].set_title("After strong-column subtraction")
    axes[2].imshow(image, cmap="gray", origin="upper", vmin=0, vmax=0.7)
    axes[2].scatter([p["x_px"] for p in strong], [p["y_px"] for p in strong],
                    s=29, facecolors="none", edgecolors="#ff6257", linewidths=0.75,
                    label="strong")
    supported = [p for p in weak if p["status"] == "measured_candidate"]
    unsupported = [p for p in weak if p["status"] == "lattice_only"]
    axes[2].scatter([p["x_px"] for p in supported], [p["y_px"] for p in supported],
                    s=25, facecolors="none", edgecolors="#39c9ec", linewidths=0.75,
                    label="seeded contrast")
    axes[2].scatter([p["x_px"] for p in unsupported], [p["y_px"] for p in unsupported],
                    s=15, c="#e5c15d", marker="x", linewidths=0.7,
                    label="lattice only")
    axes[2].set_title("Candidate positions")
    axes[2].legend(loc="lower left", framealpha=0.85)
    for ax in axes:
        ax.set(xlim=(x0, x1), ylim=(y1, y0), xlabel="x (source pixels)",
               ylabel="y (source pixels)")
    fig.savefig(output / "single_slice_diagnostic.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print(f"slice {args.slice_index}: {len(strong)} strong; {len(supported)} seeded contrast; {len(unsupported)} lattice-only")


if __name__ == "__main__":
    main()
