from __future__ import annotations

import re
from dataclasses import dataclass
from typing import NamedTuple

from app.schemas import ConfirmedItem, RegexFinding, RegexFindingKind


@dataclass(frozen=True, slots=True)
class _RegexRule:
    """Pre-compiled deterministic extraction rule."""

    rule_id: str
    kind: RegexFindingKind
    label: str
    category: str
    summary_prefix: str
    pattern: re.Pattern[str]


class RegexExtractionResult(NamedTuple):
    """Regex findings paired with span-grounded backup requirement candidates."""

    findings: list[RegexFinding]
    backup_candidates: list[ConfirmedItem]


_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"'()]+(?<![.,;:!?])")
_BUDGET_RE = re.compile(
    r"(?i)(?:"
    r"(?:₹|\$|(?<!\w)(?:rs\.?|inr|usd))\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:k|m|lakh|lakhs|cr|crore))?(?!\w)"
    r"|(?<!\w)\d[\d,]*(?:\.\d+)?\s*(?:(?:lakh|lakhs|cr|crore)(?:\s*(?:inr|rs\.?))?|k\s*(?:inr|usd|budget)|(?:inr|usd|rupees|dollars))(?!\w)"
    r"|(?<!\w)budget\s*(?:is|of|around|approx\.?|:)?\s*\d[\d,]*(?:\.\d+)?\s*k?(?!\w)"
    r")"
)
_MONTH_NAMES = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
    r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
_DATE_DEADLINE_RE = re.compile(
    rf"(?i)(?:"
    rf"\b20\d{{2}}-\d{{1,2}}-\d{{1,2}}\b"
    rf"|\b\d{{1,2}}[/-]\d{{1,2}}[/-](?:20)?\d{{2}}\b"
    rf"|\b(?:{_MONTH_NAMES})\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,?\s+20\d{{2}})?\b"
    rf"|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{_MONTH_NAMES})(?:,?\s+20\d{{2}})?\b"
    rf"|\bQ[1-4]\s*20\d{{2}}\b"
    rf"|\b(?:within|in|by)\s+\d+\s+(?:days?|weeks?|months?)\b"
    rf"|\b\d+\s+(?:days?|weeks?|months?)\s+(?:deadline|timeline|delivery|turnaround)\b"
    rf"|\bby\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b"
    rf")"
)
_EXPLICIT_COUNT_RE = re.compile(
    r"(?i)\b\d+[\s-]+(?:pages?|screens?|views?|tabs?|sections?|forms?|roles?|users?|languages?|integrations?|endpoints?|steps?|modules?)\b"
)
_FEATURE_COUNT_HINT_RE = re.compile(r"(?i)(?:forms?|roles?|users?|integrations?|endpoints?|modules?)")

_REGEX_RULES: tuple[_RegexRule, ...] = (
    _RegexRule(
        rule_id="email_address",
        kind="contact",
        label="Contact Email",
        category="content_owner",
        summary_prefix="Point of contact email provided",
        pattern=_EMAIL_RE,
    ),
    _RegexRule(
        rule_id="reference_url",
        kind="fact",
        label="Reference / Target URL",
        category="pages_scope",
        summary_prefix="Reference or target URL provided",
        pattern=_URL_RE,
    ),
    _RegexRule(
        rule_id="budget_mention",
        kind="constraint",
        label="Explicit Budget",
        category="budget",
        summary_prefix="Explicit budget figure stated",
        pattern=_BUDGET_RE,
    ),
    _RegexRule(
        rule_id="explicit_deadline",
        kind="constraint",
        label="Explicit Date / Deadline",
        category="timeline_deadline",
        summary_prefix="Concrete target date or delivery window stated",
        pattern=_DATE_DEADLINE_RE,
    ),
    _RegexRule(
        rule_id="explicit_count",
        kind="fact",
        label="Explicit Scope Count",
        category="pages_scope",
        summary_prefix="Quantified scope size stated",
        pattern=_EXPLICIT_COUNT_RE,
    ),
)


def _infer_count_category(matched_text: str) -> str:
    """Route quantified feature nouns to core_features and page/screen counts to pages_scope."""
    if _FEATURE_COUNT_HINT_RE.search(matched_text):
        return "core_features"
    return "pages_scope"


def extract_regex_findings(raw_text: str) -> RegexExtractionResult:
    """Run pre-compiled deterministic rules and return findings + span-grounded backups."""
    raw_hits: list[tuple[int, int, _RegexRule, str]] = []
    for rule in _REGEX_RULES:
        for match in rule.pattern.finditer(raw_text):
            start_idx, end_idx = match.span()
            if start_idx < end_idx:
                raw_hits.append((start_idx, end_idx, rule, raw_text[start_idx:end_idx]))

    # Deterministic order: start ascending, longest match first; prevent overlapping matches.
    raw_hits.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    findings: list[RegexFinding] = []
    backup_candidates: list[ConfirmedItem] = []

    last_end = -1
    for start_idx, end_idx, rule, matched_text in raw_hits:
        if start_idx < last_end:
            continue
        last_end = end_idx

        idx = len(findings) + 1
        findings.append(
            RegexFinding(
                id=f"rx_{idx}",
                rule_id=rule.rule_id,
                kind=rule.kind,
                label=rule.label,
                matched_text=matched_text,
                start_idx=start_idx,
                end_idx=end_idx,
            )
        )

        category = (
            _infer_count_category(matched_text)
            if rule.rule_id == "explicit_count"
            else rule.category
        )
        backup_candidates.append(
            ConfirmedItem(
                id=f"conf_rx_{idx}",
                title=f"{rule.label}: {matched_text}",
                category=category,
                summary=f"{rule.summary_prefix}: '{matched_text}'.",
                quote=matched_text,
                start_idx=start_idx,
                end_idx=end_idx,
                match_type="regex_backup",
            )
        )

    return RegexExtractionResult(findings=findings, backup_candidates=backup_candidates)
