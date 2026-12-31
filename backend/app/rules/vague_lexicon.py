from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VagueRule:
    """Data-driven specification for a subjective scope trap pattern."""

    term: str
    category: str
    reason: str
    pattern: re.Pattern[str]


@dataclass(frozen=True, slots=True)
class VagueMatch:
    """Span-grounded vague term match extracted from raw client text."""

    start_idx: int
    end_idx: int
    quote: str
    category: str
    reason: str


def _compile_term_pattern(term: str) -> re.Pattern[str]:
    """Build a case-insensitive boundary-safe regex for a word or multi-word phrase."""
    escaped = re.escape(term)
    # Allow flexible whitespace or hyphenation between multi-word/hyphenated terms.
    flexible = escaped.replace(r"\ ", r"[\s-]+").replace(r"\-", r"[\s-]+")
    # Support optional trailing period on abbreviations like 'etc.'.
    if term.endswith("."):
        flexible = flexible[:-2] + r"\.?"
    return re.compile(rf"(?<!\w){flexible}(?!\w)", re.IGNORECASE)


_RAW_VAGUE_SPEC: tuple[tuple[str, str, str], ...] = (
    (
        "something like",
        "pages_scope",
        "Reference qualifier ('something like') is ambiguous about which exact layout or features to replicate.",
    ),
    (
        "good looking",
        "pages_scope",
        "Subjective visual expectation ('good looking') needs concrete design examples or a brand style guide.",
    ),
    (
        "user-friendly",
        "definition_of_done",
        "Subjective usability term ('user-friendly') needs concrete UX flows or accessibility criteria.",
    ),
    (
        "professional",
        "pages_scope",
        "Subjective visual standard ('professional') needs reference URLs or brand guidelines.",
    ),
    (
        "affordable",
        "pages_scope",
        "Subjective pricing term ('affordable') lacks a concrete budget range.",
    ),
    (
        "scalable",
        "definition_of_done",
        "Unbounded engineering term ('scalable') needs target user volume or concurrency expectations.",
    ),
    (
        "quickly",
        "timeline_deadline",
        "Subjective delivery speed ('quickly') lacks a concrete target date or milestone schedule.",
    ),
    (
        "badhiya",
        "definition_of_done",
        "Subjective approval term ('badhiya') lacks measurable acceptance criteria.",
    ),
    (
        "minimal",
        "pages_scope",
        "Ambiguous scope/aesthetic term ('minimal') needs explicit included and excluded elements.",
    ),
    (
        "modern",
        "pages_scope",
        "Subjective visual term ('modern') requires concrete layout or style references.",
    ),
    (
        "simple",
        "core_features",
        "Subjective scope term ('simple') does not define exact feature boundaries or edge cases.",
    ),
    (
        "urgent",
        "timeline_deadline",
        "Urgency label ('urgent') does not establish an exact deadline or launch date.",
    ),
    (
        "jaldi",
        "timeline_deadline",
        "Colloquial urgency ('jaldi') lacks a specific calendar deadline.",
    ),
    (
        "sasta",
        "pages_scope",
        "Colloquial cost term ('sasta') lacks an explicit numeric budget range.",
    ),
    (
        "clean",
        "pages_scope",
        "Subjective design term ('clean') needs concrete layout or reference examples.",
    ),
    (
        "basic",
        "core_features",
        "Underspecified baseline ('basic') leaves required pages, roles, and workflows undefined.",
    ),
    (
        "cheap",
        "pages_scope",
        "Subjective cost term ('cheap') lacks a concrete budget range.",
    ),
    (
        "asap",
        "timeline_deadline",
        "Relative urgency ('asap') lacks a specific launch date or delivery milestone.",
    ),
    (
        "soon",
        "timeline_deadline",
        "Vague timeframe ('soon') lacks a calendar target date.",
    ),
    (
        "fast",
        "definition_of_done",
        "Ambiguous requirement ('fast') could refer to delivery speed or runtime performance SLA.",
    ),
    (
        "nice",
        "pages_scope",
        "Subjective quality adjective ('nice') provides no testable acceptance criteria.",
    ),
    (
        "etc.",
        "core_features",
        "Open-ended qualifier ('etc.') leaves additional features or pages unbounded.",
    ),
)

# Longest phrases first so multi-word traps match before overlapping single-word terms.
VAGUE_RULES: tuple[VagueRule, ...] = tuple(
    VagueRule(
        term=term,
        category=category,
        reason=reason,
        pattern=_compile_term_pattern(term),
    )
    for term, category, reason in sorted(_RAW_VAGUE_SPEC, key=lambda item: len(item[0]), reverse=True)
)

_COMBINED_VAGUE_RE = re.compile(
    "|".join(rule.pattern.pattern for rule in VAGUE_RULES),
    re.IGNORECASE,
)
_WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_CONCRETE_SPEC_COUNT_RE = re.compile(
    r"\b\d+[\s-]+(?:pages?|screens?|views?|tabs?|sections?|forms?|roles?|users?|fields?|steps?|endpoints?|modules?)\b",
    re.IGNORECASE,
)
_SPECIFIER_TAIL_RE = re.compile(
    r"\b(?:with|including|supporting|via|using|containing|consisting\s+of|showing|such\s+as)\b\s+(.+)$",
    re.IGNORECASE,
)
_COLON_OR_PAREN_RE = re.compile(r":\s*([^;]+)|\(([^)]+)\)")
_ETC_MARKER_RE = re.compile(r"(?<!\w)etc\.?(?!\w)", re.IGNORECASE)

RELATIVE_URGENCY_TERMS: frozenset[str] = frozenset({"asap", "quickly", "urgent", "jaldi", "soon"})

TBD_TERMS: tuple[str, ...] = (
    "to be confirmed",
    "to be decided",
    "not sure",
    "unclear",
    "pending",
    "later",
    "tbd",
    "tbc",
)
TBD_MARKER_RE: re.Pattern[str] = re.compile(
    "|".join(_compile_term_pattern(term).pattern for term in TBD_TERMS),
    re.IGNORECASE,
)
_CLAUSE_SPLIT_RE = re.compile(
    r"(?:(?<!\d)[!?]|(?<!\d)\.(?=\s|$)|[\n;]+|,?\s+\b(?:but|however|though)\b\s+)",
    re.IGNORECASE,
)
_TBD_TRAILING_PREDICATE_RE = re.compile(
    r"(?:^|(?<!\s)\s++)(?:(?:(?:is|are|will\s++be|remains?)\s++)?(?:still\s++)?)?(?:"
    + "|".join(_compile_term_pattern(term).pattern for term in TBD_TERMS)
    + r")\b.*$",
    re.IGNORECASE,
)
_TBD_LEADING_PREFIX_RE = re.compile(
    r"^(?:" + "|".join(_compile_term_pattern(term).pattern for term in TBD_TERMS) + r")\s*[:\-–—]?\s*",
    re.IGNORECASE,
)
_LIST_ITEM_SPLIT_RE = re.compile(r"\s*(?:,|&|\band\b)\s*", re.IGNORECASE)
_LEADING_FILLER_CLAUSE_RE = re.compile(r"^(?:and|or|plus|also|with|regarding|about|for)\s+", re.IGNORECASE)

_FILLER_WORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "be",
        "but",
        "for",
        "it",
        "just",
        "keep",
        "look",
        "looking",
        "make",
        "more",
        "need",
        "needs",
        "of",
        "or",
        "please",
        "pls",
        "quite",
        "really",
        "something",
        "super",
        "that",
        "the",
        "this",
        "to",
        "very",
        "want",
        "we",
        "with",
    }
)


def _has_concrete_details(text: str) -> bool:
    """Return True when a specification snippet contains concrete non-vague terms or counts."""
    if not text or _COMBINED_VAGUE_RE.search(text) is not None or has_tbd_marker(text):
        return False
    tokens = [tok.lower() for tok in _WORD_TOKEN_RE.findall(text) if tok.lower() not in _FILLER_WORDS]
    if len(tokens) >= 2:
        return True
    return _CONCRETE_SPEC_COUNT_RE.search(text) is not None


def _is_qualified_basic_or_simple(raw_text: str, start_idx: int, end_idx: int) -> bool:
    """Suppress 'basic'/'simple' when immediately accompanied by concrete listed specifications."""
    for c_start, c_end, clause_text in split_clauses_with_spans(raw_text):
        if start_idx < c_start or end_idx > c_end:
            continue
        if _ETC_MARKER_RE.search(clause_text) or has_tbd_marker(clause_text):
            return False
        local_tail = clause_text[max(0, start_idx - c_start) :]
        if _CONCRETE_SPEC_COUNT_RE.search(local_tail):
            return True
        for match in _COLON_OR_PAREN_RE.finditer(local_tail):
            group_body = match.group(1) or match.group(2) or ""
            if _has_concrete_details(group_body):
                return True
        spec_match = _SPECIFIER_TAIL_RE.search(local_tail)
        if spec_match and _has_concrete_details(spec_match.group(1)):
            return True
        return False
    return False


def scan_vague_terms(raw_text: str) -> list[VagueMatch]:
    """Scan raw_text for subjective scope traps and return non-overlapping span matches."""
    raw_matches: list[VagueMatch] = []
    for rule in VAGUE_RULES:
        for match in rule.pattern.finditer(raw_text):
            start_idx, end_idx = match.span()
            if start_idx < end_idx:
                if rule.term in {"basic", "simple"} and _is_qualified_basic_or_simple(
                    raw_text, start_idx, end_idx
                ):
                    continue
                raw_matches.append(
                    VagueMatch(
                        start_idx=start_idx,
                        end_idx=end_idx,
                        quote=raw_text[start_idx:end_idx],
                        category=rule.category,
                        reason=rule.reason,
                    )
                )

    # Sort longest match first at any given start position, then deduplicate overlaps.
    raw_matches.sort(key=lambda item: (item.start_idx, -(item.end_idx - item.start_idx)))
    deduped: list[VagueMatch] = []
    last_end = -1
    for item in raw_matches:
        if item.start_idx < last_end:
            continue
        deduped.append(item)
        last_end = item.end_idx
    return deduped


def is_purely_vague(quote: str) -> bool:
    """Return True when quote contains vague lexicon terms and zero substantive words."""
    stripped = quote.strip()
    if not stripped:
        return False

    if _COMBINED_VAGUE_RE.search(stripped) is None:
        return False

    remainder = _COMBINED_VAGUE_RE.sub(" ", stripped)
    leftover_tokens = [token.lower() for token in _WORD_TOKEN_RE.findall(remainder)]
    return all(token in _FILLER_WORDS for token in leftover_tokens)


def has_tbd_marker(text: str) -> bool:
    """Return True when text contains an unresolved/TBD marker such as TBD, TBC, or pending."""
    return TBD_MARKER_RE.search(text) is not None


def split_clauses_with_spans(raw_text: str) -> list[tuple[int, int, str]]:
    """Split text into trimmed clauses with exact (start_idx, end_idx, slice) offsets."""
    clauses: list[tuple[int, int, str]] = []
    pos = 0
    for match in _CLAUSE_SPLIT_RE.finditer(raw_text):
        seg_start, seg_end = pos, match.start()
        _append_trimmed_clause(clauses, raw_text, seg_start, seg_end)
        pos = match.end()
    if pos < len(raw_text):
        _append_trimmed_clause(clauses, raw_text, pos, len(raw_text))
    return clauses


def _append_trimmed_clause(
    clauses: list[tuple[int, int, str]],
    raw_text: str,
    start: int,
    end: int,
) -> None:
    snippet = raw_text[start:end]
    lead_ws = len(snippet) - len(snippet.lstrip())
    trail_ws = len(snippet) - len(snippet.rstrip())
    c_start = start + lead_ws
    c_end = end - trail_ws
    if c_start < c_end:
        clauses.append((c_start, c_end, raw_text[c_start:c_end]))


def extract_tbd_subjects(clause_start: int, clause_text: str) -> list[tuple[int, int, str]]:
    """Extract distinct subject phrases and exact spans from an unresolved/TBD clause."""
    if not has_tbd_marker(clause_text):
        return []

    prefix_match = _TBD_LEADING_PREFIX_RE.match(clause_text)
    body_start = prefix_match.end() if prefix_match else 0
    body = clause_text[body_start:]

    pred_match = _TBD_TRAILING_PREDICATE_RE.search(body)
    body_end = pred_match.start() if pred_match else len(body)
    subject_zone = body[:body_end]

    results: list[tuple[int, int, str]] = []
    pos = 0
    for sep in _LIST_ITEM_SPLIT_RE.finditer(subject_zone):
        _append_subject_part(results, clause_start + body_start, subject_zone, pos, sep.start())
        pos = sep.end()
    if pos < len(subject_zone):
        _append_subject_part(results, clause_start + body_start, subject_zone, pos, len(subject_zone))
    return results


def _append_subject_part(
    results: list[tuple[int, int, str]],
    base_offset: int,
    zone: str,
    start: int,
    end: int,
) -> None:
    part = zone[start:end]
    lead_ws = len(part) - len(part.lstrip())
    trail_ws = len(part) - len(part.rstrip())
    s = start + lead_ws
    e = end - trail_ws
    if s >= e:
        return
    clean = zone[s:e]
    filler_match = _LEADING_FILLER_CLAUSE_RE.match(clean)
    if filler_match:
        s += filler_match.end()
        clean = zone[s:e]
    if len(clean.strip(" .,:;-")) < 3:
        return
    results.append((base_offset + s, base_offset + e, clean))
