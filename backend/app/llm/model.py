"""Centralized LLM configuration for OpenRouter via LangChain.

All agent calls request structured Pydantic outputs. No node parses free-form
model prose into JSON.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Protocol, TypeVar

import httpx
import openai
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import LLMError, LLMNotConfiguredError, LLMOutputTruncatedError
from app.utils.retry import retry_async

logger = logging.getLogger(__name__)

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class StructuredLLM(Protocol):
    """Minimal interface used by agents. Tests inject a deterministic fake."""

    async def structured(
        self,
        schema: type[SchemaT],
        *,
        system: str,
        user: str,
    ) -> SchemaT: ...


def _error_status(exc: Exception) -> int | None:
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        return status
    response = getattr(exc, "response", None)
    if response is not None:
        code = getattr(response, "status_code", None)
        if isinstance(code, int):
            return code
    return None


def _is_retryable(exc: Exception) -> bool:
    if isinstance(
        exc,
        (
            openai.APIConnectionError,
            openai.APITimeoutError,
            openai.RateLimitError,
            openai.InternalServerError,
            httpx.TimeoutException,
            httpx.TransportError,
            asyncio.TimeoutError,
        ),
    ):
        return True
    return _error_status(exc) in {408, 409, 425, 429, 500, 502, 503, 504}


def _is_output_truncated(exc: Exception) -> bool:
    truncated_type = getattr(openai, "LengthFinishReasonError", None)
    if truncated_type is not None and isinstance(exc, truncated_type):
        return True
    message = str(exc).lower()
    if "length limit was reached" in message:
        return True
    return "finish_reason" in message and "length" in message


def _is_schema_method_unsupported(exc: Exception) -> bool:
    if _error_status(exc) not in {400, 422}:
        return False
    message = str(exc).lower()
    markers = (
        "response_format",
        "json_schema",
        "json schema",
        "structured output",
        "function calling",
        "tools",
        "tool_choice",
        "not supported",
        "unsupported",
    )
    return any(marker in message for marker in markers)


def _safe_message(exc: Exception) -> str:
    text = " ".join(str(exc).split())
    return (text[:500] + "…") if len(text) > 500 else text


class LLMClient:
    """OpenRouter chat model wrapper with structured outputs, timeouts and retries."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: ChatOpenAI | None = None

    def _get_model(self) -> ChatOpenAI:
        key = self.settings.openrouter_key
        if not key:
            raise LLMNotConfiguredError(
                "The AI model is not configured. Set OPENROUTER_API_KEY on the backend and restart it."
            )
        if self._model is None:
            self._model = ChatOpenAI(
                model=self.settings.openrouter_model,
                api_key=key,
                base_url=self.settings.openrouter_base_url,
                temperature=self.settings.openrouter_temperature,
                max_tokens=self.settings.openrouter_max_tokens,
                max_completion_tokens=self.settings.openrouter_max_tokens,
                timeout=self.settings.openrouter_timeout_seconds,
                max_retries=0,
                extra_body={"reasoning": {"enabled": self.settings.openrouter_reasoning_enabled}},
                default_headers={
                    "HTTP-Referer": self.settings.openrouter_app_url,
                    "X-Title": self.settings.openrouter_app_title,
                },
            )
        return self._model

    async def structured(
        self,
        schema: type[SchemaT],
        *,
        system: str,
        user: str,
    ) -> SchemaT:
        model = self._get_model()
        messages = [SystemMessage(content=system), HumanMessage(content=user)]
        attempts = max(1, self.settings.openrouter_max_retries + 1)
        last_exc: Exception | None = None

        # Prefer strict JSON Schema outputs. Some OpenRouter models only support
        # tool calling, so fall back once to function calling (still structured).
        for method in ("json_schema", "function_calling"):
            try:
                runnable = model.with_structured_output(schema, method=method)

                async def _invoke() -> SchemaT:
                    result = await runnable.ainvoke(messages)
                    if isinstance(result, schema):
                        return result
                    if isinstance(result, dict):
                        return schema.model_validate(result)
                    raise LLMError("The AI model returned an empty or malformed structured response.")

                return await retry_async(
                    _invoke,
                    attempts=attempts,
                    base_delay=self.settings.retry_base_delay_seconds,
                    retry_if=_is_retryable,
                    on_retry=lambda attempt, exc, delay: logger.warning(
                        "LLM call failed (attempt %s/%s, method=%s), retrying in %.1fs: %s",
                        attempt,
                        attempts,
                        method,
                        delay,
                        _safe_message(exc),
                    ),
                )
            except LLMNotConfiguredError:
                raise
            except LLMError:
                raise
            except Exception as exc:  # noqa: BLE001 - translated to a domain error below
                last_exc = exc
                if _is_output_truncated(exc):
                    logger.warning(
                        "LLM output was cut off at the token limit (max_tokens=%s).",
                        self.settings.openrouter_max_tokens,
                    )
                    raise LLMOutputTruncatedError(
                        "The AI model reached its output limit before it finished the response."
                    ) from exc
                if method == "json_schema" and _is_schema_method_unsupported(exc):
                    logger.info(
                        "Model %s rejected json_schema mode; retrying with function_calling: %s",
                        self.settings.openrouter_model,
                        _safe_message(exc),
                    )
                    continue
                logger.error("LLM structured call failed: %s", _safe_message(exc))
                raise LLMError(f"The AI model request failed: {_safe_message(exc)}") from exc

        raise LLMError(f"The AI model request failed: {_safe_message(last_exc or Exception('unknown error'))}")


def create_llm(settings: Settings) -> LLMClient:
    return LLMClient(settings)
