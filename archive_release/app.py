"""Local workbench HTTP API."""
import os
from pathlib import Path
from typing import TypeVar

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .domain import Advance, Decision, Packet
from .model import configured_model
from .store import Conflict, Store

Body = TypeVar("Body", bound=BaseModel)


async def parse(request: Request, schema: type[Body]) -> Body:
    if request.headers.get("content-type", "").split(";")[0].lower() != "application/json":
        raise HTTPException(415, "Use application/json.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 36_000:
            raise HTTPException(413, "Packet exceeds the byte limit.")
    try:
        return schema.model_validate_json(data)
    except ValidationError as exc:
        errors = exc.errors(include_input=False, include_context=False, include_url=False)
        raise HTTPException(422, errors) from exc


def create_app(db_path=None, adapter=None):
    app = FastAPI(title="Archive Release", version="1.0.0")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    store = Store(db_path or os.environ.get("ARCHIVE_DB", "archive.sqlite"))
    model = adapter or configured_model()

    @app.middleware("http")
    async def local_controls(request, call_next):
        if request.method == "POST":
            origin = request.headers.get("origin")
            expected = f"{request.url.scheme}://{request.headers.get('host')}"
            if (origin and origin != expected) or request.headers.get("x-archive-action") != "1":
                return JSONResponse({"detail": "Action requires a local workbench request."}, 403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        if not request.url.path.startswith("/docs"):
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
            )
        return response

    @app.exception_handler(KeyError)
    async def missing(_request, _exc):
        return JSONResponse({"detail": "Case not found."}, 404)

    @app.exception_handler(Conflict)
    async def conflict(_request, exc):
        return JSONResponse({"detail": str(exc)}, 409)

    @app.get("/api/config")
    def configuration():
        return {"model": model.label}

    @app.get("/api/cases")
    def cases():
        return store.list()

    @app.post("/api/cases", status_code=201)
    async def ingest(request: Request):
        packet = await parse(request, Packet)
        return await run_in_threadpool(store.create, packet, model.label)

    @app.get("/api/cases/{case_id}")
    def case(case_id: str):
        return store.get(case_id)

    @app.post("/api/cases/{case_id}/advance")
    async def advance(case_id: str, request: Request):
        command = await parse(request, Advance)
        return await run_in_threadpool(store.advance, case_id, model, command.stage)

    @app.post("/api/cases/{case_id}/decision")
    async def decide(case_id: str, request: Request):
        decision = await parse(request, Decision)
        return await run_in_threadpool(store.decide, case_id, decision)

    app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True), name="workbench")
    return app
