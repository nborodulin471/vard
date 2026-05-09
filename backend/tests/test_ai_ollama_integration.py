from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient

# Делает пакет `app` доступным, если pytest запущен не из каталога backend.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api.v1 import ai as ai_router_module
from app.core.ai_config import ai_settings
from app.services.ai import OllamaAIService, PromptBuilder
from app.services.ai_assistant_service import AIAssistantService


class _AccessibleCellRepository:
    async def get_cell_by_id_for_user(self, db: Any, cell_id: int, user_id: int) -> SimpleNamespace:
        _ = (db, user_id)
        return SimpleNamespace(id=cell_id)


class _MissingCellRepository:
    async def get_cell_by_id_for_user(self, db: Any, cell_id: int, user_id: int) -> None:
        _ = (db, cell_id, user_id)
        return None


class _NoopSchemaContextService:
    async def build_schema_context(self, db: Any) -> None:
        _ = db
        return None


class _UnexpectedCallProvider:
    provider_name = "unexpected"
    model_name = "unexpected"

    async def suggest(self, payload: Any, prompt: Any) -> Any:
        _ = (payload, prompt)
        raise AssertionError("Provider should not be called in this scenario.")

    async def autocomplete(self, payload: Any, prompt: Any) -> Any:
        _ = (payload, prompt)
        raise AssertionError("Provider should not be called in this scenario.")


def _provider(timeout_seconds: int = 2, base_url: str = "http://mock-ollama.local") -> OllamaAIService:
    return OllamaAIService(
        base_url=base_url,
        model_name="qwen3:8b",
        timeout_seconds=timeout_seconds,
    )


def _build_service(
    *,
    provider: Any | None = None,
    cell_repository: Any | None = None,
) -> AIAssistantService:
    return AIAssistantService(
        provider=provider or _provider(),
        prompt_builder=PromptBuilder(),
        schema_context_service=_NoopSchemaContextService(),
        cell_repository=cell_repository or _AccessibleCellRepository(),
    )


def _build_client(*, service: AIAssistantService) -> TestClient:
    app = FastAPI()
    app.include_router(ai_router_module.router, prefix="/api/v1")

    async def _override_db() -> Any:
        yield None

    def _override_user() -> Any:
        return SimpleNamespace(id=7)

    def _override_service() -> AIAssistantService:
        return service

    app.dependency_overrides[ai_router_module.get_db_session] = _override_db
    app.dependency_overrides[ai_router_module.get_current_user] = _override_user
    app.dependency_overrides[ai_router_module.get_ai_assistant_service] = _override_service

    return TestClient(app)


def _suggest_payload(cell_id: int = 11) -> dict[str, Any]:
    return {
        "cell_id": cell_id,
        "language": "python",
        "source": "print('hello')",
        "user_prompt": "Сделай код понятнее",
        "notebook_context": [],
        "schema_context": None,
        "chat_history": [],
    }


def _autocomplete_payload(cell_id: int = 11) -> dict[str, Any]:
    source = "result = "
    return {
        "cell_id": cell_id,
        "language": "python",
        "source": source,
        "cursor_offset": len(source),
        "notebook_context": [],
        "schema_context": None,
    }


def test_suggest_endpoint_returns_text_response(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = self
        request_payload = kwargs["json"]
        assert request_payload["think"] is False
        assert request_payload["options"] == {"temperature": 0.3, "top_p": 0.9, "num_predict": 256}
        payload = {"message": {"content": "Переименуйте переменную и уберите дублирование."}}
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/suggest", json=_suggest_payload())

    assert response.status_code == 200
    assert response.json() == {"response": "Переименуйте переменную и уберите дублирование."}


def test_autocomplete_endpoint_returns_normalized_insert_text(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = self
        request_payload = kwargs["json"]
        assert request_payload["think"] is False
        assert request_payload["options"] == {"temperature": 0.1, "top_p": 0.9, "num_predict": 80}
        payload = {"message": {"content": "```python\nvalue = total + tax\n```"}}
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/autocomplete", json=_autocomplete_payload())

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "ollama"
    assert payload["model"] == "qwen3:8b"
    assert payload["suggestion"] == {
        "label": "AI completion",
        "insert_text": "value = total + tax",
        "detail": None,
    }


def test_autocomplete_ignores_explanation_after_fenced_code_block(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, kwargs)
        payload = {
            "message": {
                "content": "```python\nprint(\"Hello, World!\")\n```\n\nThe print function does not require any suffix."
            }
        }
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/autocomplete", json=_autocomplete_payload())

    assert response.status_code == 200
    assert response.json()["suggestion"] == {
        "label": "AI completion",
        "insert_text": 'print("Hello, World!")',
        "detail": None,
    }


def test_autocomplete_trims_whole_line_response_to_insert_text(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, kwargs)
        payload = {"message": {"content": 'print("Hello, World!")'}}
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post(
        "/api/v1/ai/autocomplete",
        json={
            "cell_id": 11,
            "language": "python",
            "source": 'print("")',
            "cursor_offset": len('print("'),
            "notebook_context": [],
            "schema_context": None,
        },
    )

    assert response.status_code == 200
    assert response.json()["suggestion"] == {
        "label": "AI completion",
        "insert_text": "Hello, World!",
        "detail": None,
    }


def test_autocomplete_returns_null_on_punctuation_only_provider_response(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, kwargs)
        payload = {"message": {"content": "( )"}}
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/autocomplete", json=_autocomplete_payload())

    assert response.status_code == 200
    assert response.json()["suggestion"] is None


def test_autocomplete_returns_null_on_empty_provider_response(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, kwargs)
        payload = {"message": {"content": "   "}}
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/autocomplete", json=_autocomplete_payload())

    assert response.status_code == 200
    assert response.json()["suggestion"] is None


def test_autocomplete_unwraps_nested_json_insert_text(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, kwargs)
        payload = {
            "message": {
                "content": '```json\n{"response":"{\\n  \\"insert_text\\": \\"pass\\\\n\\"\\n}"}\n```'
            }
        }
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/autocomplete", json=_autocomplete_payload())

    assert response.status_code == 200
    assert response.json()["suggestion"] == {
        "label": "AI completion",
        "insert_text": "pass",
        "detail": None,
    }


def test_autocomplete_logs_raw_and_normalized_response_when_enabled(monkeypatch: Any, capsys: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, kwargs)
        payload = {"message": {"content": '```json\n{"insert_text":"pass\\n"}\n```'}}
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)
    monkeypatch.setattr(ai_settings, "ollama_log_io", True)
    monkeypatch.setattr(ai_settings, "ollama_log_max_chars", 400)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/autocomplete", json=_autocomplete_payload())

    assert response.status_code == 200
    captured = capsys.readouterr()
    stderr_text = captured.err
    assert "AI/Ollama request operation=autocomplete" in stderr_text
    assert "AI/Ollama response operation=autocomplete" in stderr_text
    assert "AI/Ollama normalized autocomplete" in stderr_text
    assert "pass" in stderr_text


def test_autocomplete_returns_503_on_invalid_provider_format(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, kwargs)
        payload = {"message": {"unexpected": "shape"}}
        return httpx.Response(status_code=200, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service())
    response = client.post("/api/v1/ai/autocomplete", json=_autocomplete_payload())

    assert response.status_code == 503
    assert "invalid response" in response.json()["detail"].lower()


def test_suggest_returns_503_on_ollama_timeout(monkeypatch: Any) -> None:
    async def _post(self: httpx.AsyncClient, url: str, **kwargs: Any) -> httpx.Response:
        _ = (self, url, kwargs)
        raise httpx.TimeoutException("timeout")

    monkeypatch.setattr(httpx.AsyncClient, "post", _post, raising=True)

    client = _build_client(service=_build_service(provider=_provider(timeout_seconds=1)))
    response = client.post("/api/v1/ai/suggest", json=_suggest_payload())

    assert response.status_code == 503
    assert "timed out" in response.json()["detail"].lower()


def test_suggest_returns_404_for_unknown_cell_id() -> None:
    client = _build_client(
        service=_build_service(
            provider=_UnexpectedCallProvider(),
            cell_repository=_MissingCellRepository(),
        )
    )

    response = client.post("/api/v1/ai/suggest", json=_suggest_payload(cell_id=9999))

    assert response.status_code == 404
    assert response.json()["detail"] == "Cell not found"


def test_health_endpoint_returns_degraded_payload(monkeypatch: Any) -> None:
    async def _check_availability(base_url: str, model_name: str, timeout_seconds: int) -> tuple[bool, str]:
        _ = (base_url, model_name, timeout_seconds)
        return False, "Ollama is unavailable."

    monkeypatch.setattr(OllamaAIService, "check_availability", staticmethod(_check_availability))

    client = _build_client(service=_build_service())
    response = client.get("/api/v1/ai/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["provider"] == "ollama"
    assert payload["configured_model"] == "qwen3:8b"
    assert payload["fallback_mode"] == "disabled"
    assert payload["ollama"]["checked"] is True
    assert payload["ollama"]["available"] is False
