"""Parser smoke tests (run with the project venv where OpenCV is installed)."""
import os
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from polyhedron import parse  # noqa: E402
from polyhedron.fold import fold  # noqa: E402

GWY_SOURCE_ROOT = os.environ.get("GWY_SOURCE_ROOT", os.path.join(os.path.expanduser("~"), "GWY"))


def _draw_cube_net(cells, side=120, gap=14) -> np.ndarray:
    points = list(cells.values())
    min_x = min(x for x, _ in points)
    min_y = min(y for _, y in points)
    canvas = np.full((520, 720, 3), 255, dtype=np.uint8)
    for i, (cx, cy) in enumerate(points):
        x = 60 + (cx - min_x) * side
        y = 60 + (cy - min_y) * side
        cv2.rectangle(canvas, (x, y), (x + side - gap, y + side - gap), (0, 0, 0), 3)
        cv2.putText(canvas, chr(65 + i), (x + side // 3, y + side * 2 // 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 3, cv2.LINE_AA)
    return canvas


def _draw_plain_cube_net(cells, side=120, margin=40) -> tuple[np.ndarray, dict[str, tuple[float, float]]]:
    """Draw an asymmetric cube net and return expected y-up face centres."""
    min_x = min(x for x, _ in cells.values())
    min_y = min(y for _, y in cells.values())
    max_x = max(x for x, _ in cells.values())
    max_y = max(y for _, y in cells.values())
    canvas = np.full(
        ((max_y - min_y + 1) * side + margin * 2,
         (max_x - min_x + 1) * side + margin * 2, 3),
        255, dtype=np.uint8,
    )
    expected: dict[str, tuple[float, float]] = {}
    for fid, (cx, cy) in cells.items():
        x = margin + (cx - min_x) * side
        y = margin + (cy - min_y) * side
        cv2.rectangle(canvas, (x, y), (x + side, y + side), (0, 0, 0), 3)
        cv2.putText(canvas, "F", (x + side // 3, y + side * 2 // 3),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 4, cv2.LINE_AA)
        # Image y grows down; Net/catalog convention is y-up.
        expected[f"F{fid}"] = (x + side / 2, -(y + side / 2))
    return canvas, expected


class ParseCubeNetTests(unittest.TestCase):
    def test_parse_synthetic_cube_net_preserves_orientation(self):
        cells = {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, -1), 5: (2, 0)}
        img, expected = _draw_plain_cube_net(cells)
        ok, buf = cv2.imencode(".png", img)
        self.assertTrue(ok)
        result = parse.parse_cube_net_image(buf.tobytes())
        self.assertIsNotNone(result.net, result.warnings)
        vm = {v.id: (v.x, v.y) for v in result.net.vertices.values()}
        for face in result.net.faces.values():
            pts = [vm[vid] for vid in face.vertices]
            center = (sum(x for x, _ in pts) / 4, sum(y for _, y in pts) / 4)
            want = expected[face.id]
            self.assertLess(abs(center[0] - want[0]), 3.0, face.id)
            self.assertLess(abs(center[1] - want[1]), 3.0, face.id)

    def test_parse_synthetic_cube_net(self):
        cells = {
            0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, -1), 5: (2, 0)
        }
        img = _draw_cube_net(cells)
        ok, buf = cv2.imencode(".png", img)
        self.assertTrue(ok)
        result = parse.parse_cube_net_image(buf.tobytes())
        self.assertIsNotNone(result.net, result.warnings)
        if result.net:
            self.assertEqual(len(result.net.faces), 6)
            asm = fold(result.net)
            self.assertEqual(len(asm.space_vertex_ids), 8)
        self.assertGreaterEqual(len(result.crops), 6)
        self.assertTrue(all(c.png_base64 for c in result.crops))
        # Every printed face has a different letter, so every crop and the
        # decoration copied from it must be distinct.
        self.assertEqual(len({c.png_base64 for c in result.crops}), 6)
        self.assertEqual(
            len({f.decoration.payload for f in result.net.faces.values()}), 6
        )
        crop_by_face = {c.face_id: c for c in result.crops}
        for face in result.net.faces.values():
            self.assertEqual(face.decoration.payload, crop_by_face[face.id].png_base64)

    def test_parse_question_panels(self):
        cells = {
            0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, -1), 5: (2, 0)
        }
        canvas = np.full((760, 1100, 3), 255, dtype=np.uint8)
        left = _draw_cube_net(cells)
        canvas[110:110 + left.shape[0], 40:40 + left.shape[1]] = left
        for i, (ox, oy) in enumerate([(680, 110), (950, 110), (680, 360), (950, 360)]):
            cv2.rectangle(canvas, (ox, oy), (ox + 110, oy + 110), (0, 0, 0), 3)
            cv2.putText(canvas, chr(65 + i), (ox - 22, oy + 72),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2, cv2.LINE_AA)
        ok, buf = cv2.imencode(".png", canvas)
        self.assertTrue(ok)
        result = parse.parse_question_image(buf.tobytes())
        self.assertGreaterEqual(len(result.panels), 5)

    def test_parse_tetra_net(self):
        from polyhedron.catalog import tetra_nets
        net = tetra_nets()[0]
        canvas = np.full((500, 700, 3), 255, dtype=np.uint8)
        scale = 130
        for face in net.faces.values():
            pts = [[net.vertices[v].x * scale + 40, net.vertices[v].y * scale + 80] for v in face.vertices]
            cv2.polylines(canvas, [np.array(pts, np.int32)], True, (0, 0, 0), 3)
        ok, buf = cv2.imencode(".png", canvas)
        self.assertTrue(ok)
        result = parse.parse_tetra_net_image(buf.tobytes())
        self.assertIsNotNone(result.net, result.warnings)
        if result.net:
            asm = fold(result.net)
            self.assertEqual(len(asm.space_vertex_ids), 4)
            self.assertEqual(len(asm.space_edge_net_edges), 6)
            crop_by_face = {c.face_id: c for c in result.crops}
            for face in result.net.faces.values():
                self.assertEqual(face.decoration.payload, crop_by_face[face.id].png_base64)

    def test_parse_tetra_net_preserves_orientation(self):
        from polyhedron.catalog import tetra_nets
        net = tetra_nets()[0]
        nvm = {v.id: v for v in net.vertices.values()}
        scale = 110
        margin = 40
        all_pts = []
        for face in net.faces.values():
            for vid in face.vertices:
                v = nvm[vid]
                all_pts.append((v.x * scale, v.y * scale))
        min_x = min(p[0] for p in all_pts)
        max_y = max(p[1] for p in all_pts)
        canvas = np.full(
            (int(max(p[1] for p in all_pts) - min(p[1] for p in all_pts)) + margin * 2,
             int(max(p[0] for p in all_pts) - min(p[0] for p in all_pts)) + margin * 2, 3),
            255, dtype=np.uint8,
        )
        expected = []
        for face in net.faces.values():
            pts = []
            for vid in face.vertices:
                v = nvm[vid]
                ix = margin + int(v.x * scale - min_x)
                iy = margin + int(max_y - v.y * scale)
                pts.append([ix, iy])
            cv2.polylines(canvas, [np.array(pts, np.int32)], True, (0, 0, 0), 3)
            expected.append((sum(p[0] for p in pts) / 3, -(sum(p[1] for p in pts) / 3)))
        ok, buf = cv2.imencode(".png", canvas)
        self.assertTrue(ok)
        result = parse.parse_tetra_net_image(buf.tobytes())
        self.assertIsNotNone(result.net, result.warnings)
        vm = {v.id: (v.x, v.y) for v in result.net.vertices.values()}
        got = []
        for face in result.net.faces.values():
            pts = [vm[vid] for vid in face.vertices]
            got.append((sum(p[0] for p in pts) / 3, sum(p[1] for p in pts) / 3))
        for gx, gy in got:
            self.assertTrue(
                any(abs(gx - ex) < 3.0 and abs(gy - ey) < 3.0 for ex, ey in expected),
                (gx, gy, expected),
            )


    def test_imported_net_folds_print_outside(self):
        from polyhedron.fold import fold
        cells = {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, -1), 5: (2, 0)}
        img, _ = _draw_plain_cube_net(cells)
        ok, buf = cv2.imencode(".png", img)
        self.assertTrue(ok)
        result = parse.parse_cube_net_image(buf.tobytes())
        self.assertIsNotNone(result.net, result.warnings)
        asm = fold(result.net)
        self.assertEqual(len(asm.space_vertex_ids), 8)
        self.assertIs(asm.net, result.net)
        # Print-outside convention: the box forms on the -z side of the net
        # plane, so the printed side (the side the planar view shows) ends up
        # on the outside of the solid.
        zs = [p[2] for p in asm.vertex_positions.values()]
        self.assertLessEqual(max(zs), 1e-6)
        self.assertLess(min(zs), -1.0)

    def test_auto_full_question_guidance(self):
        path = os.path.join(GWY_SOURCE_ROOT, "GWY-Study-Vault/01-教材/行测/图形推理/images/p63-visual-01.png")
        if not os.path.exists(path):
            self.skipTest("real p63 panel missing")
        result = parse.parse_net_image(path, "auto")
        self.assertIsNone(result.net)
        self.assertTrue(any("题目模式" in w for w in result.warnings))

    def test_auto_finds_tetra_in_question_panel(self):
        path = os.path.join(GWY_SOURCE_ROOT, "GWY-Study-Vault/01-教材/行测/图形推理/images/p62-visual-03.png")
        if not os.path.exists(path):
            self.skipTest("real p62 panel missing")
        result = parse.parse_net_image(path, "auto")
        self.assertIsNotNone(result.net)
        self.assertEqual(len(result.net.faces), 4)


if __name__ == "__main__":
    unittest.main()
