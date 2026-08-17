"""FastAPI router for the polyhedron training tool.

Every endpoint is a thin adapter over ``polyhedron.service`` so the GUI and
AI callers share the same geometry/topology truth.
"""
from __future__ import annotations

from typing import Any, Optional
import io

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from polyhedron import parse, service

router = APIRouter(prefix="/api/polyhedron", tags=["polyhedron"])


class ModelBody(BaseModel):
    model: dict[str, Any]
    frames: int = 0


class KeyframesBody(BaseModel):
    model: dict[str, Any]
    direction: str = "fold"
    frames: int = 24


class QueryBody(BaseModel):
    model: dict[str, Any]
    element_type: str
    element_id: str


class DocumentBody(BaseModel):
    model: dict[str, Any]
    name: str = ""
    kind: str = "net"
    source_image: Optional[str] = None


class QuestionBody(BaseModel):
    document: dict[str, Any]
    title: str = ""
    source_image: Optional[str] = None


class CorrespondBody(BaseModel):
    stem_model: dict[str, Any]
    option_model: dict[str, Any]
    element_type: str
    element_id: str


def _require_ok(result: dict[str, Any]) -> dict[str, Any]:
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result)
    return result["data"]


@router.get("/catalog")
def get_catalog() -> dict[str, Any]:
    return service.ok(service.catalog_data())


@router.post("/validate")
def validate_model(body: ModelBody) -> dict[str, Any]:
    try:
        return service.ok(service.validate_model(body.model))
    except Exception as exc:
        return service.error(str(exc))


@router.post("/fold")
def fold_model(body: ModelBody) -> dict[str, Any]:
    try:
        return service.ok(service.fold_model(body.model, frames=body.frames))
    except Exception as exc:
        return service.error(str(exc))


@router.post("/keyframes")
def keyframes(body: KeyframesBody) -> dict[str, Any]:
    try:
        return service.ok(service.keyframes(body.model, body.direction, body.frames))
    except Exception as exc:
        return service.error(str(exc))


@router.post("/query")
def query(body: QueryBody) -> dict[str, Any]:
    try:
        result = service.query_model(body.model, body.element_type, body.element_id)
        return service.ok(result) if result.get("element_type") else result
    except Exception as exc:
        return service.error(str(exc))


@router.post("/check")
def check(body: QuestionBody) -> dict[str, Any]:
    result = service.check_document(body.document)
    return result if result.get("ok") is False else service.ok(result)


@router.post("/correspond")
def correspond(body: CorrespondBody) -> dict[str, Any]:
    try:
        return service.ok(
            service.corresponding_model(
                body.stem_model, body.option_model, body.element_type, body.element_id
            )
        )
    except Exception as exc:
        return service.error(str(exc))


@router.post("/import-question")
async def import_question(
    file: UploadFile = File(...),
    title: str = Form(""),
    direction: str = Form("net_to_solid"),
    ask: str = Form("find_correct"),
    save: bool = Form(False),
) -> dict[str, Any]:
    try:
        data = await file.read()
        result = service.import_question_document(data, title, direction, ask)
        if result.get("ok") is False:
            return result
        if save:
            qid = service.save_question(
                result["document"], title=title or file.filename or "导入题目"
            )["id"]
            result["saved_question_id"] = qid
        return service.ok(result)
    except Exception as exc:
        return service.error(str(exc))


@router.get("/samples")
def samples() -> dict[str, Any]:
    return service.ok(service.sample_questions())


@router.post("/import")
async def import_image(
    file: UploadFile = File(...),
    mode: str = Form("auto"),
    save: bool = Form(False),
) -> dict[str, Any]:
    try:
        data = await file.read()
        if mode == "cube":
            result = parse.parse_cube_net_image(data)
        elif mode == "question":
            result = parse.parse_question_image(data)
        else:
            result = parse.parse_net_image(data, kind="auto")
        payload = result.to_dict()
        if save and result.net is not None:
            doc_id = service.save_document(result.net, name=file.filename or "import")["id"]
            payload["saved_document_id"] = doc_id
        return service.ok(payload)
    except Exception as exc:
        return service.error(str(exc))


@router.get("/documents")
def list_documents(kind: Optional[str] = None) -> dict[str, Any]:
    return service.ok(service.list_documents(kind))


@router.post("/documents")
def save_document(body: DocumentBody) -> dict[str, Any]:
    try:
        return service.ok(
            service.save_document(
                body.model, name=body.name, kind=body.kind, source_image=body.source_image
            )
        )
    except Exception as exc:
        return service.error(str(exc))


@router.get("/documents/{doc_id}")
def get_document(doc_id: int) -> dict[str, Any]:
    result = service.get_document(doc_id)
    return result if result.get("ok") is False else service.ok(result)


@router.put("/documents/{doc_id}")
def update_document(doc_id: int, body: DocumentBody) -> dict[str, Any]:
    try:
        return service.ok(
            service.save_document(
                body.model,
                name=body.name,
                kind=body.kind,
                source_image=body.source_image,
                doc_id=doc_id,
            )
        )
    except Exception as exc:
        return service.error(str(exc))


@router.get("/questions")
def list_questions() -> dict[str, Any]:
    return service.ok(service.list_questions())


@router.post("/questions")
def save_question(body: QuestionBody) -> dict[str, Any]:
    try:
        return service.ok(
            service.save_question(
                body.document, title=body.title, source_image=body.source_image
            )
        )
    except Exception as exc:
        return service.error(str(exc))


@router.get("/questions/{question_id}")
def get_question(question_id: int) -> dict[str, Any]:
    result = service.get_question(question_id)
    return result if result.get("ok") is False else service.ok(result)


@router.get("/questions/{question_id}/explain")
def explain_question(question_id: int, option: str) -> dict[str, Any]:
    row = service.get_question(question_id)
    if row.get("ok") is False:
        return row
    document = row["document"]
    return service.ok(service.explain_document(document, option))
