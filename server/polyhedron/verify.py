"""Option verification and structured spatial conflicts.

Both correct and incorrect verdicts are derived from the same folded
relation predicates; a verdict is never returned without the supporting
condition objects.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from .fold import FoldedAssembly, fold
from .model import Net


@dataclass
class Conflict:
    type: str
    option_label: str
    stem_elements: list[str]
    option_elements: list[str]
    expected: Any
    actual: Any
    message: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "option_label": self.option_label,
            "stem_elements": list(self.stem_elements),
            "option_elements": list(self.option_elements),
            "expected": self.expected,
            "actual": self.actual,
            "message": self.message,
        }


@dataclass
class AssemblyMatch:
    stem: FoldedAssembly
    option: FoldedAssembly
    option_label: str = ""
    face_labels: dict[str, str] = field(default_factory=dict)  # stem face id -> option face id
    space_vertex_map: dict[str, str] = field(default_factory=dict)  # stem sv -> option sv
    space_edge_map: dict[str, str] = field(default_factory=dict)  # stem se -> option se
    conflicts: list[Conflict] = field(default_factory=list)
    common_labels: list[str] = field(default_factory=list)

    @property
    def is_match(self) -> bool:
        return not self.conflicts


def _face_label(assembly: FoldedAssembly, face_id: str) -> str:
    deco = assembly.net.faces[face_id].decoration
    if deco and deco.label.strip():
        return deco.label.strip()
    return face_id


def _face_by_label(assembly: FoldedAssembly, label: str) -> Optional[str]:
    for face_id, face in assembly.net.faces.items():
        if _face_label(assembly, face_id) == label:
            return face_id
    return None


def _space_vertex_face_labels(assembly: FoldedAssembly, sv: str) -> set[str]:
    return {
        _face_label(assembly, f.id)
        for f in assembly.net.faces.values()
        if any(v in f.vertices for v in assembly.space_vertex_net_vertices[sv])
    }


def _space_edge_face_labels(assembly: FoldedAssembly, se: str) -> set[str]:
    out: set[str] = set()
    for eid in assembly.space_edge_net_edges[se]:
        edge = assembly.net.edges[eid]
        out.update(_face_label(assembly, f) for f in edge.face_ids)
    return out


def _round_vec(v: tuple[float, float, float], nd: int = 2) -> tuple[float, float, float]:
    return (round(v[0], nd), round(v[1], nd), round(v[2], nd))


def _canonical_basis(
    assembly: FoldedAssembly, ref_face: str
) -> tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]:
    """Basis aligning reference face normal to +z and first edge to +x."""
    from .fold import _cross, _dot, _norm, _sub, _unit

    z = _unit(assembly.face_normal(ref_face))
    ring = assembly.face_vertices_3d[ref_face]
    edge = _sub(ring[1], ring[0])
    d = _dot(edge, z)
    x = (
        edge[0] - z[0] * d,
        edge[1] - z[1] * d,
        edge[2] - z[2] * d,
    )
    if _norm(x) < 1e-9:
        raise ValueError("degenerate reference face edge")
    x = _unit(x)
    y = _cross(z, x)
    return x, y, z


def _canonical_coords(
    v: tuple[float, float, float],
    basis: tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]],
) -> tuple[float, float, float]:
    x, y, z = basis
    return (
        v[0] * x[0] + v[1] * x[1] + v[2] * x[2],
        v[0] * y[0] + v[1] * y[1] + v[2] * y[2],
        v[0] * z[0] + v[1] * z[1] + v[2] * z[2],
    )


def _anchor_direction(assembly: FoldedAssembly, face_id: str) -> tuple[float, float, float]:
    """Direction of the decorative anchor in folded 3D space."""
    from .fold import _norm, _sub, _unit

    face = assembly.net.faces[face_id]
    deco = face.decoration
    if deco and deco.anchor.get("kind") == "vertex":
        vid = deco.anchor.get("vertex")
        if vid in assembly.vertex_positions:
            center = assembly.face_center(face_id)
            return _unit(_sub(assembly.vertex_positions[vid], center))
    if deco and deco.anchor.get("kind") == "edge":
        eid = deco.anchor.get("edge")
        edge = assembly.net.edges.get(eid) if eid else None
        if edge is not None:
            return _unit(
                _sub(
                    assembly.vertex_positions[edge.b],
                    assembly.vertex_positions[edge.a],
                )
            )
    return assembly.face_normal(face_id)


def _orientation_keys(assembly: FoldedAssembly, basis: tuple) -> dict[str, tuple]:
    keys: dict[str, tuple] = {}
    for face_id in assembly.net.faces:
        label = _face_label(assembly, face_id)
        normal = _round_vec(_canonical_coords(assembly.face_normal(face_id), basis))
        anchor = _round_vec(_canonical_coords(_anchor_direction(assembly, face_id), basis))
        deco = assembly.net.faces[face_id].decoration
        rot = round(float(deco.rotation_deg if deco else 0.0) % 360.0, 1)
        keys[label] = (normal, anchor, rot)
    return keys


def compare_assemblies(
    stem: FoldedAssembly,
    option: FoldedAssembly,
    option_label: str = "",
) -> AssemblyMatch:
    match = AssemblyMatch(stem=stem, option=option, option_label=option_label)
    labels = sorted(
        {_face_label(stem, f) for f in stem.net.faces}
        & {_face_label(option, f) for f in option.net.faces}
    )
    match.common_labels = labels
    match.face_labels = {
        _face_by_label(stem, lab): _face_by_label(option, lab) for lab in labels
    }

    # Opposite-face relation.
    for lab in labels:
        s_face = _face_by_label(stem, lab)
        o_face = _face_by_label(option, lab)
        s_opp = {_face_label(stem, f) for f in stem.opposite_faces.get(s_face, [])}
        o_opp = {_face_label(option, f) for f in option.opposite_faces.get(o_face, [])}
        if s_opp != o_opp:
            match.conflicts.append(
                Conflict(
                    "opposite_face_violation",
                    option_label,
                    [s_face],
                    [o_face],
                    sorted(s_opp),
                    sorted(o_opp),
                    f"{lab} 的相对面应为 {sorted(s_opp) or '无'}，实际为 {sorted(o_opp) or '无'}",
                )
            )

    # Vertex classes: map by incident face label set.
    stem_vertex_sets: dict[str, set[str]] = {}
    for sv in stem.space_vertex_ids:
        stem_vertex_sets[sv] = _space_vertex_face_labels(stem, sv)
    option_vertex_sets: dict[str, set[str]] = {}
    for sv in option.space_vertex_ids:
        option_vertex_sets[sv] = _space_vertex_face_labels(option, sv)

    used: set[str] = set()
    for sv, wanted in stem_vertex_sets.items():
        candidate = next(
            (ov for ov, have in option_vertex_sets.items() if have == wanted and ov not in used),
            None,
        )
        if candidate is None:
            match.conflicts.append(
                Conflict(
                    "vertex_incident_faces_mismatch",
                    option_label,
                    [sv],
                    [],
                    sorted(wanted),
                    None,
                    f"空间顶点 {sv} 应连接面 {sorted(wanted)}，选项中没有顶点连接这组面",
                )
            )
            match.conflicts.append(
                Conflict(
                    "vertex_class_mismatch",
                    option_label,
                    stem.space_vertex_net_vertices[sv],
                    [],
                    "同一空间顶点",
                    "分散到不同空间顶点",
                    f"这些平面顶点应合并为一个空间顶点：{stem.space_vertex_net_vertices[sv]}",
                )
            )
        else:
            used.add(candidate)
            match.space_vertex_map[sv] = candidate

    # Edge classes: map by adjacent face label set.
    stem_edge_sets: dict[str, set[str]] = {}
    for se in stem.space_edge_net_edges:
        stem_edge_sets[se] = _space_edge_face_labels(stem, se)
    option_edge_sets: dict[str, set[str]] = {}
    for se in option.space_edge_net_edges:
        option_edge_sets[se] = _space_edge_face_labels(option, se)

    used_edges: set[str] = set()
    for se, wanted in stem_edge_sets.items():
        candidate = next(
            (oe for oe, have in option_edge_sets.items() if have == wanted and oe not in used_edges),
            None,
        )
        if candidate is None:
            match.conflicts.append(
                Conflict(
                    "edge_adjacent_faces_mismatch",
                    option_label,
                    [se],
                    [],
                    sorted(wanted),
                    None,
                    f"空间边 {se} 应邻接面 {sorted(wanted)}，选项中没有这样的空间边",
                )
            )
            # Boundary edges that should pair are precisely the stem net edges
            # in this space edge class; report them explicitly.
            match.conflicts.append(
                Conflict(
                    "edge_pair_mismatch",
                    option_label,
                    stem.space_edge_net_edges[se],
                    [],
                    "这些平面边折叠后应重合",
                    "无法对应",
                    f"本应重合的平面边无法对应：{stem.space_edge_net_edges[se]}",
                )
            )
        else:
            used_edges.add(candidate)
            match.space_edge_map[se] = candidate

    # Pattern orientation after aligning the smallest common face.
    if labels:
        ref_label = labels[0]
        s_ref = _face_by_label(stem, ref_label)
        o_ref = _face_by_label(option, ref_label)
        try:
            s_keys = _orientation_keys(stem, _canonical_basis(stem, s_ref))
            o_keys = _orientation_keys(option, _canonical_basis(option, o_ref))
            for lab in labels:
                if s_keys[lab] != o_keys[lab]:
                    match.conflicts.append(
                        Conflict(
                            "face_pattern_orientation_mismatch",
                            option_label,
                            [_face_by_label(stem, lab)],
                            [_face_by_label(option, lab)],
                            s_keys[lab],
                            o_keys[lab],
                            f"面 {lab} 的图案经折叠旋转后方向不一致",
                        )
                    )
        except ValueError:
            pass

    # Faces that exist only on one side.
    only_stem = {_face_label(stem, f) for f in stem.net.faces} - {
        _face_label(option, f) for f in option.net.faces
    }
    only_option = {_face_label(option, f) for f in option.net.faces} - {
        _face_label(stem, f) for f in stem.net.faces
    }
    if only_stem or only_option:
        match.conflicts.append(
            Conflict(
                "unmappable_structure",
                option_label,
                [f for lab in only_stem if (f := _face_by_label(stem, lab))],
                [f for lab in only_option if (f := _face_by_label(option, lab))],
                sorted(only_stem),
                sorted(only_option),
                "存在无法建立对应关系的面、边或顶点",
            )
        )

    # Deduplicate while preserving first-conflict order.
    unique: list[Conflict] = []
    for c in match.conflicts:
        if c.to_dict() not in [u.to_dict() for u in unique]:
            unique.append(c)
    match.conflicts = unique
    return match


def compare_nets(stem_net: Net, option_net: Net, option_label: str = "") -> AssemblyMatch:
    return compare_assemblies(fold(stem_net), fold(option_net), option_label)


def _figure_net(figure: dict[str, Any]) -> Net:
    raw = figure.get("net")
    if raw is None:
        raise ValueError(f"figure {figure.get('id')} has no structured net")
    return Net.from_dict(raw)


def check_question(doc: dict[str, Any]) -> dict[str, Any]:
    """Judge every option of a structured question document.

    ``doc`` follows the polyhedron document schema: stem[0..1], options A-D,
    ``direction`` and ``ask`` (find_correct / find_incorrect).
    """
    stem_nets = [_figure_net(f) for f in doc.get("stem", [])]
    if not stem_nets:
        raise ValueError("question has no stem figure")
    # With two stem figures use the first as the comparison base; relation
    # predicates are the same after folding for all supported directions.
    base = stem_nets[0]

    results = []
    for option in doc.get("options", []):
        label = str(option.get("label", ""))
        try:
            option_net = _figure_net(option.get("figure") or option)
            match = compare_nets(base, option_net, label)
            conflicts = [c.to_dict() for c in match.conflicts]
            ask = doc.get("ask", "find_correct")
            is_answer = (not match.is_match) if ask == "find_incorrect" else match.is_match
            results.append(
                {
                    "label": label,
                    "matches_stem": match.is_match,
                    "is_answer": is_answer,
                    "conflicts": conflicts,
                    "first_conflict": conflicts[0] if conflicts else None,
                    "common_labels": match.common_labels,
                    "space_vertex_map": match.space_vertex_map,
                    "space_edge_map": match.space_edge_map,
                }
            )
        except Exception as exc:  # a structurally unusable option is an error condition
            results.append(
                {
                    "label": label,
                    "matches_stem": False,
                    "is_answer": doc.get("ask") == "find_incorrect",
                    "error": str(exc),
                    "conflicts": [
                        Conflict(
                            "unmappable_structure",
                            label,
                            [],
                            [],
                            "可折叠结构",
                            str(exc),
                            f"选项 {label} 无法折叠或缺少结构化展开图",
                        ).to_dict()
                    ],
                    "first_conflict": {
                        "type": "unmappable_structure",
                        "option_label": label,
                        "message": f"选项 {label} 无法折叠或缺少结构化展开图",
                    },
                    "common_labels": [],
                    "space_vertex_map": {},
                    "space_edge_map": {},
                }
            )
    return {
        "direction": doc.get("direction"),
        "ask": doc.get("ask"),
        "results": results,
        "answer_options": [r["label"] for r in results if r.get("is_answer")],
    }


def explain_option(doc: dict[str, Any], option_label: str) -> dict[str, Any]:
    checked = check_question(doc)
    result = next((r for r in checked["results"] if r["label"] == option_label), None)
    if result is None:
        return {"error": f"option {option_label} not found"}
    return {
        "option_label": option_label,
        "is_answer": result.get("is_answer"),
        "matches_stem": result.get("matches_stem"),
        "first_conflict": result.get("first_conflict"),
        "all_conflicts": result.get("conflicts"),
        "conditions": "该选项与题干的空间关系一致" if result.get("matches_stem")
        else "该选项从第一个冲突开始无法与题干对应",
    }


def corresponding_element(
    stem_net: Net,
    option_net: Net,
    element_type: str,
    element_id: str,
) -> dict[str, Any]:
    """Map a stem element to the corresponding option element(s)."""
    match = compare_nets(stem_net, option_net)
    if element_type == "face":
        stem_face = stem_net.faces.get(element_id)
        if not stem_face:
            return {"element_type": element_type, "element_id": element_id, "matches": []}
        label = _face_label(match.stem, element_id)
        option_face = _face_by_label(match.option, label)
        return {
            "element_type": element_type,
            "element_id": element_id,
            "option_elements": [option_face] if option_face else [],
        }
    if element_type == "vertex":
        if element_id not in stem_net.vertices:
            return {"element_type": element_type, "element_id": element_id, "matches": []}
        sv = match.stem.space_vertices[element_id]
        ov = match.space_vertex_map.get(sv)
        if not ov:
            return {"element_type": element_type, "element_id": element_id, "matches": []}
        return {
            "element_type": element_type,
            "element_id": element_id,
            "space_vertex": sv,
            "option_elements": list(match.option.space_vertex_net_vertices[ov]),
        }
    if element_type == "edge":
        if element_id not in stem_net.edges:
            return {"element_type": element_type, "element_id": element_id, "matches": []}
        se = match.stem.space_edges[element_id]
        oe = match.space_edge_map.get(se)
        if not oe:
            return {"element_type": element_type, "element_id": element_id, "matches": []}
        return {
            "element_type": element_type,
            "element_id": element_id,
            "space_edge": se,
            "option_elements": list(match.option.space_edge_net_edges[oe]),
        }
    return {"element_type": element_type, "element_id": element_id, "matches": []}
