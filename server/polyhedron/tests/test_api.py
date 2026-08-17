"""API integration tests; run with the venv that has FastAPI/OpenCV/httpx2."""
import io
import os
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "api"))

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

GWY_SOURCE_ROOT = os.environ.get("GWY_SOURCE_ROOT", os.path.join(os.path.expanduser("~"), "GWY"))


def _cube_png() -> bytes:
    canvas = np.full((520, 520, 3), 255, dtype=np.uint8)
    cells = {0: (0, 0), 1: (1, 0), 2: (2, 0), 3: (3, 0), 4: (1, 1), 5: (1, -1)}
    pts = list(cells.values())
    min_x = min(x for x, _ in pts)
    min_y = min(y for _, y in pts)
    side = 90
    for i, (cx, cy) in enumerate(pts):
        x = 40 + (cx - min_x) * side
        y = 150 + (cy - min_y) * side
        cv2.rectangle(canvas, (x, y), (x + side - 10, y + side - 10), (0, 0, 0), 3)
        cv2.putText(canvas, chr(65 + i), (x + 30, y + 60), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)
    ok, buf = cv2.imencode(".png", canvas)
    assert ok
    return buf.tobytes()


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(main.app)

    def test_catalog(self):
        r = self.client.get("/api/polyhedron/catalog")
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertEqual(len(data["cube_nets"]), 11)
        self.assertEqual(len(data["tetra_nets"]), 2)

    def test_fold_query_and_check(self):
        sample = self.client.get("/api/polyhedron/samples").json()["data"][0]
        net = sample["stem"][0]["net"]
        r = self.client.post("/api/polyhedron/fold", json={"model": net, "frames": 8})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()["data"]["fold_keyframes"]), 8)
        face = net["faces"][0]["id"]
        r = self.client.post("/api/polyhedron/query", json={"model": net, "element_type": "face", "element_id": face})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["data"]["element_id"], face)
        r = self.client.post("/api/polyhedron/check", json={"document": sample})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["data"]["answer_options"], ["A"])

    def test_import_cube(self):
        files = {"file": ("net.png", _cube_png(), "image/png")}
        r = self.client.post("/api/polyhedron/import", files=files, data={"mode": "cube", "save": "false"})
        self.assertEqual(r.status_code, 200)
        data = r.json()["data"]
        self.assertIsNotNone(data["net"], data.get("warnings"))
        self.assertEqual(len(data["net"]["faces"]), 6)

    def test_gui_and_ai_share_verdict(self):
        sample = self.client.get("/api/polyhedron/samples").json()["data"][0]
        http = self.client.post("/api/polyhedron/check", json={"document": sample}).json()["data"]
        from polyhedron import service
        import json
        direct = json.loads(json.dumps(service.check_document(sample)))
        self.assertEqual(http, direct)

    def test_import_question_draft_from_real_panel(self):
        path = os.path.join(GWY_SOURCE_ROOT, "paddleocr-env/output/pvl_行测60/cropped/panels/p60-q02-panel-1.png")
        if not os.path.exists(path):
            self.skipTest("real crop panel missing")
        with open(path, "rb") as fh:
            payload = fh.read()
        r = self.client.post(
            "/api/polyhedron/import-question",
            files={"file": ("panel.png", payload, "image/png")},
            data={"title": "real-draft", "save": "false"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()["data"]
        self.assertTrue(data["correction_required"])
        self.assertEqual(len(data["document"]["options"]), 4)
        stem = data["document"]["stem"][0]
        self.assertTrue(stem.get("net") or stem.get("panel"))
        self.assertTrue(
            any(o["figure"].get("net") or o["figure"].get("panel") for o in data["document"]["options"])
        )

    def test_validate_model(self):
        sample = self.client.get("/api/polyhedron/samples").json()["data"][0]
        net = sample["stem"][0]["net"]
        r = self.client.post("/api/polyhedron/validate", json={"model": net})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["data"]["valid"])

    def test_import_question_real_panel_uses_textures(self):
        path = os.path.join(GWY_SOURCE_ROOT, "GWY-Study-Vault/01-教材/行测/图形推理/images/p60-visual-02.png")
        if not os.path.exists(path):
            self.skipTest("real question panel missing")
        with open(path, "rb") as fh:
            payload = fh.read()
        r = self.client.post(
            "/api/polyhedron/import-question",
            files={"file": ("p60.png", payload, "image/png")},
            data={"title": "real-p60", "save": "false"},
        )
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()["data"]
        stem = data["document"]["stem"][0]
        self.assertIn("net", stem)
        self.assertTrue(all(
            f["decoration"]["payload"].startswith("data:image/png;base64,")
            for f in stem["net"]["faces"]
        ))
        self.assertEqual(
            len({f["decoration"]["payload"] for f in stem["net"]["faces"]}), 6
        )
        self.assertTrue(any(o["figure"].get("panel") for o in data["document"]["options"]))

    def test_document_roundtrip(self):
        sample = self.client.get("/api/polyhedron/samples").json()["data"][0]
        net = sample["stem"][0]["net"]
        r = self.client.post("/api/polyhedron/documents", json={"model": net, "name": "api-test", "kind": "net"})
        self.assertEqual(r.status_code, 200)
        doc_id = r.json()["data"]["id"]
        r = self.client.get(f"/api/polyhedron/documents/{doc_id}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["data"]["model"]["name"], net["name"])


if __name__ == "__main__":
    unittest.main()
