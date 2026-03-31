class AIProviderError(Exception):
    """Ошибка AI-провайдера с безопасным сообщением для клиента."""

    def __init__(
        self,
        internal_message: str,
        *,
        client_message: str = "AI service is temporarily unavailable. Check /api/v1/ai/health.",
        status_code: int = 503,
    ) -> None:
        super().__init__(internal_message)
        self.internal_message = internal_message
        self.client_message = client_message
        self.status_code = status_code
