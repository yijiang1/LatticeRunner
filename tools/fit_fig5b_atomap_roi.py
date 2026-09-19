#!/usr/bin/env python3
"""Exploratory three-sublattice fit of a single Fig. 5b slice (right-field ROI).

Requires Atomap and HyperSpy. This is a QA experiment, not a complete validated
coordinate map; never interpret lattice seeds as measured atoms.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import atomap.main  # initializes Atomap modules without loading example EELS data
from atomap.sublattice import Sublattice
from atomap.tools import remove_atoms_from_image_using_2d_gaussian
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import tifffile

from extract_atomic_columns import detect_columns, robust_scale
from fit_fig5b_single_slice import right_field_lattice_seeds


def fit_lattice(seeds: np.ndarray, image: np.ndarray, mask_radius: float | None = None) -> Sublattice:
    lattice = Sublattice(seeds, image)
    lattice.find_nearest_neighbors()
    lattice.refine_atom_positions_using_2d_gaussian(mask_radius=mask_radius,
                                                    show_progressbar=False)
    return lattice


def positions(lattice: Sublattice) -> np.ndarray:
    return np.array([(atom.pixel_x, atom.pixel_y) for atom in lattice.atom_list])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--slice-index", type=int, default=11)
    parser.add_argument("--output-dir", type=Path, default=Path("output/fig5b-atomap-slice11"))
    args = parser.parse_args()
    stack = tifffile.imread(args.input)
    image, _, _ = robust_scale(stack[args.slice_index].astype(float))
    x0, x1, y0, y1 = 700, 1150, 100, 550
    roi = image[y0:y1, x0:x1]
    strong, _ = detect_columns(image, 42.0, 3.2)
    cation_seeds = np.array([(p["x_px"] - x0, p["y_px"] - y0) for p in strong
                             if x0 + 15 < p["x_px"] < x1 - 15 and
                             y0 + 15 < p["y_px"] < y1 - 15])
    cations = fit_lattice(cation_seeds, roi)
    r1 = remove_atoms_from_image_using_2d_gaussian(roi, cations, show_progressbar=False)
    r1 = r1 - min(0.0, r1.min()) + 1e-3
    seeds = right_field_lattice_seeds(strong)
    centers = np.array([(x - x0, y - y0) for x, y, kind in seeds if kind == "cell_center"
                        and x0 + 15 < x < x1 - 15 and y0 + 15 < y < y1 - 15])
    edges = np.array([(x - x0, y - y0) for x, y, kind in seeds if kind != "cell_center"
                      and x0 + 15 < x < x1 - 15 and y0 + 15 < y < y1 - 15])
    a_sites = fit_lattice(centers, r1, mask_radius=7)
    r2 = remove_atoms_from_image_using_2d_gaussian(r1, a_sites, show_progressbar=False)
    r2 = r2 - min(0.0, r2.min()) + 1e-3
    o_sites = fit_lattice(edges, r2, mask_radius=5)

    groups = [("cation", cation_seeds, cations), ("center", centers, a_sites),
              ("edge", edges, o_sites)]
    output_rows = []
    for name, initial, fitted in groups:
        final = positions(fitted)
        displacement = np.linalg.norm(final - initial, axis=1)
        amp = np.array([a.amplitude_gaussian for a in fitted.atom_list])
        print(name, len(initial), "displacement px quantiles", np.quantile(displacement, [0, .5, .9, 1]),
              "amplitude quantiles", np.quantile(amp, [0, .1, .5, .9, 1]))
        for i, atom in enumerate(fitted.atom_list):
            # These thresholds only flag obvious failures for manual review;
            # they are not a calibrated likelihood of element identity.
            min_amp = {"cation": 20, "center": 5, "edge": 3}[name]
            max_shift = {"cation": 1, "center": 2.5, "edge": 2.5}[name]
            status = "provisional_fit" if (np.isfinite(amp[i]) and amp[i] >= min_amp
                                           and displacement[i] <= max_shift) else "review"
            output_rows.append({"group": name, "status": status,
                                "seed_x_px": initial[i, 0] + x0,
                                "seed_y_px": initial[i, 1] + y0,
                                "fit_x_px": atom.pixel_x + x0,
                                "fit_y_px": atom.pixel_y + y0,
                                "shift_px": displacement[i],
                                "gaussian_amplitude": amp[i]})

    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / "single_slice_roi_coordinates.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output_rows[0]))
        writer.writeheader()
        writer.writerows(output_rows)
    summary = {"source": args.input.name, "slice_index_zero_based": args.slice_index,
               "roi_xyxy_source_pixels": [x0, y0, x1, y1],
               "labels": "lattice-geometry groups, not verified chemical assignments",
               "status": "provisional heuristic; review every uncertain site and inspect residual",
               "counts": {name: {status: sum(row["group"] == name and row["status"] == status
                                          for row in output_rows)
                                 for status in ("provisional_fit", "review")}
                          for name, _, _ in groups}}
    (args.output_dir / "atomap_roi_metadata.json").write_text(json.dumps(summary, indent=2) + "\n")
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.7), constrained_layout=True)
    for ax, arr, title in zip(axes, (roi, r1, r2),
                              ("Single slice", "After strong columns", "After cell centers")):
        ax.imshow(arr, cmap="gray", origin="upper", vmin=np.percentile(arr, 1),
                  vmax=np.percentile(arr, 99))
        ax.set(xlim=(20, 360), ylim=(360, 20), title=title,
               xlabel="ROI x (px)", ylabel="ROI y (px)")
    fig.savefig(args.output_dir / "atomap_residual_steps.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 6), constrained_layout=True)
    ax.imshow(roi, cmap="gray", origin="upper", vmin=0, vmax=.7)
    colors = {"cation": "#ff6257", "center": "#39c9ec", "edge": "#ffd166"}
    for name, _, _ in groups:
        good = [row for row in output_rows if row["group"] == name and row["status"] == "provisional_fit"]
        ax.scatter([row["fit_x_px"] - x0 for row in good],
                   [row["fit_y_px"] - y0 for row in good], s=20,
                   facecolors="none", linewidths=.7, edgecolors=colors[name], label=name)
    review = [row for row in output_rows if row["status"] == "review"]
    ax.scatter([row["seed_x_px"] - x0 for row in review],
               [row["seed_y_px"] - y0 for row in review], s=15,
               marker="x", linewidths=.7, c="#b8b8b8", label="review / lattice seed")
    ax.set(xlim=(20, 360), ylim=(360, 20), xlabel="ROI x (px)", ylabel="ROI y (px)")
    ax.legend(loc="lower left")
    fig.savefig(args.output_dir / "atomap_roi_overlay.png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    print("status counts", summary["counts"])


if __name__ == "__main__":
    main()
