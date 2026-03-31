from __future__ import annotations

import time
from typing import Any

from fastapi.testclient import TestClient
from app.schemas.ai import AIAutocompleteResponse, AISuggestResponse


def wait_for_ai_health(
    client: TestClient,
    *,
    timeout_seconds: float = 20.0,
    poll_interval_seconds: float = 1.0,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_seconds
    last_payload: dict[str, Any] | None = None

    while time.monotonic() < deadline:
        response = client.get("/api/v1/ai/health")
        if response.status_code == 200:
            payload = response.json()
            if isinstance(payload, dict):
                last_payload = payload
                if payload.get("status") in {"ok", "degraded"}:
                    return payload
        time.sleep(poll_interval_seconds)

    raise AssertionError(f"AI health-check did not become ready in time. Last payload: {last_payload}")


def assert_ai_health_payload(payload: dict[str, Any]) -> None:
    assert isinstance(payload.get("status"), str)
    assert payload["status"] in {"ok", "degraded"}
    assert isinstance(payload.get("provider"), str)
    assert isinstance(payload.get("configured_model"), str)
    assert isinstance(payload.get("fallback_mode"), str)
    assert isinstance(payload.get("ollama"), dict)

    ollama = payload["ollama"]
    assert isinstance(ollama.get("checked"), bool)
    assert isinstance(ollama.get("base_url"), (str, type(None)))
    assert isinstance(ollama.get("configured_model"), (str, type(None)))
    assert isinstance(ollama.get("detail"), (str, type(None)))
    assert isinstance(ollama.get("available"), (bool, type(None)))


def assert_suggest_payload(payload: dict[str, Any]) -> None:
    # Contract-level schema validation against backend DTO.
    AISuggestResponse.model_validate(payload)

    assert isinstance(payload.get("response"), str)


def assert_autocomplete_payload(payload: dict[str, Any]) -> None:
    # Contract-level schema validation against backend DTO.
    AIAutocompleteResponse.model_validate(payload)

    assert isinstance(payload.get("provider"), str)
    assert isinstance(payload.get("model"), str)

    suggestion = payload.get("suggestion")
    assert suggestion is None or isinstance(suggestion, dict)
    if suggestion is None:
        return

    assert isinstance(suggestion.get("label"), str)
    assert isinstance(suggestion.get("insert_text"), str)
    assert isinstance(suggestion.get("detail"), (str, type(None)))
