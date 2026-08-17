"""AI-facing CLI entry: ``python -m polyhedron <command>``.

HTTP endpoints and this CLI both delegate to ``service.py``, so GUI and AI
consume the same geometry/topology results.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import parse, service


def _load_model_arg(value: str) -> dict[str, Any]:
    path = Path(value)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if value in {"sample-cube", "sample-tetra"}:
        from . import catalog
        net = catalog.sample_cube_net() if value == "sample-cube" else catalog.sample_tetra_net()
        return net.to_dict()
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        raise SystemExit(f"model not found or invalid json: {value}")


def _print(result: Any) -> None:
    print(json.dumps(result, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m polyhedron")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("catalog", help="list built-in nets and samples")

    fp = sub.add_parser("fold", help="fold a net model")
    fp.add_argument("model")
    fp.add_argument("--frames", type=int, default=0)

    qp = sub.add_parser("query", help="query face/edge/vertex relations")
    qp.add_argument("model")
    qp.add_argument("element_type", choices=["face", "edge", "vertex"])
    qp.add_argument("element_id")

    cp = sub.add_parser("check", help="judge all options of a question document")
    cp.add_argument("document")

    ep = sub.add_parser("explain", help="explain one option")
    ep.add_argument("document")
    ep.add_argument("option")

    ip = sub.add_parser("import", help="import a printed net image")
    ip.add_argument("image")
    ip.add_argument("--kind", choices=["auto", "cube", "tetra", "question"], default="auto")

    args = p.parse_args(argv)
    if args.command == "catalog":
        _print(service.catalog_data())
    elif args.command == "fold":
        model = _load_model_arg(args.model)
        _print(service.fold_model(model, frames=args.frames))
    elif args.command == "query":
        model = _load_model_arg(args.model)
        result = service.query_model(model, args.element_type, args.element_id)
        _print(result)
    elif args.command == "check":
        doc = json.loads(Path(args.document).read_text(encoding="utf-8")) if Path(args.document).exists() else json.loads(args.document)
        _print(service.check_document(doc))
    elif args.command == "explain":
        doc = json.loads(Path(args.document).read_text(encoding="utf-8")) if Path(args.document).exists() else json.loads(args.document)
        _print(service.explain_document(doc, args.option))
    elif args.command == "import":
        if args.kind == "question":
            result = parse.parse_question_image(args.image)
        else:
            result = parse.parse_net_image(args.image, kind=args.kind)
        _print(result.to_dict())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
