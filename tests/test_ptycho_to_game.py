import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import ptycho_to_game as workflow


class PtychoToGameTest(unittest.TestCase):
    def test_bright_and_faint_columns_are_candidates(self):
        yy, xx = np.indices((128, 128))
        image = np.full((128, 128), 0.05)
        faint = []
        for y in (20, 50, 80, 110):
            for x in (20, 50, 80, 110):
                image += 0.85 * np.exp(-((xx-x)**2 + (yy-y)**2) / (2*1.7**2))
        for y in (35, 65, 95):
            for x in (35, 65, 95):
                faint.append((x, y))
                image += 0.19 * np.exp(-((xx-x)**2 + (yy-y)**2) / (2*1.7**2))
        image += np.random.default_rng(3).normal(0, 0.005, image.shape)
        rows, _ = workflow.find_candidates(image, 30, 3.2, 2.0)
        coords = np.array([(float(r["x_px"]), float(r["y_px"])) for r in rows])
        for x, y in faint:
            self.assertLess(np.min(np.linalg.norm(coords - [x, y], axis=1)), 0.6)
        self.assertTrue(all(r["status"] == "review" for r in rows))

    def test_export_requires_review_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "provenance.json").write_text(json.dumps({
                "crop_xyxy_source_px": [0, 0, 100, 100], "estimated_spacing_px": 20
            }))
            review = folder / "review.csv"
            row = {"id": "c00000", "x_px": "20", "y_px": "30", "pass": "bright",
                   "response": "0.8", "status": "review", "element": "", "note": ""}

            def write():
                with review.open("w", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=workflow.FIELDS)
                    writer.writeheader()
                    writer.writerow(row)

            args = SimpleNamespace(review=review, output=folder / "export", px_per_unit=None)
            write()
            with self.assertRaisesRegex(ValueError, "accept/reject"):
                workflow.export(args)
            row["status"] = "accept"
            write()
            with self.assertRaisesRegex(ValueError, "element"):
                workflow.export(args)
            row["element"] = "Nb"
            write()
            workflow.export(args)
            atoms = json.loads((args.output / "game_atoms.json").read_text())
            self.assertEqual(atoms[0]["element"], "Nb")
            self.assertEqual((atoms[0]["x"], atoms[0]["y"]), (1.0, 1.5))


if __name__ == "__main__":
    unittest.main()
