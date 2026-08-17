"""Fixed-sample tests for the polyhedron geometry core."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from polyhedron import catalog, fold, relations, service, verify  # noqa: E402
from polyhedron.model import Net  # noqa: E402


class CatalogTests(unittest.TestCase):
    def test_cube_net_count_and_fold(self):
        nets = catalog.cube_nets()
        self.assertEqual(len(nets), 11)
        for net in nets:
            asm = fold.fold(net)
            self.assertEqual(len(asm.space_vertex_ids), 8)
            self.assertEqual(len(asm.space_edge_net_edges), 12)
            for sv in asm.space_vertex_ids:
                incident = {
                    f.id
                    for f in net.faces.values()
                    if any(v in f.vertices for v in asm.space_vertex_net_vertices[sv])
                }
                self.assertEqual(len(incident), 3, (net.name, sv))
            self.assertEqual(
                sum(len(v) for v in asm.opposite_faces.values()), 6, net.name
            )
            for face, opp in asm.opposite_faces.items():
                self.assertEqual(len(opp), 1, (net.name, face))
                self.assertIn(face, asm.opposite_faces[opp[0]])

    def test_tetra_net_count_and_fold(self):
        nets = catalog.tetra_nets()
        self.assertEqual(len(nets), 2)
        for net in nets:
            asm = fold.fold(net)
            self.assertEqual(len(asm.space_vertex_ids), 4)
            self.assertEqual(len(asm.space_edge_net_edges), 6)
            for sv in asm.space_vertex_ids:
                incident = {
                    f.id
                    for f in net.faces.values()
                    if any(v in f.vertices for v in asm.space_vertex_net_vertices[sv])
                }
                self.assertEqual(len(incident), 3, (net.name, sv))
            for opp in asm.opposite_faces.values():
                self.assertEqual(opp, [], net.name)

    def test_sample_cube_is_legal(self):
        net = catalog.sample_cube_net()
        asm = fold.fold(net)
        self.assertEqual(len(asm.space_vertex_ids), 8)
        self.assertEqual(len(asm.space_edge_net_edges), 12)
        self.assertEqual(
            sum(len(v) for v in asm.opposite_faces.values()), 6
        )
        # Print-outside convention: the box forms on the -z side of the net
        # plane, same as for imported nets (see test_parse).
        zs = [p[2] for p in asm.vertex_positions.values()]
        self.assertLessEqual(max(zs), 1e-6)
        self.assertLess(min(zs), -0.5)

    def test_serialization_roundtrip(self):
        net = catalog.sample_cube_net()
        clone = Net.from_json(net.to_json())
        self.assertEqual(set(clone.faces), set(net.faces))
        self.assertEqual(set(clone.vertices), set(net.vertices))
        self.assertEqual(len(clone.shared_edges()), len(net.shared_edges()))


class RelationTests(unittest.TestCase):
    def setUp(self):
        self.net = catalog.sample_cube_net()
        self.asm = fold.fold(self.net)

    def test_face_query_opposite(self):
        face_id = next(iter(self.net.faces))
        result = relations.face_relation(self.asm, face_id)
        self.assertEqual(result["element_id"], face_id)
        self.assertEqual(len(result["opposite_faces"]), 1)
        self.assertIn("adjacent", result)
        self.assertEqual(len(result["adjacent"]), len(result["adjacent_faces"]))
        for item in result["adjacent"]:
            self.assertIn(item["side"], {"bottom", "right", "top", "left"})
            self.assertIn(item["neighbor_side"], {"bottom", "right", "top", "left"})

    def test_vertex_query(self):
        vid = next(iter(self.net.vertices))
        result = relations.vertex_relation(self.asm, vid)
        self.assertIn(result["space_vertex_id"], self.asm.space_vertex_ids)
        self.assertIn(vid, result["merged_net_vertices"])
        self.assertGreaterEqual(len(result["incident_faces"]), 1)

    def test_edge_query(self):
        edge_id = next(iter(self.net.edges))
        result = relations.edge_relation(self.asm, edge_id)
        self.assertIn(result["space_edge_id"], self.asm.space_edge_net_edges)
        self.assertIn(edge_id, result["merged_net_edges"])

    def test_keyframes(self):
        frames = fold.fold_keyframes(self.net, 8)
        self.assertEqual(len(frames), 8)
        self.assertEqual(frames[0].t, 0.0)
        self.assertEqual(frames[-1].t, 1.0)
        root_face = next(iter(self.net.faces))
        moving_face = next(f for f in self.net.faces if f != root_face)
        first = frames[0].face_vertices_3d[moving_face]
        last = frames[-1].face_vertices_3d[moving_face]
        self.assertNotEqual([tuple(round(v, 4) for v in p) for p in first],
                            [tuple(round(v, 4) for v in p) for p in last])


class VerifyTests(unittest.TestCase):
    def test_sample_find_correct(self):
        doc = service.sample_questions()[0]
        result = verify.check_question(doc)
        self.assertEqual(result["ask"], "find_correct")
        self.assertEqual([r["label"] for r in result["results"] if r["is_answer"]], ["A"])
        self.assertTrue(result["results"][0]["matches_stem"])
        self.assertFalse(result["results"][1]["matches_stem"])

    def test_sample_find_incorrect(self):
        doc = service.sample_questions()[1]
        result = verify.check_question(doc)
        self.assertEqual([r["label"] for r in result["results"] if r["is_answer"]], ["A"])
        self.assertTrue(result["results"][0]["conflicts"])

    def test_tetra_sample(self):
        doc = service.sample_questions()[2]
        result = verify.check_question(doc)
        self.assertEqual([r["label"] for r in result["results"] if r["is_answer"]], ["A"])


class ServiceTests(unittest.TestCase):
    def test_catalog_payload(self):
        data = service.catalog_data()
        self.assertEqual(len(data["cube_nets"]), 11)
        self.assertEqual(len(data["tetra_nets"]), 2)
        self.assertIn("sample_cube", data)

    def test_fold_model_payload(self):
        data = service.fold_model(catalog.sample_cube_net(), frames=10)
        self.assertEqual(data["solid_kind"], "cube")
        self.assertEqual(len(data["fold_keyframes"]), 10)
        self.assertIn("relation_summary", data)

    def test_check_error_shape(self):
        self.assertFalse(service.check_document({})["ok"])


if __name__ == "__main__":
    unittest.main()
