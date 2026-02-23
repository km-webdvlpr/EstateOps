from __future__ import annotations

import json
import logging
import time
import uuid
from collections import Counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("estateops.api")
error_counter: Counter[str] = Counter()


def _request_id(request: Request) -> str:
    rid = getattr(request.state, "request_id", None)
    return rid or "unknown"


def register_observability(app: FastAPI) -> None:
    logging.basicConfig(level=logging.INFO)

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        request_id = request.headers.get("x-request-id", "") or str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()

        response = await call_next(request)

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        status_code = response.status_code
        if status_code >= 400:
            key = f"{request.method} {request.url.path} {status_code}"
            error_counter[key] += 1

        logger.info(
            json.dumps(
                {
                    "event": "http_request",
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "error_count_total": sum(error_counter.values()),
                }
            )
        )
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail if isinstance(exc.detail, dict) else {"error": "http_error", "detail": str(exc.detail)}
        payload = {
            "error": detail.get("error", "http_error"),
            "detail": detail.get("detail"),
            "request_id": _request_id(request),
        }
        return JSONResponse(status_code=exc.status_code, content=payload)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        payload = {
            "error": "validation_error",
            "detail": exc.errors(),
            "request_id": _request_id(request),
        }
        return JSONResponse(status_code=422, content=payload)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, _exc: Exception):
        payload = {
            "error": "internal_error",
            "detail": "Internal server error.",
            "request_id": _request_id(request),
        }
        return JSONResponse(status_code=500, content=payload)
