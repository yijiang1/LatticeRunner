#!/usr/bin/env python3
"""Review-gated conversion of a ptychographic image to Lattice Runner sites.

This finds *candidates*, not a complete or chemically identified atom map.
The source image and every candidate must be inspected before export.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image, ImageDraw

from extract_atomic_columns import detect_columns, estimate_spacing, robust_scale


FIELDS = ("id", "x_px", "y_px", "pass", "response", "status", "element", "note")
ELEMENTS = {"C", "N", "O", "Na", "Si", "Se", "Sc", "Nb", "Dy", "W", "Au", "Pr"}


def read_image(path: Path, slice_index: int | None, crop: tuple[int, int, int, int] | None):
    if path.suffix.lower() in {".tif", ".tiff"}:
        raw = tifffile.imread(path)
    else:
        raw = np.asarray(Image.open(path))
    if raw.ndim == 3 and slice_index is not None:
        if not 0 <= slice_index < len(raw):
            raise ValueError(f"slice {slice_index} outside stack of {len(raw)}")
        raw = raw[slice_index]
    if raw.ndim != 2:
        raise ValueError(f"expected a 2D grayscale reconstruction; got shape {raw.shape}. Select a slice or convert the source explicitly")
    if not np.isfinite(raw).all():
        raise ValueError("image contains NaN or infinite values")
    height, width = raw.shape
    x0, y0, x1, y1 = crop or (0, 0, width, height)
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ValueError("crop must be x0,y0,x1,y1 within the source image")
    return np.asarray(raw[y0:y1, x0:x1], dtype=float), (x0, y0, x1, y1), (height, width)


def parse_crop(value: str | None):
    if value is None:
        return None
    try:
        result = tuple(int(x) for x in value.split(","))
    except ValueError as exc:
        raise ValueError("crop must be x0,y0,x1,y1") from exc
    if len(result) != 4:
        raise ValueError("crop must be x0,y0,x1,y1")
    return result


def subtract_strong(image: np.ndarray, strong: list[dict], spacing: float) -> np.ndarray:
    """Remove a conservative, local circular core; residual is only a search aid."""
    residual = image.copy()
    sigma = max(1.0, spacing * 0.105)
    radius = int(np.ceil(3 * sigma))
    for peak in strong:
        x, y = peak["x_px"], peak["y_px"]
        x0, x1 = max(0, int(x) - radius), min(image.shape[1], int(x) + radius + 2)
        y0, y1 = max(0, int(y) - radius), min(image.shape[0], int(y) + radius + 2)
        yy, xx = np.mgrid[y0:y1, x0:x1]
        amplitude = max(0.0, peak["peak"] - peak["background"])
        residual[y0:y1, x0:x1] -= amplitude * np.exp(-((xx-x)**2 + (yy-y)**2) / (2*sigma*sigma))
    return residual


def find_candidates(image: np.ndarray, spacing: float, bright_threshold: float, weak_threshold: float):
    strong, _ = detect_columns(image, spacing, bright_threshold)
    residual = subtract_strong(image, strong, spacing)
    # A smaller suppression radius lets weak edge/oxygen columns appear near cations.
    weak, _ = detect_columns(residual, spacing * 0.55, weak_threshold)
    rows = []
    for group, candidates in (("bright", strong), ("residual", weak)):
        for candidate in candidates:
            x, y = candidate["x_px"], candidate["y_px"]
            if group == "residual" and any(np.hypot(x-p["x_px"], y-p["y_px"]) < spacing * 0.18 for p in strong):
                continue
            rows.append({"id": f"c{len(rows):05d}", "x_px": f"{x:.3f}", "y_px": f"{y:.3f}",
                         "pass": group, "response": f"{candidate['response']:.5f}",
                         "status": "review", "element": "", "note": ""})
    return rows, residual


def preview(image: np.ndarray, rows: list[dict], path: Path):
    scaled, _, _ = robust_scale(image)
    canvas = Image.fromarray(np.repeat((scaled * 255).astype("uint8")[..., None], 3, axis=2))
    draw = ImageDraw.Draw(canvas)
    for row in rows:
        x, y = float(row["x_px"]), float(row["y_px"])
        color = "#ff615c" if row["pass"] == "bright" else "#57e2f5"
        draw.ellipse((x-3, y-3, x+3, y+3), outline=color, width=1)
    canvas.save(path)


def prepare(args):
    if (args.output / "review.csv").exists() and not args.overwrite:
        raise FileExistsError(f"{args.output / 'review.csv'} already exists; choose a new output directory or pass --overwrite")
    image, crop, source_shape = read_image(args.input, args.slice, parse_crop(args.crop))
    if args.invert:
        image = -image
    image, _, _ = robust_scale(image)
    spacing = args.spacing or estimate_spacing(image)
    if not 4 <= spacing <= min(image.shape) / 3:
        raise ValueError(f"implausible spacing {spacing:.2f} px; set --spacing")
    rows, residual = find_candidates(image, spacing, args.bright_threshold, args.weak_threshold)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "review.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    preview(image, rows, args.output / "candidate_overlay.png")
    Image.fromarray((image * 255).astype("uint8")).save(args.output / "source_crop.png")
    res_scaled, _, _ = robust_scale(residual)
    Image.fromarray((res_scaled * 255).astype("uint8")).save(args.output / "residual.png")
    metadata = {"source": args.input.name, "paper_doi": args.paper_doi,
                "figure": args.figure, "projection": args.projection,
                "pixel_size": args.pixel_size, "contrast_type": args.contrast_type,
                "slice_zero_based": args.slice,
                "source_shape_yx": source_shape, "crop_xyxy_source_px": crop,
                "contrast_inverted": args.invert, "estimated_spacing_px": spacing,
                "candidate_counts": {name: sum(r["pass"] == name for r in rows)
                                     for name in ("bright", "residual")},
                "warning": "All rows are unreviewed candidates; neither completeness nor element identity is automatic."}
    (args.output / "provenance.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"{len(rows)} candidates; review {args.output / 'review.csv'} against overlay, source crop, and residual")


def export(args):
    folder = args.review.parent
    metadata = json.loads((folder / "provenance.json").read_text())
    with args.review.open(newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError(f"review CSV must contain {', '.join(FIELDS)}")
        rows = list(reader)
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("review CSV must contain unique IDs")
    unresolved = [r["id"] for r in rows if r["status"] not in {"accept", "reject"}]
    if unresolved:
        raise ValueError(f"{len(unresolved)} sites still need accept/reject review; first: {unresolved[:5]}")
    chosen = [r for r in rows if r["status"] == "accept"]
    if not chosen:
        raise ValueError("no accepted sites")
    invalid = [r["id"] for r in chosen if r["element"] not in ELEMENTS]
    if invalid:
        raise ValueError(f"accepted sites need an element supported by the game; first: {invalid[:5]}")
    coords = np.array([(float(r["x_px"]), float(r["y_px"])) for r in chosen])
    if not np.isfinite(coords).all():
        raise ValueError("non-finite coordinates")
    crop = metadata["crop_xyxy_source_px"]
    if np.any(coords < 0) or np.any(coords[:, 0] >= crop[2]-crop[0]) or np.any(coords[:, 1] >= crop[3]-crop[1]):
        raise ValueError("accepted coordinate outside source crop")
    # Check duplicates without imposing a minimum lattice spacing; real split columns can be close.
    for i in range(len(coords)):
        if np.any(np.linalg.norm(coords[i+1:] - coords[i], axis=1) < 0.5):
            raise ValueError(f"duplicate accepted coordinates near {chosen[i]['id']}")
    response = np.array([float(r["response"]) for r in chosen])
    if not np.isfinite(response).all():
        raise ValueError("non-finite responses")
    lo, hi = np.percentile(response, [5, 95])
    intensity = np.clip((response-lo) / max(hi-lo, 1e-9), 0.15, 1.0)
    scale = args.px_per_unit or metadata["estimated_spacing_px"]
    if scale <= 0:
        raise ValueError("--px-per-unit must be positive")
    atoms = [{"x": round(float(x / scale), 4), "y": round(float(y / scale), 4),
              "element": r["element"], "intensity": round(float(v), 3),
              "note": r["note"] or None, "source_id": r["id"]}
             for (x, y), r, v in zip(coords, chosen, intensity)]
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "game_atoms.json").write_text(json.dumps(atoms, indent=2) + "\n")
    (args.output / "game_atoms.js.txt").write_text(
        "// Reviewed measured columns; confirm game reachability and element assignments.\n"
        "function importedPtychoSample() { return " + json.dumps(atoms, separators=(",", ":")) + "; }\n")
    audit = {"source": metadata, "review_csv": args.review.name, "accepted": len(chosen),
             "rejected": len(rows)-len(chosen), "px_per_game_unit": scale,
             "warning": "Export is not automatically inserted into index.html; playability and chemistry require separate checks."}
    (args.output / "export_audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(f"Exported {len(chosen)} reviewed columns to {args.output}; game remains unchanged")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="generate candidates and diagnostics")
    p.add_argument("input", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--slice", type=int, help="zero-based index for a TIFF stack")
    p.add_argument("--crop", help="source-pixel x0,y0,x1,y1")
    p.add_argument("--invert", action="store_true", help="use for dark columns on bright background")
    p.add_argument("--spacing", type=float, help="approximate bright-column spacing in pixels")
    p.add_argument("--bright-threshold", type=float, default=3.2)
    p.add_argument("--weak-threshold", type=float, default=2.0)
    p.add_argument("--overwrite", action="store_true", help="replace an existing review CSV and diagnostics")
    p.add_argument("--paper-doi", help="paper DOI for provenance")
    p.add_argument("--figure", help="figure and panel label")
    p.add_argument("--projection", help="reported projection direction")
    p.add_argument("--pixel-size", help="physical pixel calibration including units")
    p.add_argument("--contrast-type", help="phase, amplitude, or other image contrast")
    p.set_defaults(func=prepare)
    e = sub.add_parser("export", help="convert a fully reviewed CSV to game-ready data")
    e.add_argument("review", type=Path)
    e.add_argument("--output", type=Path, required=True)
    e.add_argument("--px-per-unit", type=float, help="pixel distance corresponding to one game lattice unit")
    e.set_defaults(func=export)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
