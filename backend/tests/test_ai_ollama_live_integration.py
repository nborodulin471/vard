from __future__ import annotations

import pytest

from tests.ai_live_helpers import assert_ai_health_payload, assert_autocomplete_payload, assert_suggest_payload, wait_for_ai_health


pytestmark = [pytest.mark.ai_integration, pytest.mark.ollama_live]


def test_ai_health_live_ollama_ready(
    ai_api_client,
    require_live_ollama,
) -> None:
    _ = require_live_ollama
    payload = wait_for_ai_health(ai_api_client, timeout_seconds=25)
    assert_ai_health_payload(payload)
    assert payload["provider"] == "ollama"
    assert payload["configured_model"] == "qwen2.5-coder:1.5b"


def test_ai_suggest_success_code_cell_contract(
    ai_api_client,
    require_live_ollama,
    test_entities,
) -> None:
    _ = require_live_ollama
    response = ai_api_client.post(
        "/api/v1/ai/suggest",
        json={
            "cell_id": test_entities.code_cell.id,
            "language": "python",
            "source": "def multiply(a, b):\n    return a * b\n",
            "user_prompt": "Сделай код короче",
            "notebook_context": [],
            "schema_context": None,
            "chat_history": [],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert_suggest_payload(payload)
    assert isinstance(payload["response"], str)


def test_ai_suggest_empty_source_safe_behavior(
    ai_api_client,
    require_live_ollama,
    test_entities,
) -> None:
    _ = require_live_ollama
    response = ai_api_client.post(
        "/api/v1/ai/suggest",
        json={
            "cell_id": test_entities.code_cell.id,
            "language": "python",
            "source": "",
            "user_prompt": "Предложи следующий шаг",
            "notebook_context": [],
            "schema_context": None,
            "chat_history": [],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert_suggest_payload(payload)


def test_ai_suggest_sql_with_schema_context_success(
    ai_api_client,
    require_live_ollama,
    test_entities,
) -> None:
    _ = require_live_ollama
    response = ai_api_client.post(
        "/api/v1/ai/suggest",
        json={
            "cell_id": test_entities.sql_cell.id,
            "language": "sql",
            "source": "SELECT region, SUM(amount) FROM public.demo_sales GROUP BY region",
            "user_prompt": "Предложи улучшение запроса",
            "notebook_context": [],
            "schema_context": {
                "dialect": "postgresql",
                "tables": [
                    {
                        "name": "public.demo_sales",
                        "columns": [
                            {"name": "sale_date", "data_type": "date"},
                            {"name": "region", "data_type": "text"},
                            {"name": "amount", "data_type": "numeric"},
                        ],
                    }
                ],
            },
            "chat_history": [],
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert_suggest_payload(payload)


def test_ai_suggest_unknown_cell_returns_404(
    ai_api_client,
    require_live_ollama,
) -> None:
    _ = require_live_ollama
    response = ai_api_client.post(
        "/api/v1/ai/suggest",
        json={
            "cell_id": 9_999_999,
            "language": "python",
            "source": "print('x')",
            "user_prompt": "Сделай лучше",
            "notebook_context": [],
            "schema_context": None,
            "chat_history": [],
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Cell not found"


def test_ai_autocomplete_live_response_shape(
    ai_api_client,
    require_live_ollama,
    test_entities,
) -> None:
    _ = require_live_ollama
    source = "SELECT *\nFROM "
    response = ai_api_client.post(
        "/api/v1/ai/autocomplete",
        json={
            "cell_id": test_entities.sql_cell.id,
            "language": "sql",
            "source": source,
            "cursor_offset": len(source),
            "notebook_context": [],
            "schema_context": None,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert_autocomplete_payload(payload)
    assert payload["provider"] == "ollama"


def test_ai_autocomplete_inline_success_contract(
    ai_api_client,
    require_live_ollama,
    test_entities,
) -> None:
    _ = require_live_ollama
    source = "def add(a, b):\n    return "
    response = ai_api_client.post(
        "/api/v1/ai/autocomplete",
        json={
            "cell_id": test_entities.code_cell.id,
            "language": "python",
            "source": source,
            "cursor_offset": len(source),
            "notebook_context": [],
            "schema_context": None,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert_autocomplete_payload(payload)
    assert isinstance(payload["provider"], str)
    assert isinstance(payload["model"], str)
