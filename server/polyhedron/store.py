"""SQLite persistence for structured polyhedron documents.

Standalone database under the project's data/ directory (not SH-ZF-90's
learning.db); tables are created idempotently and the document payload is
one JSON text column. Paths can be overridden via POLYHEDRON_DB_PATH and
POLYHEDRON_IMAGES_DIR.
"""
from __future__ import annotations

from pathlib import Path
import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
DB_PATH = Path(os.environ.get("POLYHEDRON_DB_PATH") or _DATA_DIR / "polyhedron.db")
IMAGES_DIR = Path(os.environ.get("POLYHEDRON_IMAGES_DIR") or _DATA_DIR / "images" / "polyhedron")

SCHEMA = """
CREATE TABLE IF NOT EXISTS polyhedron_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    model_json TEXT NOT NULL,
    source_image TEXT,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS polyhedron_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT '',
    document_json TEXT NOT NULL,
    source_image TEXT,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def save_document(
    model: dict[str, Any],
    name: str = "",
    kind: str = "net",
    source_image: Optional[str] = None,
    status: str = "draft",
    doc_id: Optional[int] = None,
) -> int:
    payload = json.dumps(model, ensure_ascii=False)
    now = _now()
    conn = connect()
    try:
        if doc_id is None:
            cur = conn.execute(
                "INSERT INTO polyhedron_documents"
                "(kind,name,model_json,source_image,status,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?,?)",
                (kind, name, payload, source_image, status, now, now),
            )
            new_id = int(cur.lastrowid)
            conn.commit()
            return new_id
        cur = conn.execute(
            "UPDATE polyhedron_documents SET kind=?,name=?,model_json=?,"
            "source_image=?,status=?,updated_at=? WHERE id=?",
            (kind, name, payload, source_image, status, now, doc_id),
        )
        if cur.rowcount == 0:
            raise KeyError(f"document {doc_id} not found")
        conn.commit()
        return doc_id
    finally:
        conn.close()


def get_document(doc_id: int) -> Optional[dict[str, Any]]:
    conn = connect()
    try:
        row = conn.execute(
            "SELECT * FROM polyhedron_documents WHERE id=?", (doc_id,)
        ).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["model"] = json.loads(d.pop("model_json"))
        return d
    finally:
        conn.close()


def list_documents(kind: Optional[str] = None) -> list[dict[str, Any]]:
    conn = connect()
    try:
        if kind:
            rows = conn.execute(
                "SELECT id,kind,name,source_image,status,created_at,updated_at"
                " FROM polyhedron_documents WHERE kind=? ORDER BY id DESC",
                (kind,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id,kind,name,source_image,status,created_at,updated_at"
                " FROM polyhedron_documents ORDER BY id DESC"
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def save_question(
    document: dict[str, Any],
    title: str = "",
    source_image: Optional[str] = None,
    status: str = "draft",
    question_id: Optional[int] = None,
) -> int:
    payload = json.dumps(document, ensure_ascii=False)
    now = _now()
    conn = connect()
    try:
        if question_id is None:
            cur = conn.execute(
                "INSERT INTO polyhedron_questions"
                "(title,document_json,source_image,status,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?)",
                (title, payload, source_image, status, now, now),
            )
            new_id = int(cur.lastrowid)
            conn.commit()
            return new_id
        cur = conn.execute(
            "UPDATE polyhedron_questions SET title=?,document_json=?,source_image=?,"
            "status=?,updated_at=? WHERE id=?",
            (title, payload, source_image, status, now, question_id),
        )
        if cur.rowcount == 0:
            raise KeyError(f"question {question_id} not found")
        conn.commit()
        return question_id
    finally:
        conn.close()


def get_question(question_id: int) -> Optional[dict[str, Any]]:
    conn = connect()
    try:
        row = conn.execute(
            "SELECT * FROM polyhedron_questions WHERE id=?", (question_id,)
        ).fetchone()
        if row is None:
            return None
        d = dict(row)
        d["document"] = json.loads(d.pop("document_json"))
        return d
    finally:
        conn.close()


def list_questions() -> list[dict[str, Any]]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT id,title,source_image,status,created_at,updated_at"
            " FROM polyhedron_questions ORDER BY id DESC"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def save_asset(filename: str, data: bytes) -> str:
    """Persist an imported asset and return its web path."""
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    safe = Path(filename).name
    path = IMAGES_DIR / safe
    path.write_bytes(data)
    return f"/api/images/polyhedron/{safe}"
