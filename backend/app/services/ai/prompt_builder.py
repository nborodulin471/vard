from dataclasses import dataclass

from app.core.ai_config import ai_settings
from app.schemas.ai import AIAutocompleteRequest, AINotebookContextCell, AISchemaContext, AISuggestRequest

AUTOCOMPLETE_PREFIX_CHARS = 500
AUTOCOMPLETE_SUFFIX_CHARS = 120


@dataclass(slots=True)
class AIPrompt:
    """Контейнер prompt для Ollama chat API."""

    content: str
    system: str
    messages: list[dict[str, str]]


class PromptBuilder:
    """
    Простой конструктор prompt-текста без скрытой логики.

    suggest:
    - фиксирует правила ответа в `system`;
    - передает в `user`-сообщении задачу, текущий код, notebook context и схему БД;
    - оставляет историю чата отдельными сообщениями.

    autocomplete:
    - передает только локальный контекст вокруг курсора;
    - для SQL добавляет схему БД;
    - просит короткий текст вставки без JSON-оберток и объяснений.
    """

    def build_suggest_prompt(self, payload: AISuggestRequest) -> AIPrompt:
        user_text = (payload.user_prompt or "").strip() or "Предложи улучшение."
        user_text = self._clip_message(user_text)
        user_message = self._build_suggest_user_message(payload, user_text)

        return AIPrompt(
            content=user_message,
            system=self._build_suggest_system_prompt(payload),
            messages=self._build_suggest_messages(payload, user_message),
        )

    def build_autocomplete_prompt(self, payload: AIAutocompleteRequest) -> AIPrompt:
        prefix = payload.source[: payload.cursor_offset]
        suffix = payload.source[payload.cursor_offset :]
        local_prefix = prefix[-AUTOCOMPLETE_PREFIX_CHARS:]
        local_suffix = suffix[:AUTOCOMPLETE_SUFFIX_CHARS]
        user_message = self._build_autocomplete_user_message(payload, local_prefix, local_suffix)

        return AIPrompt(
            content=user_message,
            system=self._build_autocomplete_system_prompt(),
            messages=[
                {
                    "role": "user",
                    "content": user_message,
                }
            ],
        )

    def _build_suggest_messages(self, payload: AISuggestRequest, user_message: str) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = []
        if ai_settings.ai_suggest_history_messages > 0:
            recent = payload.chat_history[-ai_settings.ai_suggest_history_messages :]
            for message in recent:
                text = self._clip_message(message.text.strip())
                if text:
                    messages.append({"role": message.role, "content": text})

        messages.append({"role": "user", "content": user_message})
        return messages

    def _build_suggest_system_prompt(self, payload: AISuggestRequest) -> str:
        system_parts = [
            "Ты помощник по коду для notebook-IDE.",
            "Дай один короткий и практический совет по улучшению текущего кода.",
            "Если видишь ошибку или риск, назови проблему и предложи исправление.",
            "Если код уже выглядит нормально, скажи это одной короткой фразой.",
            "Не используй markdown, списки, заголовки, префиксы ролей и длинные объяснения.",
            "Не переписывай весь код целиком, если достаточно одного точечного совета.",
            f"Ответ должен быть не длиннее {ai_settings.ai_message_max_chars} символов.",
        ]

        if payload.response_language == "ru":
            system_parts.append("Отвечай на русском языке.")
        elif payload.response_language == "en":
            system_parts.append("Answer in English.")

        return "\n".join(system_parts)

    def _build_suggest_user_message(self, payload: AISuggestRequest, user_text: str) -> str:
        parts = [
            f"Язык ячейки: {payload.language.value}",
            f"Задача пользователя:\n{user_text}",
        ]

        notebook_block = self._render_notebook_context(payload.notebook_context)
        if notebook_block:
            parts.append(f"Контекст notebook:\n{notebook_block}")

        schema_block = self._render_schema_context(payload.schema_context)
        if schema_block:
            parts.append(f"Схема БД:\n{schema_block}")

        source = payload.source.strip()
        source = source[:4000] if len(source) > 4000 else source
        parts.append(f"Текущий код:\n{source or '(empty)'}")

        return "\n\n".join(parts)

    def _build_autocomplete_system_prompt(self) -> str:
        return "\n".join(
            [
                "You are at the cursor in an IDE.",
                "Complete the code at <CURSOR>.",
                "Return only the code to insert at <CURSOR>.",
                "Do not explain the answer.",
                "Do not use markdown, code fences, or JSON.",
                "Do not repeat code that is already before or after the cursor.",
                "Prefer a short local completion.",
                "If there is no useful completion, return an empty string.",
            ]
        )

    def _build_autocomplete_user_message(
        self,
        payload: AIAutocompleteRequest,
        prefix: str,
        suffix: str,
    ) -> str:
        parts = [f"LANGUAGE: {payload.language.value}"]

        schema_block = self._render_schema_context(payload.schema_context)
        if schema_block:
            parts.append(f"SCHEMA:\n{schema_block}")

        parts.extend(
            [
                "The marker <CURSOR> shows the current cursor position.",
                f"CODE:\n{prefix}<CURSOR>{suffix}",
            ]
        )
        return "\n\n".join(parts)

    def _render_notebook_context(self, notebook_context: list[AINotebookContextCell]) -> str:
        if not notebook_context:
            return ""

        lines: list[str] = []
        for cell in notebook_context:
            source = cell.source.strip()
            if len(source) > 500:
                source = f"{source[:500]}..."

            lines.append(
                (
                    f"- cell_id={cell.cell_id}, order_index={cell.order_index}, "
                    f"type={cell.type.value}, language={cell.language.value}\n"
                    f"  source: {source or '(empty)'}"
                )
            )
        return "\n".join(lines)

    def _render_schema_context(self, schema_context: AISchemaContext | None) -> str:
        if schema_context is None or not schema_context.tables:
            return ""

        lines: list[str] = [f"dialect={schema_context.dialect}"]
        for table in schema_context.tables:
            columns = ", ".join(f"{column.name}:{column.data_type}" for column in table.columns)
            lines.append(f"- {table.name}: {columns or '(no columns)'}")
        return "\n".join(lines)

    def _clip_message(self, text: str) -> str:
        limit = ai_settings.ai_message_max_chars
        if len(text) <= limit:
            return text
        return text[:limit]
