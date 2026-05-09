from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.ai_config import ai_settings
from app.schemas.ai import (
    AIAutocompleteRequest,
    AIAutocompleteResponse,
    AIAutocompleteSuggestion,
    AISuggestRequest,
    AISuggestResponse,
)
from app.services.ai.base import AIService
from app.services.ai.errors import AIProviderError
from app.services.ai.prompt_builder import AIPrompt

logger = logging.getLogger(__name__)


class OllamaAIService(AIService):
    """Минимальный адаптер к Ollama chat API."""

    provider_name = "ollama"

    def __init__(self, base_url: str, model_name: str, timeout_seconds: int) -> None:
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds

    async def suggest(self, payload: AISuggestRequest, prompt: AIPrompt) -> AISuggestResponse:
        _ = payload
        text = await self._chat(prompt=prompt, operation="suggest")
        return AISuggestResponse(response=text.strip())

    async def autocomplete(self, payload: AIAutocompleteRequest, prompt: AIPrompt) -> AIAutocompleteResponse:
        text = await self._chat(prompt=prompt, operation="autocomplete")
        insert_text = self._normalize_autocomplete_insert_text(text)
        insert_text = self._sanitize_autocomplete_insert_text(payload, insert_text)
        self._log_normalized_autocomplete(insert_text)
        suggestion = (
            None
            if insert_text is None
            else AIAutocompleteSuggestion(
                label="AI completion",
                insert_text=insert_text,
            )
        )
        return AIAutocompleteResponse(
            provider=self.provider_name,
            model=self.model_name,
            suggestion=suggestion,
        )

    async def _chat(self, *, prompt: AIPrompt, operation: str) -> str:
        payload = {
            "model": self.model_name,
            "stream": False,
            "think": False,
            "options": self._build_options(operation),
            "messages": [{"role": "system", "content": prompt.system}, *prompt.messages],
        }
        timeout = httpx.Timeout(self.timeout_seconds, connect=self.timeout_seconds)
        self._log_request(operation, payload)

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(f"{self.base_url}/api/chat", json=payload)
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            self._log_error(operation, "timeout")
            raise AIProviderError(
                "Ollama request timed out.",
                client_message="AI service timed out. Check /api/v1/ai/health.",
            ) from exc
        except httpx.HTTPStatusError as exc:
            self._log_error(operation, f"http_{exc.response.status_code}")
            raise AIProviderError(
                f"Ollama returned HTTP {exc.response.status_code}.",
                client_message="AI service returned an error. Check /api/v1/ai/health.",
            ) from exc
        except httpx.RequestError as exc:
            self._log_error(operation, type(exc).__name__)
            raise AIProviderError(
                "Ollama request failed.",
                client_message="AI service is temporarily unavailable. Check /api/v1/ai/health.",
            ) from exc

        self._log_response(operation, response.text)
        text = self._extract_response_text(response)
        if text is None:
            raise AIProviderError(
                "Ollama returned an unexpected response format.",
                client_message="AI service returned an invalid response. Check /api/v1/ai/health.",
            )
        return text

    @staticmethod
    def _sanitize_autocomplete_insert_text(payload: AIAutocompleteRequest, insert_text: str | None) -> str | None:
        if insert_text is None:
            return None

        candidate = insert_text.strip()
        if not candidate:
            return None

        prefix = payload.source[: payload.cursor_offset]
        suffix = payload.source[payload.cursor_offset :]

        # Models often return the completed whole line. Convert that to the actual insertion.
        if prefix and candidate.startswith(prefix):
            candidate = candidate[len(prefix) :].strip()
        if suffix and candidate.endswith(suffix):
            candidate = candidate[: -len(suffix)].strip()

        # Avoid low-value completions like "(", "( )", quotes, commas, etc.
        # They make manual toolbar completion feel broken; no suggestion is better.
        if all(not char.isalnum() and char != "_" for char in candidate):
            return None

        inside_double_quoted_string = prefix.endswith('"') and suffix.startswith('"')
        inside_single_quoted_string = prefix.endswith("'") and suffix.startswith("'")
        if inside_double_quoted_string or inside_single_quoted_string:
            if len(candidate) >= 2 and candidate[0] == candidate[-1] and candidate[0] in {"'", '"'}:
                return candidate[1:-1].strip() or None

        return candidate

    @staticmethod
    def _build_options(operation: str) -> dict[str, int | float]:
        if operation == "autocomplete":
            return {
                "temperature": 0.1,
                "top_p": 0.9,
                "num_predict": 80,
            }

        return {
            "temperature": 0.3,
            "top_p": 0.9,
            "num_predict": 256,
        }

    @staticmethod
    async def check_availability(base_url: str, model_name: str, timeout_seconds: int) -> tuple[bool, str]:
        timeout = httpx.Timeout(timeout_seconds, connect=timeout_seconds)
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(f"{base_url.rstrip('/')}/api/tags")
                response.raise_for_status()
        except httpx.TimeoutException:
            return False, f"Ollama health check timed out after {timeout_seconds} seconds."
        except httpx.HTTPStatusError as exc:
            return False, f"Ollama returned HTTP {exc.response.status_code} during health check."
        except httpx.RequestError as exc:
            return False, f"Ollama is unavailable: {exc!s}"

        payload = OllamaAIService._safe_json(response)
        models = payload.get("models", []) if isinstance(payload, dict) else []
        names = {item.get("name", "").strip() for item in models if isinstance(item, dict)}
        if model_name in names:
            return True, f"Ollama model '{model_name}' is available."
        return False, f"Ollama model '{model_name}' is not available."

    @staticmethod
    def _extract_response_text(response: httpx.Response) -> str | None:
        payload = OllamaAIService._safe_json(response)
        message = payload.get("message") if isinstance(payload, dict) else None
        text = message.get("content") if isinstance(message, dict) else None
        if isinstance(text, str):
            return text

        chunks: list[str] = []
        for raw_line in response.text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            chunk = OllamaAIService._safe_json_text(line)
            if not isinstance(chunk, dict):
                continue

            chunk_message = chunk.get("message")
            chunk_text = chunk_message.get("content") if isinstance(chunk_message, dict) else None
            if isinstance(chunk_text, str):
                chunks.append(chunk_text)

        if not chunks:
            return None
        return "".join(chunks)

    @staticmethod
    def _normalize_autocomplete_insert_text(text: str) -> str | None:
        candidate = text.strip()
        if not candidate:
            return None

        # Некоторые модели возвращают JSON-обертки или fenced code block с пояснением
        # ниже. Сначала разворачиваем вложенные форматы, затем забираем только код.
        for _ in range(3):
            candidate = OllamaAIService._extract_code_candidate(candidate)
            if not candidate:
                return None

            parsed_json = OllamaAIService._safe_json_text(candidate)
            if not isinstance(parsed_json, dict):
                break

            for key in ("insert_text", "completion", "response", "text"):
                value = parsed_json.get(key)
                if isinstance(value, str):
                    candidate = value
                    break
            else:
                return None

        candidate = OllamaAIService._extract_code_candidate(candidate)
        return candidate or None

    def _log_request(self, operation: str, payload: dict[str, Any]) -> None:
        if not ai_settings.ollama_log_io:
            return
        self._ensure_logger_enabled()
        logger.info(
            "AI/Ollama request operation=%s model=%s payload=%s",
            operation,
            self.model_name,
            self._clip_for_log(json.dumps(payload, ensure_ascii=False)),
        )

    def _log_response(self, operation: str, raw_text: str) -> None:
        if not ai_settings.ollama_log_io:
            return
        self._ensure_logger_enabled()
        logger.info(
            "AI/Ollama response operation=%s model=%s raw=%s",
            operation,
            self.model_name,
            self._clip_for_log(raw_text),
        )

    def _log_error(self, operation: str, reason: str) -> None:
        if not ai_settings.ollama_log_io:
            return
        self._ensure_logger_enabled()
        logger.warning(
            "AI/Ollama error operation=%s model=%s reason=%s",
            operation,
            self.model_name,
            reason,
        )

    def _log_normalized_autocomplete(self, insert_text: str | None) -> None:
        if not ai_settings.ollama_log_io:
            return
        self._ensure_logger_enabled()
        normalized = "<empty>" if insert_text is None else insert_text
        logger.info(
            "AI/Ollama normalized autocomplete model=%s insert_text=%s",
            self.model_name,
            self._clip_for_log(normalized),
        )

    @staticmethod
    def _clip_for_log(value: str) -> str:
        normalized = value.replace("\r", "\\r").replace("\n", "\\n")
        if len(normalized) <= ai_settings.ollama_log_max_chars:
            return normalized
        return f"{normalized[:ai_settings.ollama_log_max_chars]}..."

    @staticmethod
    def _ensure_logger_enabled() -> None:
        if logger.handlers:
            logger.setLevel(logging.INFO)
            return

        handler = logging.StreamHandler()
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter("%(levelname)s:%(name)s:%(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False

    @staticmethod
    def _extract_code_candidate(text: str) -> str:
        code_block = OllamaAIService._extract_first_markdown_code_block(text)
        if code_block is not None:
            return code_block.strip()
        return OllamaAIService._strip_markdown_code_fence(text).strip()

    @staticmethod
    def _strip_markdown_code_fence(text: str) -> str:
        if not text.startswith("```"):
            return text

        lines = text.splitlines()
        if len(lines) < 2 or lines[-1].strip() != "```":
            return text

        return "\n".join(lines[1:-1])

    @staticmethod
    def _extract_first_markdown_code_block(text: str) -> str | None:
        match = re.search(r"```[^\n]*\n(.*?)\n```", text, re.DOTALL)
        if match is None:
            return None
        return match.group(1)

    @staticmethod
    def _safe_json(response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except ValueError:
            return {}
        return payload if isinstance(payload, dict) else {}

    @staticmethod
    def _safe_json_text(value: str) -> dict[str, Any] | None:
        try:
            payload = json.loads(value)
        except json.JSONDecodeError:
            return None
        return payload if isinstance(payload, dict) else None
