from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AISettings(BaseSettings):
    """Минимальная конфигурация подключения к Ollama."""

    ai_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:1.5b"
    ollama_timeout_seconds: int = 20
    ollama_log_io: bool = False
    ollama_log_max_chars: int = 1200
    ai_suggest_history_messages: int = 3
    ai_message_max_chars: int = 200

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @model_validator(mode="after")
    def validate_provider_settings(self) -> "AISettings":
        if self.ai_provider != "ollama":
            raise ValueError("AI_PROVIDER must be 'ollama'. Stub mode is no longer supported.")

        if not self.ollama_base_url.strip():
            raise ValueError("OLLAMA_BASE_URL must be provided when AI_PROVIDER=ollama.")
        if not self.ollama_model.strip():
            raise ValueError("OLLAMA_MODEL must be provided when AI_PROVIDER=ollama.")
        if self.ollama_timeout_seconds <= 0:
            raise ValueError("OLLAMA_TIMEOUT_SECONDS must be greater than 0 when AI_PROVIDER=ollama.")
        if self.ollama_log_max_chars <= 0:
            raise ValueError("OLLAMA_LOG_MAX_CHARS must be greater than 0.")
        if self.ai_suggest_history_messages < 0:
            raise ValueError("AI_SUGGEST_HISTORY_MESSAGES must be >= 0.")
        if self.ai_message_max_chars <= 0:
            raise ValueError("AI_MESSAGE_MAX_CHARS must be > 0.")

        return self


ai_settings = AISettings()
