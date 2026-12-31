"""Deterministic requirement verification and gap-detection rules."""

from app.rules.gap_ontology import (
    MANDATORY_CATEGORIES,
    build_copy_ready_chat_message,
    build_deliverables_checklist,
    build_draft_brief,
    build_impact_graph,
    build_missing_items,
    build_quick_questions,
    normalize_category,
)
from app.rules.regex_backup import RegexExtractionResult, extract_regex_findings
from app.rules.vague_lexicon import VagueMatch, is_purely_vague, scan_vague_terms

__all__ = [
    "MANDATORY_CATEGORIES",
    "RegexExtractionResult",
    "VagueMatch",
    "build_copy_ready_chat_message",
    "build_deliverables_checklist",
    "build_draft_brief",
    "build_impact_graph",
    "build_missing_items",
    "build_quick_questions",
    "extract_regex_findings",
    "is_purely_vague",
    "normalize_category",
    "scan_vague_terms",
]
