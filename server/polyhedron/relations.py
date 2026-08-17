"""Spatial relation queries used by GUI, API and AI.

Every query takes a folded assembly and an element id from the original net,
so both views can use the same identity.
"""
from __future__ import annotations

from typing import Any, Optional

from .fold import FoldedAssembly


_SQUARE_SIDES = ["bottom", "right", "top", "left"]


def _face_side(net: Any, face_id: str, edge_id: str) -> str:
    face = net.faces[face_id]
    ring = face.edge_ids(net)
    if edge_id not in ring:
        return "side"
    idx = ring.index(edge_id)
    if len(ring) == 4:
        return _SQUARE_SIDES[idx]
    return f"side{idx}"


def face_relation(assembly: FoldedAssembly, face_id: str) -> dict[str, Any]:
    face = assembly.net.faces[face_id]
    adjacent: list[dict[str, str]] = []
    for edge_id in face.edge_ids(assembly.net):
        edge = assembly.net.edges[edge_id]
        for other in edge.face_ids:
            if other == face_id:
                continue
            adjacent.append(
                {
                    "face_id": other,
                    "edge_id": edge_id,
                    "side": _face_side(assembly.net, face_id, edge_id),
                    "neighbor_side": _face_side(assembly.net, other, edge_id),
                }
            )
    return {
        "element_type": "face",
        "element_id": face_id,
        "label": face.decoration.label if face.decoration else "",
        "opposite_faces": list(assembly.opposite_faces.get(face_id, [])),
        "adjacent_faces": assembly.net.adjacent_face_ids(face_id),
        "adjacent": adjacent,
        "vertex_ids": list(face.vertices),
        "edge_ids": face.edge_ids(assembly.net),
        "local_sides": {
            edge_id: _face_side(assembly.net, face_id, edge_id)
            for edge_id in face.edge_ids(assembly.net)
        },
        "decoration": face.decoration.to_dict() if face.decoration else None,
    }


def vertex_relation(assembly: FoldedAssembly, net_vertex_id: str) -> dict[str, Any]:
    space_id = assembly.space_vertices[net_vertex_id]
    net_vertices = assembly.space_vertex_net_vertices[space_id]
    incident_faces: list[str] = []
    for vid in net_vertices:
        for face in assembly.net.faces.values():
            if vid in face.vertices and face.id not in incident_faces:
                incident_faces.append(face.id)
    incident_edges: list[str] = []
    for eid, edge in assembly.net.edges.items():
        if net_vertex_id in (edge.a, edge.b) and eid not in incident_edges:
            incident_edges.append(eid)
    return {
        "element_type": "vertex",
        "element_id": net_vertex_id,
        "space_vertex_id": space_id,
        "merged_net_vertices": net_vertices,
        "incident_faces": sorted(incident_faces),
        "incident_edges": sorted(incident_edges),
        "position": list(assembly.vertex_positions[net_vertex_id]),
    }


def edge_relation(assembly: FoldedAssembly, net_edge_id: str) -> dict[str, Any]:
    edge = assembly.net.edges[net_edge_id]
    space_id = assembly.space_edges[net_edge_id]
    merged = assembly.space_edge_net_edges[space_id]
    adjacent_faces: list[str] = []
    for eid in merged:
        for f in assembly.net.edges[eid].face_ids:
            if f not in adjacent_faces:
                adjacent_faces.append(f)
    return {
        "element_type": "edge",
        "element_id": net_edge_id,
        "space_edge_id": space_id,
        "merged_net_edges": merged,
        "adjacent_faces": sorted(adjacent_faces),
        "vertices": [edge.a, edge.b],
        "space_vertices": [assembly.space_vertices[edge.a], assembly.space_vertices[edge.b]],
    }


def query(
    assembly: FoldedAssembly,
    element_type: str,
    element_id: str,
) -> Optional[dict[str, Any]]:
    if element_type == "face":
        if element_id not in assembly.net.faces:
            return None
        return face_relation(assembly, element_id)
    if element_type == "vertex":
        if element_id not in assembly.net.vertices:
            return None
        return vertex_relation(assembly, element_id)
    if element_type == "edge":
        if element_id not in assembly.net.edges:
            return None
        return edge_relation(assembly, element_id)
    return None


def relation_summary(assembly: FoldedAssembly) -> dict[str, Any]:
    """Full explicit relation tables for AI consumers."""
    return {
        "opposite_faces": {k: list(v) for k, v in assembly.opposite_faces.items()},
        "space_vertices": {
            k: {
                "net_vertices": list(v),
                "incident_faces": sorted(
                    {
                        f.id
                        for f in assembly.net.faces.values()
                        if any(x in f.vertices for x in v)
                    }
                ),
            }
            for k, v in assembly.space_vertex_net_vertices.items()
        },
        "space_edges": {
            k: {
                "net_edges": list(v),
                "adjacent_faces": sorted(
                    {
                        f
                        for e in v
                        for f in assembly.net.edges[e].face_ids
                    }
                ),
            }
            for k, v in assembly.space_edge_net_edges.items()
        },
    }
