from __future__ import annotations

import io
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.schemas import AnalyzeResponse

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _build_minimal_pdf_bytes(text: str) -> bytes:
    """Construct a minimal valid single-page PDF byte payload purely in memory."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1")
        + stream
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_start = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for offset in offsets[1:]:
        buf.write(f"{offset:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF".encode(
            "latin-1"
        )
    )
    return buf.getvalue()


@pytest.fixture(autouse=True)
def _offline_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure API tests run deterministically offline without external LLM calls."""
    for key_var in (
        "GROQ_API_KEY",
        "EXTRA_OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "GEMINI_API_KEY",
    ):
        monkeypatch.setenv(key_var, "")
    monkeypatch.setenv("LAYER_CHAIN", "groq,extra,openrouter")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def test_health_endpoint(client: TestClient) -> None:
    """GET /health returns 200 with stateless and database='none' indicators."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "reqwise-backend"
    assert data["stateless"] is True
    assert data["database"] == "none"


def test_analyze_text_valid_and_invalid(client: TestClient) -> None:
    """POST /api/analyze returns 200 on valid brief and 422 on empty/<5 char inputs."""
    ok_resp = client.post(
        "/api/analyze",
        json={"raw_text": "Build a modern website quickly.", "project_type": "website"},
    )
    assert ok_resp.status_code == 200
    parsed = AnalyzeResponse.model_validate(ok_resp.json())
    assert parsed.meta.source_type == "text"

    for invalid_text in ("", "hi", "    "):
        bad_resp = client.post(
            "/api/analyze",
            json={"raw_text": invalid_text, "project_type": "website"},
        )
        assert bad_resp.status_code == 422


def test_analyze_file_txt_eml_pdf_and_error_codes(client: TestClient) -> None:
    """POST /api/analyze/file supports .txt/.eml/.pdf in memory and maps 400/413/422 errors."""
    txt_resp = client.post(
        "/api/analyze/file",
        files={"file": ("brief.txt", b"Need 5 pages with contact form by 15 Feb 2027.", "text/plain")},
        data={"project_type": "website"},
    )
    assert txt_resp.status_code == 200
    assert txt_resp.json()["meta"]["source_type"] == "file"
    assert "5 pages" in txt_resp.json()["raw_text"]

    eml_bytes = (
        b"From: client@example.com\r\n"
        b"To: studio@example.com\r\n"
        b"Subject: Mobile App Scope\r\n"
        b"Content-Type: text/plain; charset=\"utf-8\"\r\n\r\n"
        b"We want an iOS and Android booking app by Q2 2027.\r\n"
    )
    eml_resp = client.post(
        "/api/analyze/file",
        files={"file": ("inquiry.eml", eml_bytes, "message/rfc822")},
        data={"project_type": "mobile_app"},
    )
    assert eml_resp.status_code == 200
    assert "Subject: Mobile App Scope" in eml_resp.json()["raw_text"]
    assert "booking app" in eml_resp.json()["raw_text"]

    pdf_bytes = _build_minimal_pdf_bytes("Build 4 screens with Stripe checkout")
    pdf_resp = client.post(
        "/api/analyze/file",
        files={"file": ("scope.pdf", pdf_bytes, "application/pdf")},
        data={"project_type": "web_app"},
    )
    assert pdf_resp.status_code == 200
    assert "Build 4 screens with Stripe checkout" in pdf_resp.json()["raw_text"]

    exe_resp = client.post(
        "/api/analyze/file",
        files={"file": ("bad.exe", b"MZ1234567890", "application/octet-stream")},
    )
    assert exe_resp.status_code == 400

    max_bytes = get_settings().MAX_UPLOAD_BYTES
    oversized_resp = client.post(
        "/api/analyze/file",
        files={"file": ("huge.txt", b"a" * (max_bytes + 1), "text/plain")},
    )
    assert oversized_resp.status_code == 413

    empty_txt_resp = client.post(
        "/api/analyze/file",
        files={"file": ("blank.txt", b"   \r\n\t  ", "text/plain")},
    )
    assert empty_txt_resp.status_code == 422


def test_privacy_zero_storage_and_zero_raw_text_logging(
    client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Requests must never log raw client text or create any files inside backend/."""
    sentinel = "SECRET_CLIENT_TOKEN_9912"

    def _snapshot_backend_files() -> set[Path]:
        return {
            path
            for path in BACKEND_DIR.rglob("*")
            if path.is_file()
            and ".venv" not in path.parts
            and "__pycache__" not in path.parts
            and ".pytest_cache" not in path.parts
        }

    before_files = _snapshot_backend_files()

    with caplog.at_level(logging.DEBUG):
        text_resp = client.post(
            "/api/analyze",
            json={
                "raw_text": f"Build a modern website quickly for {sentinel}.",
                "project_type": "website",
            },
        )
        assert text_resp.status_code == 200

        file_resp = client.post(
            "/api/analyze/file",
            files={
                "file": (
                    "secret_brief.txt",
                    f"Need 5 pages for {sentinel} by 15 Feb 2027.".encode("utf-8"),
                    "text/plain",
                )
            },
            data={"project_type": "website"},
        )
        assert file_resp.status_code == 200

    after_files = _snapshot_backend_files()
    assert after_files == before_files, f"Unexpected files created: {after_files - before_files}"

    for record in caplog.records:
        message = record.getMessage()
        assert sentinel not in message
        assert sentinel not in repr(record.args)
