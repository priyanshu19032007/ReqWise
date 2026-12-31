from __future__ import annotations

import re
from typing import overload

from app.schemas import (
    LayerPatchPayload,
    LLMConfirmedCandidate,
    LLMDeliverableCandidate,
    LLMExtractionPayload,
    LLMUnclearCandidate,
)

# Pre-compiled module-level PII patterns (URLs and secrets before emails and phones).
_URL_PII_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"'()]+(?<![.,;:!?])")
_SECRET_PII_RE = re.compile(
    r"(?:"
    r"\b(?:sk-[A-Za-z0-9_-]{12,}|gsk_[A-Za-z0-9_-]{12,}|AIza[0-9A-Za-z_-]{20,}"
    r"|gh[pousr]_[A-Za-z0-9]{16,}|xox[baprs]-[0-9A-Za-z-]{12,}|AKIA[0-9A-Z]{16}"
    r"|[pr]k_(?:live|test)_[0-9A-Za-z]{12,})\b"
    r"|(?i:\bBearer\s+[A-Za-z0-9._-]{16,}\b)"
    r"|(?i:\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*[\"']?[A-Za-z0-9._-]{12,}[\"']?)"
    r")"
)
_EMAIL_PII_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_PII_RE = re.compile(
    r"(?<![\w₹$/])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?|\d{2,5}[\s.-]?)\d{3,5}[\s.-]?\d{3,5}(?![\w/])"
)
_PLACEHOLDER_RE = re.compile(r"\[(?:URL|SECRET|EMAIL|PHONE)_\d+\]")


def _is_valid_phone_match(text: str, start_idx: int, candidate: str) -> bool:
    """Confirm candidate is a plausible 10-15 digit phone number and not a date, IP, or currency amount."""
    if start_idx > 0 and text[start_idx - 1] in {"₹", "$", "€", "£"}:
        return False
    digits = sum(1 for ch in candidate if ch.isdigit())
    if digits < 10 or digits > 15:
        return False
    if "/" in candidate or "," in candidate:
        return False
    if candidate.count(".") >= 2 and "+" not in candidate and "(" not in candidate:
        return False
    return True


def mask_pii(text: str) -> tuple[str, dict[str, str]]:
    """Mask URLs, API-key-like secrets, emails, and phones in memory; return (masked_text, map)."""
    if not text:
        return text, {}

    mapping: dict[str, str] = {}
    counters = {"URL": 0, "SECRET": 0, "EMAIL": 0, "PHONE": 0}

    def _replace_with(kind: str, original: str) -> str:
        counters[kind] += 1
        placeholder = f"[{kind}_{counters[kind]}]"
        mapping[placeholder] = original
        return placeholder

    # 1. Mask URLs first so URL paths containing digits, tokens, or '@' are not mangled.
    masked = _URL_PII_RE.sub(lambda m: _replace_with("URL", m.group(0)), text)

    # 2. Mask API-key-like strings and credential tokens before email/phone matching.
    def _secret_sub(match: re.Match[str]) -> str:
        value = match.group(0)
        if _PLACEHOLDER_RE.fullmatch(value):
            return value
        return _replace_with("SECRET", value)

    masked = _SECRET_PII_RE.sub(_secret_sub, masked)

    # 3. Mask emails next (skipping anything inside an already-assigned placeholder).
    def _email_sub(match: re.Match[str]) -> str:
        value = match.group(0)
        if _PLACEHOLDER_RE.fullmatch(value):
            return value
        return _replace_with("EMAIL", value)

    masked = _EMAIL_PII_RE.sub(_email_sub, masked)

    # 4. Mask conservative 10-15 digit phone numbers last.
    def _phone_sub(match: re.Match[str]) -> str:
        value = match.group(0)
        if not _is_valid_phone_match(masked, match.start(), value):
            return value
        return _replace_with("PHONE", value)

    masked = _PHONE_PII_RE.sub(_phone_sub, masked)
    return masked, mapping


def unmask_pii(text: str, mapping: dict[str, str]) -> str:
    """Restore masked placeholders back to original strings in a single non-recursive pass."""
    if not text or not mapping:
        return text
    pattern = re.compile("|".join(re.escape(key) for key in mapping))
    return pattern.sub(lambda m: mapping[m.group(0)], text)


def _unmask_opt(value: str | None, mapping: dict[str, str]) -> str | None:
    if value is None:
        return None
    return unmask_pii(value, mapping)


@overload
def unmask_payload(payload: LLMExtractionPayload, mapping: dict[str, str]) -> LLMExtractionPayload: ...


@overload
def unmask_payload(payload: LayerPatchPayload, mapping: dict[str, str]) -> LayerPatchPayload: ...


def unmask_payload(
    payload: LLMExtractionPayload | LayerPatchPayload,
    mapping: dict[str, str],
) -> LLMExtractionPayload | LayerPatchPayload:
    """Deterministically unmask candidate fields strictly in RAM before Pass 2 verification."""
    if not mapping:
        return payload

    if isinstance(payload, LLMExtractionPayload):
        return LLMExtractionPayload(
            confirmed_candidates=[
                LLMConfirmedCandidate(
                    title=unmask_pii(item.title, mapping),
                    category=item.category,
                    exact_quote=unmask_pii(item.exact_quote, mapping),
                    summary=unmask_pii(item.summary, mapping),
                )
                for item in payload.confirmed_candidates
            ],
            unclear_candidates=[
                LLMUnclearCandidate(
                    title=unmask_pii(item.title, mapping),
                    category=item.category,
                    reason=unmask_pii(item.reason, mapping),
                    exact_quote=_unmask_opt(item.exact_quote, mapping),
                    suggested_question=_unmask_opt(item.suggested_question, mapping),
                )
                for item in payload.unclear_candidates
            ],
            detected_deliverables=[
                LLMDeliverableCandidate(
                    title=unmask_pii(deliv.title, mapping),
                    category=deliv.category,
                    evidence_quote=_unmask_opt(deliv.evidence_quote, mapping),
                    notes=unmask_pii(deliv.notes, mapping),
                )
                for deliv in payload.detected_deliverables
            ],
        )

    return LayerPatchPayload(
        add_confirmed=[
            LLMConfirmedCandidate(
                title=unmask_pii(item.title, mapping),
                category=item.category,
                exact_quote=unmask_pii(item.exact_quote, mapping),
                summary=unmask_pii(item.summary, mapping),
            )
            for item in payload.add_confirmed
        ],
        add_unclear=[
            LLMUnclearCandidate(
                title=unmask_pii(item.title, mapping),
                category=item.category,
                reason=unmask_pii(item.reason, mapping),
                exact_quote=_unmask_opt(item.exact_quote, mapping),
                suggested_question=_unmask_opt(item.suggested_question, mapping),
            )
            for item in payload.add_unclear
        ],
        demote_to_unclear=[
            item.model_copy(update={"reason": unmask_pii(item.reason, mapping)})
            for item in payload.demote_to_unclear
        ],
        remove_ids=list(payload.remove_ids),
        add_deliverables=[unmask_pii(title, mapping) for title in payload.add_deliverables],
    )
