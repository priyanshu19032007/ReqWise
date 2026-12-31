from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache

from google import genai
from google.genai import types
from pydantic import ValidationError

from app.rules.regex_backup import extract_regex_findings
from app.rules.vague_lexicon import (
    extract_tbd_subjects,
    has_tbd_marker,
    split_clauses_with_spans,
)
from app.schemas import (
    LayerPatchPayload,
    LLMConfirmedCandidate,
    LLMDeliverableCandidate,
    LLMExtractionPayload,
    LLMUnclearCandidate,
    ProjectType,
)

logger = logging.getLogger("reqwise.llm_reader")

MAX_LLM_RETRIES: int = 2

# Concrete deterministic feature keywords used only during offline/error fallback.
_FALLBACK_FEATURE_PATTERNS: tuple[tuple[re.Pattern[str], str, str, str], ...] = (
    (
        re.compile(r"(?i)\b(?:stripe|razorpay|paypal|checkout|payment\s+gateway)\b"),
        "Payment Integration",
        "core_features",
        "Payment or checkout integration requested",
    ),
    (
        re.compile(r"(?i)\b(?:contact\s+form|lead\s+form|inquiry\s+form|signup\s+form)\b"),
        "Lead / Contact Form",
        "core_features",
        "Interactive form submission requested",
    ),
    (
        re.compile(r"(?i)\b(?:login|sign[\s-]?up|oauth|sso|authentication|user\s+accounts?)\b"),
        "User Authentication",
        "core_features",
        "User authentication / account system requested",
    ),
    (
        re.compile(r"(?i)\b(?:admin\s+panel|admin\s+dashboard|analytics\s+dashboard|dashboard)\b"),
        "Admin / Dashboard View",
        "pages_scope",
        "Dedicated dashboard or admin view requested",
    ),
    (
        re.compile(r"(?i)\b(?:booking\s+system|appointment\s+booking|calendar\s+sync)\b"),
        "Booking & Scheduling",
        "core_features",
        "Appointment or booking flow requested",
    ),
    (
        re.compile(r"(?i)\b(?:cms|wordpress|webflow|shopify|blog\s+section)\b"),
        "CMS / Content Platform",
        "content_owner",
        "Content management platform or blog capability requested",
    ),
    (
        re.compile(r"(?i)\b(?:push\s+notifications?|email\s+notifications?|sms\s+alerts?)\b"),
        "Notifications System",
        "core_features",
        "User notification delivery requested",
    ),
    (
        re.compile(r"(?i)\b(?:seo\s+optimization|wcag|lighthouse|ssl|vercel|aws|netlify)\b"),
        "Deployment / Quality Target",
        "definition_of_done",
        "Concrete deployment or quality target stated",
    ),
)


class GeminiRateLimitError(Exception):
    """Raised when Gemini returns a quota or 429 rate-limit response."""


class GeminiValidationFailedError(Exception):
    """Raised when Gemini output fails Pydantic validation after all retries."""


@dataclass(frozen=True, slots=True)
class LLMReadResult:
    """Result returned by Pass 1 reader / relay including fallback and layer telemetry."""

    payload: LLMExtractionPayload
    model: str | None
    fallback_mode: bool
    llm_retries_used: int
    warning: str | None = None
    layer_mode: str = "relay"
    layers_executed: list[str] = field(default_factory=list)
    layers_skipped: list[str] = field(default_factory=list)
    layer_trace: list[dict[str, str | int]] = field(default_factory=list)
    change_log: list[dict[str, str | int]] = field(default_factory=list)
    pii_masked_count: int = 0
    relay_demoted_quotes: frozenset[str] = frozenset()
    relay_demoted_count: int = 0


@lru_cache(maxsize=4)
def _get_genai_client(api_key: str, timeout_ms: int) -> genai.Client:
    """Lazily construct and cache a google-genai Client singleton with request timeout."""
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )


def strip_code_fences(raw: str) -> str:
    """Strip optional outer Markdown JSON code fences in linear time."""
    stripped = raw.strip()
    if not stripped.startswith("```"):
        return stripped
    first_newline = stripped.find("\n")
    if first_newline < 0:
        return stripped
    opening = stripped[3:first_newline].strip().lower()
    if opening not in {"", "json"}:
        return stripped
    body = stripped[first_newline + 1 :]
    if not body.rstrip().endswith("```"):
        return stripped
    closing_idx = body.rfind("```")
    return body[:closing_idx].strip()


def _infer_tbd_category(subject_text: str) -> str:
    """Infer a baseline category for a subject phrase extracted from a TBD clause."""
    low = subject_text.lower()
    if any(kw in low for kw in ("timeline", "deadline", "schedule", "date", "launch")):
        return "timeline_deadline"
    if any(kw in low for kw in ("content", "copy", "logo", "image", "asset", "brand")):
        return "content_owner"
    if any(
        kw in low
        for kw in (
            "host",
            "domain",
            "deploy",
            "ssl",
            "dns",
            "ci/cd",
            "cicd",
            "handoff",
            "handover",
            "qa",
            "test",
            "policy",
            "rule",
            "terms",
            "sla",
        )
    ):
        return "definition_of_done"
    if any(kw in low for kw in ("page", "screen", "layout", "design", "ui", "menu")):
        return "pages_scope"
    return "core_features"


def _deterministic_fallback_extract(raw_text: str) -> LLMExtractionPayload:
    """Deterministic offline extractor splitting clauses so TBD features route to unclear."""
    _, backup_candidates = extract_regex_findings(raw_text)
    clauses = split_clauses_with_spans(raw_text)
    tbd_spans = [(c_start, c_end) for c_start, c_end, c_text in clauses if has_tbd_marker(c_text)]

    def _in_tbd_clause(start_idx: int, end_idx: int) -> bool:
        return any(max(start_idx, ts) < min(end_idx, te) for ts, te in tbd_spans)

    confirmed: list[LLMConfirmedCandidate] = []
    unclear: list[LLMUnclearCandidate] = []
    deliverables: list[LLMDeliverableCandidate] = []
    seen_confirmed_spans: list[tuple[int, int]] = []
    seen_unclear_spans: list[tuple[int, int]] = []

    for item in backup_candidates:
        if _in_tbd_clause(item.start_idx, item.end_idx):
            seen_unclear_spans.append((item.start_idx, item.end_idx))
            unclear.append(
                LLMUnclearCandidate(
                    title=item.title,
                    category=item.category,
                    reason="Requirement mentioned inside an unresolved/TBD clause needs confirmation.",
                    exact_quote=item.quote,
                )
            )
            continue
        seen_confirmed_spans.append((item.start_idx, item.end_idx))
        confirmed.append(
            LLMConfirmedCandidate(
                title=item.title,
                category=item.category,
                exact_quote=item.quote,
                summary=item.summary,
            )
        )

    for clause_start, _, clause_text in clauses:
        is_tbd = has_tbd_marker(clause_text)
        if is_tbd:
            for s_start, s_end, s_quote in extract_tbd_subjects(clause_start, clause_text):
                if any(max(s_start, us) < min(s_end, ue) for us, ue in seen_unclear_spans):
                    continue
                seen_unclear_spans.append((s_start, s_end))
                formatted_title = s_quote[0].upper() + s_quote[1:]
                unclear.append(
                    LLMUnclearCandidate(
                        title=formatted_title,
                        category=_infer_tbd_category(s_quote),
                        reason=f"Listed as TBD/unresolved ('{s_quote}'); exact rules or scope are missing.",
                        exact_quote=s_quote,
                    )
                )

        for pattern, title, category, summary_prefix in _FALLBACK_FEATURE_PATTERNS:
            for match in pattern.finditer(clause_text):
                start_idx = clause_start + match.start()
                end_idx = clause_start + match.end()
                quote = raw_text[start_idx:end_idx]
                if is_tbd:
                    if any(max(start_idx, us) < min(end_idx, ue) for us, ue in seen_unclear_spans):
                        continue
                    seen_unclear_spans.append((start_idx, end_idx))
                    unclear.append(
                        LLMUnclearCandidate(
                            title=title,
                            category=category,
                            reason=f"'{quote}' appears in a TBD/unresolved clause and requires details.",
                            exact_quote=quote,
                        )
                    )
                else:
                    if any(max(start_idx, cs) < min(end_idx, ce) for cs, ce in seen_confirmed_spans):
                        continue
                    seen_confirmed_spans.append((start_idx, end_idx))
                    confirmed.append(
                        LLMConfirmedCandidate(
                            title=title,
                            category=category,
                            exact_quote=quote,
                            summary=f"{summary_prefix}: '{quote}'.",
                        )
                    )
                    deliverables.append(
                        LLMDeliverableCandidate(
                            title=title,
                            category=category,
                            evidence_quote=quote,
                        )
                    )

    return LLMExtractionPayload(
        confirmed_candidates=confirmed,
        unclear_candidates=unclear,
        detected_deliverables=deliverables,
    )


def call_gemini_structured(
    *,
    api_key: str,
    model: str,
    timeout_seconds: float,
    system_instruction: str,
    user_prompt: str,
    response_schema: type[LLMExtractionPayload] | type[LayerPatchPayload],
) -> tuple[LLMExtractionPayload | LayerPatchPayload, int]:
    """Call optional google-genai client with Pydantic retries when Gemini is enabled."""
    timeout_ms = max(1000, int(round(timeout_seconds * 1000)))
    client = _get_genai_client(api_key, timeout_ms)
    config = types.GenerateContentConfig(
        temperature=0.0,
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=response_schema,
    )

    prompt_to_send = user_prompt
    retries_used = 0
    deadline = time.monotonic() + timeout_seconds

    for attempt in range(MAX_LLM_RETRIES + 1):
        if time.monotonic() >= deadline:
            raise TimeoutError("Gemini wall-clock timeout exceeded.")
        try:
            response = client.models.generate_content(
                model=model,
                contents=prompt_to_send,
                config=config,
            )
            response_text = strip_code_fences(response.text or "")
            if not response_text:
                raise ValueError("Empty response text returned by Gemini.")
            parsed = response_schema.model_validate_json(response_text)
            return parsed, retries_used
        except (ValidationError, ValueError) as exc:
            if attempt < MAX_LLM_RETRIES:
                retries_used += 1
                prompt_to_send = (
                    f"{user_prompt}\n\n"
                    f"Previous output failed Pydantic validation:\n{exc}\n"
                    "Return valid JSON strictly matching the schema."
                )
                continue
            raise GeminiValidationFailedError(type(exc).__name__) from exc
        except Exception as exc:
            status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
            exc_str = type(exc).__name__.lower()
            if status_code == 429 or "ratelimit" in exc_str or "resourceexhausted" in exc_str:
                raise GeminiRateLimitError(type(exc).__name__) from exc
            raise

    raise GeminiValidationFailedError("ValidationError")


def read_requirements_with_llm(
    raw_text: str,
    project_type: ProjectType = "website",
) -> LLMReadResult:
    """Run the sequential layered relay pipeline (falling back deterministically when offline)."""
    from app.services.layered_pipeline import run_layered_pipeline

    return run_layered_pipeline(raw_text, project_type)
