from __future__ import annotations

import html
import re
import threading
import time
from collections import deque

_MAX_IP_BUCKETS = 10000

_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_BLOCKED_CONTAINER_TAGS: tuple[str, ...] = (
    "script",
    "style",
    "iframe",
    "object",
    "embed",
    "svg",
    "math",
)
_HTML_TAG_RE = re.compile(r"</?[a-zA-Z!/?][^>]*>?")
_DANGEROUS_SCHEME_RE = re.compile(
    r"(?i)\b(?:j\s{0,4}a\s{0,4}v\s{0,4}a|v\s{0,4}b)\s{0,4}s\s{0,4}c\s{0,4}r\s{0,4}"
    r"i\s{0,4}p\s{0,4}t\s{0,4}(?::|&#0*58;?|&#x0*3a;?)"
    r"|\bd\s{0,4}a\s{0,4}t\s{0,4}a\s{0,4}(?::|&#0*58;?|&#x0*3a;?)\s{0,4}"
    r"(?:text/html|application/|image/svg)"
)
_INLINE_EVENT_HANDLER_RE = re.compile(r"(?i)\b(on[a-z]{2,24})\s*=")
_SCHEME_PREFIX_CHECK_RE = re.compile(r"^(?:javascript|vbscript|data)\s*:", re.IGNORECASE)
_SPACE_STRIP_RE = re.compile(r"\s+")


def _strip_blocked_container_blocks(text: str) -> str:
    """Remove dangerous HTML container blocks in linear time without backtracking regexes."""
    result = text
    for tag in _BLOCKED_CONTAINER_TAGS:
        open_token = f"<{tag}"
        close_token = f"</{tag}"
        out: list[str] = []
        pos = 0
        lowered = result.lower()
        n = len(result)
        while pos < n:
            start = lowered.find(open_token, pos)
            if start < 0:
                out.append(result[pos:])
                break
            next_idx = start + len(open_token)
            if next_idx < n and not (result[next_idx].isspace() or result[next_idx] in {">", "/"}):
                out.append(result[pos:next_idx])
                pos = next_idx
                continue
            out.append(result[pos:start])
            close_start = lowered.find(close_token, next_idx)
            if close_start < 0:
                pos = n
                break
            close_end = result.find(">", close_start + len(close_token))
            pos = n if close_end < 0 else close_end + 1
        result = "".join(out)
    return result


def _sanitize_markdown_links(text: str) -> str:
    """Replace dangerous URI schemes inside Markdown link destinations in linear time."""
    out: list[str] = []
    pos = 0
    n = len(text)
    while pos < n:
        bracket_start = text.find("[", pos)
        if bracket_start < 0:
            out.append(text[pos:])
            break
        bracket_end = text.find("]", bracket_start + 1)
        if bracket_end < 0 or bracket_end + 1 >= n or text[bracket_end + 1] != "(":
            out.append(text[pos : bracket_start + 1])
            pos = bracket_start + 1
            continue

        depth = 1
        idx = bracket_end + 2
        while idx < n and depth > 0:
            ch = text[idx]
            if ch == "\n":
                break
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            idx += 1

        if depth != 0:
            out.append(text[pos : bracket_end + 2])
            pos = bracket_end + 2
            continue

        out.append(text[pos:bracket_start])
        label = text[bracket_start + 1 : bracket_end]
        target = text[bracket_end + 2 : idx]
        decoded = _SPACE_STRIP_RE.sub("", html.unescape(target).strip("<> \t\r\n"))
        if _SCHEME_PREFIX_CHECK_RE.match(decoded):
            out.append(f"[{label}](#blocked)")
        else:
            out.append(text[bracket_start : idx + 1])
        pos = idx + 1

    return "".join(out)


def sanitize_output_text(text: str) -> str:
    """Neutralize raw HTML/scripts, inline event handlers, and dangerous URIs in output text."""
    if not text:
        return text

    cleaned = _CONTROL_CHARS_RE.sub("", text)
    for _ in range(5):
        updated = _strip_blocked_container_blocks(cleaned)
        updated = _HTML_TAG_RE.sub("", updated)
        if updated == cleaned:
            break
        cleaned = updated

    cleaned = cleaned.replace("<", "&lt;").replace(">", "&gt;")
    cleaned = _sanitize_markdown_links(cleaned)
    cleaned = _DANGEROUS_SCHEME_RE.sub("[blocked-uri]:", cleaned)
    cleaned = _INLINE_EVENT_HANDLER_RE.sub(r"\1:", cleaned)
    return cleaned


class InMemoryRateLimiter:
    """Thread-safe stdlib sliding-window per-IP rate limiter with bounded bucket memory."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def check(
        self,
        client_key: str,
        *,
        max_requests: int,
        window_seconds: float,
    ) -> tuple[bool, int]:
        """Record a request if under quota; return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - window_seconds

        with self._lock:
            if len(self._buckets) > _MAX_IP_BUCKETS and client_key not in self._buckets:
                stale_keys = [
                    key
                    for key, timestamps in self._buckets.items()
                    if not timestamps or timestamps[-1] <= cutoff
                ]
                for key in stale_keys:
                    self._buckets.pop(key, None)
                if len(self._buckets) > _MAX_IP_BUCKETS:
                    oldest_key = next(iter(self._buckets))
                    self._buckets.pop(oldest_key, None)

            bucket = self._buckets.setdefault(client_key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0

    def reset(self) -> None:
        """Clear all recorded per-IP timestamps (for deterministic unit testing)."""
        with self._lock:
            self._buckets.clear()
