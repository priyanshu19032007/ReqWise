from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app.config import get_settings
from app.rules.gap_ontology import MANDATORY_CATEGORIES, build_missing_items, normalize_category
from app.rules.regex_backup import extract_regex_findings
from app.schemas import (
    AnalyzeResponse,
    ConfirmedItem,
    LLMConfirmedCandidate,
    LLMDeliverableCandidate,
    LLMExtractionPayload,
    LLMUnclearCandidate,
)
from app.services.llm_reader import LLMReadResult, read_requirements_with_llm
from app.services.verifier import analyze_brief

FIXTURES_PATH = Path(__file__).resolve().parent / "fixtures" / "sample_briefs.json"


def _load_sample_briefs() -> list[dict[str, object]]:
    return json.loads(FIXTURES_PATH.read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def _offline_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep verifier unit tests deterministic and offline unless explicitly mocked."""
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


def test_core_demo_brief_requirements() -> None:
    """Verify core demo brief captures vague spans, 5 TBC gaps, sorted quick questions, and valid graph."""
    raw_text = "Build a modern website quickly."
    response = analyze_brief(raw_text, "website")

    assert isinstance(response, AnalyzeResponse)
    assert response.raw_text == raw_text

    unclear_by_lower = {
        item.quote.lower(): item
        for item in response.unclear_items
        if item.quote is not None and item.start_idx is not None and item.end_idx is not None
    }
    for term in ("modern", "quickly"):
        assert term in unclear_by_lower
        item = unclear_by_lower[term]
        assert item.start_idx is not None and item.end_idx is not None
        assert raw_text[item.start_idx : item.end_idx].lower() == term

    missing_by_cat = {item.category: item.status_label for item in response.missing_items}
    assert set(missing_by_cat.keys()) == set(MANDATORY_CATEGORIES)
    assert all(status == "To Be Confirmed" for status in missing_by_cat.values())

    assert 2 <= len(response.quick_questions) <= 4
    blocks_counts = [qq.blocks_count for qq in response.quick_questions]
    assert blocks_counts == sorted(blocks_counts, reverse=True)
    assert response.copy_ready_chat_message.strip() != ""

    node_ids = {node.id for node in response.impact_graph.nodes}
    assert len(node_ids) > 0
    for edge in response.impact_graph.edges:
        assert edge.source in node_ids
        assert edge.target in node_ids


def test_anti_hallucination_demotes_fabricated_quote() -> None:
    """Fabricated Pass 1 quotes absent from raw_text must be demoted to unclear_items."""
    raw_text = "We need a basic company site for our clinic."
    fabricated_quote = "5 pages with Stripe checkout"

    mocked_llm = LLMReadResult(
        payload=LLMExtractionPayload(
            confirmed_candidates=[
                LLMConfirmedCandidate(
                    title="Stripe Checkout & 5 Pages",
                    category="core_features",
                    exact_quote=fabricated_quote,
                    summary="Fabricated requirement.",
                )
            ],
            unclear_candidates=[],
            detected_deliverables=[],
        ),
        model="gemini-2.5-flash",
        fallback_mode=False,
        llm_retries_used=0,
    )

    with patch("app.services.verifier.read_requirements_with_llm", return_value=mocked_llm):
        response = analyze_brief(raw_text, "website")

    confirmed_quotes = [item.quote for item in response.confirmed_items]
    assert fabricated_quote not in confirmed_quotes

    demoted = [
        item
        for item in response.unclear_items
        if item.demoted_from_confirmed is True and item.source == "demoted_unverified_quote"
    ]
    assert len(demoted) == 1
    assert demoted[0].start_idx is None
    assert demoted[0].end_idx is None
    assert response.meta.verifier_demoted_count >= 1


@pytest.mark.parametrize("vague_word", ["quickly", "ASAP"])
def test_vague_word_in_confirmed_candidates_is_demoted(vague_word: str) -> None:
    """Purely vague quotes placed in confirmed_candidates by Pass 1 must be demoted."""
    raw_text = f"Build a landing page for our studio {vague_word}."

    mocked_llm = LLMReadResult(
        payload=LLMExtractionPayload(
            confirmed_candidates=[
                LLMConfirmedCandidate(
                    title="Delivery Speed",
                    category="timeline_deadline",
                    exact_quote=vague_word,
                    summary="Client asked for fast delivery.",
                )
            ],
            unclear_candidates=[],
            detected_deliverables=[],
        ),
        model="gemini-2.5-flash",
        fallback_mode=False,
        llm_retries_used=0,
    )

    with patch("app.services.verifier.read_requirements_with_llm", return_value=mocked_llm):
        response = analyze_brief(raw_text, "website")

    assert all(item.quote.lower() != vague_word.lower() for item in response.confirmed_items)
    demoted = [
        item
        for item in response.unclear_items
        if item.demoted_from_confirmed is True
        and item.quote is not None
        and item.quote.lower() == vague_word.lower()
    ]
    assert len(demoted) == 1
    item = demoted[0]
    assert item.start_idx is not None and item.end_idx is not None
    assert raw_text[item.start_idx : item.end_idx] == item.quote


@pytest.mark.parametrize("fixture_entry", _load_sample_briefs(), ids=lambda b: str(b["id"]))
def test_span_index_invariants_across_all_fixtures(fixture_entry: dict[str, object]) -> None:
    """Every indexed item across all 5 sample briefs must satisfy strict slice invariants."""
    raw_text = str(fixture_entry["raw_text"])
    project_type = str(fixture_entry["project_type"])
    expected_vague = [str(term).lower() for term in fixture_entry["expected_vague_quotes"]]  # type: ignore[arg-type]

    response = analyze_brief(raw_text, project_type)  # type: ignore[arg-type]

    for c_item in response.confirmed_items:
        assert 0 <= c_item.start_idx < c_item.end_idx <= len(raw_text)
        assert raw_text[c_item.start_idx : c_item.end_idx] == c_item.quote

    for u_item in response.unclear_items:
        if u_item.start_idx is not None or u_item.end_idx is not None:
            assert u_item.start_idx is not None and u_item.end_idx is not None
            assert 0 <= u_item.start_idx < u_item.end_idx <= len(raw_text)
            if u_item.quote is not None:
                assert raw_text[u_item.start_idx : u_item.end_idx] == u_item.quote

    for rx in response.regex_findings:
        assert 0 <= rx.start_idx < rx.end_idx <= len(raw_text)
        assert raw_text[rx.start_idx : rx.end_idx] == rx.matched_text

    found_vague = {
        u.quote.lower()
        for u in response.unclear_items
        if u.quote is not None
    }
    for term in expected_vague:
        assert term in found_vague


def test_regex_backup_extracts_and_promotes_missed_facts() -> None:
    """Regex backup must extract dates, budgets, URLs, emails, and counts and promote missed ones."""
    raw_text = (
        "Build 5 pages like https://acme.example.com for ₹25,000 or $500 "
        "by 15 Feb 2027. Contact owner@acme.io."
    )
    findings, backups = extract_regex_findings(raw_text)
    rule_ids = {f.rule_id for f in findings}
    assert {"explicit_count", "reference_url", "budget_mention", "explicit_deadline", "email_address"} <= rule_ids
    assert len(backups) >= 5

    # Simulate Pass 1 returning zero candidates; verifier step 2 must promote regex backups.
    empty_llm = LLMReadResult(
        payload=LLMExtractionPayload(),
        model="gemini-2.5-flash",
        fallback_mode=False,
        llm_retries_used=0,
    )
    with patch("app.services.verifier.read_requirements_with_llm", return_value=empty_llm):
        response = analyze_brief(raw_text, "website")

    promoted_quotes = {
        item.quote: item
        for item in response.confirmed_items
        if item.match_type == "regex_backup"
    }
    for expected_quote in ("5 pages", "https://acme.example.com", "₹25,000", "$500", "15 Feb 2027", "owner@acme.io"):
        assert expected_quote in promoted_quotes
        item = promoted_quotes[expected_quote]
        assert raw_text[item.start_idx : item.end_idx] == expected_quote


def test_fallback_resilience_on_missing_key_and_gemini_exception(monkeypatch: pytest.MonkeyPatch) -> None:
    """Both missing API key and runtime Gemini errors must trigger clean fallback without crashing."""
    raw_text = "Need 5 pages with a contact form by 2027-03-01."

    # 1. Missing API key
    res_no_key = analyze_brief(raw_text, "website")
    assert isinstance(res_no_key, AnalyzeResponse)
    assert res_no_key.meta.fallback_mode is True
    assert res_no_key.meta.analysis_mode == "rules_fallback"

    # 2. Gemini SDK raises an unexpected timeout/network exception
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-present")
    get_settings.cache_clear()

    def _boom(**kwargs: object) -> object:
        raise TimeoutError("Simulated Gemini timeout")

    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=_boom))
    with patch("app.services.llm_reader._get_genai_client", return_value=fake_client):
        llm_res = read_requirements_with_llm(raw_text, "website")
        assert llm_res.fallback_mode is True
        resp = analyze_brief(raw_text, "website", llm_result=llm_res)
        assert isinstance(resp, AnalyzeResponse)
        assert resp.meta.fallback_mode is True
        assert resp.meta.stateless_verified is True


def test_distinct_unclear_items_sharing_sentence_span_preserved_and_matched() -> None:
    """Distinct unclear items citing the same sentence span must all be kept and matched in quick_questions."""
    prefix = "Build a restaurant website with table reservation and online menu. "
    shared_sentence = "Need an admin panel with refund policy and cancellation rules for orders."
    raw_text = prefix + shared_sentence

    mocked_llm = LLMReadResult(
        payload=LLMExtractionPayload(
            confirmed_candidates=[],
            unclear_candidates=[
                LLMUnclearCandidate(
                    title="Admin panel details",
                    category="core_features",
                    reason="Admin controls and staff permissions are unspecified.",
                    exact_quote=shared_sentence,
                ),
                LLMUnclearCandidate(
                    title="Refund policy",
                    category="core_features",
                    reason="Refund eligibility window and percentage are unspecified.",
                    exact_quote=shared_sentence,
                ),
                LLMUnclearCandidate(
                    title="Cancellation rules",
                    category="core_features",
                    reason="Cancellation cutoff timing is unspecified.",
                    exact_quote=shared_sentence,
                ),
            ],
            detected_deliverables=[],
        ),
        model="openrouter:test",
        fallback_mode=False,
        llm_retries_used=0,
    )

    with patch("app.services.verifier.read_requirements_with_llm", return_value=mocked_llm):
        response = analyze_brief(raw_text, "website")

    titles = [u.title for u in response.unclear_items]
    assert "Admin panel details" in titles
    assert "Refund policy" in titles
    assert "Cancellation rules" in titles
    for u in response.unclear_items:
        if u.title in {"Admin panel details", "Refund policy", "Cancellation rules"}:
            assert u.start_idx is not None and u.end_idx is not None
            assert raw_text[u.start_idx : u.end_idx] == shared_sentence

    qq_targets = {qq.target_item_id: qq for qq in response.quick_questions}
    unc_ids_by_title = {u.title: u.id for u in response.unclear_items}
    matched_topics = [
        t for t in ("Admin panel details", "Refund policy", "Cancellation rules")
        if unc_ids_by_title[t] in qq_targets
    ]
    assert len(matched_topics) >= 2
    assert any("refund" in qq.question.lower() for qq in response.quick_questions)
    assert any("cancel" in qq.question.lower() for qq in response.quick_questions)


def test_deliverables_deduplication_and_non_deliverable_constraint_filtering() -> None:
    """Duplicate LLM/confirmed deliverables merge cleanly and budget constraints are excluded."""
    raw_text = (
        "Build a restaurant site with online menu, table reservation, and UPI payment "
        "with a budget of ₹25,000."
    )
    mocked_llm = LLMReadResult(
        payload=LLMExtractionPayload(
            confirmed_candidates=[
                LLMConfirmedCandidate(
                    title="Online menu display",
                    category="pages_scope",
                    exact_quote="online menu",
                    summary="Display digital restaurant menu.",
                ),
                LLMConfirmedCandidate(
                    title="Table reservation feature",
                    category="core_features",
                    exact_quote="table reservation",
                    summary="Allow guests to book tables.",
                ),
                LLMConfirmedCandidate(
                    title="UPI payment support",
                    category="core_features",
                    exact_quote="UPI payment",
                    summary="Accept UPI payments.",
                ),
                LLMConfirmedCandidate(
                    title="Budget constraint",
                    category="budget",
                    exact_quote="₹25,000",
                    summary="Budget capped at ₹25,000.",
                ),
            ],
            unclear_candidates=[],
            detected_deliverables=[
                LLMDeliverableCandidate(
                    title="Online menu",
                    category="pages_scope",
                    evidence_quote="online menu",
                ),
                LLMDeliverableCandidate(
                    title="Table reservation system",
                    category="core_features",
                    evidence_quote="table reservation",
                ),
                LLMDeliverableCandidate(
                    title="UPI payment",
                    category="core_features",
                    evidence_quote="UPI payment",
                ),
            ],
        ),
        model="groq:test",
        fallback_mode=False,
        llm_retries_used=0,
    )

    with patch("app.services.verifier.read_requirements_with_llm", return_value=mocked_llm):
        response = analyze_brief(raw_text, "website")

    deliv_titles_lower = [d.title.lower() for d in response.deliverables_checklist]
    assert sum("table reservation" in t for t in deliv_titles_lower) == 1
    assert sum("online menu" in t for t in deliv_titles_lower) == 1
    assert sum("upi payment" in t for t in deliv_titles_lower) == 1
    assert all("budget" not in t for t in deliv_titles_lower)


def test_draft_brief_no_double_prefix_and_suppresses_represented_constraints() -> None:
    """Draft brief markdown never repeats To Be Confirmed twice and avoids duplicating regex constraints."""
    raw_text = "Build a modern website in 4 weeks with budget ₹25,000."
    mocked_llm = LLMReadResult(
        payload=LLMExtractionPayload(
            confirmed_candidates=[
                LLMConfirmedCandidate(
                    title="4-Week Timeline",
                    category="timeline_deadline",
                    exact_quote="in 4 weeks",
                    summary="Target delivery in 4 weeks.",
                ),
            ],
            unclear_candidates=[],
            detected_deliverables=[],
        ),
        model="groq:test",
        fallback_mode=False,
        llm_retries_used=0,
    )

    with patch("app.services.verifier.read_requirements_with_llm", return_value=mocked_llm):
        response = analyze_brief(raw_text, "website")

    md = response.draft_brief.markdown
    assert "- [To Be Confirmed] To Be Confirmed" not in md
    assert "- [To Be Confirmed]" in md

    sections_by_heading = {s.heading: s for s in response.draft_brief.sections}
    timeline_section = sections_by_heading["Timeline & Target Deadline"]
    assert any("in 4 weeks" in line for line in timeline_section.confirmed)

    extra_section = sections_by_heading.get("Additional Verified Constraints & Contacts")
    if extra_section is not None:
        assert all("in 4 weeks" not in line for line in extra_section.confirmed)
        assert any("₹25,000" in line for line in extra_section.confirmed)


def test_impact_graph_blocks_count_and_blocked_count_direction() -> None:
    """Gap nodes carry outgoing blocks_count (blocked_count=0); deliverable nodes carry incoming blocked_count."""
    response = analyze_brief("Build a modern website quickly.", "website")

    outgoing: dict[str, int] = {}
    incoming: dict[str, int] = {}
    for edge in response.impact_graph.edges:
        outgoing[edge.source] = outgoing.get(edge.source, 0) + 1
        incoming[edge.target] = incoming.get(edge.target, 0) + 1

    for node in response.impact_graph.nodes:
        if node.data.kind in {"unclear", "missing"}:
            assert node.data.blocks_count == outgoing.get(node.id, 0)
            assert node.data.blocked_count == 0
        elif node.data.kind == "deliverable":
            assert node.data.blocks_count == 0
            assert node.data.blocked_count == incoming.get(node.id, 0)

    deliv_nodes = {n.id: n for n in response.impact_graph.nodes if n.data.kind == "deliverable"}
    assert deliv_nodes["deliv_ia"].data.blocked_count > 0
    assert deliv_nodes["deliv_ui"].data.blocked_count > 0


def test_deterministic_fallback_routes_tbd_clause_to_unclear_items() -> None:
    """Fallback must route TBD-clause features/subjects to unclear_items, never confirmed_items."""
    raw_text = (
        "We need a restaurant booking website in 4 weeks with table reservation, "
        "online menu, and UPI payment. Budget is Rs 1.5 lakh. Admin panel details, "
        "refund policy, and exact cancellation rules are still TBD."
    )
    response = analyze_brief(raw_text, "website")

    assert response.meta.fallback_mode is True
    confirmed_titles = [c.title for c in response.confirmed_items]
    assert "Admin / Dashboard View" not in confirmed_titles
    assert all("admin panel" not in c.quote.lower() for c in response.confirmed_items)
    assert any("in 4 weeks" in c.quote for c in response.confirmed_items)
    assert any("Rs 1.5 lakh" in c.quote for c in response.confirmed_items)

    unclear_titles_lower = [u.title.lower() for u in response.unclear_items]
    assert any("admin panel" in t for t in unclear_titles_lower)
    assert any("refund policy" in t for t in unclear_titles_lower)
    assert any("cancellation rules" in t for t in unclear_titles_lower)
    for item in response.unclear_items:
        if item.start_idx is not None and item.end_idx is not None and item.quote is not None:
            assert raw_text[item.start_idx : item.end_idx] == item.quote


def test_category_normalization_covers_synonyms_and_compound_labels() -> None:
    """Synonym and compound LLM category labels must resolve to canonical mandatory categories."""
    assert normalize_category("Timeline") == "timeline_deadline"
    assert normalize_category("4 Weeks Timeline") == "timeline_deadline"
    assert normalize_category("Feature") == "core_features"
    assert normalize_category("Payment") == "core_features"
    assert normalize_category("UPI Payment Integration") == "core_features"
    assert normalize_category("Website Pages & Menu") == "pages_scope"
    assert normalize_category("Budget & Pricing") == "budget"

    confirmed = [
        ConfirmedItem(
            id="conf_1",
            title="Delivery Timeline",
            category="4 Weeks Timeline",
            summary="Launch in 4 weeks.",
            quote="in 4 weeks",
            start_idx=0,
            end_idx=10,
            match_type="exact",
        ),
        ConfirmedItem(
            id="conf_2",
            title="Payment Flow",
            category="Payment",
            summary="UPI checkout.",
            quote="UPI payment",
            start_idx=11,
            end_idx=22,
            match_type="exact",
        ),
    ]
    missing = build_missing_items(confirmed, project_type="website")
    missing_cats = {m.category for m in missing}
    assert "timeline_deadline" not in missing_cats
    assert "core_features" not in missing_cats


def test_regex_backup_promotes_specific_timeline_inside_broad_confirmed_sentence() -> None:
    """Specific regex constraints inside a broad LLM sentence quote must still promote."""
    raw_text = "We need a restaurant booking website in 4 weeks with table reservation."
    mocked_llm = LLMReadResult(
        payload=LLMExtractionPayload(
            confirmed_candidates=[
                LLMConfirmedCandidate(
                    title="Restaurant booking website",
                    category="pages_scope",
                    exact_quote=raw_text,
                    summary="Restaurant booking site.",
                )
            ],
            unclear_candidates=[],
            detected_deliverables=[],
        ),
        model="openrouter:test",
        fallback_mode=False,
        llm_retries_used=0,
    )

    with patch("app.services.verifier.read_requirements_with_llm", return_value=mocked_llm):
        response = analyze_brief(raw_text, "website")

    assert any(
        c.quote == "in 4 weeks" and c.match_type == "regex_backup"
        for c in response.confirmed_items
    )
    assert all(m.category != "timeline_deadline" for m in response.missing_items)
