from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi import HTTPException

from app.core.ai_config import ai_settings
from app.schemas.ai import (
    AIChatMessage,
    AIAutocompleteRequest,
    AIAutocompleteResponse,
    AINotebookContextCell,
    AISchemaColumnContext,
    AISchemaContext,
    AISchemaTableContext,
    AISuggestRequest,
    AISuggestResponse,
)
from app.services.ai import OllamaAIService, PromptBuilder
from app.services.ai_assistant_service import AIAssistantService


class _FakeProvider:
    provider_name = "fake"
    model_name = "fake-model"

    def __init__(self) -> None:
        self.last_suggest_payload: AISuggestRequest | None = None
        self.last_autocomplete_payload: AIAutocompleteRequest | None = None

    async def suggest(self, payload: AISuggestRequest, prompt: Any) -> AISuggestResponse:
        _ = prompt
        self.last_suggest_payload = payload
        return AISuggestResponse(response=payload.source)

    async def autocomplete(self, payload: AIAutocompleteRequest, prompt: Any) -> AIAutocompleteResponse:
        _ = prompt
        self.last_autocomplete_payload = payload
        return AIAutocompleteResponse(provider=self.provider_name, model=self.model_name, suggestion=None)


class _FakeSchemaContextService:
    async def build_schema_context(self, db: Any) -> AISchemaContext:
        _ = db
        return AISchemaContext(
            dialect="postgresql",
            tables=[
                AISchemaTableContext(
                    name="public.demo",
                    columns=[AISchemaColumnContext(name="id", data_type="integer")],
                )
            ],
        )


class _AllowCellRepository:
    async def get_cell_by_id_for_user(self, db: Any, cell_id: int, user_id: int) -> SimpleNamespace:
        _ = (db, user_id)
        return SimpleNamespace(id=cell_id)


class _MissingCellRepository:
    async def get_cell_by_id_for_user(self, db: Any, cell_id: int, user_id: int) -> None:
        _ = (db, cell_id, user_id)
        return None


def test_prompt_builder_suggest_builds_structured_user_message() -> None:
    builder = PromptBuilder()
    payload = AISuggestRequest(
        cell_id=1,
        language="python",
        source="print('x')",
        user_prompt="make it shorter",
        notebook_context=[
            AINotebookContextCell(
                cell_id=2,
                order_index=0,
                type="markdown",
                language="markdown",
                source="This cell explains the goal.",
            )
        ],
        schema_context=AISchemaContext(
            dialect="postgresql",
            tables=[
                AISchemaTableContext(
                    name="public.users",
                    columns=[AISchemaColumnContext(name="id", data_type="integer")],
                )
            ],
        ),
    )

    prompt = builder.build_suggest_prompt(payload)
    user_message = prompt.messages[-1]["content"]

    assert prompt.content == user_message
    assert "Ответь на последнее сообщение пользователя" in prompt.system
    assert "Код выбранной ячейки — это контекст" in prompt.system
    assert "Не повторяй предыдущие ответы" in prompt.system
    assert "Язык ячейки: python" in user_message
    assert "Запрос пользователя:\nmake it shorter" in user_message
    assert "Контекст notebook:" in user_message
    assert "cell_id=2" in user_message
    assert "Схема БД:" in user_message
    assert "public.users" in user_message
    assert "Текущий код:\nprint('x')" in user_message
    assert user_message.strip().endswith("Запрос пользователя:\nmake it shorter")


def test_prompt_builder_suggest_adds_recent_chat_history_as_messages() -> None:
    builder = PromptBuilder()
    payload = AISuggestRequest(
        cell_id=1,
        language="python",
        source="print('x')",
        user_prompt="improve",
        chat_history=[
            AIChatMessage(role="user", text="older message"),
            AIChatMessage(role="assistant", text="first answer"),
            AIChatMessage(role="user", text="second question"),
            AIChatMessage(role="assistant", text="third answer"),
        ],
    )

    prompt = builder.build_suggest_prompt(payload)
    history_messages = prompt.messages[:-1]
    all_history_text = "\n".join(message["content"] for message in history_messages)

    assert [message["role"] for message in history_messages] == ["assistant", "user", "assistant"]
    assert "older message" not in all_history_text
    assert "first answer" in all_history_text
    assert "second question" in all_history_text
    assert "third answer" in all_history_text


def test_prompt_builder_clips_messages_by_config_limit() -> None:
    builder = PromptBuilder()
    previous_limit = ai_settings.ai_message_max_chars
    ai_settings.ai_message_max_chars = 5
    try:
        payload = AISuggestRequest(
            cell_id=1,
            language="python",
            source="print('x')",
            user_prompt="123456789",
            chat_history=[AIChatMessage(role="user", text="abcdefg")],
        )

        prompt = builder.build_suggest_prompt(payload)

        assert "12345" in prompt.content
        assert "123456789" not in prompt.content
        assert prompt.messages[0]["content"] == "abcde"
    finally:
        ai_settings.ai_message_max_chars = previous_limit


def test_prompt_builder_autocomplete_uses_cursor_marker_and_schema() -> None:
    builder = PromptBuilder()
    payload = AIAutocompleteRequest(
        cell_id=10,
        language="sql",
        source="SELECT * FROM ",
        cursor_offset=len("SELECT * FROM "),
        notebook_context=[
            AINotebookContextCell(
                cell_id=9,
                order_index=1,
                type="markdown",
                language="markdown",
                source="Use the demo table for defense queries.",
            )
        ],
        schema_context=AISchemaContext(
            dialect="postgresql",
            tables=[
                AISchemaTableContext(
                    name="public.users",
                    columns=[AISchemaColumnContext(name="id", data_type="integer")],
                )
            ],
        ),
    )

    prompt = builder.build_autocomplete_prompt(payload)
    user_message = prompt.messages[0]["content"]

    assert prompt.content == user_message
    assert "Complete the code at <CURSOR>." in prompt.system
    assert "Return only the code to insert." in prompt.system
    assert "Do not repeat existing code." in prompt.system
    assert "Do not explain." in prompt.system
    assert "LANGUAGE: sql" in user_message
    assert "Контекст notebook:" not in user_message
    assert "SCHEMA:" in user_message
    assert "public.users" in user_message
    assert "The marker <CURSOR> shows the current cursor position." in user_message
    assert "CODE:\nSELECT * FROM <CURSOR>" in user_message


def test_ollama_autocomplete_sanitizer_trims_existing_prefix_and_suffix() -> None:
    payload = AIAutocompleteRequest(
        cell_id=1,
        language="python",
        source='print("")',
        cursor_offset=len('print("'),
    )

    result = OllamaAIService._sanitize_autocomplete_insert_text(payload, 'print("Hello, World!")')

    assert result == "Hello, World!"


def test_ollama_autocomplete_sanitizer_drops_punctuation_only_completion() -> None:
    payload = AIAutocompleteRequest(
        cell_id=1,
        language="python",
        source="print",
        cursor_offset=len("print"),
    )

    result = OllamaAIService._sanitize_autocomplete_insert_text(payload, "( )")

    assert result is None


def test_ollama_builds_operation_specific_options() -> None:
    assert OllamaAIService._build_options("autocomplete") == {
        "temperature": 0.1,
        "top_p": 0.9,
        "num_predict": 80,
    }
    assert OllamaAIService._build_options("suggest") == {
        "temperature": 0.3,
        "top_p": 0.9,
        "num_predict": 256,
    }


def test_service_autocomplete_adds_schema_context_when_missing() -> None:
    provider = _FakeProvider()
    service = AIAssistantService(
        provider=provider,
        prompt_builder=PromptBuilder(),
        schema_context_service=_FakeSchemaContextService(),
        cell_repository=_AllowCellRepository(),
    )
    payload = AIAutocompleteRequest(
        cell_id=15,
        language="sql",
        source="SELECT * FROM ",
        cursor_offset=len("SELECT * FROM "),
        schema_context=None,
    )

    asyncio.run(service.autocomplete(db=SimpleNamespace(), user_id=7, payload=payload))

    assert provider.last_autocomplete_payload is not None
    assert provider.last_autocomplete_payload.schema_context is not None
    assert provider.last_autocomplete_payload.schema_context.tables[0].name == "public.demo"


def test_service_suggest_adds_schema_context_when_missing() -> None:
    provider = _FakeProvider()
    service = AIAssistantService(
        provider=provider,
        prompt_builder=PromptBuilder(),
        schema_context_service=_FakeSchemaContextService(),
        cell_repository=_AllowCellRepository(),
    )
    payload = AISuggestRequest(
        cell_id=20,
        language="sql",
        source="SELECT * FROM public.demo",
        user_prompt="optimize query",
        schema_context=None,
    )

    result = asyncio.run(service.suggest(db=SimpleNamespace(), user_id=7, payload=payload))

    assert result == AISuggestResponse(response="SELECT * FROM public.demo")
    assert provider.last_suggest_payload is not None
    assert provider.last_suggest_payload.schema_context is not None
    assert provider.last_suggest_payload.schema_context.tables[0].name == "public.demo"


def test_service_does_not_add_schema_context_for_python_request() -> None:
    provider = _FakeProvider()
    service = AIAssistantService(
        provider=provider,
        prompt_builder=PromptBuilder(),
        schema_context_service=_FakeSchemaContextService(),
        cell_repository=_AllowCellRepository(),
    )
    payload = AISuggestRequest(
        cell_id=21,
        language="python",
        source="print('demo')",
        user_prompt="shorten it",
        schema_context=None,
    )

    asyncio.run(service.suggest(db=SimpleNamespace(), user_id=7, payload=payload))

    assert provider.last_suggest_payload is not None
    assert provider.last_suggest_payload.schema_context is None


def test_service_raises_404_when_cell_is_not_accessible() -> None:
    provider = _FakeProvider()
    service = AIAssistantService(
        provider=provider,
        prompt_builder=PromptBuilder(),
        schema_context_service=_FakeSchemaContextService(),
        cell_repository=_MissingCellRepository(),
    )
    payload = AISuggestRequest(
        cell_id=404,
        language="python",
        source="print('x')",
        user_prompt="improve",
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(service.suggest(db=SimpleNamespace(), user_id=7, payload=payload))

    assert error.value.status_code == 404
    assert error.value.detail == "Cell not found"
    assert provider.last_suggest_payload is None
