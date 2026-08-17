"""Polyhedron Studio — standalone backend app.

Only the polyhedron router. Run with cwd=server/ so ``polyhedron`` and
``polyhedron_api`` resolve (uvicorn's --app-dir defaults to the cwd):

  cd server && .venv/bin/uvicorn main:app --port <port>
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from polyhedron_api import router as polyhedron_router


def create_app() -> FastAPI:
    app = FastAPI(
        title="Polyhedron Studio API",
        description="多面体空间训练独立后端",
        version="0.1.0",
    )
    app.include_router(polyhedron_router)
    # CORS：开发期放行前端 dev server（沿用 SH-ZF-90 origin 配置）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return app


app = create_app()
