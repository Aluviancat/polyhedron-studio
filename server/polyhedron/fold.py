"""Fold and unfold a planar net into a polyhedron.

The algorithm is generic over the net graph:

1. choose a root face in the z=0 plane;
2. walk a spanning tree over shared edges;
3. for a child face, rotate the parent-mapped child coordinates around the
   shared 3D edge.  The rotation sign is derived from the 2D side of the
   child relative to the edge, and all children fold toward -z: the side the
   planar view shows (+z) is the printed side, so folding away from it puts
   the print on the outside of the solid (the physical paper fold);
4. keyframes reuse the same propagation with a depth-cascaded progress value.

The dihedral angle is selected from the face count/shape catalogue:
squares -> cube (90 deg), equilateral triangles -> tetrahedron
(acos(1/3)).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional
import math

from .model import Net, NetEdge


def _vec(x: Any, y: Any = None, z: Any = None) -> tuple[float, float, float]:
    if y is None:
        assert len(x) == 3
        return (float(x[0]), float(x[1]), float(x[2]))
    return (float(x), float(y), float(z))


def _add(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mul(a: tuple[float, float, float], s: float) -> tuple[float, float, float]:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(a: tuple[float, float, float]) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a: tuple[float, float, float]) -> tuple[float, float, float]:
    n = _norm(a)
    if n < 1e-12:
        raise ValueError("zero-length vector")
    return _mul(a, 1.0 / n)


def _mat_vec(m: tuple[tuple[float, float, float], ...], v: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def _mat_mul(a: Any, b: Any) -> tuple[tuple[float, float, float], ...]:
    cols = list(zip(*b))
    return tuple(
        tuple(sum(a[i][k] * cols[j][k] for k in range(3)) for j in range(3))
        for i in range(3)
    )


def _axis_rotation(axis: tuple[float, float, float], angle: float) -> tuple[tuple[float, float, float], ...]:
    x, y, z = axis
    c = math.cos(angle)
    s = math.sin(angle)
    t = 1.0 - c
    return (
        (t * x * x + c, t * x * y - s * z, t * x * z + s * y),
        (t * x * y + s * z, t * y * y + c, t * y * z - s * x),
        (t * x * z - s * y, t * y * z + s * x, t * z * z + c),
    )


def _cross2(ax: float, ay: float, bx: float, by: float) -> float:
    return ax * by - ay * bx


def _sign(v: float) -> int:
    return 1 if v > 1e-9 else (-1 if v < -1e-9 else 0)


def _face_normal(points: list[tuple[float, float, float]]) -> tuple[float, float, float]:
    for i in range(len(points)):
        a = _sub(points[(i + 1) % len(points)], points[i])
        b = _sub(points[(i + 2) % len(points)], points[i])
        n = _cross(a, b)
        if _norm(n) > 1e-9:
            return _unit(n)
    return (0.0, 0.0, 1.0)


def _face_center_2d(net: Net, face_id: str) -> tuple[float, float]:
    face = net.faces[face_id]
    xs = [net.vertices[v].x for v in face.vertices]
    ys = [net.vertices[v].y for v in face.vertices]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _face_area_2d(net: Net, face_id: str) -> float:
    pts = [(net.vertices[v].x, net.vertices[v].y) for v in net.faces[face_id].vertices]
    area = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        area += x1 * y2 - x2 * y1
    return abs(area) / 2.0


def _is_regular_face(net: Net, face_id: str, sides: int) -> bool:
    face = net.faces[face_id]
    if len(face.vertices) != sides:
        return False
    pts = [(net.vertices[v].x, net.vertices[v].y) for v in face.vertices]
    lengths = []
    for i in range(sides):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % sides]
        lengths.append(math.hypot(x2 - x1, y2 - y1))
    return max(lengths) - min(lengths) < max(lengths) * 1e-3 and min(lengths) > 1e-6


def infer_dihedral(net: Net) -> float:
    """Return the convex dihedral fold angle for the catalogued solids."""
    if len(net.faces) == 6 and all(_is_regular_face(net, f, 4) for f in net.faces):
        return math.pi / 2
    if len(net.faces) == 4 and all(_is_regular_face(net, f, 3) for f in net.faces):
        # Rotate the coplanar child by the supplement of the tetrahedron's
        # interior dihedral angle; the normals then differ by acos(1/3).
        return math.pi - math.acos(1.0 / 3.0)
    raise ValueError(
        "unsupported net shape: only square-face cube nets and equilateral "
        "triangular tetrahedron nets are supported"
    )


@dataclass
class FoldedAssembly:
    net: Net
    transforms: dict[str, tuple[tuple[tuple[float, float, float], ...], tuple[float, float, float]]] = field(default_factory=dict)
    vertex_positions: dict[str, tuple[float, float, float]] = field(default_factory=dict)
    face_vertices_3d: dict[str, list[tuple[float, float, float]]] = field(default_factory=dict)
    space_vertices: dict[str, str] = field(default_factory=dict)  # net vertex -> space vertex id
    space_vertex_ids: list[str] = field(default_factory=list)
    space_vertex_net_vertices: dict[str, list[str]] = field(default_factory=dict)
    space_edges: dict[str, str] = field(default_factory=dict)  # net edge -> space edge id
    space_edge_net_edges: dict[str, list[str]] = field(default_factory=dict)
    opposite_faces: dict[str, list[str]] = field(default_factory=dict)

    def face_center(self, face_id: str) -> tuple[float, float, float]:
        pts = self.face_vertices_3d[face_id]
        return (
            sum(p[0] for p in pts) / len(pts),
            sum(p[1] for p in pts) / len(pts),
            sum(p[2] for p in pts) / len(pts),
        )

    def face_normal(self, face_id: str) -> tuple[float, float, float]:
        return _face_normal(self.face_vertices_3d[face_id])

    def to_dict(self) -> dict[str, Any]:
        return {
            "net": self.net.to_dict(),
            "vertex_positions": {k: list(v) for k, v in self.vertex_positions.items()},
            "space_vertices": dict(self.space_vertices),
            "space_vertex_net_vertices": {k: list(v) for k, v in self.space_vertex_net_vertices.items()},
            "space_edges": dict(self.space_edges),
            "space_edge_net_edges": {k: list(v) for k, v in self.space_edge_net_edges.items()},
            "opposite_faces": {k: list(v) for k, v in self.opposite_faces.items()},
        }


def fold_tree(net: Net) -> tuple[dict[str, tuple[Any, ...]], dict[str, int], dict[str, Optional[str]]]:
    """BFS spanning tree over shared edges.

    Returns (tree[face_id]=(parent, shared_edge_id), depth, parent edge id).
    """
    shared = net.shared_edges()
    by_face: dict[str, list[NetEdge]] = {}
    for e in shared:
        for f in e.face_ids:
            by_face.setdefault(f, []).append(e)

    face_ids = list(net.faces)
    root = face_ids[0]
    parent_edge: dict[str, Optional[str]] = {root: None}
    depth = {root: 0}
    queue = [root]
    seen = {root}
    tree: dict[str, tuple[str, str]] = {}
    while queue:
        cur = queue.pop(0)
        for edge in by_face.get(cur, []):
            nxt = edge.face_ids[0] if edge.face_ids[0] != cur else edge.face_ids[1]
            if nxt in seen:
                continue
            seen.add(nxt)
            tree[nxt] = (cur, edge.id)
            parent_edge[nxt] = edge.id
            depth[nxt] = depth[cur] + 1
            queue.append(nxt)
    if len(seen) != len(face_ids):
        raise ValueError("net face graph is disconnected")
    return tree, depth, parent_edge


def _propagate(net: Net, angle: float) -> tuple[
    dict[str, tuple[tuple[tuple[float, float, float], ...], tuple[float, float, float]]],
    dict[str, int],
]:
    tree, depth, _ = fold_tree(net)
    transforms: dict[str, tuple[tuple[tuple[float, float, float], ...], tuple[float, float, float]]] = {}
    identity = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    root = next(iter(net.faces))
    transforms[root] = (identity, (0.0, 0.0, 0.0))
    max_depth = max(depth.values())

    def cascade(d: int) -> float:
        if max_depth == 0:
            return 1.0
        start = d / (max_depth + 1)
        end = (d + 1) / (max_depth + 1)
        # Fold depth d while earlier faces are still moving: progress along
        # its own cascade window.
        return min(1.0, max(0.0, (angle - start) / (end - start))) if angle > start else 0.0

    # Process parents before children (BFS tree order guarantees it).
    for child, (parent, edge_id) in sorted(tree.items(), key=lambda kv: depth[kv[0]]):
        edge = net.edges[edge_id]
        a2 = net.vertices[edge.a]
        b2 = net.vertices[edge.b]
        ra, ta = transforms[parent]
        pa = _add(_mat_vec(ra, _vec(a2.x, a2.y, 0.0)), ta)
        pb = _add(_mat_vec(ra, _vec(b2.x, b2.y, 0.0)), ta)
        axis = _unit(_sub(pb, pa))
        # Child interior point on the opposite 2D side of the shared edge.
        cid = next(v for v in net.faces[child].vertices if v not in (edge.a, edge.b))
        c2 = net.vertices[cid]
        ex = b2.x - a2.x
        ey = b2.y - a2.y
        side = _sign(_cross2(ex, ey, c2.x - a2.x, c2.y - a2.y))
        if side == 0:
            raise ValueError(f"degenerate fold edge {edge_id}")
        # Print-outside fold: children rotate away from the printed side (+z),
        # so the box forms on the -z side of the net plane.
        rot = _axis_rotation(axis, -side * angle * cascade(depth[child]))
        r_child = _mat_mul(rot, ra)
        # G_child(x) = rot * (G_parent(x) - pa) + pa
        t_child = _add(_mat_vec(rot, _sub(ta, pa)), pa)
        transforms[child] = (r_child, t_child)
    return transforms, depth


def fold(net: Net, dihedral: Optional[float] = None) -> FoldedAssembly:
    angle = infer_dihedral(net) if dihedral is None else dihedral
    transforms, _ = _propagate(net, angle)
    return _assemble(net, transforms)


def _assemble(
    net: Net,
    transforms: dict[str, tuple[tuple[tuple[float, float, float], ...], tuple[float, float, float]]],
) -> FoldedAssembly:
    face_vertices: dict[str, list[tuple[float, float, float]]] = {}
    accum: dict[str, list[tuple[float, float, float]]] = {v: [] for v in net.vertices}
    for face_id, face in net.faces.items():
        r, t = transforms[face_id]
        pts: list[tuple[float, float, float]] = []
        for vid in face.vertices:
            v = net.vertices[vid]
            p = _add(_mat_vec(r, _vec(v.x, v.y, 0.0)), t)
            pts.append(p)
            accum[vid].append(p)
        face_vertices[face_id] = pts

    vertex_positions: dict[str, tuple[float, float, float]] = {}
    for vid, positions in accum.items():
        avg = (
            sum(p[0] for p in positions) / len(positions),
            sum(p[1] for p in positions) / len(positions),
            sum(p[2] for p in positions) / len(positions),
        )
        vertex_positions[vid] = avg

    # Equivalence classes by rounded coordinates.
    groups: dict[tuple[int, int, int], list[str]] = {}
    for vid, p in vertex_positions.items():
        key = (round(p[0], 3), round(p[1], 3), round(p[2], 3))
        groups.setdefault(key, []).append(vid)

    space_vertices: dict[str, str] = {}
    space_vertex_net_vertices: dict[str, list[str]] = {}
    for i, (key, members) in enumerate(sorted(groups.items())):
        svid = f"S{i}"
        space_vertex_net_vertices[svid] = sorted(members)
        for m in members:
            space_vertices[m] = svid

    space_edges: dict[str, str] = {}
    space_edge_net_edges: dict[str, list[str]] = {}
    edge_groups: dict[tuple[str, str], list[str]] = {}
    for eid, edge in net.edges.items():
        key = tuple(sorted((space_vertices[edge.a], space_vertices[edge.b])))
        edge_groups.setdefault(key, []).append(eid)
    for i, (key, members) in enumerate(sorted(edge_groups.items())):
        seid = f"E{i}"
        space_edge_net_edges[seid] = sorted(members)
        for m in members:
            space_edges[m] = seid

    # Opposite faces: cube has three parallel opposite pairs; tetrahedron has none.
    opposite: dict[str, list[str]] = {f: [] for f in net.faces}
    face_normals = {f: _face_normal(face_vertices[f]) for f in net.faces}
    for a in net.faces:
        for b in net.faces:
            if a >= b:
                continue
            if _dot(face_normals[a], face_normals[b]) < -0.99:
                opposite[a].append(b)
                opposite[b].append(a)

    return FoldedAssembly(
        net=net,
        transforms=transforms,
        vertex_positions=vertex_positions,
        face_vertices_3d=face_vertices,
        space_vertices=space_vertices,
        space_vertex_ids=list(space_vertex_net_vertices),
        space_vertex_net_vertices=space_vertex_net_vertices,
        space_edges=space_edges,
        space_edge_net_edges=space_edge_net_edges,
        opposite_faces=opposite,
    )


@dataclass
class Keyframe:
    t: float
    face_vertices_3d: dict[str, list[tuple[float, float, float]]]
    face_normals: dict[str, tuple[float, float, float]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "t": self.t,
            "faces": {
                f: {
                    "vertices": [list(p) for p in pts],
                    "normal": list(self.face_normals[f]),
                }
                for f, pts in self.face_vertices_3d.items()
            },
        }


def fold_keyframes(net: Net, frames: int = 24, dihedral: Optional[float] = None) -> list[Keyframe]:
    if frames < 2:
        raise ValueError("frames must be >= 2")
    angle = infer_dihedral(net) if dihedral is None else dihedral
    out: list[Keyframe] = []
    for i in range(frames):
        t = i / (frames - 1)
        transforms, _ = _propagate(net, angle * t)
        assembly = _assemble(net, transforms)
        face_normals = {
            f: _face_normal(assembly.face_vertices_3d[f]) for f in net.faces
        }
        out.append(Keyframe(t, assembly.face_vertices_3d, face_normals))
    return out


def unfold_keyframes(net: Net, frames: int = 24, dihedral: Optional[float] = None) -> list[Keyframe]:
    return list(reversed(fold_keyframes(net, frames, dihedral)))


def project_ortho(
    pts: list[tuple[float, float, float]],
    yaw_deg: float = -30.0,
    pitch_deg: float = 20.0,
    scale: float = 1.0,
) -> list[tuple[float, float, float]]:
    """Orthographic projection returning (screen_x, screen_y, depth)."""
    yaw = math.radians(yaw_deg)
    pitch = math.radians(pitch_deg)
    cy, sy = math.cos(yaw), math.sin(yaw)
    cp, sp = math.cos(pitch), math.sin(pitch)
    out: list[tuple[float, float, float]] = []
    for x, y, z in pts:
        x1 = cy * x - sy * z
        z1 = sy * x + cy * z
        y1 = cp * y - sp * z1
        z2 = sp * y + cp * z1
        out.append((x1 * scale, -y1 * scale, z2))
    return out
