"""Polyhedron topology model.

The model is intentionally generic: a net is a planar embedding of faces,
edges and vertices with stable string IDs.  The folded state is computed by
``fold.py`` and never stored as a second truth.  Only cubes and tetrahedra are
catalogued in ``catalog.py``; this module itself does not know about either.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Optional
import json


def _round(v: float, digits: int = 6) -> float:
    return round(float(v), digits)


@dataclass
class Decoration:
    """A directional face pattern.

    ``kind`` selects the rendering family; ``payload`` is the source (SVG text,
    raster asset path or plain label).  ``anchor`` ties the pattern to face
    topology so that its orientation survives folding:

    * ``{"kind": "vertex", "vertex": "V..."}``  pattern points at a vertex
    * ``{"kind": "edge", "edge": "E..."}``      pattern aligns with an edge
    * ``{"kind": "none"}``                      no directional information
    """

    kind: str = "text"
    payload: str = ""
    label: str = ""
    anchor: dict[str, str] = field(default_factory=lambda: {"kind": "none"})
    rotation_deg: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "payload": self.payload,
            "label": self.label,
            "anchor": dict(self.anchor),
            "rotation_deg": self.rotation_deg,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Decoration":
        return cls(
            kind=str(d.get("kind", "text")),
            payload=str(d.get("payload", "")),
            label=str(d.get("label", "")),
            anchor=dict(d.get("anchor") or {"kind": "none"}),
            rotation_deg=float(d.get("rotation_deg", 0.0)),
        )

    def signature(self) -> tuple[str, str, str]:
        return (self.kind, self.payload, self.label)


@dataclass
class Face:
    id: str
    vertices: list[str]
    decoration: Optional[Decoration] = None
    meta: dict[str, Any] = field(default_factory=dict)

    def edge_ids(self, net: "Net") -> list[str]:
        out: list[str] = []
        vs = self.vertices
        for i, _ in enumerate(vs):
            out.append(net.edge_id_for(vs[i], vs[(i + 1) % len(vs)]))
        return out

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "vertices": list(self.vertices),
            "decoration": self.decoration.to_dict() if self.decoration else None,
            "meta": dict(self.meta),
        }


@dataclass
class NetVertex:
    id: str
    x: float
    y: float

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "x": self.x, "y": self.y}


@dataclass
class NetEdge:
    id: str
    a: str
    b: str
    face_ids: list[str] = field(default_factory=list)

    def other(self, v: str) -> str:
        return self.b if v == self.a else self.a

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "a": self.a,
            "b": self.b,
            "face_ids": list(self.face_ids),
        }


class Net:
    """A structured planar net.

    ``build()`` is the single constructor path: it derives vertex IDs from
    coordinates, derives edges from face vertex rings and records shared
    (two-face) edges.
    """

    def __init__(
        self,
        vertices: dict[str, NetVertex],
        faces: dict[str, Face],
        edges: dict[str, NetEdge],
        name: str = "",
    ) -> None:
        self.vertices = vertices
        self.faces = faces
        self.edges = edges
        self.name = name

    @staticmethod
    def _vid(x: float, y: float) -> str:
        return f"V{_round(x)}:{_round(y)}"

    @staticmethod
    def _eid(a: str, b: str) -> str:
        return f"E{min(a, b)}|{max(a, b)}"

    @classmethod
    def build(
        cls,
        faces: Iterable[dict[str, Any]],
        name: str = "",
        default_meta: Optional[dict[str, Any]] = None,
    ) -> "Net":
        vertices: dict[str, NetVertex] = {}
        face_map: dict[str, Face] = {}
        for raw in faces:
            fid = str(raw["id"])
            ring: list[str] = []
            for i, point in enumerate(raw["vertices"]):
                x, y = (float(point[0]), float(point[1]))
                vid = cls._vid(x, y)
                if vid not in vertices:
                    vertices[vid] = NetVertex(vid, _round(x), _round(y))
                # Keep shared vertices in each face's ring; the coordinate
                # based id guarantees identity.
                ring.append(vid)
            deco = raw.get("decoration")
            face_map[fid] = Face(
                id=fid,
                vertices=ring,
                decoration=Decoration.from_dict(deco) if deco else None,
                meta=dict(raw.get("meta") or default_meta or {}),
            )

        edges: dict[str, NetEdge] = {}
        for face in face_map.values():
            ring = face.vertices
            for i in range(len(ring)):
                a, b = ring[i], ring[(i + 1) % len(ring)]
                eid = cls._eid(a, b)
                edge = edges.get(eid)
                if edge is None:
                    edge = NetEdge(eid, min(a, b), max(a, b))
                    edges[eid] = edge
                if face.id not in edge.face_ids:
                    edge.face_ids.append(face.id)

        # Stable face order follows first-seen order, which catalog authors
        # control and import documents preserve.
        return cls(vertices, face_map, edges, name)

    def edge_id_for(self, a: str, b: str) -> str:
        return self._eid(a, b)

    def shared_edges(self) -> list[NetEdge]:
        return [e for e in self.edges.values() if len(e.face_ids) == 2]

    def boundary_edges(self) -> list[NetEdge]:
        return [e for e in self.edges.values() if len(e.face_ids) == 1]

    def adjacent_face_ids(self, face_id: str) -> list[str]:
        out: list[str] = []
        for e in self.edges.values():
            if face_id in e.face_ids:
                out.extend(f for f in e.face_ids if f != face_id)
        return out

    def interior_point(self, face_id: str, exclude_edge: Optional[tuple[str, str]] = None) -> tuple[float, float]:
        face = self.faces[face_id]
        for v in face.vertices:
            if exclude_edge is None or v not in exclude_edge:
                return (self.vertices[v].x, self.vertices[v].y)
        v = face.vertices[0]
        return (self.vertices[v].x, self.vertices[v].y)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "name": self.name,
            "vertices": [v.to_dict() for v in self.vertices.values()],
            "faces": [f.to_dict() for f in self.faces.values()],
            "edges": [e.to_dict() for e in self.edges.values()],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Net":
        coord: dict[str, tuple[float, float]] = {}
        for v in d.get("vertices", []):
            coord[str(v["id"])] = (float(v["x"]), float(v["y"]))
        faces: list[dict[str, Any]] = []
        for f in d.get("faces", []):
            ring: list[list[float]] = []
            for vid in f["vertices"]:
                x, y = coord[str(vid)]
                ring.append([x, y])
            faces.append(
                {
                    "id": f["id"],
                    "vertices": ring,
                    "decoration": f.get("decoration"),
                    "meta": f.get("meta"),
                }
            )
        return cls.build(faces, name=d.get("name", ""))

    @classmethod
    def from_json(cls, text: str) -> "Net":
        return cls.from_dict(json.loads(text))
