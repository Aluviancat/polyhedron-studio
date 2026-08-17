"""Unified programmatic interface.

GUI endpoints and AI callers must use these functions; the FastAPI router is
a thin adapter over this module.  This is the single seam where geometry,
animation, relations, verification and persistence meet.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from . import catalog, fold, parse, relations, store, verify
from .model import Decoration, Net
from .fold import FoldedAssembly


def ok(data: Any) -> dict[str, Any]:
    return {"ok": True, "data": data}


def error(message: str, detail: Any = None) -> dict[str, Any]:
    return {"ok": False, "error": message, "detail": detail}


def _net_from(model: Any) -> Net:
    if isinstance(model, Net):
        return model
    if isinstance(model, dict):
        if "faces" in model and "vertices" in model:
            return Net.from_dict(model)
        if "net" in model:
            return Net.from_dict(model["net"])
    raise ValueError("expected a net model or dict with net key")


def catalog_data() -> dict[str, Any]:
    cube = catalog.cube_nets()
    tetra = catalog.tetra_nets()
    sample_cube = catalog.sample_cube_net()
    sample_tetra = catalog.sample_tetra_net()
    return {
        "cube_nets": [
            {"id": f"cube-{i + 1}", "name": net.name, "net": net.to_dict()}
            for i, net in enumerate(cube)
        ],
        "tetra_nets": [
            {"id": f"tetra-{i + 1}", "name": net.name, "net": net.to_dict()}
            for i, net in enumerate(tetra)
        ],
        "sample_cube": {"id": "sample-cube", "net": sample_cube.to_dict()},
        "sample_tetra": {"id": "sample-tetra", "net": sample_tetra.to_dict()},
    }


def assembly_data(assembly: FoldedAssembly) -> dict[str, Any]:
    d = assembly.to_dict()
    d["relation_summary"] = relations.relation_summary(assembly)
    d["face_vertices_3d"] = {
        f: [list(p) for p in pts] for f, pts in assembly.face_vertices_3d.items()
    }
    return d


def fold_model(model: Any, frames: int = 0) -> dict[str, Any]:
    net = _net_from(model)
    assembly = fold.fold(net)
    data = assembly_data(assembly)
    data["solid_kind"] = "cube" if len(net.faces) == 6 else "tetrahedron"
    if frames >= 2:
        data["fold_keyframes"] = [k.to_dict() for k in fold.fold_keyframes(net, frames)]
        data["unfold_keyframes"] = [k.to_dict() for k in fold.unfold_keyframes(net, frames)]
    return data


def keyframes(model: Any, direction: str = "fold", frames: int = 24) -> dict[str, Any]:
    net = _net_from(model)
    frames = max(2, min(int(frames), 120))
    kf = fold.fold_keyframes(net, frames) if direction == "fold" else fold.unfold_keyframes(net, frames)
    return {"frames": [k.to_dict() for k in kf]}


def query_model(model: Any, element_type: str, element_id: str) -> dict[str, Any]:
    net = _net_from(model)
    assembly = fold.fold(net)
    result = relations.query(assembly, element_type, element_id)
    if result is None:
        return error(f"unknown {element_type}: {element_id}")
    return result


def validate_model(model: Any) -> dict[str, Any]:
    """Reject 'looks foldable but is not' imports before they become models."""
    try:
        net = _net_from(model)
        assembly = fold.fold(net)
    except Exception as exc:
        return {"valid": False, "reason": f"fold failed: {exc}", "counts": {}}

    def incident_faces(svid: str) -> set[str]:
        return {
            f.id
            for f in net.faces.values()
            if any(v in f.vertices for v in assembly.space_vertex_net_vertices[svid])
        }

    counts = {
        "faces": len(net.faces),
        "space_vertices": len(assembly.space_vertex_ids),
        "space_edges": len(assembly.space_edge_net_edges),
        "opposite_pairs": sum(len(v) for v in assembly.opposite_faces.values()) // 2,
    }
    if len(net.faces) == 6:
        valid = (
            counts["space_vertices"] == 8
            and counts["space_edges"] == 12
            and counts["opposite_pairs"] == 3
            and all(len(incident_faces(sv)) == 3 for sv in assembly.space_vertex_ids)
        )
        reason = None if valid else "not a legal cube net (vertex/edge/opposite-face counts invalid)"
    elif len(net.faces) == 4:
        valid = (
            counts["space_vertices"] == 4
            and counts["space_edges"] == 6
            and all(len(incident_faces(sv)) == 3 for sv in assembly.space_vertex_ids)
        )
        reason = None if valid else "not a legal tetrahedron net"
    else:
        valid = False
        reason = "only 6-face cube nets and 4-face tetrahedron nets are supported"
    return {"valid": valid, "reason": reason, "counts": counts}


def check_document(doc: dict[str, Any]) -> dict[str, Any]:
    try:
        return verify.check_question(doc)
    except Exception as exc:
        return error(str(exc))


def explain_document(doc: dict[str, Any], option_label: str) -> dict[str, Any]:
    try:
        return verify.explain_option(doc, option_label)
    except Exception as exc:
        return error(str(exc))


def corresponding_model(
    stem_model: Any, option_model: Any, element_type: str, element_id: str
) -> dict[str, Any]:
    try:
        return verify.corresponding_element(
            _net_from(stem_model), _net_from(option_model), element_type, element_id
        )
    except Exception as exc:
        return error(str(exc))


def sample_questions() -> list[dict[str, Any]]:
    """Built-in demonstrations covering the four directions and error marks."""
    cube = catalog.sample_cube_net()
    tetra = catalog.sample_tetra_net()
    out = [
        _sample_cube_find_correct(),
        _sample_cube_find_incorrect(),
        _sample_tetra_find_correct(),
        _sample_net_to_net(),
        _sample_solid_to_net(),
        _sample_solid_to_solid(),
    ]
    return out


def _relabel(net: Net, labels: dict[str, str], rotation_shift: int = 0) -> Net:
    clone = Net.from_dict(net.to_dict())
    for face in clone.faces.values():
        label = labels.get(face.id, face.id)
        original = face.decoration
        deco = Decoration(
            kind="svg",
            payload=original.payload if original else "",
            label=label,
            anchor={"kind": "vertex", "vertex": face.vertices[0]},
            rotation_deg=(
                float(original.rotation_deg if original else 0.0)
                + rotation_shift * 30.0
            )
            % 360.0,
        )
        face.decoration = deco
    return clone


def _figure(fid: str, net: Net) -> dict[str, Any]:
    return {"id": fid, "kind": "net", "net": net.to_dict()}


def _sample_cube_find_correct() -> dict[str, Any]:
    stem = catalog.sample_cube_net()
    labels = {"F0": "A", "F1": "B", "F2": "C", "F3": "D", "F4": "E", "F5": "F"}
    opt_correct = _relabel(catalog.sample_cube_net(), labels, 0)
    opt_wrong_rot = _relabel(catalog.sample_cube_net(), labels, 2)
    opt_wrong_swap = _relabel(catalog.sample_cube_net(), {**labels, "F1": "C", "F2": "B"}, 0)
    opt_wrong_missing = _relabel(catalog.sample_cube_net(), {**labels, "F5": "X"}, 0)
    return {
        "title": "正方体：展开图 → 立体（找正确项）",
        "direction": "net_to_solid",
        "ask": "find_correct",
        "answer": "A",
        "stem": [_figure("stem-1", stem)],
        "options": [
            {"label": "A", "figure": _figure("opt-a", opt_correct)},
            {"label": "B", "figure": _figure("opt-b", opt_wrong_rot)},
            {"label": "C", "figure": _figure("opt-c", opt_wrong_swap)},
            {"label": "D", "figure": _figure("opt-d", opt_wrong_missing)},
        ],
        "explanation": "正确项与题干展开图折叠后的相对面、顶点连接面和图案方向全部一致。",
    }


def _sample_cube_find_incorrect() -> dict[str, Any]:
    labels = {"F0": "甲", "F1": "乙", "F2": "丙", "F3": "丁", "F4": "戊", "F5": "己"}
    stem = _relabel(catalog.sample_cube_net(), labels, 0)
    wrong = _relabel(catalog.sample_cube_net(), {**labels, "F0": "乙", "F1": "甲"}, 1)
    others = [_relabel(catalog.sample_cube_net(), labels, 0) for _ in range(3)]
    return {
        "title": "正方体：找不能由题干折叠成的选项",
        "direction": "net_to_solid",
        "ask": "find_incorrect",
        "answer": "A",
        "stem": [_figure("stem-1", stem)],
        "options": [
            {"label": "A", "figure": _figure("opt-a", wrong)},
            {"label": "B", "figure": _figure("opt-b", others[0])},
            {"label": "C", "figure": _figure("opt-c", others[1])},
            {"label": "D", "figure": _figure("opt-d", others[2])},
        ],
        "explanation": "A 选项交换了甲/乙两个面的相对位置关系，折叠后空间条件不成立。",
    }


def _sample_tetra_find_correct() -> dict[str, Any]:
    stem = catalog.sample_tetra_net()
    labels = {"F0": "1", "F1": "2", "F2": "3", "F3": "4"}
    opt_correct = _relabel(catalog.sample_tetra_net(), labels, 0)
    opt_wrong = _relabel(catalog.sample_tetra_net(), {**labels, "F2": "4", "F3": "3"}, 0)
    return {
        "title": "四面体：展开图 → 立体（找正确项）",
        "direction": "net_to_solid",
        "ask": "find_correct",
        "answer": "A",
        "stem": [_figure("stem-1", stem)],
        "options": [
            {"label": "A", "figure": _figure("opt-a", opt_correct)},
            {"label": "B", "figure": _figure("opt-b", opt_wrong)},
        ],
        "explanation": "四面体每两个面都相邻，不存在相对面；重点检查顶点连接面与图案方向。",
    }


def _sample_net_to_net() -> dict[str, Any]:
    stem = catalog.sample_cube_net()
    labels = {"F0": "A", "F1": "B", "F2": "C", "F3": "D", "F4": "E", "F5": "F"}
    correct = _relabel(catalog.sample_cube_net(), labels, 0)
    wrong = _relabel(catalog.sample_cube_net(), {**labels, "F2": "D", "F3": "C"}, 0)
    return {
        "title": "正方体：展开图 ↔ 展开图（找正确项）",
        "direction": "net_to_net",
        "ask": "find_correct",
        "answer": "A",
        "stem": [_figure("stem-1", stem)],
        "options": [
            {"label": "A", "figure": _figure("opt-a", correct)},
            {"label": "B", "figure": _figure("opt-b", wrong)},
        ],
        "explanation": "两个展开图折叠后的相对面、顶点连接面和图案方向应完全一致。",
    }


def _sample_solid_to_net() -> dict[str, Any]:
    stem = catalog.sample_cube_net()
    labels = {"F0": "A", "F1": "B", "F2": "C", "F3": "D", "F4": "E", "F5": "F"}
    correct = _relabel(catalog.sample_cube_net(), labels, 0)
    wrong = _relabel(catalog.sample_cube_net(), {**labels, "F1": "E", "F4": "B"}, 0)
    return {
        "title": "正方体：立体 → 展开图（找正确项）",
        "direction": "solid_to_net",
        "ask": "find_correct",
        "answer": "A",
        "stem": [_figure("stem-1", stem)],
        "options": [
            {"label": "A", "figure": _figure("opt-a", correct)},
            {"label": "B", "figure": _figure("opt-b", wrong)},
        ],
        "explanation": "把立体重新展开后，面、边、点的对应关系必须与题干一致。",
    }


def _sample_solid_to_solid() -> dict[str, Any]:
    stem = catalog.sample_cube_net()
    labels = {"F0": "A", "F1": "B", "F2": "C", "F3": "D", "F4": "E", "F5": "F"}
    correct = _relabel(catalog.sample_cube_net(), labels, 0)
    wrong = _relabel(catalog.sample_cube_net(), {**labels, "F0": "F", "F5": "A"}, 1)
    return {
        "title": "正方体：立体 ↔ 立体（找正确项）",
        "direction": "solid_to_solid",
        "ask": "find_correct",
        "answer": "A",
        "stem": [_figure("stem-1", stem)],
        "options": [
            {"label": "A", "figure": _figure("opt-a", correct)},
            {"label": "B", "figure": _figure("opt-b", wrong)},
        ],
        "explanation": "两个立体可见面的相对位置和图案方向必须一致。",
    }


def import_question_document(
    data: bytes,
    title: str = "",
    direction: str = "",
    ask: str = "find_correct",
) -> dict[str, Any]:
    """Build a correction draft from a real printed question image.

    Detected structured nets keep their own face textures and topology; panels
    that cannot be structured yet are kept as visual-only figures.  No option
    is synthesized from the stem when a real panel exists.
    """
    result = parse.parse_question_image(data)
    figures = list(result.figures)
    visual_panels = [
        p for p in result.panels
        if not p.get("structured") and p.get("png_base64")
    ]

    def area(b: list[int]) -> int:
        return int(b[2]) * int(b[3])

    structured = sorted(figures, key=lambda f: area(f["bbox"]), reverse=True)
    visuals = sorted(visual_panels, key=lambda p: area(p["bbox"]), reverse=True)

    # Choose the stem: prefer a large structured net; use a leftmost/large
    # unparsed panel as a visual stem only when it is clearly separate (e.g.
    # solid stem on the left with net options on the right).
    stem_figure: dict[str, Any] | None = None
    option_candidates: list[dict[str, Any]] = []
    if structured and visuals:
        max_struct = area(structured[0]["bbox"])
        max_visual = area(visuals[0]["bbox"])
        struct_min_x = min(f["bbox"][0] for f in structured)
        visual_left = visuals[0]["bbox"][0]
        if max_visual >= max_struct * 0.45 and visual_left + visuals[0]["bbox"][2] < struct_min_x:
            stem_figure = {
                "id": "stem-1",
                "kind": "visual",
                "panel": {
                    "bbox": visuals[0]["bbox"],
                    "png_base64": visuals[0]["png_base64"],
                },
            }
            option_candidates = [{"figure": f} for f in structured]
        else:
            stem_figure = {"figure": structured[0]}
            option_candidates = [{"figure": f} for f in structured[1:]]
            option_candidates.extend({"visual": v} for v in visuals)
    elif structured:
        stem_figure = {"figure": structured[0]}
        option_candidates = [{"figure": f} for f in structured[1:]]
        option_candidates.extend({"visual": v} for v in visuals)
    elif visuals:
        stem_figure = {
            "id": "stem-1",
            "kind": "visual",
            "panel": {"bbox": visuals[0]["bbox"], "png_base64": visuals[0]["png_base64"]},
        }
        option_candidates = [{"visual": v} for v in visuals[1:]]
    else:
        return error("no structured or visual panel detected in question image", result.to_dict())

    def net_figure(item: dict[str, Any], fid: str) -> dict[str, Any]:
        fig = item["figure"]
        return {
            "id": fid,
            "kind": fig.get("kind", "cube"),
            "net": fig["net"],
            "source_bbox": fig["bbox"],
        }

    def visual_figure(item: dict[str, Any], fid: str) -> dict[str, Any]:
        return {"id": fid, "kind": "visual", "panel": item["visual"]}

    if stem_figure.get("figure") is not None:
        stem = net_figure(stem_figure, "stem-1")
        stem_kind = "net"
    else:
        stem = stem_figure
        stem_kind = "visual"

    labels = ["A", "B", "C", "D"]
    options = []
    option_kinds: list[str] = []
    for i, item in enumerate(option_candidates[:4]):
        fid = f"opt-{labels[i].lower()}"
        if item.get("figure") is not None:
            options.append({"label": labels[i], "figure": net_figure(item, fid)})
            option_kinds.append("net")
        else:
            options.append({"label": labels[i], "figure": visual_figure(item, fid)})
            option_kinds.append("visual")
    if not options:
        return error("no option panels detected", result.to_dict())

    if direction in {"net_to_solid", "solid_to_net", "net_to_net", "solid_to_solid"}:
        inferred_direction = direction
    elif stem_kind == "net" and any(k == "visual" for k in option_kinds):
        inferred_direction = "net_to_solid"
    elif stem_kind == "visual" and any(k == "net" for k in option_kinds):
        inferred_direction = "solid_to_net"
    elif stem_kind == "net":
        inferred_direction = "net_to_net"
    else:
        inferred_direction = "solid_to_solid"

    doc = {
        "title": title or f"导入题目 · {stem.get('kind', 'figure')}",
        "direction": inferred_direction,
        "ask": ask,
        "answer": None,
        "stem": [stem],
        "options": options,
        "source_panels": [
            {k: v for k, v in p.items() if k != "png_base64"}
            for p in result.panels
        ],
        "explanation": "由真实题图裁切的结构草稿；视觉面板与隐藏面仍需人工校正。",
    }
    return {
        "document": doc,
        "parse": result.to_dict(),
        "correction_required": True,
        "auto_detected": {
            "stem_kind": stem_kind,
            "structured_figures": len(structured),
            "option_structured": sum(1 for k in option_kinds if k == "net"),
            "option_visual_only": sum(1 for k in option_kinds if k == "visual"),
        },
    }


def save_document(model: Any, name: str = "", kind: str = "net", source_image: Optional[str] = None) -> dict[str, Any]:
    net = _net_from(model)
    doc_id = store.save_document(net.to_dict(), name=name, kind=kind, source_image=source_image)
    return {"id": doc_id, "status": "draft"}


def get_document(doc_id: int) -> dict[str, Any]:
    row = store.get_document(doc_id)
    if row is None:
        return error(f"document {doc_id} not found")
    return row


def list_documents(kind: Optional[str] = None) -> list[dict[str, Any]]:
    return store.list_documents(kind)


def save_question(doc: dict[str, Any], title: str = "", source_image: Optional[str] = None) -> dict[str, Any]:
    qid = store.save_question(doc, title=title, source_image=source_image)
    return {"id": qid, "status": "draft"}


def get_question(qid: int) -> dict[str, Any]:
    row = store.get_question(qid)
    if row is None:
        return error(f"question {qid} not found")
    return row


def list_questions() -> list[dict[str, Any]]:
    return store.list_questions()
