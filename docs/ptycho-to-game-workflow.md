# Ptychography reconstruction → reviewed game map

This is a reusable *review workflow*, not a universal atom recognizer. A 2D
ptychographic phase image contains projected **columns**, not a list of all 3D
atoms. Weak oxygen columns, overlapping/split columns, defects, image artifacts,
and contrast inversions require paper-specific interpretation. Do not label an
intensity class as an element without structural or paper evidence.

## 1. Choose and record the source

Prefer the authors' raw numeric reconstruction over a screenshot or figure
panel. Preserve the paper DOI, figure/panel, data DOI, source filename, slice,
projection direction, pixel size, reconstruction type (phase/amplitude), and
any image processing in a lab note. The script records the source filename,
slice, crop and polarity, but cannot infer physical calibration or chemistry.

TIFF and single-channel images are supported. For a stack, select one slice
explicitly. For a color figure or a complex-valued reconstruction, first make a
documented scientific grayscale conversion; the script refuses ambiguous
arrays. If atoms appear dark, use `--invert`.

## 2. Generate candidate coordinates and diagnostics

```sh
python3 tools/ptycho_to_game.py prepare \
  /path/to/reconstruction.tiff \
  --slice 11 --crop 700,100,1150,550 --spacing 42 \
  --paper-doi 10.1038/s41563-025-02205-x --figure 5b \
  --contrast-type phase \
  --output output/my-paper-slice
```

`prepare` searches the original image for bright columns, subtracts a simple
model of those bright cores, then searches the residual for weaker candidates.
It saves `source_crop.png`, `residual.png`, `candidate_overlay.png`,
`review.csv`, and `provenance.json`. **All candidates start as `review`; none
are automatically accepted.** Residual peaks can be subtraction artifacts,
and a missing overlay circle can be a missed real column.

For the supplied Fig. 5b stack, the command above creates 216 bright and 347
residual candidates in the 450×450 px test ROI. That count is *not* a validated
atom count. The overlay still needs site-by-site review, especially faint,
split, boundary, and edge sites.

## 3. Review for completeness and identity

Open the source, overlay, and residual at native resolution. For each CSV row:

- Set `status` to `accept` only when a column is supported by image contrast;
  set it to `reject` for artifacts or duplicate candidates.
- Give accepted rows a supported `element` (currently C, N, O, Na, Si, Se,
  Sc, Nb, Dy, W, Au, Pr). Use the paper's projected structure and sublattice
  context, not brightness alone.
- Correct coordinates against the source if necessary. Add a new row with a
  unique `id`, measured `x_px`/`y_px`, `pass=manual`, and `status=accept` for a
  column the detector missed. Record why in `note`.
- Inspect every unmarked periodic site and every unexplained positive feature
  in the residual. For close pairs, fit or mark both explicitly; do not replace
  the pair with a lattice midpoint. Note genuinely unresolved overlaps.

Reviewing an entire image may be impractical; define a representative,
contiguous game crop and report its boundaries. For publication-quality claims,
compare independent annotations and quantify completeness/precision on held-out
regions. No threshold can establish that **all** atoms were extracted.

## 4. Export, then design a playable level

```sh
python3 tools/ptycho_to_game.py export output/my-paper-slice/review.csv \
  --output output/my-paper-game --px-per-unit 42
```

Export fails if any site is still `review`, any accepted site has an unsupported
element, coordinates lie outside the crop, or accepted sites collide within
0.5 px. It writes `game_atoms.json`, `game_atoms.js.txt`, and
`export_audit.json`; it never silently edits the game.

The JS snippet returns the game's `{x, y, element, intensity}` atom contract.
To add a shipped level, put that function in `index.html`, add a card to
`SAMPLES`, and choose a valid spawn index. Preserve measured coordinates in
the scientific export. If rotation, stretching, selective omission, or wider
collision pads are needed for platforming, apply those separately and label the
result as a **game adaptation**, not a measured coordinate map. Test reachability
and balance before shipping.

## Current limits and next upgrades

The current detector uses local quadratic peak centers, not the authors'
Atomap 2D Gaussian fits. Residual subtraction is deliberately conservative and
may create artifacts. A robust production workflow should add configurable
sublattice-specific Gaussian fitting, close-pair fitting, calibrated fit
uncertainty, and an interactive review UI. The review gate and provenance are
intended to keep these limits visible in the meantime.
