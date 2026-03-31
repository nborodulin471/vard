"""Контракты AI API для suggest, autocomplete и health.

Модуль специально держит простые и явные DTO:
- `suggest` возвращает один текстовый ответ;
- `autocomplete` возвращает одну inline-вставку или `null`;
- `notebook_context` приходит от клиента и не достраивается скрыто на backend;
- `schema_context` клиент может передать явно, а backend при необходимости
  добавляет снимок текущей схемы БД сам.
"""

from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import CellLanguage, CellType

MAX_AI_SOURCE_CHARS = 12_000
MAX_AI_NOTEBOOK_CONTEXT_CELLS = 8
MAX_AI_CONTEXT_CELL_SOURCE_CHARS = 4_000
MAX_AI_SCHEMA_TABLES = 24
MAX_AI_SCHEMA_COLUMNS_PER_TABLE = 48
MAX_AI_IDENTIFIER_CHARS = 128
MAX_AI_DIALECT_CHARS = 32
MAX_AI_USER_PROMPT_CHARS = 2_000
MAX_AI_CHAT_HISTORY_MESSAGES = 20
MAX_AI_CHAT_HISTORY_TEXT_CHARS = 6_000


class AINotebookContextCell(BaseModel):
    """Краткое описание соседней ячейки ноутбука."""

    # cell_id is used instead of plain id to keep API payload explicit for clients.
    cell_id: int
    order_index: int
    type: CellType
    language: CellLanguage
    source: str = Field(default="", max_length=MAX_AI_CONTEXT_CELL_SOURCE_CHARS)


class AISchemaColumnContext(BaseModel):
    """Описание одного столбца таблицы для SQL-контекста."""

    name: str = Field(max_length=MAX_AI_IDENTIFIER_CHARS)
    data_type: str = Field(max_length=MAX_AI_IDENTIFIER_CHARS)


class AISchemaTableContext(BaseModel):
    """Описание таблицы для SQL-контекста AI."""

    name: str = Field(max_length=MAX_AI_IDENTIFIER_CHARS)
    columns: list[AISchemaColumnContext] = Field(default_factory=list, max_length=MAX_AI_SCHEMA_COLUMNS_PER_TABLE)


class AISchemaContext(BaseModel):
    """Снимок схемы БД, который можно передать в AI-запрос."""

    dialect: str = Field(default="postgresql", max_length=MAX_AI_DIALECT_CHARS)
    tables: list[AISchemaTableContext] = Field(default_factory=list, max_length=MAX_AI_SCHEMA_TABLES)


class AIChatMessage(BaseModel):
    """Элемент истории диалога пользователя с AI-панелью."""

    role: Literal["user", "assistant"]
    text: str = Field(default="", max_length=MAX_AI_CHAT_HISTORY_TEXT_CHARS)


class AISuggestRequest(BaseModel):
    """Запрос на текстовую подсказку по выбранной ячейке."""

    cell_id: int
    language: CellLanguage
    source: str = Field(default="", max_length=MAX_AI_SOURCE_CHARS)
    user_prompt: str | None = Field(default=None, max_length=MAX_AI_USER_PROMPT_CHARS)
    response_language: Literal["ru", "en"] | None = None
    notebook_context: list[AINotebookContextCell] = Field(default_factory=list, max_length=MAX_AI_NOTEBOOK_CONTEXT_CELLS)
    schema_context: AISchemaContext | None = None
    chat_history: list[AIChatMessage] = Field(default_factory=list, max_length=MAX_AI_CHAT_HISTORY_MESSAGES)


class AISuggestResponse(BaseModel):
    """Ответ AI-панели в виде одной текстовой реплики."""

    response: str


class AIAutocompleteRequest(BaseModel):
    """Запрос на inline-дополнение кода в позиции курсора."""

    cell_id: int
    language: CellLanguage
    source: str = Field(default="", max_length=MAX_AI_SOURCE_CHARS)
    cursor_offset: int = Field(ge=0)
    notebook_context: list[AINotebookContextCell] = Field(default_factory=list, max_length=MAX_AI_NOTEBOOK_CONTEXT_CELLS)
    schema_context: AISchemaContext | None = None


class AIAutocompleteSuggestion(BaseModel):
    """Одна нормализованная вставка для Monaco."""

    label: str
    insert_text: str
    detail: str | None = None


class AIAutocompleteResponse(BaseModel):
    """Ответ autocomplete с метаданными провайдера."""

    provider: str
    model: str
    suggestion: AIAutocompleteSuggestion | None = None


class AIOllamaHealth(BaseModel):
    """Техническое состояние соединения с Ollama."""

    checked: bool
    available: bool | None = None
    detail: str | None = None
    base_url: str | None = None
    configured_model: str | None = None


class AIHealthResponse(BaseModel):
    """Сводный ответ для `/api/v1/ai/health`."""

    status: Literal["ok", "degraded"]
    provider: str
    configured_model: str
    fallback_mode: str
    ollama: AIOllamaHealth
