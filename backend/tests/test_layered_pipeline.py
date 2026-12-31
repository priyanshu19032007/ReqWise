from __future__ import annotations

import json
import logging
import socket
import threading
import time
from typing import Any
from unittest.mock import patch

import httpx
import pytest

from app.config import get_settings
from app.schemas import AnalyzeResponse
from app.services.layered_pipeline import _get_http_client, reset_cooldowns
from app.services.verifier import analyze_brief


@pytest.fixture(autouse=True)
def _reset_env_and_cooldowns(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure clean settings cache and provider cooldown state around every test."""
    reset_cooldowns()
    defaults = {
        "LAYER_MODE": "relay",
        "LAYER_CHAIN": "groq,extra,openrouter",
        "GROQ_API_KEY": "",
        "GROQ_MODEL": "",
        "GROQ_BASE_URL": "https://api.groq.com/openai/v1",
        "EXTRA_OPENAI_API_KEY": "",
        "EXTRA_OPENAI_MODEL": "",
        "EXTRA_OPENAI_BASE_URL": "",
        "OPENROUTER_API_KEY": "",
        "OPENROUTER_MODEL": "",
        "OPENROUTER_BASE_URL": "https://openrouter.ai/api/v1",
        "GEMINI_API_KEY": "",
        "ENABLE_PII_MASKING": "true",
        "PROVIDER_TIMEOUT_SECONDS": "12.0",
        "PROVIDER_COOLDOWN_SECONDS": "60.0",
        "MAX_CHANGE_LOG_FORWARD": "20",
        "MAX_REVIEWER_NEW_CONFIRMED": "5",
        "MAX_REVIEWER_NEW_UNCLEAR": "8",
    }
    for var, val in defaults.items():
        monkeypatch.setenv(var, val)
    _get_http_client.cache_clear()
    get_settings.cache_clear()
    yield
    reset_cooldowns()
    _get_http_client.cache_clear()
    get_settings.cache_clear()


def _configure_three_providers(monkeypatch: pytest.MonkeyPatch, layer_mode: str = "relay") -> None:
    monkeypatch.setenv("LAYER_MODE", layer_mode)
    monkeypatch.setenv("LAYER_CHAIN", "groq,extra,openrouter")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq-key")
    monkeypatch.setenv("GROQ_MODEL", "groq-test-model")
    monkeypatch.setenv("GROQ_BASE_URL", "https://groq.mock.local/v1")
    monkeypatch.setenv("EXTRA_OPENAI_API_KEY", "test-extra-key")
    monkeypatch.setenv("EXTRA_OPENAI_MODEL", "extra-test-model")
    monkeypatch.setenv("EXTRA_OPENAI_BASE_URL", "https://extra.mock.local/v1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-or-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "or-test-model")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://openrouter.mock.local/v1")
    get_settings.cache_clear()


def _chat_completion_response(content_obj: dict[str, Any] | str, status_code: int = 200) -> httpx.Response:
    text = content_obj if isinstance(content_obj, str) else json.dumps(content_obj)
    return httpx.Response(
        status_code=status_code,
        json={"choices": [{"message": {"content": text}}]},
    )


def test_sequential_relay_order_and_compact_diff_passing(monkeypatch: pytest.MonkeyPatch) -> None:
    """3-provider relay runs strictly sequentially, forwards compact change_log, and merges patches."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    raw_text = "Need 5 pages and a contact form with scalable architecture."

    call_order: list[str] = []
    seen_prompts: dict[str, str] = {}
    in_flight = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight
        assert in_flight == 0, "Providers must run strictly sequentially, never concurrently"
        in_flight += 1
        try:
            body = json.loads(request.content.decode("utf-8"))
            user_prompt = body["messages"][1]["content"]
            host = request.url.host

            if host == "groq.mock.local":
                call_order.append("groq")
                seen_prompts["groq"] = user_prompt
                return _chat_completion_response(
                    {
                        "confirmed_candidates": [
                            {
                                "title": "5-Page Scope",
                                "category": "pages_scope",
                                "exact_quote": "5 pages",
                                "summary": "Client requested 5 pages.",
                            },
                            {
                                "title": "Scalable Architecture",
                                "category": "definition_of_done",
                                "exact_quote": "scalable architecture",
                                "summary": "Scalable architecture requested.",
                            },
                        ],
                        "unclear_candidates": [],
                        "detected_deliverables": [],
                    }
                )
            if host == "extra.mock.local":
                call_order.append("extra")
                seen_prompts["extra"] = user_prompt
                assert '"from": "none"' in user_prompt and '"to": "confirmed"' in user_prompt
                return _chat_completion_response(
                    {
                        "add_confirmed": [
                            {
                                "title": "Contact Form",
                                "category": "core_features",
                                "exact_quote": "contact form",
                                "summary": "Lead capture contact form requested.",
                            }
                        ],
                        "add_unclear": [],
                        "demote_to_unclear": [],
                        "remove_ids": [],
                        "add_deliverables": ["Contact Form Handler"],
                    }
                )
            if host == "openrouter.mock.local":
                call_order.append("openrouter")
                seen_prompts["openrouter"] = user_prompt
                assert '"action": "added"' in user_prompt
                assert '"item_id": "conf_3"' in user_prompt
                return _chat_completion_response(
                    {
                        "add_confirmed": [],
                        "add_unclear": [],
                        "demote_to_unclear": [
                            {
                                "item_id": "conf_2",
                                "reason": "Scalable lacks concrete traffic targets.",
                            }
                        ],
                        "remove_ids": [],
                        "add_deliverables": [],
                    }
                )
            raise AssertionError(f"Unexpected host: {host}")
        finally:
            in_flight -= 1

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp = analyze_brief(raw_text, "website")

    assert call_order == ["groq", "extra", "openrouter"]
    assert resp.meta.fallback_mode is False
    assert resp.meta.layers_executed == [
        "groq:extractor",
        "extra:gap_auditor",
        "openrouter:ambiguity_reviewer",
    ]

    confirmed_quotes = {item.quote for item in resp.confirmed_items}
    assert {"5 pages", "contact form"} <= confirmed_quotes
    assert "scalable architecture" not in confirmed_quotes

    demoted = [u for u in resp.unclear_items if u.demoted_from_confirmed]
    assert any(u.quote == "scalable architecture" for u in demoted)
    assert any(entry.get("action") == "demoted" and entry.get("to") == "unclear" for entry in resp.meta.change_log)


def test_quote_lock_blocks_fabricated_addition_and_verbatim_removal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Layer 2 cannot add non-verbatim quotes or remove verbatim Layer 1 quotes."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    monkeypatch.setenv("LAYER_CHAIN", "groq,extra")
    get_settings.cache_clear()
    raw_text = "Build 5 pages with a contact form."

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "groq.mock.local":
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "5 Pages",
                            "category": "pages_scope",
                            "exact_quote": "5 pages",
                            "summary": "5 pages requested.",
                        }
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        return _chat_completion_response(
            {
                "add_confirmed": [
                    {
                        "title": "Fabricated Payment",
                        "category": "core_features",
                        "exact_quote": "Stripe billing portal",
                        "summary": "Invented requirement.",
                    },
                    {
                        "title": "Reworded Pages",
                        "category": "pages_scope",
                        "exact_quote": "5 pages",
                        "summary": "Duplicate rewording.",
                    },
                ],
                "add_unclear": [],
                "demote_to_unclear": [],
                "remove_ids": ["conf_1"],  # Valid verbatim quote must NOT be removable
                "add_deliverables": [],
            }
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp = analyze_brief(raw_text, "website")

    assert any(c.quote == "5 pages" for c in resp.confirmed_items)
    assert all(c.quote != "Stripe billing portal" for c in resp.confirmed_items)
    blocked = [e for e in resp.meta.change_log if e.get("action") == "blocked_by_lock"]
    assert len(blocked) >= 3


def test_no_ping_pong_rule_prevents_readding_demoted_quote(monkeypatch: pytest.MonkeyPatch) -> None:
    """Once an earlier layer demotes/removes a quote, later layers cannot re-add it to confirmed."""
    monkeypatch.setenv("LAYER_MODE", "relay")
    monkeypatch.setenv("LAYER_CHAIN", "groq,extra,openrouter,gemini")
    monkeypatch.setenv("GROQ_API_KEY", "k1")
    monkeypatch.setenv("GROQ_MODEL", "m1")
    monkeypatch.setenv("GROQ_BASE_URL", "https://groq.mock.local/v1")
    monkeypatch.setenv("EXTRA_OPENAI_API_KEY", "k2")
    monkeypatch.setenv("EXTRA_OPENAI_MODEL", "m2")
    monkeypatch.setenv("EXTRA_OPENAI_BASE_URL", "https://extra.mock.local/v1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "k3")
    monkeypatch.setenv("OPENROUTER_MODEL", "m3")
    monkeypatch.setenv("OPENROUTER_BASE_URL", "https://openrouter.mock.local/v1")
    get_settings.cache_clear()

    raw_text = "We need 5 pages and simple booking flow."

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host == "groq.mock.local":
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "Simple Booking",
                            "category": "core_features",
                            "exact_quote": "simple booking flow",
                            "summary": "Booking requested.",
                        }
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        if host == "extra.mock.local":
            return _chat_completion_response(
                {
                    "add_confirmed": [],
                    "add_unclear": [],
                    "demote_to_unclear": [],
                    "remove_ids": [],
                    "add_deliverables": [],
                }
            )
        return _chat_completion_response(
            {
                "add_confirmed": [],
                "add_unclear": [],
                "demote_to_unclear": [
                    {"item_id": "conf_1", "reason": "Simple is ambiguous."}
                ],
                "remove_ids": [],
                "add_deliverables": [],
            }
        )

    # Also test a 2nd-pass gap_auditor scenario after an item was demoted/removed:
    # configure custom 3-layer flow where Gemini (4th) or mocked Layer 4 tries add_confirmed.
    monkeypatch.setenv("GEMINI_API_KEY", "gem-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    get_settings.cache_clear()

    from app.schemas import LayerPatchPayload, LLMConfirmedCandidate

    gem_patch = LayerPatchPayload(
        add_confirmed=[
            LLMConfirmedCandidate(
                title="Re-add Simple Booking",
                category="core_features",
                exact_quote="simple booking flow",
                summary="Try re-adding demoted item.",
            )
        ]
    )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with (
        patch("app.services.layered_pipeline._get_http_client", return_value=mock_client),
        patch("app.services.layered_pipeline.call_gemini_structured", return_value=(gem_patch, 0)),
    ):
        resp = analyze_brief(raw_text, "website")

    assert all(c.quote != "simple booking flow" for c in resp.confirmed_items)
    assert any(
        e.get("action") == "blocked_by_lock" and e.get("layer") == 4
        for e in resp.meta.change_log
    )

    # Additionally verify explicit No-Ping-Pong guard when gap_auditor attempts to re-add a removed quote.
    monkeypatch.setenv("LAYER_CHAIN", "groq,extra")
    get_settings.cache_clear()

    def ping_pong_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "groq.mock.local":
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "Hallucinated Quote",
                            "category": "pages_scope",
                            "exact_quote": "invented feature x",
                            "summary": "Not in raw text.",
                        }
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        return _chat_completion_response(
            {
                "add_confirmed": [
                    {
                        "title": "Try Readd Removed",
                        "category": "pages_scope",
                        "exact_quote": "invented feature x",
                        "summary": "Re-add attempt.",
                    }
                ],
                "add_unclear": [],
                "demote_to_unclear": [],
                "remove_ids": ["conf_1"],
                "add_deliverables": [],
            }
        )

    mock_client_pp = httpx.Client(transport=httpx.MockTransport(ping_pong_handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client_pp):
        pp_resp = analyze_brief(raw_text, "website")
    assert all(c.quote != "invented feature x" for c in pp_resp.confirmed_items)


def test_role_enforcement_and_soft_caps(monkeypatch: pytest.MonkeyPatch) -> None:
    """ambiguity_reviewer cannot add_confirmed; soft caps limit additions to 5 confirmed / 8 unclear."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    monkeypatch.setenv("MAX_REVIEWER_NEW_CONFIRMED", "5")
    monkeypatch.setenv("MAX_REVIEWER_NEW_UNCLEAR", "8")
    get_settings.cache_clear()

    raw_text = (
        "Alpha1, Beta2, Gamma3, Delta4, Epsilon5, Zeta6, Eta7, "
        "vagueA, vagueB, vagueC, vagueD, vagueE, vagueF, vagueG, vagueH, vagueI, vagueJ."
    )
    seven_confirmed = [
        {
            "title": f"Item {i}",
            "category": "core_features",
            "exact_quote": tok,
            "summary": f"Item {tok}.",
        }
        for i, tok in enumerate(["Alpha1", "Beta2", "Gamma3", "Delta4", "Epsilon5", "Zeta6", "Eta7"], start=1)
    ]
    ten_unclear = [
        {
            "title": f"Unc {i}",
            "category": "pages_scope",
            "reason": f"Ambiguous term {i}",
            "exact_quote": f"vague{ch}",
        }
        for i, ch in enumerate(["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"], start=1)
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host == "groq.mock.local":
            return _chat_completion_response(
                {"confirmed_candidates": [], "unclear_candidates": [], "detected_deliverables": []}
            )
        if host == "extra.mock.local":
            return _chat_completion_response(
                {
                    "add_confirmed": seven_confirmed,
                    "add_unclear": [],
                    "demote_to_unclear": [],
                    "remove_ids": [],
                    "add_deliverables": [],
                }
            )
        return _chat_completion_response(
            {
                "add_confirmed": [
                    {
                        "title": "Sneaky Add",
                        "category": "core_features",
                        "exact_quote": "Eta7",
                        "summary": "Disallowed in layer 3.",
                    }
                ],
                "add_unclear": ten_unclear,
                "demote_to_unclear": [],
                "remove_ids": ["unc_1"],  # Disallowed in layer 3
                "add_deliverables": [],
            }
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp = analyze_brief(raw_text, "website")

    assert len(resp.confirmed_items) == 5
    assert all(c.quote != "Eta7" for c in resp.confirmed_items)
    assert len(resp.unclear_items) == 8
    assert any(
        e.get("action") == "blocked_by_lock" and e.get("role") == "ambiguity_reviewer"
        for e in resp.meta.change_log
    )


def test_429_cooldown_skip_without_data_loss(monkeypatch: pytest.MonkeyPatch) -> None:
    """HTTP 429 puts provider on cooldown, records rate_limited, preserves Layer 1 state, and skips on next call."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    monkeypatch.setenv("PROVIDER_COOLDOWN_SECONDS", "60")
    get_settings.cache_clear()

    raw_text = "Need 5 pages with Stripe checkout."
    extra_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal extra_calls
        host = request.url.host
        if host == "groq.mock.local":
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "5 Pages",
                            "category": "pages_scope",
                            "exact_quote": "5 pages",
                            "summary": "5 pages requested.",
                        }
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        if host == "extra.mock.local":
            extra_calls += 1
            return httpx.Response(status_code=429, json={"error": "rate limit"})
        body = json.loads(request.content.decode("utf-8"))
        # Layer 3 must still receive Layer 1's intact confirmed item.
        assert "5 pages" in body["messages"][1]["content"]
        return _chat_completion_response(
            {
                "add_confirmed": [],
                "add_unclear": [],
                "demote_to_unclear": [],
                "remove_ids": [],
                "add_deliverables": [],
            }
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        first = analyze_brief(raw_text, "website")
        assert "extra:rate_limited" in first.meta.layers_skipped
        assert any(c.quote == "5 pages" for c in first.confirmed_items)
        assert extra_calls == 1

        # Second call must skip 'extra' immediately due to cooldown without hitting extra.mock.local.
        second = analyze_brief(raw_text, "website")
        assert "extra:cooldown" in second.meta.layers_skipped
        assert extra_calls == 1
        assert any(c.quote == "5 pages" for c in second.confirmed_items)


def test_invalid_json_anti_drift_preserves_previous_state(monkeypatch: pytest.MonkeyPatch) -> None:
    """Malformed JSON from Layer 2 is discarded cleanly without losing Layer 1 state."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    raw_text = "Need 5 pages and user login."

    def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host == "groq.mock.local":
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "User Login",
                            "category": "core_features",
                            "exact_quote": "user login",
                            "summary": "Login requested.",
                        }
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        if host == "extra.mock.local":
            return _chat_completion_response("{not valid json!!!")
        body = json.loads(request.content.decode("utf-8"))
        assert "user login" in body["messages"][1]["content"]
        return _chat_completion_response(
            {
                "add_confirmed": [],
                "add_unclear": [],
                "demote_to_unclear": [],
                "remove_ids": [],
                "add_deliverables": [],
            }
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp = analyze_brief(raw_text, "website")

    assert "extra:invalid_json" in resp.meta.layers_skipped
    assert any(c.quote == "user login" for c in resp.confirmed_items)


def test_fast_mode_stops_after_first_succeeding_layer(monkeypatch: pytest.MonkeyPatch) -> None:
    """LAYER_MODE='fast' executes only Layer 1 and skips remaining providers."""
    _configure_three_providers(monkeypatch, layer_mode="fast")
    raw_text = "Need 5 pages for company showcase."
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.host)
        return _chat_completion_response(
            {
                "confirmed_candidates": [
                    {
                        "title": "5 Pages",
                        "category": "pages_scope",
                        "exact_quote": "5 pages",
                        "summary": "5 pages requested.",
                    }
                ],
                "unclear_candidates": [],
                "detected_deliverables": [],
            }
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp = analyze_brief(raw_text, "website")

    assert calls == ["groq.mock.local"]
    assert len(resp.meta.layers_executed) == 1
    assert resp.meta.layer_mode == "fast"


def test_all_providers_blank_or_down_uses_deterministic_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    """When all configured providers are blank or fail, deterministic fallback produces a valid response."""
    raw_text = "Need 5 pages with contact form by 15 Feb 2027."

    # Case 1: All blank
    resp_blank = analyze_brief(raw_text, "website")
    assert isinstance(resp_blank, AnalyzeResponse)
    assert resp_blank.meta.fallback_mode is True

    # Case 2: All configured providers return HTTP 503
    _configure_three_providers(monkeypatch, layer_mode="relay")

    def down_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code=503, json={"error": "service unavailable"})

    mock_client = httpx.Client(transport=httpx.MockTransport(down_handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp_down = analyze_brief(raw_text, "website")

    assert isinstance(resp_down, AnalyzeResponse)
    assert resp_down.meta.fallback_mode is True
    assert len(resp_down.meta.layers_executed) == 0
    assert len(resp_down.meta.layers_skipped) == 3


def test_pii_masking_roundtrip_and_exact_offset_invariant(monkeypatch: pytest.MonkeyPatch) -> None:
    """External LLM layers see masked placeholders only while final AnalyzeResponse restores exact original spans."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    monkeypatch.setenv("ENABLE_PII_MASKING", "true")
    get_settings.cache_clear()

    raw_text = (
        "Email client@example.com or call +91 9876543210, ref https://example.org, "
        "budget ₹25,000 by 2027."
    )
    external_payloads_seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        user_msg = body["messages"][1]["content"]
        external_payloads_seen.append(user_msg)

        # Ensure raw PII never leaves the server, while budget/year stay intact.
        assert "client@example.com" not in user_msg
        assert "+91 9876543210" not in user_msg
        assert "https://example.org" not in user_msg
        assert "[EMAIL_1]" in user_msg
        assert "[PHONE_1]" in user_msg
        assert "[URL_1]" in user_msg
        assert "₹25,000" in user_msg
        assert "2027" in user_msg

        if request.url.host == "groq.mock.local":
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "Client Email",
                            "category": "content_owner",
                            "exact_quote": "[EMAIL_1]",
                            "summary": "Contact email is [EMAIL_1].",
                        },
                        {
                            "title": "Reference URL",
                            "category": "pages_scope",
                            "exact_quote": "[URL_1]",
                            "summary": "Reference site [URL_1].",
                        },
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        if request.url.host == "extra.mock.local":
            return _chat_completion_response(
                {
                    "add_confirmed": [
                        {
                            "title": "Client Phone",
                            "category": "content_owner",
                            "exact_quote": "[PHONE_1]",
                            "summary": "Phone number [PHONE_1].",
                        }
                    ],
                    "add_unclear": [],
                    "demote_to_unclear": [],
                    "remove_ids": [],
                    "add_deliverables": [],
                }
            )
        return _chat_completion_response(
            {
                "add_confirmed": [],
                "add_unclear": [],
                "demote_to_unclear": [],
                "remove_ids": [],
                "add_deliverables": [],
            }
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp = analyze_brief(raw_text, "website")

    assert len(external_payloads_seen) == 3
    assert resp.meta.pii_masked_count >= 3

    quotes = {c.quote for c in resp.confirmed_items}
    assert "client@example.com" in quotes
    assert "+91 9876543210" in quotes
    assert "https://example.org" in quotes
    for item in resp.confirmed_items:
        assert raw_text[item.start_idx : item.end_idx] == item.quote


def test_zero_logging_privacy_across_relay_429_and_invalid_json(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Raw client sentinels and PII must never appear in logs or change_log across success, 429, and invalid JSON."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    sentinel = "SECRET_RELAY_TOKEN_4421"
    secret_email = "secret.user@test.com"
    raw_text = f"Build portal for {sentinel}, contact {secret_email}."

    # Scenario A: 3-layer relay with Layer 2 returning invalid JSON and Layer 3 quoting sentinel in reason
    def mixed_handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host == "groq.mock.local":
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "Portal Scope",
                            "category": "pages_scope",
                            "exact_quote": f"portal for {sentinel}",
                            "summary": "Custom portal.",
                        }
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        if host == "extra.mock.local":
            return _chat_completion_response("invalid-json-payload")
        return _chat_completion_response(
            {
                "add_confirmed": [],
                "add_unclear": [
                    {
                        "title": "Ambiguous Portal",
                        "category": "pages_scope",
                        "reason": f"Client wrote '{sentinel}' for {secret_email} without details.",
                        "exact_quote": sentinel,
                    }
                ],
                "demote_to_unclear": [],
                "remove_ids": [],
                "add_deliverables": [],
            }
        )

    # Scenario B: 429 failover
    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "extra.mock.local":
            return httpx.Response(status_code=429, json={"error": "rate limit"})
        return mixed_handler(request)

    with caplog.at_level(logging.DEBUG):
        with patch(
            "app.services.layered_pipeline._get_http_client",
            return_value=httpx.Client(transport=httpx.MockTransport(mixed_handler)),
        ):
            resp_a = analyze_brief(raw_text, "website")

        reset_cooldowns()
        with patch(
            "app.services.layered_pipeline._get_http_client",
            return_value=httpx.Client(transport=httpx.MockTransport(rate_limit_handler)),
        ):
            resp_b = analyze_brief(raw_text, "website")

    for resp in (resp_a, resp_b):
        serialized_log = json.dumps(resp.meta.change_log)
        assert sentinel not in serialized_log
        assert secret_email not in serialized_log

    for record in caplog.records:
        msg = record.getMessage()
        assert sentinel not in msg
        assert secret_email not in msg
        assert sentinel not in repr(record.args)
        assert secret_email not in repr(record.args)


def test_total_wall_clock_timeout_aborts_trickling_http_response(monkeypatch: pytest.MonkeyPatch) -> None:
    """Slow trickling HTTP response must abort strictly within PROVIDER_TIMEOUT_SECONDS total wall-clock time."""
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.bind(("127.0.0.1", 0))
    server_sock.listen(1)
    port = server_sock.getsockname()[1]

    stop_event = threading.Event()

    def _serve_slow_chunked() -> None:
        try:
            conn, _ = server_sock.accept()
            with conn:
                conn.recv(4096)
                conn.sendall(
                    b"HTTP/1.1 200 OK\r\n"
                    b"Content-Type: application/json\r\n"
                    b"Transfer-Encoding: chunked\r\n\r\n"
                )
                time.sleep(0.12)
                conn.sendall(b"2\r\n{\"\r\n")
                # Sleep longer than remaining budget in small steps; per-chunk read would reset without deadline.
                for _ in range(10):
                    if stop_event.is_set():
                        return
                    time.sleep(0.08)
                conn.sendall(b"0\r\n\r\n")
        except OSError:
            pass

    srv_thread = threading.Thread(target=_serve_slow_chunked, daemon=True)
    srv_thread.start()

    try:
        monkeypatch.setenv("LAYER_MODE", "relay")
        monkeypatch.setenv("LAYER_CHAIN", "groq")
        monkeypatch.setenv("GROQ_API_KEY", "test-key")
        monkeypatch.setenv("GROQ_MODEL", "test-model")
        monkeypatch.setenv("GROQ_BASE_URL", f"http://127.0.0.1:{port}/v1")
        monkeypatch.setenv("PROVIDER_TIMEOUT_SECONDS", "0.30")
        _get_http_client.cache_clear()
        get_settings.cache_clear()

        started = time.monotonic()
        resp = analyze_brief("Need 5 pages with contact form.", "website")
        elapsed = time.monotonic() - started

        assert elapsed < 0.70, f"Request exceeded wall-clock timeout: {elapsed:.2f}s"
        assert resp.meta.fallback_mode is True
        assert "groq:timeout" in resp.meta.layers_skipped
    finally:
        stop_event.set()
        server_sock.close()
        srv_thread.join(timeout=1.0)


def test_openrouter_reasoning_flag_gated_to_openrouter_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """reasoning={'enabled': False} must be sent only to OpenRouter and stripped on 400 fallback."""
    _configure_three_providers(monkeypatch, layer_mode="relay")
    raw_text = "Need 5 pages with contact form."
    seen_bodies_by_host: dict[str, list[dict[str, Any]]] = {}
    or_attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal or_attempts
        body = json.loads(request.content.decode("utf-8"))
        seen_bodies_by_host.setdefault(request.url.host, []).append(body)

        if request.url.host == "groq.mock.local":
            assert "reasoning" not in body
            return _chat_completion_response(
                {
                    "confirmed_candidates": [
                        {
                            "title": "5 Pages",
                            "category": "pages_scope",
                            "exact_quote": "5 pages",
                            "summary": "5 pages requested.",
                        }
                    ],
                    "unclear_candidates": [],
                    "detected_deliverables": [],
                }
            )
        if request.url.host == "extra.mock.local":
            assert "reasoning" not in body
            return _chat_completion_response(
                {
                    "add_confirmed": [],
                    "add_unclear": [],
                    "demote_to_unclear": [],
                    "remove_ids": [],
                    "add_deliverables": [],
                }
            )
        # OpenRouter receives reasoning={"enabled": False}, and retries cleanly without it on 400.
        or_attempts += 1
        if or_attempts == 1:
            assert body.get("reasoning") == {"enabled": False}
            return httpx.Response(status_code=400, json={"error": "unsupported param"})
        assert "reasoning" not in body
        assert "response_format" not in body
        return _chat_completion_response(
            {
                "add_confirmed": [],
                "add_unclear": [],
                "demote_to_unclear": [],
                "remove_ids": [],
                "add_deliverables": [],
            }
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(handler))
    with patch("app.services.layered_pipeline._get_http_client", return_value=mock_client):
        resp = analyze_brief(raw_text, "website")

    assert resp.meta.fallback_mode is False
    assert or_attempts == 2
    assert "reasoning" not in seen_bodies_by_host["groq.mock.local"][0]
    assert "reasoning" not in seen_bodies_by_host["extra.mock.local"][0]
