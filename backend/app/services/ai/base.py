from abc import ABC, abstractmethod

from app.schemas.ai import AIAutocompleteRequest, AIAutocompleteResponse, AISuggestRequest, AISuggestResponse
from app.services.ai.prompt_builder import AIPrompt


class AIService(ABC):
    """Минимальный контракт AI-провайдера."""

    provider_name: str = "unknown"
    model_name: str = "unknown"

    @abstractmethod
    async def suggest(self, payload: AISuggestRequest, prompt: AIPrompt) -> AISuggestResponse:
        """Вернуть текстовый ответ для сценария `suggest`."""

    @abstractmethod
    async def autocomplete(self, payload: AIAutocompleteRequest, prompt: AIPrompt) -> AIAutocompleteResponse:
        """Вернуть одну вставку для сценария `autocomplete`."""
