"""Real exam-crop regression: three printed cube-net crops must fold validly.

Paths point at the existing OCR crop evidence tree; the test skips when that
tree is absent so the geometry core remains runnable without raw materials.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from polyhedron import parse  # noqa: E402
from polyhedron.fold import fold  # noqa: E402

GWY_SOURCE_ROOT = os.environ.get("GWY_SOURCE_ROOT", os.path.join(os.path.expanduser("~"), "GWY"))

REAL_CROPS = [
    os.path.join(GWY_SOURCE_ROOT, "paddleocr-env/output/pvl_行测60/cropped/q例3_stem_1_None.jpg"),
    os.path.join(GWY_SOURCE_ROOT, "paddleocr-env/output/pvl_行测56/cropped/q17_opt_D.jpg"),
    os.path.join(GWY_SOURCE_ROOT, "paddleocr-env/output/pvl_行测75/cropped/q35_stem_1_None.jpg"),
]


@unittest.skipUnless(all(os.path.exists(p) for p in REAL_CROPS), "real crop tree missing")
class RealCropTests(unittest.TestCase):
    def test_real_cube_nets_fold_validly(self):
        for path in REAL_CROPS:
            with self.subTest(path=path):
                result = parse.parse_cube_net_image(path)
                self.assertIsNotNone(result.net, result.warnings)
                assembly = fold(result.net)
                self.assertEqual(len(assembly.space_vertex_ids), 8, path)
                self.assertEqual(len(assembly.space_edge_net_edges), 12, path)
                self.assertEqual(
                    sum(len(v) for v in assembly.opposite_faces.values()), 6, path
                )


if __name__ == "__main__":
    unittest.main()
