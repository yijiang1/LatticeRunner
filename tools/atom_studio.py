#!/usr/bin/env python3
"""Local-only atom fitting GUI and reviewed-level publisher for Lattice Runner."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs, urlsplit

import numpy as np
import tifffile
from PIL import Image

from extract_atomic_columns import detect_columns, estimate_spacing, robust_scale
from ptycho_to_game import ELEMENTS, find_candidates

ROOT = Path(__file__).resolve().parents[1]
STUDIO_HTML = Path(__file__).with_name("atom_studio.html")
LEVELS_JSON = ROOT / "data" / "imported_levels.json"
LEVELS_JS = ROOT / "data" / "imported_levels.js"
MAX_UPLOAD = 300 * 1024 * 1024
MAX_POINTS = 3000
BUILTIN_IDS = {"graphene", "scandate", "mepedf", "zeolite", "niobate"}


def decode_image(blob: bytes, filename: str) -> np.ndarray:
    suffix = Path(filename).suffix.lower()
    if suffix in {".tif", ".tiff"}:
        raw = tifffile.imread(io.BytesIO(blob))
    elif suffix in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}:
        raw = np.asarray(Image.open(io.BytesIO(blob)))
    else:
        raise ValueError("Use TIFF, PNG, JPEG, BMP, or WebP. HDF5/MRC need a documented conversion to TIFF first.")
    if raw.ndim == 2:
        return raw
    if raw.ndim == 3 and raw.shape[-1] in (3, 4):
        # Display-image RGB conversion; raw scientific single-channel data is preferred.
        return np.asarray(raw[..., :3], dtype=float) @ [0.2126, 0.7152, 0.0722]
    if raw.ndim == 3:
        return raw
    raise ValueError(f"Unsupported image shape {raw.shape}; select/convert a 2D image or 3D stack")


def plane_from_raw(raw: np.ndarray, slice_index: int, contrast: str) -> np.ndarray:
    if raw.ndim == 3:
        if not 0 <= slice_index < raw.shape[0]:
            raise ValueError(f"slice must be between 0 and {raw.shape[0] - 1}")
        plane = raw[slice_index]
    else:
        plane = raw
    if np.iscomplexobj(plane):
        operators = {"phase": np.angle, "amplitude": np.abs,
                     "real": np.real, "imaginary": np.imag}
        if contrast not in operators:
            raise ValueError("choose phase, amplitude, real, or imaginary for complex data")
        plane = operators[contrast](plane)
    plane = np.asarray(plane, dtype=float)
    if not np.isfinite(plane).all():
        raise ValueError("selected image contains NaN or infinite values")
    return plane


def parse_crop(crop: object, shape: tuple[int, int]) -> tuple[int, int, int, int]:
    height, width = shape
    if crop in (None, ""):
        return 0, 0, width, height
    try:
        x0, y0, x1, y1 = (int(part) for part in str(crop).split(","))
    except ValueError as exc:
        raise ValueError("crop must be x0,y0,x1,y1") from exc
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ValueError(f"crop outside {width}×{height} source image")
    return x0, y0, x1, y1


def normalize_plane(raw: np.ndarray, *, slice_index=0, contrast="phase", crop=None, invert=False):
    plane = plane_from_raw(raw, int(slice_index), contrast)
    box = parse_crop(crop, plane.shape)
    x0, y0, x1, y1 = box
    roi = plane[y0:y1, x0:x1]
    if invert:
        roi = -roi
    try:
        normalized, _, _ = robust_scale(roi)
    except ValueError:
        lo, hi = float(np.min(roi)), float(np.max(roi))
        if hi <= lo:
            raise ValueError("selected image has no contrast") from None
        normalized = (roi - lo) / (hi - lo)
    return normalized, box


def png_bytes(image: np.ndarray) -> bytes:
    out = io.BytesIO()
    Image.fromarray(np.uint8(np.clip(image, 0, 1) * 255)).save(out, format="PNG")
    return out.getvalue()


def method_availability() -> list[dict]:
    methods = [
        {"id": "manual", "name": "Manual placement", "available": True,
         "detail": "Start with an empty overlay; Shift-click to add measured columns"},
        {"id": "local", "name": "Local peaks · NumPy", "available": True,
         "detail": "Band-pass maxima and subpixel quadratic centers"},
        {"id": "two_pass", "name": "Bright + residual · NumPy", "available": True,
         "detail": "Search faint columns after conservative bright-core subtraction"},
    ]
    try:
        import atomap.main  # Initializes Atomap modules before Sublattice import.
        import atomap.sublattice  # noqa: F401
        atomap_available = True
    except ImportError:
        atomap_available = False
    methods.append({"id": "atomap", "name": "Atomap · 2D Gaussian", "available": atomap_available,
                    "detail": "Refine local-peak seeds with Atomap; requires Atomap in this Python environment"})
    return methods


def fit_atoms(image: np.ndarray, params: dict) -> tuple[list[dict], dict]:
    method = str(params.get("method", "two_pass"))
    spacing = float(params.get("spacing") or estimate_spacing(image))
    if not 4 <= spacing <= min(image.shape) / 3:
        raise ValueError("spacing must be at least 4 px and less than one-third of the image size")
    bright = float(params.get("bright_threshold", 3.2))
    weak = float(params.get("weak_threshold", 2.0))
    if not (0.2 <= bright <= 20 and 0.2 <= weak <= 20):
        raise ValueError("thresholds must be between 0.2 and 20")
    if method == "manual":
        rows = []
    elif method == "local":
        peaks, _ = detect_columns(image, spacing, bright)
        rows = [{"x_px": p["x_px"], "y_px": p["y_px"], "response": p["response"],
                 "pass": "local"} for p in peaks]
    elif method == "two_pass":
        candidates, _ = find_candidates(image, spacing, bright, weak)
        rows = [{"x_px": float(p["x_px"]), "y_px": float(p["y_px"]),
                 "response": float(p["response"]), "pass": p["pass"]} for p in candidates]
    elif method == "atomap":
        try:
            import atomap.main  # Atomap 0.4.2 requires this import order.
            from atomap.sublattice import Sublattice
        except ImportError as exc:
            raise ValueError("Atomap is not installed in the Python environment running this GUI") from exc
        seeds, _ = detect_columns(image, spacing, bright)
        if len(seeds) < 3:
            raise ValueError("Atomap needs at least three initial peaks; lower the bright threshold")
        positions = np.array([(p["x_px"], p["y_px"]) for p in seeds])
        lattice = Sublattice(positions, image)
        lattice.find_nearest_neighbors()
        mask = float(params.get("atomap_mask", 0) or 0)
        if mask and not 1 <= mask <= spacing / 2:
            raise ValueError("Atomap mask radius must be 1 px to half the spacing")
        lattice.refine_atom_positions_using_2d_gaussian(mask_radius=mask or None,
                                                        show_progressbar=False)
        rows = []
        for seed, atom in zip(seeds, lattice.atom_list):
            x, y = float(atom.pixel_x), float(atom.pixel_y)
            if np.isfinite([x, y]).all() and 0 <= x < image.shape[1] and 0 <= y < image.shape[0]:
                rows.append({"x_px": x, "y_px": y, "response": seed["response"],
                             "pass": "atomap"})
    else:
        raise ValueError(f"unknown method {method!r}")
    if len(rows) > MAX_POINTS:
        raise ValueError(f"{len(rows)} candidates exceeds {MAX_POINTS}; crop the image or raise thresholds")
    output = [{"id": f"p{i:05d}", "x": round(p["x_px"], 3), "y": round(p["y_px"], 3),
               "response": round(float(p["response"]), 5), "pass": p["pass"],
               "status": "review", "element": "", "note": ""} for i, p in enumerate(rows)]
    return output, {"method": method, "spacing_px": spacing, "count": len(output),
                    "warning": "Candidates only. Review completeness, coordinates, and chemical identity before publishing."}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48]


def validate_level(payload: dict, shape: tuple[int, int], existing_ids: set[str]) -> dict:
    name = str(payload.get("name", "")).strip()
    if not 1 <= len(name) <= 80:
        raise ValueError("level name must be 1–80 characters")
    level_id = "import-" + slug(name)
    if level_id == "import-" or level_id in existing_ids or level_id in BUILTIN_IDS:
        raise ValueError("level name must be unique and contain letters or numbers")
    points = payload.get("points")
    if not isinstance(points, list) or not 10 <= len(points) <= MAX_POINTS:
        raise ValueError("reviewed candidate list must have 10–3000 entries")
    unresolved = [p.get("id") for p in points if p.get("status") not in {"accept", "reject"}]
    if unresolved:
        raise ValueError(f"{len(unresolved)} candidates still need accept/reject review")
    chosen = [p for p in points if p["status"] == "accept"]
    if len(chosen) < 10:
        raise ValueError("at least 10 measured columns must be accepted")
    if any(p.get("element") not in ELEMENTS for p in chosen):
        raise ValueError("assign a supported element to every accepted column")
    scale = float(payload.get("px_per_unit") or 0)
    if not math.isfinite(scale) or not 2 <= scale <= 1000:
        raise ValueError("pixels per game unit must be between 2 and 1000")
    xy = np.array([(float(p["x"]), float(p["y"])) for p in chosen])
    height, width = shape
    if not np.isfinite(xy).all() or np.any(xy < 0) or np.any(xy[:, 0] >= width) or np.any(xy[:, 1] >= height):
        raise ValueError("accepted coordinates must lie inside the selected image")
    if len({p.get("id") for p in points}) != len(points):
        raise ValueError("candidate IDs must be unique")
    for i in range(len(xy)):
        if np.any(np.linalg.norm(xy[i + 1:] - xy[i], axis=1) < 0.5):
            raise ValueError("accepted positions contain duplicates within 0.5 px")
    values = np.array([float(p.get("response", 0.5)) for p in chosen])
    if not np.isfinite(values).all():
        raise ValueError("non-finite fitted response")
    lo, hi = np.percentile(values, (5, 95))
    intensity = np.clip((values - lo) / max(hi-lo, 1e-9), 0.15, 1)
    # Preserve the fitted map up to translation and one uniform scale.
    xy -= xy.min(axis=0)
    atoms = [{"x": round(float(x / scale), 4), "y": round(float(y / scale), 4),
              "element": p["element"], "intensity": round(float(v), 3),
              "source_id": str(p["id"])}
             for (x, y), p, v in zip(xy, chosen, intensity)]
    spawn = min(range(len(atoms)), key=lambda i: (atoms[i]["x"], atoms[i]["y"]))
    return {"id": level_id, "name": name, "tag": f"Reviewed import · {len(atoms)} columns",
            "blurb": "Reviewed projected columns from a ptychographic reconstruction; element assignments are user-supplied.",
            "spawn": spawn, "atoms": atoms, "provenance": payload.get("provenance", {}),
            "fit": payload.get("fit", {}),
            "review": {"accepted": len(chosen), "rejected": len(points)-len(chosen),
                       "coordinate_transform": "translated to minimum x/y and uniformly scaled; no lattice snapping"}}


def read_levels() -> list[dict]:
    if not LEVELS_JSON.exists():
        return []
    data = json.loads(LEVELS_JSON.read_text())
    if not isinstance(data, list):
        raise ValueError("imported level database is not a list")
    return data


def save_level(level: dict) -> None:
    levels = read_levels()
    if any(item["id"] == level["id"] for item in levels):
        raise ValueError("a level with this name already exists")
    levels.append(level)
    LEVELS_JSON.parent.mkdir(parents=True, exist_ok=True)
    new_json = json.dumps(levels, indent=2, ensure_ascii=False) + "\n"
    # This JavaScript is data only. The game constructs safe sample objects from it.
    new_js = "// Generated by Atom Studio; edit through the GUI.\nwindow.LATTICE_IMPORTED_LEVELS = " + \
             json.dumps(levels, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n"
    json_tmp, js_tmp = LEVELS_JSON.with_suffix(".json.tmp"), LEVELS_JS.with_suffix(".js.tmp")
    json_tmp.write_text(new_json)
    js_tmp.write_text(new_js)
    json_tmp.replace(LEVELS_JSON)
    js_tmp.replace(LEVELS_JS)


class StudioState:
    def __init__(self):
        self.raw: np.ndarray | None = None
        self.filename = ""
        self.sha256 = ""
        self.image: np.ndarray | None = None
        self.crop = (0, 0, 0, 0)
        self.selection: dict = {}
        self.lock = Lock()


STATE = StudioState()


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, data: bytes, content_type: str):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, status: int, value: object):
        self._send(status, json.dumps(value, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _body(self, limit=2_000_000):
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= limit:
            raise ValueError(f"request must contain 1 to {limit} bytes")
        return self.rfile.read(size)

    def _check_origin(self):
        origin = self.headers.get("Origin", "")
        host = self.headers.get("Host", "")
        if origin and origin not in (f"http://{host}", f"http://localhost:{self.server.server_port}",
                                     f"http://127.0.0.1:{self.server.server_port}"):
            raise ValueError("cross-origin requests are not allowed")

    def do_GET(self):
        try:
            path = urlsplit(self.path).path
            if path == "/":
                self._send(200, STUDIO_HTML.read_bytes(), "text/html; charset=utf-8")
            elif path == "/game":
                self._send(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif path == "/data/imported_levels.js":
                self._send(200, LEVELS_JS.read_bytes(), "application/javascript; charset=utf-8")
            elif path == "/api/methods":
                self._json(200, {"methods": method_availability(), "elements": sorted(ELEMENTS)})
            elif path == "/api/levels":
                self._json(200, [{"id": x["id"], "name": x["name"], "count": len(x["atoms"])} for x in read_levels()])
            elif path == "/api/preview":
                with STATE.lock:
                    if STATE.image is None:
                        raise ValueError("load an image first")
                    data = png_bytes(STATE.image)
                self._send(200, data, "image/png")
            else:
                self._json(404, {"error": "not found"})
        except (ValueError, OSError) as exc:
            self._json(400, {"error": str(exc)})

    def do_POST(self):
        try:
            self._check_origin()
            path = urlsplit(self.path).path
            if path == "/api/upload":
                blob = self._body(MAX_UPLOAD)
                name = parse_qs(urlsplit(self.path).query).get("filename", ["upload.tif"])[0]
                name = Path(name).name[:120]
                raw = decode_image(blob, name)
                with STATE.lock:
                    STATE.raw, STATE.filename, STATE.sha256 = raw, name, hashlib.sha256(blob).hexdigest()
                    STATE.image = None
                self._json(200, {"filename": name, "shape": list(raw.shape),
                                 "slices": int(raw.shape[0]) if raw.ndim == 3 else 1,
                                 "complex": bool(np.iscomplexobj(raw)), "sha256": STATE.sha256})
            elif path == "/api/select":
                params = json.loads(self._body())
                with STATE.lock:
                    if STATE.raw is None:
                        raise ValueError("load an image first")
                    image, box = normalize_plane(STATE.raw, slice_index=params.get("slice", 0),
                                                  contrast=params.get("contrast", "phase"),
                                                  crop=params.get("crop"), invert=bool(params.get("invert")))
                    STATE.image, STATE.crop, STATE.selection = image, box, params
                    provenance = {"filename": STATE.filename, "sha256": STATE.sha256,
                                  "slice": params.get("slice", 0), "crop_xyxy": box,
                                  "contrast": params.get("contrast", "phase"),
                                  "inverted": bool(params.get("invert"))}
                self._json(200, {"width": image.shape[1], "height": image.shape[0],
                                 "provenance": provenance})
            elif path == "/api/fit":
                params = json.loads(self._body())
                with STATE.lock:
                    if STATE.image is None:
                        raise ValueError("select an image first")
                    image = STATE.image.copy()
                points, summary = fit_atoms(image, params)
                self._json(200, {"points": points, "summary": summary})
            elif path == "/api/publish":
                payload = json.loads(self._body(4_000_000))
                with STATE.lock:
                    if STATE.image is None:
                        raise ValueError("select an image first")
                    payload["provenance"] = {"filename": STATE.filename, "sha256": STATE.sha256,
                                             "selection": STATE.selection, "crop_xyxy": STATE.crop}
                    shape = STATE.image.shape
                level = validate_level(payload, shape, {x["id"] for x in read_levels()})
                save_level(level)
                self._json(200, {"id": level["id"], "count": len(level["atoms"]), "game_url": "/game"})
            else:
                self._json(404, {"error": "not found"})
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc)})

    def log_message(self, fmt, *args):
        print("[atom-studio] " + fmt % args, file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Atom Studio: http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
