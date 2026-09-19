import io
import sys
import unittest
from pathlib import Path

import numpy as np
import tifffile

sys.path.insert(0, str(Path(__file__).parents[1] / "tools"))
import atom_studio as studio


class AtomStudioTest(unittest.TestCase):
    def test_stack_selection_crop_and_inversion(self):
        stack = np.zeros((2, 30, 40), dtype=np.float32)
        stack[1, 10, 12] = 10
        blob = io.BytesIO()
        tifffile.imwrite(blob, stack)
        raw = studio.decode_image(blob.getvalue(), "sample.tiff")
        selected, box = studio.normalize_plane(raw, slice_index=1, crop="5,5,25,25")
        self.assertEqual(box, (5, 5, 25, 25))
        self.assertEqual(selected.shape, (20, 20))
        self.assertGreater(selected[5, 7], selected[0, 0])
        inverted, _ = studio.normalize_plane(raw, slice_index=1, crop="5,5,25,25", invert=True)
        self.assertLess(inverted[5, 7], inverted[0, 0])

    def test_methods_include_optional_atomap_and_manual(self):
        methods = {m["id"]: m for m in studio.method_availability()}
        self.assertTrue(methods["manual"]["available"])
        self.assertTrue(methods["two_pass"]["available"])
        self.assertIn("atomap", methods)

    def test_publish_gate_preserves_coordinates(self):
        points = []
        for i in range(10):
            points.append({"id": f"p{i}", "x": 10 + i * 10, "y": 15,
                           "status": "accept", "element": "O", "response": 0.3 + i * .01})
        payload = {"name": "Test sample", "points": points, "px_per_unit": 10}
        level = studio.validate_level(payload, (100, 120), set())
        self.assertEqual(level["id"], "import-test-sample")
        self.assertEqual(level["spawn"], 0)
        self.assertEqual(level["atoms"][1]["x"] - level["atoms"][0]["x"], 1)
        self.assertEqual(level["review"]["accepted"], 10)
        points[0]["status"] = "review"
        with self.assertRaisesRegex(ValueError, "accept/reject"):
            studio.validate_level(payload, (100, 120), set())


if __name__ == "__main__":
    unittest.main()
