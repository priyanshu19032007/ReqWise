from __future__ import annotations

import email
import email.policy
import html
import io
import re
import unicodedata
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".txt", ".eml", ".pdf"})
ALLOWED_MIME_TYPES_BY_EXT: dict[str, frozenset[str]] = {
    ".txt": frozenset({"", "text/plain", "application/octet-stream"}),
    ".eml": frozenset(
        {"", "message/rfc822", "text/plain", "application/eml", "application/octet-stream"}
    ),
    ".pdf": frozenset({"", "application/pdf", "application/x-pdf", "application/octet-stream"}),
}
MIN_EXTRACTED_CHARS: int = 5
MAX_EXTRACTED_CHARS: int = 50000
MAX_PDF_PAGES: int = 100
MAX_EML_PARTS: int = 50
_SAFE_EXT_RE = re.compile(r"^\.[a-z0-9]{1,12}$")

_CRLF_OR_CR_RE = re.compile(r"\r\n|\r")
_HORIZONTAL_SPACE_RE = re.compile(r"[ \t]{2,}")
_TRAILING_LINE_SPACE_RE = re.compile(r"[ \t]+\n")
_EXCESS_BLANK_LINES_RE = re.compile(r"\n(?:[ \t]*\n){2,}")
_HTML_BLOCK_TAGS: frozenset[str] = frozenset(
    {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}
)
_HTML_CELL_TAGS: frozenset[str] = frozenset({"td", "th"})
_HTML_SKIP_TAGS: frozenset[str] = frozenset({"script", "style", "head"})


class FileParserError(Exception):
    """Base error for in-memory file parsing failures."""


class UnsupportedFileTypeError(FileParserError):
    """Raised when an uploaded filename extension is not .txt, .eml, or .pdf."""


class FileTooLargeError(FileParserError):
    """Raised when uploaded file bytes exceed the configured size limit."""


class EmptyContentError(FileParserError):
    """Raised when extracted normalized text is empty or below minimum length."""


class _HTMLTextExtractor(HTMLParser):
    """Stdlib HTML-to-text extractor for HTML-only .eml bodies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self._chunks: list[str] = []
        self._skip_depth: int = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower = tag.lower()
        if lower in _HTML_SKIP_TAGS:
            self._skip_depth += 1
        elif self._skip_depth == 0 and lower in _HTML_BLOCK_TAGS:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in _HTML_SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif self._skip_depth == 0 and lower in _HTML_BLOCK_TAGS:
            self._chunks.append("\n")
        elif self._skip_depth == 0 and lower in _HTML_CELL_TAGS:
            self._chunks.append(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(data)

    def handle_entityref(self, name: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(html.unescape(f"&{name};"))

    def handle_charref(self, name: str) -> None:
        if self._skip_depth == 0:
            self._chunks.append(html.unescape(f"&#{name};"))

    def get_text(self) -> str:
        return "".join(self._chunks)


def normalize_text(text: str) -> str:
    """Normalize line endings, NBSP/zero-width chars, excess spaces, and blank lines."""
    cleaned = text.replace("\x00", "").replace("\u200b", "").replace("\ufeff", "")
    cleaned = cleaned.replace("\u00a0", " ")
    cleaned = _CRLF_OR_CR_RE.sub("\n", cleaned)
    cleaned = _TRAILING_LINE_SPACE_RE.sub("\n", cleaned)
    cleaned = _HORIZONTAL_SPACE_RE.sub(" ", cleaned)
    cleaned = _EXCESS_BLANK_LINES_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def sanitize_filename(filename: str) -> str:
    """Strip directory paths and reject control characters or path-traversal attempts."""
    raw = filename or ""
    if any(ord(ch) < 32 or ch == "\x7f" for ch in raw):
        raise UnsupportedFileTypeError("Invalid filename.")
    if ".." in raw:
        raise UnsupportedFileTypeError("Invalid filename.")

    normalized = raw.replace("\\", "/")
    parts = [part for part in normalized.split("/") if part]
    basename = parts[-1].strip() if parts else ""
    if not basename or basename in {".", ".."}:
        raise UnsupportedFileTypeError("Invalid filename.")
    return basename[:255]


def _safe_extension_label(extension: str) -> str:
    """Return a clean extension label safe for error messages."""
    if _SAFE_EXT_RE.match(extension):
        return extension
    return "invalid"


def _decode_bytes(raw: bytes, charset: str | None = None) -> str:
    """Decode raw bytes safely without raising on legacy encodings."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        try:
            return raw.decode("utf-16")
        except UnicodeDecodeError:
            pass
    candidates: list[str] = []
    if charset:
        candidates.append(charset)
    candidates.extend(("utf-8-sig", "cp1252"))
    for encoding in candidates:
        try:
            return raw.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def _html_to_text(html_body: str) -> str:
    """Convert an HTML email body into plain text using stdlib HTMLParser."""
    parser = _HTMLTextExtractor()
    parser.feed(html_body)
    parser.close()
    return html.unescape(parser.get_text())


def _extract_email_part_text(part: EmailMessage) -> str:
    """Extract decoded text from a single EmailMessage leaf part."""
    content_type = part.get_content_type()
    try:
        content = part.get_content()
    except (LookupError, UnicodeDecodeError, ValueError):
        payload = part.get_payload(decode=True)
        if not isinstance(payload, (bytes, bytearray)):
            return ""
        content = _decode_bytes(bytes(payload), part.get_content_charset())

    if not isinstance(content, str):
        return ""
    if content_type == "text/html":
        return _html_to_text(content)
    return content


def _extract_eml_text(data: bytes) -> str:
    """Parse an .eml byte payload strictly in memory using stdlib email."""
    message = email.message_from_bytes(data, policy=email.policy.default)
    sections: list[str] = []

    subject = message.get("Subject")
    if isinstance(subject, str) and subject.strip():
        sections.append(f"Subject: {subject.strip()}")

    body_text = ""
    if isinstance(message, EmailMessage):
        preferred = message.get_body(preferencelist=("plain", "html"))
        if preferred is not None:
            body_text = _extract_email_part_text(preferred)

    if not body_text.strip():
        fallback_parts: list[str] = []
        total_chars = 0
        for part_count, part in enumerate(message.walk(), start=1):
            if part_count > MAX_EML_PARTS or total_chars >= MAX_EXTRACTED_CHARS * 2:
                break
            if part.is_multipart() or part.get_content_disposition() == "attachment":
                continue
            if part.get_content_type() in {"text/plain", "text/html"}:
                extracted = _extract_email_part_text(part)
                if extracted.strip():
                    fallback_parts.append(extracted)
                    total_chars += len(extracted)
        body_text = "\n\n".join(fallback_parts)

    if body_text.strip():
        sections.append(body_text)
    return "\n\n".join(sections)


def _extract_pdf_text(data: bytes) -> str:
    """Extract text from a PDF byte payload strictly in memory via io.BytesIO and pypdf."""
    if b"%PDF-" not in data[:1024]:
        raise EmptyContentError("Uploaded file content does not match valid PDF format.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            decrypt_result = reader.decrypt("")
            if decrypt_result == 0:
                raise EmptyContentError("Encrypted PDF cannot be read without a password.")
        pages: list[str] = []
        total_chars = 0
        for page_num, page in enumerate(reader.pages, start=1):
            if page_num > MAX_PDF_PAGES or total_chars >= MAX_EXTRACTED_CHARS * 2:
                break
            raw_page_text = page.extract_text() or ""
            page_text = unicodedata.normalize("NFKC", raw_page_text)
            if page_text:
                pages.append(page_text)
                total_chars += len(page_text)
    except EmptyContentError:
        raise
    except (PdfReadError, ValueError, RuntimeError, OSError) as exc:
        raise EmptyContentError("Could not extract readable text from the PDF file.") from exc
    return "\n\n".join(pages)


def extract_text_from_bytes(
    filename: str,
    data: bytes,
    max_bytes: int = 15728640,
    content_type: str | None = None,
) -> str:
    """Validate size/type/MIME, extract text strictly in memory, normalize, and bound chars."""
    if len(data) > max_bytes:
        raise FileTooLargeError(
            f"Uploaded file size ({len(data)} bytes) exceeds the {max_bytes}-byte limit."
        )

    safe_name = sanitize_filename(filename)
    extension = Path(safe_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        ext_label = _safe_extension_label(extension) if extension else "none"
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{ext_label}'. Allowed types: {allowed}."
        )

    if content_type is not None:
        normalized_mime = content_type.split(";", 1)[0].strip().lower()
        allowed_mimes = ALLOWED_MIME_TYPES_BY_EXT[extension]
        if normalized_mime not in allowed_mimes:
            raise UnsupportedFileTypeError(
                f"Unsupported MIME type for '{extension}' upload."
            )

    if extension == ".txt":
        raw_text = _decode_bytes(data)
    elif extension == ".eml":
        raw_text = _extract_eml_text(data)
    else:
        raw_text = _extract_pdf_text(data)

    normalized = normalize_text(raw_text)
    if len(normalized) < MIN_EXTRACTED_CHARS:
        raise EmptyContentError(
            f"Extracted text is shorter than the minimum {MIN_EXTRACTED_CHARS} characters."
        )

    if len(normalized) > MAX_EXTRACTED_CHARS:
        return normalized[:MAX_EXTRACTED_CHARS]
    return normalized
