"""Best-effort import of printed question images.

The parser is deliberately a *candidate producer*, never the final truth:
it returns a ``draft`` structured document plus cropped face assets.  Any
unresolved structure is marked and the web editor remains the verification
step.  It never falls back to using the whole question image as a texture.

OpenCV is used for contour and template work; the geometry core itself stays
dependency-free.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional
import base64
import io
import math

import cv2
import numpy as np

from .catalog import CUBE_NET_CELLS, cube_face_defs
from .model import Decoration, Net


@dataclass
class FaceCrop:
    face_id: str
    bbox: list[int]
    png_base64: str
    anchor_vertex_index: int = 0


@dataclass
class ParseResult:
    net: Optional[Net] = None
    crops: list[FaceCrop] = field(default_factory=list)
    panels: list[dict[str, Any]] = field(default_factory=list)
    figures: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source_size: tuple[int, int] = (0, 0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "net": self.net.to_dict() if self.net else None,
            "crops": [
                {
                    "face_id": c.face_id,
                    "bbox": c.bbox,
                    "png_base64": c.png_base64,
                    "anchor_vertex_index": c.anchor_vertex_index,
                }
                for c in self.crops
            ],
            "panels": self.panels,
            "figures": self.figures,
            "warnings": list(self.warnings),
            "source_size": list(self.source_size),
        }


def _load_rgb(src: Any) -> np.ndarray:
    if isinstance(src, (str, Path)):
        data = Path(src).read_bytes()
        arr = np.frombuffer(data, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    else:
        arr = np.frombuffer(src, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("could not decode image")
    return img


def _resize_long_edge(img: np.ndarray, max_edge: int = 2000) -> np.ndarray:
    h, w = img.shape[:2]
    if max(h, w) <= max_edge:
        return img
    scale = max_edge / max(h, w)
    return cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)


def _normalize_cells(cells: set[tuple[int, int]]) -> tuple[tuple[int, int], ...]:
    min_x = min(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    return tuple(sorted((x - min_x, y - min_y) for x, y in cells))


def _all_transforms(cells: set[tuple[int, int]]) -> list[tuple[tuple[int, int], ...]]:
    pts = list(cells)
    funcs = [
        lambda x, y: (x, y),
        lambda x, y: (-x, y),
        lambda x, y: (x, -y),
        lambda x, y: (-x, -y),
        lambda x, y: (y, x),
        lambda x, y: (-y, x),
        lambda x, y: (y, -x),
        lambda x, y: (-y, -x),
    ]
    out = []
    for fn in funcs:
        out.append(_normalize_cells({fn(x, y) for x, y in pts}))
    return out


def _match_cube_cells(detected: set[tuple[int, int]]) -> Optional[dict[int, tuple[int, int]]]:
    """Match a lattice of square centers against the 11 canonical cube nets.

    Returns the canonical cells (cube face index -> cell) whose transformed
    coordinates equal the detected lattice.
    """
    normalized = _normalize_cells(detected)
    for canonical in CUBE_NET_CELLS:
        canon_cells = set(canonical.values())
        if normalized not in _all_transforms(canon_cells):
            continue
        for fn in [
            lambda x, y: (x, y),
            lambda x, y: (-x, y),
            lambda x, y: (x, -y),
            lambda x, y: (-x, -y),
            lambda x, y: (y, x),
            lambda x, y: (-y, x),
            lambda x, y: (y, -x),
            lambda x, y: (-y, -x),
        ]:
            mapped = {idx: fn(x, y) for idx, (x, y) in canonical.items()}
            if _normalize_cells(set(mapped.values())) == normalized:
                min_x = min(x for x, _ in mapped.values())
                min_y = min(y for _, y in mapped.values())
                return {
                    idx: (x - min_x, y - min_y) for idx, (x, y) in mapped.items()
                }
    return None


def _approx_square(cnt: np.ndarray, img_area: int) -> Optional[tuple[np.ndarray, float, tuple[float, float]]]:
    area = cv2.contourArea(cnt)
    if area < img_area * 0.0015 or area > img_area * 0.30:
        return None
    peri = cv2.arcLength(cnt, True)
    approx = cv2.approxPolyDP(cnt, 0.02 * peri, True)
    if len(approx) != 4:
        # Filled squares may approximate with 4; broken outlines may have more.
        if len(approx) < 4 or len(approx) > 8:
            return None
    rect = cv2.minAreaRect(cnt)
    (cx, cy), (w, h), _ = rect
    side = max(w, h)
    if side < 12:
        return None
    if min(w, h) / max(w, h) < 0.78:
        return None
    return cnt, side, (float(cx), float(cy))


def _cluster_1d(values: list[int], tol: int = 10) -> list[float]:
    out: list[list[int]] = []
    for v in sorted(values):
        if out and abs(v - sum(out[-1]) / len(out[-1])) <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [float(sum(g) / len(g)) for g in out]


def _line_support(
    segs: list[tuple[int, int, int]], coord: float, lo: float, hi: float, tol: int = 12
) -> bool:
    """True if horizontal/vertical segments cover [lo,hi] at coord."""
    intervals = []
    for c, a, b in segs:
        if abs(c - coord) <= tol:
            intervals.append((min(a, b), max(a, b)))
    intervals.sort()
    cursor = lo
    for a, b in intervals:
        if a > cursor + 14:
            return False
        cursor = max(cursor, b)
        if cursor >= hi - 14:
            return True
    return cursor >= hi - 14


def _cube_cells_from_lines(binary: np.ndarray) -> Optional[tuple[list[tuple[float, float, float]], list[list[int]]]]:
    """Detect square grid cells from line segments (fallback for printed nets)."""
    edges = cv2.Canny(binary, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=55, minLineLength=50, maxLineGap=14)
    if lines is None or len(lines) < 8:
        return None
    horiz: list[tuple[int, int, int]] = []
    vert: list[tuple[int, int, int]] = []
    for x1, y1, x2, y2 in lines:
        if abs(y2 - y1) <= 8 and abs(x2 - x1) >= 30:
            horiz.append((int((y1 + y2) / 2), int(min(x1, x2)), int(max(x1, x2))))
        elif abs(x2 - x1) <= 8 and abs(y2 - y1) >= 30:
            vert.append((int((x1 + x2) / 2), int(min(y1, y2)), int(max(y1, y2))))
    y_clusters = _cluster_1d([c for c, _, _ in horiz], 9)
    x_clusters = _cluster_1d([c for c, _, _ in vert], 9)
    if len(y_clusters) < 2 or len(x_clusters) < 2:
        return None
    cells: list[tuple[float, float, float]] = []
    boxes: list[list[int]] = []
    for yi in range(len(y_clusters) - 1):
        for yj in range(yi + 1, len(y_clusters)):
            y0, y1 = y_clusters[yi], y_clusters[yj]
            for xi in range(len(x_clusters) - 1):
                for xj in range(xi + 1, len(x_clusters)):
                    x0, x1 = x_clusters[xi], x_clusters[xj]
                    w = x1 - x0
                    h = y1 - y0
                    if w < 18 or h < 18 or not (0.72 < w / h < 1.38):
                        continue
                    if not _line_support(horiz, y0, x0, x1) or not _line_support(horiz, y1, x0, x1):
                        continue
                    if not _line_support(vert, x0, y0, y1) or not _line_support(vert, x1, y0, y1):
                        continue
                    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                    side = max(w, h)
                    # Reject a cell that fully contains another candidate.
                    if any(
                        abs(cx - c[0]) < side * 0.3 and abs(cy - c[1]) < side * 0.3
                        for c in cells
                    ):
                        continue
                    cells.append((cx, side, cy))
                    boxes.append([int(x0), int(y0), int(x1 - x0), int(y1 - y0)])
    if len(cells) != 6:
        return None
    return cells, boxes


def _lattice_from_squares(squares: list[tuple[float, float, float]]) -> Optional[set[tuple[int, int]]]:
    if len(squares) < 4:
        return None
    sides = sorted(s for _, s, _ in squares)
    med = sides[len(sides) // 2]
    if med <= 0:
        return None
    centers = [(cx, cy) for cx, _, cy in squares]
    # Union-find two squares that are one lattice step apart.
    n = len(centers)
    parent = list(range(n))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        for j in range(i + 1, n):
            dx = centers[i][0] - centers[j][0]
            dy = centers[i][1] - centers[j][1]
            dist = math.hypot(dx, dy)
            if dist < med * 0.55:
                union(i, j)
            elif dist < med * 1.45:
                ang = abs(math.degrees(math.atan2(dy, dx)))
                if min(ang % 90, 90 - (ang % 90)) < 22:
                    union(i, j)
    comps: dict[int, list[int]] = {}
    for i in range(n):
        comps.setdefault(find(i), []).append(i)
    largest = max(comps.values(), key=len)
    if len(largest) != len(squares):
        return None
    # Lattice rounding from the centroid of the component.
    xs = [centers[i][0] for i in largest]
    ys = [centers[i][1] for i in largest]
    cx0 = sum(xs) / len(xs)
    cy0 = sum(ys) / len(ys)
    cells_raw = {
        tuple((round((x - cx0) / med), round((y - cy0) / med))) for x, y in zip(xs, ys)
    }
    # Normalize so the smallest cell is (0,0); matching uses the same frame.
    min_cx = min(c[0] for c in cells_raw)
    min_cy = min(c[1] for c in cells_raw)
    cells = {(x - min_cx, y - min_cy) for x, y in cells_raw}
    if len(cells) != len(squares):
        return None
    return cells


def _order_points(pts: np.ndarray) -> np.ndarray:
    pts = pts.reshape(4, 2).astype(np.float32)
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).reshape(-1)
    return np.array(
        [pts[np.argmin(s)], pts[np.argmin(d)], pts[np.argmax(s)], pts[np.argmax(d)]],
        dtype=np.float32,
    )


def _face_crop_base64(img: np.ndarray, cnt: np.ndarray, size: int = 160) -> str:
    """Warp a detected face into the standard local frame.

    The returned image uses local axes ``x: v0 -> v1`` and ``y: v0 -> v3``
    (image pixel y grows downward), matching the face polygon ring used by the
    frontend matrix mapping.  This keeps pattern orientation attached to face
    topology, not to screen orientation.
    """
    rect = cv2.minAreaRect(cnt)
    box = cv2.boxPoints(rect).astype(np.float32)
    # Image coords: top row has small y; sort into top-left, top-right,
    # bottom-right, bottom-left.
    pts = sorted(box.tolist(), key=lambda p: (round(p[1], 2), round(p[0], 2)))
    if len(pts) != 4:
        return ""
    (tlx, tly), (trx, tr_y), (blx, bly), (brx, bry) = pts
    # For a mirrored/rotated box, ensure left/right separation on the top row.
    if trx < tlx:
        (tlx, tly), (trx, tr_y) = (trx, tr_y), (tlx, tly)
    src = np.array(
        [[blx, bly], [brx, bry], [tlx, tly], [trx, tr_y]],
        dtype=np.float32,
    )
    dst = np.array(
        [[0, size - 1], [size - 1, size - 1], [0, 0], [size - 1, 0]],
        dtype=np.float32,
    )
    m = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(img, m, (size, size), flags=cv2.INTER_LINEAR)
    ok, buf = cv2.imencode(".png", warped)
    if not ok:
        return ""
    return "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


def _anchor_index_for_crop(crop: np.ndarray) -> int:
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ys, xs = np.where(binary > 0)
    if len(xs) < 16:
        return 0
    cx, cy = float(xs.mean()), float(ys.mean())
    h, w = binary.shape
    corners = [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)]
    return int(np.argmin([math.hypot(cx - x, cy - y) for x, y in corners]))


def detect_panels(img_bgr: np.ndarray) -> list[dict[str, Any]]:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 11
    )
    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    h, w = gray.shape
    img_area = h * w
    panels = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < img_area * 0.001:
            continue
        x, y, cw, ch = cv2.boundingRect(cnt)
        if cw < 20 or ch < 20 or cw * ch > img_area * 0.92:
            continue
        panels.append(
            {
                "bbox": [int(x), int(y), int(cw), int(ch)],
                "area_ratio": round(float(area) / img_area, 4),
                "aspect": round(cw / max(ch, 1), 3),
            }
        )
    panels.sort(key=lambda p: (p["bbox"][1], p["bbox"][0]))
    return panels


def _valid_fold(net: Net, kind: str) -> bool:
    from .fold import fold

    try:
        asm = fold(net)
    except Exception:
        return False
    incident = {
        sv: {
            f.id
            for f in net.faces.values()
            if any(v in f.vertices for v in asm.space_vertex_net_vertices[sv])
        }
        for sv in asm.space_vertex_ids
    }
    if kind == "cube":
        return (
            len(net.faces) == 6
            and len(asm.space_vertex_ids) == 8
            and len(asm.space_edge_net_edges) == 12
            and sum(len(v) for v in asm.opposite_faces.values()) == 6
            and all(len(faces) == 3 for faces in incident.values())
        )
    return (
        len(net.faces) == 4
        and len(asm.space_vertex_ids) == 4
        and len(asm.space_edge_net_edges) == 6
        and all(len(faces) == 3 for faces in incident.values())
    )


def _build_cube_from_cells(
    img: np.ndarray,
    centers: list[tuple[float, float, float]],
    boxes: list[list[int]],
    result: ParseResult,
) -> ParseResult:
    """Common final assembly for contour or line-detected cube cells."""
    med = sorted(s for _, s, _ in centers)[len(centers) // 2]
    min_cx = min(c[0] for c in centers)
    min_cy = min(c[2] for c in centers)
    dists = []
    for i in range(len(centers)):
        for j in range(i + 1, len(centers)):
            d = math.hypot(centers[i][0] - centers[j][0], centers[i][2] - centers[j][2])
            if med * 0.55 < d < med * 1.7:
                dists.append(d)
    step = sorted(dists)[len(dists) // 2] if dists else med
    step = round(step, 1)
    cells = {
        (round((cx - min_cx) / step), round((cy - min_cy) / step))
        for cx, _, cy in centers
    }
    matched = _match_cube_cells(cells)
    if matched is None:
        result.warnings.append("detected lattice does not match any of the 11 cube nets")
        result.panels = detect_panels(img)
        return result
    origin_x = min_cx - step / 2
    origin_y = min_cy - step / 2
    center_to_idx: dict[tuple[int, int], int] = {}
    for idx, (cx, _, cy) in enumerate(centers):
        center_to_idx[(round((cx - min_cx) / step), round((cy - min_cy) / step))] = idx

    face_defs = []
    crops: list[FaceCrop] = []
    for cube_face in sorted(matched):
        cell = matched[cube_face]
        idx = center_to_idx.get(cell)
        if idx is None:
            result.warnings.append(f"missing square for canonical cell {cell}")
            return result
        cx, _, cy = centers[idx]
        box = boxes[idx]
        gx, gy = cell
        x0 = origin_x + gx * step
        y0 = origin_y + gy * step
        # Detected boxes live in image coordinates (y grows downward).  The
        # shared Net convention is y-up (same as catalog nets), so negate y
        # here; PolyNetView flips y back for screen rendering.  Without this,
        # an imported net is drawn as a vertical mirror of the uploaded image.
        face_defs.append(
            {
                "id": f"F{cube_face}",
                "vertices": [
                    [round(x0, 2), round(-y0, 2)],
                    [round(x0 + step, 2), round(-y0, 2)],
                    [round(x0 + step, 2), round(-(y0 + step), 2)],
                    [round(x0, 2), round(-(y0 + step), 2)],
                ],
                "meta": {"cube_face": cube_face, "cell": list(cell)},
            }
        )
        x, y, w, h = box
        crop = img[max(0, y):y + h, max(0, x):x + w]
        ok, buf = cv2.imencode(".png", crop)
        crop_b64 = "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii") if ok else ""
        decoded = (
            cv2.imdecode(
                np.frombuffer(
                    base64.b64decode(crop_b64.split(",", 1)[1] if "," in crop_b64 else crop_b64),
                    dtype=np.uint8,
                ),
                cv2.IMREAD_COLOR,
            )
            if crop_b64
            else np.zeros((8, 8), dtype=np.uint8)
        )
        anchor = _anchor_index_for_crop(decoded) if crop_b64 else 0
        crops.append(
            FaceCrop(
                face_id=f"F{cube_face}",
                bbox=[int(cx - step / 2), int(cy - step / 2), int(step), int(step)],
                png_base64=crop_b64,
                anchor_vertex_index=anchor,
            )
        )

    net = Net.build(face_defs, name="imported-cube-net")
    if not _valid_fold(net, "cube"):
        result.warnings.append("detected faces fail cube topology validation; marked for correction")
        result.panels = detect_panels(img)
        return result
    for face in net.faces.values():
        crop = next(c for c in crops if c.face_id == face.id)
        face.decoration = Decoration(
            kind="raster",
            payload=crop.png_base64 or f"face-{face.id}.png",
            label=face.id,
            anchor={"kind": "vertex", "vertex": face.vertices[crop.anchor_vertex_index % len(face.vertices)]},
            rotation_deg=0.0,
        )
    result.net = net
    result.crops = crops
    return result


def parse_cube_net_image(src: Any) -> ParseResult:
    """Detect and reconstruct a cube net from a printed image.

    Two candidate producers feed the same canonical matcher: square contours
    (clean vector-like scans) and line-grid cells (scans with decorated faces).
    """
    img = _resize_long_edge(_load_rgb(src))
    result = ParseResult(source_size=(img.shape[1], img.shape[0]))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 11
    )
    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    img_area = gray.shape[0] * gray.shape[1]
    square_contours: list[tuple[np.ndarray, float, tuple[float, float]]] = []
    for cnt in contours:
        sq = _approx_square(cnt, img_area)
        if sq is not None:
            square_contours.append(sq)

    centers: list[tuple[float, float, float]] = []
    boxes: list[list[int]] = []

    if square_contours:
        sides = sorted(s for _, s, _ in square_contours)
        med_side = sides[len(sides) // 2]
        square_contours = [
            sq for sq in square_contours if med_side * 0.55 < sq[1] < med_side * 1.6
        ]
    if len(square_contours) > 1:
        ordered = sorted(
            square_contours,
            key=lambda item: (abs(item[1] - med_side), -item[1]),
        )
        unique: list[tuple[np.ndarray, float, tuple[float, float]]] = []
        for sq in ordered:
            cx, cy = sq[2]
            if not any(math.hypot(cx - u[2][0], cy - u[2][1]) < sq[1] * 0.30 for u in unique):
                unique.append(sq)
        square_contours = unique

    if len(square_contours) == 6:
        centers = [(cx, side, cy) for _, side, (cx, cy) in square_contours]
        boxes = [list(cv2.boundingRect(cnt)) for cnt, _, _ in square_contours]

    if len(centers) != 6:
        line_result = _cube_cells_from_lines(binary)
        if line_result is None:
            result.warnings.append(
                f"cube net expects 6 square faces, detected {len(centers)} candidates"
            )
            result.panels = detect_panels(img)
            return result
        line_centers, line_boxes = line_result
        centers = line_centers
        boxes = line_boxes

    return _build_cube_from_cells(img, centers, boxes, result)


def parse_question_image(src: Any) -> ParseResult:
    """Detect panels in a whole question image and try to structure each one.

    Panel crops that fold into a cube or tetrahedron are attached as
    ``figures``; the remaining panels are the correction surface for the web
    editor.
    """
    img = _resize_long_edge(_load_rgb(src))
    result = ParseResult(source_size=(img.shape[1], img.shape[0]))
    result.panels = detect_panels(img)
    if not result.panels:
        result.warnings.append("no panels detected; import the net crop separately")
        return result

    for idx, panel in enumerate(result.panels):
        x, y, w, h = panel["bbox"]
        crop = img[max(0, y):y + h, max(0, x):x + w]
        if crop.size == 0:
            continue
        ok, buf = cv2.imencode(".png", crop)
        if not ok:
            continue
        cube = parse_cube_net_image(buf.tobytes())
        if cube.net is not None:
            result.figures.append(
                {
                    "panel_index": idx,
                    "bbox": panel["bbox"],
                    "kind": "cube",
                    "net": cube.net.to_dict(),
                    "crops": [c.__dict__ for c in cube.crops],
                }
            )
            panel["structured"] = "cube"
            continue
        tetra = parse_tetra_net_image(buf.tobytes())
        if tetra.net is not None:
            result.figures.append(
                {
                    "panel_index": idx,
                    "bbox": panel["bbox"],
                    "kind": "tetra",
                    "net": tetra.net.to_dict(),
                    "crops": [c.__dict__ for c in tetra.crops],
                }
            )
            panel["structured"] = "tetra"
            continue
        # Keep unparsed large panels as visual fallback for the draft builder.
        if panel.get("area_ratio", 0) >= 0.012 and 0.55 <= panel.get("aspect", 0) <= 2.6:
            panel["png_base64"] = "data:image/png;base64," + base64.b64encode(buf.tobytes()).decode("ascii")
    return result


def parse_net_image(src: Any, kind: str = "auto") -> ParseResult:
    if kind == "cube":
        return parse_cube_net_image(src)
    if kind == "tetra":
        return parse_tetra_net_image(src)

    result = parse_cube_net_image(src)
    if result.net is not None:
        return result
    tetra = parse_tetra_net_image(src)
    if tetra.net is not None:
        return tetra

    # Auto mode failed on the whole image.  It may still be a full question
    # page: look inside panels for any structured net and, if none, explain
    # the correct entry instead of dumping two low-level contour counts.
    question = parse_question_image(src)
    if question.figures:
        fig = question.figures[0]
        result.net = Net.from_dict(fig["net"])
        result.crops = []
        result.warnings = [
            "已从整张题目图的面板中识别出展开图；如需完整题干/选项，请使用题目模式导入。"
        ]
        return result
    if len(question.panels) >= 5:
        result.warnings = [
            "未能把整张图片识别为单个展开图；这看起来像完整题目图，请使用“题目模式 → 导入题目图片”。"
        ]
        result.panels = question.panels
        return result
    result.warnings = list(dict.fromkeys(result.warnings + tetra.warnings))
    return result


def _fit_similarity(
    src: np.ndarray, dst: np.ndarray
) -> tuple[float, float, float, float] | None:
    """Fit dst ~ s*R(src) + t in 2D; return (scale, cos, sin, residual)."""
    src_c = src - src.mean(axis=0)
    dst_c = dst - dst.mean(axis=0)
    src_norm = float(np.sqrt((src_c**2).sum()))
    dst_norm = float(np.sqrt((dst_c**2).sum()))
    if src_norm < 1e-9 or dst_norm < 1e-9:
        return None
    a = float((src_c * dst_c).sum())  # sum x*x' + y*y'
    b = float((src_c[:, 0] * dst_c[:, 1] - src_c[:, 1] * dst_c[:, 0]).sum())
    denom = float((src_c**2).sum())
    cos = a / denom
    sin = b / denom
    scale = math.hypot(cos, sin)
    if scale < 1e-9:
        return None
    cos /= scale
    sin /= scale
    mapped = np.column_stack(
        (
            src[:, 0] * cos - src[:, 1] * sin,
            src[:, 0] * sin + src[:, 1] * cos,
        )
    ) * scale
    mapped += dst.mean(axis=0) - mapped.mean(axis=0)
    residual = float(np.sqrt(((mapped - dst) ** 2).sum()) / max(dst.shape[0], 1))
    return scale, cos, sin, residual


def _match_point_set(
    detected: np.ndarray, known: np.ndarray
) -> tuple[float, dict[int, int], int] | None:
    """Brute-force 2D similarity match with reflection variants.

    Returns the best residual, the permutation mapping ``known index ->
    detected index``, and the index of the winning reflection variant.
    """
    if detected.shape[0] != known.shape[0]:
        return None
    n = detected.shape[0]
    funcs = [
        lambda p: p,
        lambda p: np.column_stack((-p[:, 0], p[:, 1])),
        lambda p: np.column_stack((p[:, 0], -p[:, 1])),
        lambda p: np.column_stack((-p[:, 0], -p[:, 1])),
        lambda p: np.column_stack((p[:, 1], p[:, 0])),
        lambda p: np.column_stack((-p[:, 1], p[:, 0])),
        lambda p: np.column_stack((p[:, 1], -p[:, 0])),
        lambda p: np.column_stack((-p[:, 1], -p[:, 0])),
    ]
    best: tuple[float, dict[int, int], int] | None = None
    import itertools

    for variant_idx, fn in enumerate(funcs):
        src = fn(known).astype(np.float64)
        for perm in itertools.permutations(range(n)):
            dst = detected[list(perm)].astype(np.float64)
            fit = _fit_similarity(src, dst)
            if fit is None:
                continue
            residual = fit[3]
            if best is None or residual < best[0]:
                best = (residual, {i: perm[i] for i in range(n)}, variant_idx)
    return best


def _triangle_props(cnt: np.ndarray, img_area: int) -> Optional[tuple[np.ndarray, tuple[float, float], float]]:
    area = cv2.contourArea(cnt)
    if area < img_area * 0.0003:
        return None
    peri = cv2.arcLength(cnt, True)
    approx = cv2.approxPolyDP(cnt, 0.03 * peri, True)
    if len(approx) != 3:
        return None
    pts = approx.reshape(3, 2)
    sides = [
        float(np.linalg.norm(pts[i] - pts[(i + 1) % 3])) for i in range(3)
    ]
    if min(sides) < 12 or (max(sides) - min(sides)) / max(sides) > 0.22:
        return None
    center = (float(pts[:, 0].mean()), float(pts[:, 1].mean()))
    return approx, center, max(sides)


def parse_tetra_net_image(src: Any) -> ParseResult:
    img = _resize_long_edge(_load_rgb(src))
    result = ParseResult(source_size=(img.shape[1], img.shape[0]))
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 11
    )
    contours, _ = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    img_area = gray.shape[0] * gray.shape[1]
    triangles = []
    for cnt in contours:
        props = _triangle_props(cnt, img_area)
        if props is not None:
            triangles.append(props)
    if len(triangles) != 4:
        result.warnings.append(f"tetra net expects 4 triangles, detected {len(triangles)}")
        result.panels = detect_panels(img)
        return result

    detected_centers = np.array([t[1] for t in triangles], dtype=np.float64)
    # Fit against y-up model coordinates: image y grows downward while the
    # Net/catalog convention is y-up.  Flipping the detected centres before
    # matching keeps the reconstructed tetrahedron visually identical to the
    # uploaded net instead of mirroring it.
    model_centers = np.column_stack(
        (detected_centers[:, 0], -detected_centers[:, 1])
    ).astype(np.float64)
    from .catalog import tetra_nets

    best_match: tuple[float, dict[int, int], int, Net, list] | None = None
    for known_net in tetra_nets():
        known_pts = []
        for face in known_net.faces.values():
            xs = [known_net.vertices[v].x for v in face.vertices]
            ys = [known_net.vertices[v].y for v in face.vertices]
            known_pts.append([sum(xs) / 3, sum(ys) / 3])
        known_arr = np.array(known_pts, dtype=np.float64)
        matched = _match_point_set(model_centers, known_arr)
        if matched is None:
            continue
        residual, mapping, variant_idx = matched
        if best_match is None or residual < best_match[0]:
            best_match = (residual, mapping, variant_idx, known_net, [t for t in triangles])

    if best_match is None:
        result.warnings.append("detected triangles do not match a tetrahedron net")
        result.panels = detect_panels(img)
        return result

    residual, mapping, variant_idx, known_net, tri_list = best_match
    funcs = [
        lambda p: p,
        lambda p: np.column_stack((-p[:, 0], p[:, 1])),
        lambda p: np.column_stack((p[:, 0], -p[:, 1])),
        lambda p: np.column_stack((-p[:, 0], -p[:, 1])),
        lambda p: np.column_stack((p[:, 1], p[:, 0])),
        lambda p: np.column_stack((-p[:, 1], p[:, 0])),
        lambda p: np.column_stack((p[:, 1], -p[:, 0])),
        lambda p: np.column_stack((-p[:, 1], -p[:, 0])),
    ]
    # Reuse the exact winning correspondence + reflection instead of fitting a
    # translation-only guess: a reflected tetra net otherwise lands far from
    # the detected triangles and every face is labelled with the wrong crop.
    face_defs = []
    crops: list[FaceCrop] = []
    known_centers = np.array(
        [
            [sum(known_net.vertices[v].x for v in known_net.faces[fid].vertices) / 3,
             sum(known_net.vertices[v].y for v in known_net.faces[fid].vertices) / 3]
            for fid in known_net.faces
        ],
        dtype=np.float64,
    )
    src_for_fit = funcs[variant_idx](known_centers).astype(np.float64)
    dst_for_fit = model_centers[[mapping[i] for i in range(len(mapping))]].astype(np.float64)
    fit = _fit_similarity(src_for_fit, dst_for_fit)
    if fit is None:
        result.warnings.append("tetra net fit failed; marked for correction")
        result.panels = detect_panels(img)
        return result
    scale, cos, sin, _ = fit
    # Use one translation for every vertex (based on the fitted face centres).
    # A per-face translation would split shared net vertices into separate
    # coordinate IDs and make the reconstructed net fail topology validation.
    src_fit_rotated = np.column_stack(
        (
            src_for_fit[:, 0] * cos - src_for_fit[:, 1] * sin,
            src_for_fit[:, 0] * sin + src_for_fit[:, 1] * cos,
        )
    ) * scale
    offset = dst_for_fit.mean(axis=0) - src_fit_rotated.mean(axis=0)

    def transform(pts: np.ndarray) -> np.ndarray:
        rotated = np.column_stack(
            (
                pts[:, 0] * cos - pts[:, 1] * sin,
                pts[:, 0] * sin + pts[:, 1] * cos,
            )
        ) * scale
        return rotated + offset

    for order, fid in enumerate(known_net.faces):
        # Map known face id -> detected triangle index through the matched
        # permutation.
        det_idx = mapping[order]
        approx, center, side = tri_list[det_idx]
        face = known_net.faces[fid]
        src_pts = np.array(
            [[known_net.vertices[vid].x, known_net.vertices[vid].y] for vid in face.vertices],
            dtype=np.float64,
        )
        pts = transform(funcs[variant_idx](src_pts).astype(np.float64)).tolist()
        face_defs.append({"id": fid, "vertices": pts, "meta": {"tetra_face": order}})
        bbox = cv2.boundingRect(approx)
        crop_b64 = _face_crop_base64(img, approx)
        decoded = (
            cv2.imdecode(
                np.frombuffer(
                    base64.b64decode(crop_b64.split(",", 1)[1] if "," in crop_b64 else crop_b64),
                    dtype=np.uint8,
                ),
                cv2.IMREAD_COLOR,
            )
            if crop_b64
            else np.zeros((8, 8), dtype=np.uint8)
        )
        anchor = _anchor_index_for_crop(decoded) if crop_b64 else 0
        crops.append(FaceCrop(face_id=fid, bbox=list(bbox), png_base64=crop_b64, anchor_vertex_index=anchor))

    net = Net.build(face_defs, name="imported-tetra-net")
    if not _valid_fold(net, "tetra"):
        result.warnings.append("detected faces fail tetrahedron topology validation; marked for correction")
        result.panels = detect_panels(img)
        return result
    for face in net.faces.values():
        crop = next(c for c in crops if c.face_id == face.id)
        face.decoration = Decoration(
            kind="raster",
            payload=crop.png_base64 or f"face-{face.id}.png",
            label=face.id,
            anchor={"kind": "vertex", "vertex": face.vertices[crop.anchor_vertex_index % len(face.vertices)]},
        )
    result.net = net
    result.crops = crops
    return result



