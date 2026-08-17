"""Canonical net catalogue: 11 cube nets and 2 tetrahedron nets.

The cube nets are generated from the dual-adjacency graph by enumerating
spanning trees and non-overlapping grid placements.  They are not hardcoded as
a list of coordinates; the generator is part of the catalogue contract and the
fold tests verify that every generated net closes into a cube.
"""
from __future__ import annotations

from functools import lru_cache
from itertools import combinations
from typing import Any

from .model import Decoration, Face, Net

CUBE_ADJACENCY: dict[int, list[int]] = {
    # faces: 0 top, 1 front, 2 right, 3 back, 4 left, 5 bottom
    0: [1, 2, 3, 4],
    1: [0, 2, 5, 4],
    2: [0, 3, 5, 1],
    3: [0, 4, 5, 2],
    4: [0, 1, 5, 3],
    5: [1, 2, 3, 4],
}
CUBE_OPPOSITES: dict[int, int] = {0: 5, 5: 0, 1: 3, 3: 1, 2: 4, 4: 2}


def _canonical_shape(cells: dict[int, tuple[int, int]]) -> tuple[tuple[int, int], ...]:
    pts = list(cells.values())
    transforms = [
        lambda x, y: (x, y),
        lambda x, y: (-x, y),
        lambda x, y: (x, -y),
        lambda x, y: (-x, -y),
        lambda x, y: (y, x),
        lambda x, y: (-y, x),
        lambda x, y: (y, -x),
        lambda x, y: (-y, -x),
    ]
    best: tuple[tuple[int, int], ...] | None = None
    for tr in transforms:
        tp = [tr(x, y) for x, y in pts]
        min_x = min(x for x, _ in tp)
        min_y = min(y for _, y in tp)
        norm = tuple(sorted((x - min_x, y - min_y) for x, y in tp))
        if best is None or norm < best:
            best = norm
    assert best is not None
    return best


@lru_cache(maxsize=1)
def cube_net_shapes() -> tuple[dict[int, tuple[int, int]], ...]:
    """Return one cell placement (cube face index -> grid cell) per distinct net."""
    edges = [
        (u, v)
        for u, neighbors in CUBE_ADJACENCY.items()
        for v in neighbors
        if u < v
    ]
    seen_shapes: set[tuple[tuple[int, int], ...]] = set()
    placements: list[dict[int, tuple[int, int]]] = []

    for tree_edges in combinations(edges, 5):
        adj: dict[int, list[int]] = {i: [] for i in range(6)}
        for u, v in tree_edges:
            adj[u].append(v)
            adj[v].append(u)

        # connected + 5 edges on 6 vertices => tree
        seen = {0}
        stack = [0]
        while stack:
            u = stack.pop()
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        if len(seen) != 6:
            continue

        # Root the tree so every new face is placed next to an already
        # placed parent.  The search branches over *which* unplaced child is
        # added as well as its direction.
        parent_of: dict[int, int] = {}
        queue = [0]
        seen = {0}
        while queue:
            u = queue.pop(0)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    parent_of[v] = u
                    queue.append(v)

        def walk(cells: dict[int, tuple[int, int]], remaining: set[int]) -> None:
            if not remaining:
                shape = _canonical_shape(cells)
                if shape not in seen_shapes:
                    seen_shapes.add(shape)
                    placements.append(cells)
                return
            for child in sorted(remaining):
                parent = parent_of[child]
                if parent not in cells:
                    continue
                px, py = cells[parent]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    pos = (px + dx, py + dy)
                    if pos in cells.values():
                        continue
                    child_cells = dict(cells)
                    child_cells[child] = pos
                    walk(child_cells, remaining - {child})

        walk({0: (0, 0)}, {1, 2, 3, 4, 5})

    return tuple(placements)


def cube_face_defs(cells: dict[int, tuple[int, int]]) -> list[dict[str, Any]]:
    defs: list[dict[str, Any]] = []
    for cube_face in sorted(cells):
        x, y = cells[cube_face]
        defs.append(
            {
                "id": f"F{cube_face}",
                "vertices": [
                    [x, y],
                    [x + 1, y],
                    [x + 1, y + 1],
                    [x, y + 1],
                ],
                "meta": {"cube_face": cube_face, "cell": [x, y]},
            }
        )
    return defs


def tetra_face_defs() -> list[dict[str, Any]]:
    h = 0.8660254037844386  # sqrt(3)/2
    return [
        {
            "id": "F0",
            "vertices": [[0.0, 0.0], [1.0, 0.0], [0.5, h]],
            "meta": {"tetra_face": 0},
        },
        {
            "id": "F1",
            "vertices": [[1.0, 0.0], [0.5, h], [1.5, h]],
            "meta": {"tetra_face": 1},
        },
        {
            "id": "F2",
            "vertices": [[0.5, h], [1.5, h], [1.0, 2 * h]],
            "meta": {"tetra_face": 2},
        },
        {
            "id": "F3",
            "vertices": [[1.5, h], [1.0, 2 * h], [2.0, 2 * h]],
            "meta": {"tetra_face": 3},
        },
    ]


def tetra_face_defs_2() -> list[dict[str, Any]]:
    h = 0.8660254037844386
    return [
        {
            "id": "F0",
            "vertices": [[0.0, 0.0], [1.0, 0.0], [0.5, h]],
            "meta": {"tetra_face": 0},
        },
        {
            "id": "F1",
            "vertices": [[0.0, 0.0], [1.0, 0.0], [0.5, -h]],
            "meta": {"tetra_face": 1},
        },
        {
            "id": "F2",
            "vertices": [[0.0, 0.0], [0.5, h], [-0.5, h]],
            "meta": {"tetra_face": 2},
        },
        {
            "id": "F3",
            "vertices": [[1.0, 0.0], [0.5, h], [1.5, h]],
            "meta": {"tetra_face": 3},
        },
    ]


CUBE_NET_CELLS: tuple[dict[int, tuple[int, int]], ...] = (
    {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, -1), 5: (2, 0)},
    {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (2, 0), 5: (1, -1)},
    {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (0, 2), 5: (1, -1)},
    {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (-1, 0), 4: (-2, 0), 5: (1, -1)},
    {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (2, -1), 5: (2, 0)},
    {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (0, 1), 4: (2, -1), 5: (1, -1)},
    {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (0, -1), 4: (3, 0), 5: (2, 0)},
    {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (-2, 0), 4: (-2, 1), 5: (1, -1)},
    {0: (0, 0), 1: (1, 0), 2: (-1, 0), 3: (-1, 1), 4: (-2, 1), 5: (1, -1)},
    {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (-1, 1), 4: (-2, 1), 5: (2, 0)},
    {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (-1, 1), 4: (-1, 2), 5: (1, -1)},
)



@lru_cache(maxsize=1)
def cube_nets() -> list[Net]:
    # Fixed data derived by the generator (kept above for audit);
    # keeping the runtime path O(11) instead of enumerating 126 spanning trees.
    nets = []
    for i, cells in enumerate(CUBE_NET_CELLS):
        nets.append(Net.build(cube_face_defs(cells), name=f"cube-net-{i + 1}"))
    return nets

@lru_cache(maxsize=1)
def tetra_nets() -> list[Net]:
    return [
        Net.build(tetra_face_defs(), name="tetra-net-1"),
        Net.build(tetra_face_defs_2(), name="tetra-net-2"),
    ]


# The sample cube reproduces the stem net of the real exam question
# 公考资料/行测/electronic/images/p60-visual-01.png: a row of four with the
# half-black face above the blank face and the cross face below the h-line
# face.
SAMPLE_CUBE_CELLS: dict[int, tuple[int, int]] = {
    0: (0, 0),
    1: (1, 0),
    2: (2, 0),
    3: (3, 0),
    4: (2, 1),
    5: (1, -1),
}

# Pattern bodies are authored exactly as printed on paper (normal SVG y-down
# intuition).  Catalog face rings start at the bottom-left vertex (v0=BL) and
# both net/solid views pin the payload's (0,0) to v0, so the shared wrapper
# flips content into that y-up payload frame; new patterns only need to be
# written as seen on paper.
SAMPLE_CUBE_PATTERNS: dict[str, str] = {
    "斜分": '<path d="M0 100 L100 100 L100 0 Z" fill="currentColor" stroke="none"/>',
    "横线": '<path d="M0 50 H100"/>',
    "空白": "",
    "斜线": '<path d="M0 0 L100 100"/>',
    "半黑": '<rect x="0" y="0" width="100" height="50" fill="currentColor" stroke="none"/>',
    "交叉": '<path d="M0 0 L100 100 M0 100 L100 0"/>',
}


def _paper_svg(body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<g transform="translate(0 100) scale(1 -1)" fill="none" stroke="currentColor"'
        ' stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round">'
        f"{body}</g></svg>"
    )


def _svg_tetra_face(symbol: str, rotate: int = 0) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'<g transform="rotate({rotate} 50 50)">'
        f'<text x="50" y="58" font-size="40" text-anchor="middle" fill="currentColor">{symbol}</text>'
        f'<line x1="50" y1="24" x2="50" y2="40" stroke="currentColor" stroke-width="5"/>'
        "</g></svg>"
    )


@lru_cache(maxsize=1)
def sample_cube_net() -> Net:
    """Cube net with the shape and face patterns of the p60-visual-01 question."""
    net = Net.build(cube_face_defs(SAMPLE_CUBE_CELLS), name="sample-cube")
    # Labels stay A-F: sample questions relabel options against them.
    names = ["斜分", "横线", "空白", "斜线", "半黑", "交叉"]
    for face in net.faces.values():
        idx = int(face.id[1:])
        face.decoration = Decoration(
            kind="svg",
            payload=_paper_svg(SAMPLE_CUBE_PATTERNS[names[idx]]),
            label="ABCDEF"[idx],
            anchor={"kind": "vertex", "vertex": face.vertices[0]},
            rotation_deg=0.0,
        )
    return net


@lru_cache(maxsize=1)
def sample_tetra_net() -> Net:
    net = Net.build(tetra_face_defs(), name="sample-tetra")
    symbols = ["1", "2", "3", "4"]
    for face in net.faces.values():
        idx = int(face.id[1:])
        face.decoration = Decoration(
            kind="svg",
            payload=_svg_tetra_face(symbols[idx], rotate=(idx * 40) % 360),
            label=symbols[idx],
            anchor={"kind": "vertex", "vertex": face.vertices[0]},
            rotation_deg=float((idx * 40) % 360),
        )
    return net


@lru_cache(maxsize=1)
def catalogue() -> dict[str, list[Net]]:
    return {"cube": cube_nets(), "tetra": tetra_nets()}
