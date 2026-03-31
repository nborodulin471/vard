from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.ai_config import ai_settings
from app.models.enums import CellLanguage
from app.repositories import CellRepository
from app.schemas.ai import (
    AIAutocompleteRequest,
    AIAutocompleteResponse,
    AIHealthResponse,
    AIOllamaHealth,
    AISuggestRequest,
    AISuggestResponse,
)
from app.services.ai import AIService, AISchemaContextService, OllamaAIService, PromptBuilder
from app.services.schema_service import SchemaService

AIRequestPayload = AISuggestRequest | AIAutocompleteRequest


class AIAssistantService:
    """Простой сервис для AI-запросов notebook IDE.

    Поток данных остается линейным и читаемым:
    1. Проверяем, что пользователь видит нужную ячейку.
    2. При необходимости добавляем `schema_context`.
    3. Строим prompt.
    4. Вызываем AI-провайдера.
    5. Возвращаем нормализованный DTO без скрытых пост-обработок.
    """

    def __init__(
        self,
        provider: AIService | None = None,
        prompt_builder: PromptBuilder | None = None,
        schema_context_service: AISchemaContextService | None = None,
        schema_service: SchemaService | None = None,
        cell_repository: CellRepository | None = None,
    ) -> None:
        base_schema_service = schema_service or SchemaService()
        self.provider = provider or OllamaAIService(
            base_url=ai_settings.ollama_base_url,
            model_name=ai_settings.ollama_model,
            timeout_seconds=ai_settings.ollama_timeout_seconds,
        )
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.schema_context_service = schema_context_service or AISchemaContextService(base_schema_service)
        self.cell_repository = cell_repository or CellRepository()

    async def suggest(self, db: AsyncSession, user_id: int, payload: AISuggestRequest) -> AISuggestResponse:
        await self._ensure_cell_access(db, user_id, payload.cell_id)
        request_payload = await self._attach_schema_context(db, payload)
        prompt = self.prompt_builder.build_suggest_prompt(request_payload)
        return await self.provider.suggest(request_payload, prompt)

    async def autocomplete(
        self,
        db: AsyncSession,
        user_id: int,
        payload: AIAutocompleteRequest,
    ) -> AIAutocompleteResponse:
        await self._ensure_cell_access(db, user_id, payload.cell_id)
        request_payload = await self._attach_schema_context(db, payload)
        prompt = self.prompt_builder.build_autocomplete_prompt(request_payload)
        return await self.provider.autocomplete(request_payload, prompt)

    async def health(self) -> AIHealthResponse:
        is_available, detail = await OllamaAIService.check_availability(
            base_url=ai_settings.ollama_base_url,
            model_name=ai_settings.ollama_model,
            timeout_seconds=ai_settings.ollama_timeout_seconds,
        )
        return AIHealthResponse(
            status="ok" if is_available else "degraded",
            provider=getattr(self.provider, "provider_name", "unknown"),
            configured_model=getattr(self.provider, "model_name", "unknown"),
            fallback_mode="disabled",
            ollama=AIOllamaHealth(
                checked=True,
                available=is_available,
                detail=detail,
                base_url=ai_settings.ollama_base_url,
                configured_model=ai_settings.ollama_model,
            ),
        )

    async def _ensure_cell_access(self, db: AsyncSession, user_id: int, cell_id: int) -> None:
        cell = await self.cell_repository.get_cell_by_id_for_user(db, cell_id, user_id)
        if cell is not None:
            return

        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cell not found")

    async def _attach_schema_context(
        self,
        db: AsyncSession,
        payload: AIRequestPayload,
    ) -> AIRequestPayload:
        if payload.language != CellLanguage.SQL:
            return payload

        if payload.schema_context is not None:
            return payload

        schema_context = await self.schema_context_service.build_schema_context(db)
        if schema_context is None:
            return payload

        return payload.model_copy(update={"schema_context": schema_context})
