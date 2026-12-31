from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.schemas import AnalyzeResponse, AnalyzeTextRequest, HealthResponse, ProjectType
from app.security import InMemoryRateLimiter
from app.services.file_parser import (
    MAX_EXTRACTED_CHARS,
    EmptyContentError,
    FileTooLargeError,
    UnsupportedFileTypeError,
    extract_text_from_bytes,
    normalize_text,
    sanitize_filename,
)
from app.services.verifier import analyze_brief

logger = logging.getLogger("reqwise.api")

_RATE_LIMITER = InMemoryRateLimiter()
_RATE_LIMITED_PATHS: frozenset[str] = frozenset({"/api/analyze", "/api/analyze/file"})
_MULTIPART_OVERHEAD_BYTES = 65536
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "ReqWise-main" / "dist"
_RESERVED_NON_SPA_EXACT: frozenset[str] = frozenset(
    {"api", "health", "docs", "redoc", "openapi.json"}
)
_RESERVED_NON_SPA_PREFIXES: tuple[str, ...] = ("api/", "docs/")


def reset_rate_limiter() -> None:
    """Clear all recorded per-IP rate-limiter buckets (used by unit tests)."""
    _RATE_LIMITER.reset()


def _apply_security_headers(response: Response, *, path: str, enable_hsts: bool) -> None:
    """Attach baseline security headers, /api/* strict CSP/no-store, and optional HSTS."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if path == "/api" or path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
    if enable_hsts:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"


def _safe_ext_for_log(raw_filename: str) -> str:
    """Return an ASCII-safe extension string for structured request logs."""
    leaf = raw_filename.replace("\\", "/").rsplit("/", 1)[-1]
    ext = Path(leaf).suffix.lower()
    if ext and len(ext) <= 12 and ext.isascii() and ext[1:].isalnum():
        return ext
    return "none" if not ext else "invalid"


def create_app() -> FastAPI:
    """Build and configure the FastAPI application from current settings."""
    settings = get_settings()
    docs_enabled = settings.ENABLE_DOCS

    application = FastAPI(
        title="ReqWise Backend",
        version="0.1.0",
        description="Stateless, evidence-verified client requirement analysis API.",
        debug=False,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    @application.middleware("http")
    async def _security_and_rate_limit_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        runtime_settings = get_settings()
        path = request.url.path

        if request.method == "POST" and path in _RATE_LIMITED_PATHS:
            raw_content_length = request.headers.get("content-length")
            if raw_content_length is not None:
                try:
                    content_length = int(raw_content_length)
                except ValueError:
                    bad_len_resp = JSONResponse(
                        status_code=400,
                        content={"detail": "Invalid Content-Length header."},
                    )
                    _apply_security_headers(
                        bad_len_resp,
                        path=path,
                        enable_hsts=runtime_settings.ENABLE_HSTS,
                    )
                    return bad_len_resp

                max_bytes = (
                    runtime_settings.MAX_UPLOAD_BYTES + _MULTIPART_OVERHEAD_BYTES
                    if path == "/api/analyze/file"
                    else runtime_settings.MAX_ANALYZE_BODY_BYTES
                )
                if content_length > max_bytes:
                    too_large_resp = JSONResponse(
                        status_code=413,
                        content={"detail": "Request payload exceeds maximum allowed size."},
                    )
                    _apply_security_headers(
                        too_large_resp,
                        path=path,
                        enable_hsts=runtime_settings.ENABLE_HSTS,
                    )
                    return too_large_resp

            if runtime_settings.RATE_LIMIT_ENABLED:
                client_ip = (
                    request.client.host
                    if request.client and request.client.host
                    else "unknown"
                )
                allowed, retry_after = _RATE_LIMITER.check(
                    client_ip,
                    max_requests=runtime_settings.RATE_LIMIT_MAX_REQUESTS,
                    window_seconds=runtime_settings.RATE_LIMIT_WINDOW_SECONDS,
                )
                if not allowed:
                    limited_resp = JSONResponse(
                        status_code=429,
                        content={"detail": "Rate limit exceeded. Please try again later."},
                        headers={"Retry-After": str(retry_after)},
                    )
                    _apply_security_headers(
                        limited_resp,
                        path=path,
                        enable_hsts=runtime_settings.ENABLE_HSTS,
                    )
                    return limited_resp

        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error(
                "Unhandled exception method=%s path=%s exc_type=%s",
                request.method,
                path,
                type(exc).__name__,
            )
            response = JSONResponse(
                status_code=500,
                content={"detail": "Internal server error."},
            )
        _apply_security_headers(
            response,
            path=path,
            enable_hsts=runtime_settings.ENABLE_HSTS,
        )
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @application.exception_handler(Exception)
    async def _unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Return generic 500 JSON without leaking stack traces, file paths, or secrets."""
        runtime_settings = get_settings()
        logger.error(
            "Unhandled exception method=%s path=%s exc_type=%s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        error_resp = JSONResponse(
            status_code=500,
            content={"detail": "Internal server error."},
        )
        _apply_security_headers(
            error_resp,
            path=request.url.path,
            enable_hsts=runtime_settings.ENABLE_HSTS,
        )
        return error_resp

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Return service health and stateless privacy status."""
        runtime_settings = get_settings()
        chain = set(runtime_settings.layer_chain_list)
        any_llm_configured = (
            (
                "groq" in chain
                and bool(
                    runtime_settings.GROQ_API_KEY.strip()
                    and runtime_settings.GROQ_MODEL.strip()
                    and runtime_settings.GROQ_BASE_URL.strip()
                )
            )
            or (
                "extra" in chain
                and bool(
                    runtime_settings.EXTRA_OPENAI_API_KEY.strip()
                    and runtime_settings.EXTRA_OPENAI_MODEL.strip()
                    and runtime_settings.EXTRA_OPENAI_BASE_URL.strip()
                )
            )
            or (
                "openrouter" in chain
                and bool(
                    runtime_settings.OPENROUTER_API_KEY.strip()
                    and runtime_settings.OPENROUTER_MODEL.strip()
                    and runtime_settings.OPENROUTER_BASE_URL.strip()
                )
            )
            or (
                "gemini" in chain
                and bool(
                    runtime_settings.GEMINI_API_KEY.strip()
                    and runtime_settings.GEMINI_MODEL.strip()
                )
            )
        )
        return HealthResponse(
            status="ok",
            service="reqwise-backend",
            version="0.1.0",
            llm_configured=any_llm_configured,
            stateless_mode=True,
            stateless=True,
            database="none",
        )

    @application.post("/api/analyze", response_model=AnalyzeResponse)
    def analyze_text(payload: AnalyzeTextRequest) -> AnalyzeResponse:
        """Normalize raw text and execute two-pass verified requirement analysis."""
        started = time.perf_counter()
        normalized = normalize_text(payload.raw_text)
        if len(normalized) < 5:
            raise HTTPException(
                status_code=422,
                detail="raw_text must contain at least 5 characters after normalization.",
            )

        result = analyze_brief(
            normalized,
            payload.project_type,
            source_type="text",
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "POST /api/analyze status=200 char_count=%d latency_ms=%.2f fallback_mode=%s",
            len(normalized),
            latency_ms,
            result.meta.fallback_mode,
        )
        return result

    @application.post("/api/analyze/file", response_model=AnalyzeResponse)
    def analyze_file(
        file: UploadFile = File(...),
        project_type: ProjectType = Form("website"),
    ) -> AnalyzeResponse:
        """Extract text strictly in memory from .txt/.eml/.pdf and execute verified analysis."""
        started = time.perf_counter()
        runtime_settings = get_settings()
        raw_filename = file.filename or ""
        extension = _safe_ext_for_log(raw_filename)

        try:
            data = file.file.read(runtime_settings.MAX_UPLOAD_BYTES + 1)
        finally:
            file.file.close()

        try:
            safe_filename = sanitize_filename(raw_filename)
            extracted = extract_text_from_bytes(
                safe_filename,
                data,
                max_bytes=runtime_settings.MAX_UPLOAD_BYTES,
                content_type=file.content_type,
            )
        except UnsupportedFileTypeError as exc:
            logger.info(
                "POST /api/analyze/file status=400 ext=%s bytes=%d",
                extension,
                len(data),
            )
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileTooLargeError as exc:
            logger.info(
                "POST /api/analyze/file status=413 ext=%s bytes=%d",
                extension,
                len(data),
            )
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except EmptyContentError as exc:
            logger.info(
                "POST /api/analyze/file status=422 ext=%s bytes=%d",
                extension,
                len(data),
            )
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        warnings: list[str] = []
        if len(extracted) == MAX_EXTRACTED_CHARS:
            warnings.append("Extracted file text reached the 50,000-character limit.")

        result = analyze_brief(
            extracted,
            project_type,
            source_type="file",
            initial_warnings=warnings,
        )
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info(
            "POST /api/analyze/file status=200 ext=%s char_count=%d latency_ms=%.2f fallback_mode=%s",
            extension,
            len(extracted),
            latency_ms,
            result.meta.fallback_mode,
        )
        return result

    if FRONTEND_DIST.exists():
        dist_root = FRONTEND_DIST.resolve()
        assets_dir = dist_root / "assets"
        if assets_dir.is_dir():
            application.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        @application.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            """Serve built frontend files when present and fall back to index.html for SPA routes."""
            if (
                full_path in _RESERVED_NON_SPA_EXACT
                or full_path.startswith(_RESERVED_NON_SPA_PREFIXES)
            ):
                raise HTTPException(status_code=404, detail="Not found.")
            if full_path:
                candidate = (dist_root / full_path).resolve()
                if not candidate.is_relative_to(dist_root):
                    raise HTTPException(status_code=404, detail="Not found.")
                if candidate.is_file():
                    return FileResponse(candidate)
            index_file = dist_root / "index.html"
            if not index_file.is_file():
                raise HTTPException(status_code=404, detail="Frontend build not found.")
            return FileResponse(index_file)

    return application


app = create_app()
