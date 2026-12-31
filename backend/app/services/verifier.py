from __future__ import annotations

import difflib
import logging
import re
import time
from datetime import datetime, timezone
from typing import Literal

from app.rules.gap_ontology import (
    MANDATORY_CATEGORIES,
    build_copy_ready_chat_message,
    build_deliverables_checklist,
    build_draft_brief,
    build_impact_graph,
    build_missing_items,
    build_quick_questions,
    canonicalize_unclear_category,
    normalize_category,
)
from app.rules.regex_backup import extract_regex_findings
from app.rules.vague_lexicon import (
    RELATIVE_URGENCY_TERMS,
    is_purely_vague,
    scan_vague_terms,
    split_clauses_with_spans,
)
from app.schemas import (
    AnalysisMeta,
    AnalyzeResponse,
    ConfirmedItem,
    MatchType,
    ProjectType,
    UnclearItem,
)
from app.services.llm_reader import LLMReadResult, read_requirements_with_llm

logger = logging.getLogger("reqwise.verifier")

_TOKEN_SPAN_RE = re.compile(r"\S+")
_FUZZY_THRESHOLD: float = 0.85
_PIPELINE_STEPS: tuple[str, ...] = (
    "quote_match",
    "vague_lexicon",
    "gap_checklist",
    "impact_graph",
)


def _spans_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    """Return True when two half-open spans intersect."""
    return max(a_start, b_start) < min(a_end, b_end)


def _find_quote_span(raw_text: str, quote: str) -> tuple[int, int, MatchType] | None:
    """Locate quote in raw_text using exact -> case-insensitive -> bounded fuzzy match."""
    cleaned = quote.strip()
    if not cleaned:
        return None

    # 1. Fast-path O(n) exact substring match.
    exact_idx = raw_text.find(cleaned)
    if exact_idx >= 0:
        return exact_idx, exact_idx + len(cleaned), "exact"

    # 2. Fast-path O(n) case-insensitive match preserving exact character offsets.
    ci_match = re.search(re.escape(cleaned), raw_text, re.IGNORECASE)
    if ci_match is not None:
        return ci_match.start(), ci_match.end(), "case_insensitive"

    # 3. Bounded whitespace-normalized difflib.SequenceMatcher fuzzy match (>= 0.85).
    norm_quote = " ".join(cleaned.split()).lower()
    if len(norm_quote) < 4:
        return None

    tokens = [(m.group(0).lower(), m.start(), m.end()) for m in _TOKEN_SPAN_RE.finditer(raw_text)]
    if not tokens:
        return None

    q_words = norm_quote.split()
    k = len(q_words)
    if k > 60:
        return None

    min_w = max(1, k - 2)
    max_w = min(len(tokens), k + 2)
    min_len = int(len(norm_quote) * 0.70)
    max_len = int(len(norm_quote) * 1.40) + 2

    matcher = difflib.SequenceMatcher(None, "", norm_quote)
    best_ratio = 0.0
    best_span: tuple[int, int] | None = None

    for w in range(min_w, max_w + 1):
        for i in range(0, len(tokens) - w + 1):
            window_str = " ".join(tok[0] for tok in tokens[i : i + w])
            w_len = len(window_str)
            if w_len < min_len or w_len > max_len:
                continue
            matcher.set_seq1(window_str)
            if matcher.quick_ratio() < _FUZZY_THRESHOLD:
                continue
            ratio = matcher.ratio()
            if ratio >= _FUZZY_THRESHOLD and ratio > best_ratio:
                best_ratio = ratio
                best_span = (tokens[i][1], tokens[i + w - 1][2])

    if best_span is not None:
        return best_span[0], best_span[1], "normalized"
    return None


def _titles_are_duplicate(title_a: str, title_b: str) -> bool:
    """Return True when two unclear item titles represent the same requirement topic."""
    norm_a = " ".join(title_a.strip().lower().split())
    norm_b = " ".join(title_b.strip().lower().split())
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    return difflib.SequenceMatcher(None, norm_a, norm_b).ratio() >= 0.85


def _is_duplicate_unclear_candidate(
    unclear_items: list[UnclearItem],
    title: str,
    quote: str | None,
    start_idx: int | None,
    end_idx: int | None,
) -> bool:
    """Deduplicate identical unclear topics while keeping distinct items sharing a sentence span."""
    norm_quote = " ".join((quote or "").strip().lower().split())
    for existing in unclear_items:
        if _titles_are_duplicate(existing.title, title):
            if start_idx is None or existing.start_idx is None:
                return True
            if existing.end_idx is not None and end_idx is not None:
                if _spans_overlap(existing.start_idx, existing.end_idx, start_idx, end_idx):
                    return True
        if (
            start_idx is not None
            and end_idx is not None
            and existing.start_idx is not None
            and existing.end_idx is not None
            and _spans_overlap(existing.start_idx, existing.end_idx, start_idx, end_idx)
        ):
            existing_norm_quote = " ".join((existing.quote or "").strip().lower().split())
            if norm_quote and existing_norm_quote == norm_quote and _titles_are_duplicate(existing.title, title):
                return True
    return False


def _vague_term_already_covered(
    unclear_items: list[UnclearItem],
    vague_start: int,
    vague_end: int,
    vague_quote: str,
) -> bool:
    """Return True if an overlapping unclear item already covers this specific vague term."""
    vague_lower = vague_quote.strip().lower()
    for existing in unclear_items:
        if existing.start_idx is None or existing.end_idx is None:
            continue
        if not _spans_overlap(existing.start_idx, existing.end_idx, vague_start, vague_end):
            continue
        if existing.source == "vague_lexicon":
            return True
        if vague_lower in existing.title.lower():
            return True
        if existing.quote is not None:
            existing_lower = existing.quote.strip().lower()
            if existing_lower == vague_lower:
                return True
            if (
                vague_lower in existing_lower
                and (existing.demoted_from_confirmed or len(existing_lower) <= len(vague_lower) + 16)
            ):
                return True
    return False


def _has_overlapping_unclear(
    unclear_items: list[UnclearItem],
    start_idx: int,
    end_idx: int,
) -> bool:
    """Return True if any existing unclear item with indices overlaps [start_idx, end_idx)."""
    for existing in unclear_items:
        if existing.start_idx is not None and existing.end_idx is not None:
            if _spans_overlap(existing.start_idx, existing.end_idx, start_idx, end_idx):
                return True
    return False


def _has_overlapping_confirmed(
    confirmed_items: list[ConfirmedItem],
    start_idx: int,
    end_idx: int,
) -> bool:
    """Return True if any confirmed item overlaps [start_idx, end_idx)."""
    return any(
        _spans_overlap(item.start_idx, item.end_idx, start_idx, end_idx)
        for item in confirmed_items
    )


def _backup_already_covered(
    confirmed_items: list[ConfirmedItem],
    backup: ConfirmedItem,
) -> bool:
    """Skip regex backup only if an overlapping confirmed item covers the same category or tight span."""
    backup_cat = normalize_category(backup.category)
    for item in confirmed_items:
        if not _spans_overlap(item.start_idx, item.end_idx, backup.start_idx, backup.end_idx):
            continue
        if normalize_category(item.category) == backup_cat:
            return True
        if len(item.quote) <= len(backup.quote) + 15:
            return True
    return False


def _clean_ws(text: str) -> str:
    """Collapse embedded newlines and repeated whitespace into single spaces."""
    return " ".join(text.split())


def _infer_local_urgency_category(
    raw_text: str,
    start_idx: int | None,
    end_idx: int | None,
    confirmed_items: list[ConfirmedItem],
    unclear_items: list[UnclearItem],
) -> str | None:
    """Infer a local non-timeline category for an urgency term in a sentence with a confirmed deadline."""
    if start_idx is None or end_idx is None:
        return None
    clause_start, clause_end, clause_text = 0, len(raw_text), raw_text
    for c_start, c_end, c_text in split_clauses_with_spans(raw_text):
        if c_start <= start_idx and end_idx <= c_end:
            clause_start, clause_end, clause_text = c_start, c_end, c_text
            break

    allowed_local = {"core_features", "definition_of_done", "content_owner", "pages_scope"}
    for item in confirmed_items:
        cat = normalize_category(item.category)
        if cat in allowed_local and _spans_overlap(item.start_idx, item.end_idx, clause_start, clause_end):
            return cat
    for item in unclear_items:
        if item.start_idx is None or item.end_idx is None:
            continue
        if item.start_idx == start_idx and item.end_idx == end_idx:
            continue
        cat = canonicalize_unclear_category(item.category, item.title, item.quote, item.reason)
        if cat in allowed_local and _spans_overlap(item.start_idx, item.end_idx, clause_start, clause_end):
            return cat

    stripped_clause = " ".join(
        tok
        for tok in re.findall(r"[A-Za-z0-9/]+", clause_text.lower())
        if tok not in RELATIVE_URGENCY_TERMS
        and tok not in {"timeline", "deadline", "schedule", "launch", "date", "delivery"}
    )
    inferred = canonicalize_unclear_category("general", stripped_clause)
    if inferred in allowed_local:
        return inferred
    return None


def _compute_readiness_score(
    confirmed_items: list[ConfirmedItem],
    unclear_items: list[UnclearItem],
) -> int:
    """Compute deterministic readiness score clamped to [0, 100]."""
    covered_mandatory = len(
        {
            normalize_category(item.category)
            for item in confirmed_items
            if normalize_category(item.category) in MANDATORY_CATEGORIES
        }
    )
    raw_score = round(
        (covered_mandatory / 5) * 80
        + min(20, len(confirmed_items) * 5)
        - min(20, len(unclear_items) * 5)
    )
    return max(0, min(100, raw_score))


def analyze_brief(
    raw_text: str,
    project_type: ProjectType = "website",
    *,
    source_type: Literal["text", "file"] = "text",
    initial_warnings: list[str] | None = None,
    llm_result: LLMReadResult | None = None,
) -> AnalyzeResponse:
    """Run Pass 1 extraction + 4-step deterministic Pass 2 verification pipeline."""
    started = time.perf_counter()
    warnings: list[str] = list(initial_warnings or [])

    if llm_result is None:
        llm_result = read_requirements_with_llm(raw_text, project_type)
    if llm_result.warning:
        warnings.append(llm_result.warning)

    # Step 1: Exact Quote Match & Anti-Hallucination Demotion.
    grounded_confirmed: list[ConfirmedItem] = []
    unclear_items: list[UnclearItem] = []
    demoted_count = llm_result.relay_demoted_count

    for candidate in llm_result.payload.confirmed_candidates:
        span = _find_quote_span(raw_text, candidate.exact_quote)
        if span is None:
            demoted_count += 1
            unclear_items.append(
                UnclearItem(
                    id=f"unc_{len(unclear_items) + 1}",
                    title=candidate.title,
                    category=candidate.category,
                    reason=(
                        "Unverified LLM claim demoted: quoted text was not found verbatim in client input."
                    ),
                    quote=None,
                    start_idx=None,
                    end_idx=None,
                    source="demoted_unverified_quote",
                    demoted_from_confirmed=True,
                    status_label="Needs Clarification",
                )
            )
            continue

        start_idx, end_idx, match_type = span
        grounded_quote = raw_text[start_idx:end_idx]
        if is_purely_vague(grounded_quote):
            demoted_count += 1
            unclear_items.append(
                UnclearItem(
                    id=f"unc_{len(unclear_items) + 1}",
                    title=candidate.title,
                    category=candidate.category,
                    reason=(
                        f"Quoted phrase '{grounded_quote}' is subjective and requires concrete acceptance criteria."
                    ),
                    quote=grounded_quote,
                    start_idx=start_idx,
                    end_idx=end_idx,
                    source="vague_lexicon",
                    demoted_from_confirmed=True,
                    status_label="Needs Clarification",
                )
            )
            continue

        if not _has_overlapping_confirmed(grounded_confirmed, start_idx, end_idx):
            grounded_confirmed.append(
                ConfirmedItem(
                    id=f"conf_{len(grounded_confirmed) + 1}",
                    title=candidate.title,
                    category=candidate.category,
                    summary=candidate.summary,
                    quote=grounded_quote,
                    start_idx=start_idx,
                    end_idx=end_idx,
                    match_type=match_type,
                )
            )

    for uc in llm_result.payload.unclear_candidates:
        u_start: int | None = None
        u_end: int | None = None
        u_quote: str | None = None
        if uc.exact_quote:
            span = _find_quote_span(raw_text, uc.exact_quote)
            if span is not None:
                u_start, u_end, _ = span
                u_quote = raw_text[u_start:u_end]
        if _is_duplicate_unclear_candidate(unclear_items, uc.title, u_quote, u_start, u_end):
            continue
        norm_u_quote = " ".join((u_quote or uc.exact_quote or "").strip().lower().split())
        is_relay_demoted = bool(norm_u_quote and norm_u_quote in llm_result.relay_demoted_quotes)
        unclear_items.append(
            UnclearItem(
                id=f"unc_{len(unclear_items) + 1}",
                title=uc.title,
                category=uc.category,
                reason=uc.reason,
                quote=u_quote,
                start_idx=u_start,
                end_idx=u_end,
                source="verifier" if is_relay_demoted else "llm",
                demoted_from_confirmed=is_relay_demoted,
                status_label="Needs Clarification",
                suggested_question=uc.suggested_question,
            )
        )

    # Step 2: Vague-Word Lexicon Scan & Deterministic Regex Backup Promotion.
    for vague_match in scan_vague_terms(raw_text):
        exact_slice = raw_text[vague_match.start_idx : vague_match.end_idx]
        if _vague_term_already_covered(unclear_items, vague_match.start_idx, vague_match.end_idx, exact_slice):
            continue
        unclear_items.append(
            UnclearItem(
                id=f"unc_{len(unclear_items) + 1}",
                title=f"Ambiguous Term: '{exact_slice}'",
                category=vague_match.category,
                reason=vague_match.reason,
                quote=exact_slice,
                start_idx=vague_match.start_idx,
                end_idx=vague_match.end_idx,
                source="vague_lexicon",
                demoted_from_confirmed=False,
                status_label="Needs Clarification",
            )
        )

    regex_findings, backup_candidates = extract_regex_findings(raw_text)
    for backup in backup_candidates:
        if _backup_already_covered(grounded_confirmed, backup):
            continue
        if _has_overlapping_unclear(unclear_items, backup.start_idx, backup.end_idx):
            continue
        exact_slice = raw_text[backup.start_idx : backup.end_idx]
        grounded_confirmed.append(
            ConfirmedItem(
                id=f"conf_{len(grounded_confirmed) + 1}",
                title=backup.title,
                category=backup.category,
                summary=backup.summary,
                quote=exact_slice,
                start_idx=backup.start_idx,
                end_idx=backup.end_idx,
                match_type="regex_backup",
            )
        )

    # Re-number IDs sequentially after all deduplication and verify exact slice invariants.
    confirmed_items: list[ConfirmedItem] = []
    for idx, item in enumerate(grounded_confirmed, start=1):
        assert raw_text[item.start_idx : item.end_idx] == item.quote
        confirmed_items.append(
            item.model_copy(
                update={
                    "id": f"conf_{idx}",
                    "title": _clean_ws(item.title) or item.title,
                    "summary": _clean_ws(item.summary) or item.summary,
                }
            )
        )

    has_confirmed_timeline = any(
        normalize_category(item.category) == "timeline_deadline" for item in confirmed_items
    )

    normalized_unclear: list[UnclearItem] = []
    for idx, item in enumerate(unclear_items, start=1):
        if item.start_idx is not None and item.end_idx is not None and item.quote is not None:
            assert raw_text[item.start_idx : item.end_idx] == item.quote
        clean_title = _clean_ws(item.title) or item.title
        clean_reason = _clean_ws(item.reason) or item.reason
        clean_question = _clean_ws(item.suggested_question) if item.suggested_question else None
        resolved_cat = canonicalize_unclear_category(
            item.category, clean_title, item.quote, clean_reason
        )
        if (
            has_confirmed_timeline
            and resolved_cat == "timeline_deadline"
            and item.quote is not None
            and item.quote.strip().lower() in RELATIVE_URGENCY_TERMS
        ):
            local_cat = _infer_local_urgency_category(
                raw_text,
                item.start_idx,
                item.end_idx,
                confirmed_items,
                unclear_items,
            )
            if local_cat is not None:
                resolved_cat = local_cat
                clean_reason = (
                    f"Urgency term ('{_clean_ws(item.quote)}') appears alongside a confirmed deadline; "
                    "clarify scope or acceptance criteria for this item."
                )

        normalized_unclear.append(
            item.model_copy(
                update={
                    "id": f"unc_{idx}",
                    "title": clean_title,
                    "category": resolved_cat,
                    "reason": clean_reason,
                    "suggested_question": clean_question or None,
                }
            )
        )

    # Step 3: Gap Checklist, Draft Brief, Deliverables & Readiness Score.
    missing_items = build_missing_items(
        confirmed_items,
        project_type=project_type,
        unclear_items=normalized_unclear,
    )
    draft_brief = build_draft_brief(
        project_type=project_type,
        confirmed_items=confirmed_items,
        unclear_items=normalized_unclear,
        missing_items=missing_items,
        regex_findings=regex_findings,
    )
    deliverables_checklist = build_deliverables_checklist(
        project_type=project_type,
        confirmed_items=confirmed_items,
        unclear_items=normalized_unclear,
        missing_items=missing_items,
        detected_deliverables=llm_result.payload.detected_deliverables,
    )
    readiness_score = _compute_readiness_score(
        confirmed_items=confirmed_items,
        unclear_items=normalized_unclear,
    )

    # Step 4: React-Flow Impact Graph, Ranked A/B Quick Questions & Copy-Ready Chat Message.
    impact_graph = build_impact_graph(
        unclear_items=normalized_unclear,
        missing_items=missing_items,
        deliverables_checklist=deliverables_checklist,
        has_confirmed_timeline=has_confirmed_timeline,
    )
    quick_questions = build_quick_questions(
        project_type=project_type,
        unclear_items=normalized_unclear,
        missing_items=missing_items,
        deliverables_checklist=deliverables_checklist,
        impact_graph=impact_graph,
        has_confirmed_timeline=has_confirmed_timeline,
    )
    copy_ready_chat_message = build_copy_ready_chat_message(
        project_type=project_type,
        confirmed_items=confirmed_items,
        quick_questions=quick_questions,
    )

    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    logger.info(
        "verifier status=ok project_type=%s char_count=%d confirmed=%d unclear=%d missing=%d demoted=%d score=%d latency_ms=%.2f fallback_mode=%s",
        project_type,
        len(raw_text),
        len(confirmed_items),
        len(normalized_unclear),
        len(missing_items),
        demoted_count,
        readiness_score,
        latency_ms,
        llm_result.fallback_mode,
    )

    meta = AnalysisMeta(
        analysis_mode="rules_fallback" if llm_result.fallback_mode else "llm_plus_rules",
        model=llm_result.model,
        verifier_demoted_count=demoted_count,
        processing_time_ms=latency_ms,
        char_count=len(raw_text),
        source_type=source_type,
        stateless_privacy=True,
        stateless_verified=True,
        processed_at_utc=datetime.now(timezone.utc).isoformat(),
        fallback_mode=llm_result.fallback_mode,
        llm_retries_used=llm_result.llm_retries_used,
        pipeline_steps_executed=list(_PIPELINE_STEPS),
        layer_mode=llm_result.layer_mode,
        layers_executed=list(llm_result.layers_executed),
        layers_skipped=list(llm_result.layers_skipped),
        layer_trace=list(llm_result.layer_trace),
        change_log=list(llm_result.change_log),
        pii_masked_count=llm_result.pii_masked_count,
        warnings=warnings,
    )

    return AnalyzeResponse(
        raw_text=raw_text,
        project_type=project_type,
        readiness_score=readiness_score,
        confirmed_items=confirmed_items,
        unclear_items=normalized_unclear,
        missing_items=missing_items,
        regex_findings=regex_findings,
        draft_brief=draft_brief,
        deliverables_checklist=deliverables_checklist,
        impact_graph=impact_graph,
        quick_questions=quick_questions,
        copy_ready_chat_message=copy_ready_chat_message,
        meta=meta,
    )
