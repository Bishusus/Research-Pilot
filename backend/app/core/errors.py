"""Domain exceptions with stable HTTP mappings."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base class for expected application failures."""

    status_code: int = 500
    code: str = "internal_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code
        self.details = details


class BadRequestError(AppError):
    status_code = 400
    code = "bad_request"


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limited"


class ExternalServiceError(AppError):
    status_code = 502
    code = "external_service_error"


class LLMError(ExternalServiceError):
    code = "llm_error"


class LLMNotConfiguredError(LLMError):
    status_code = 503
    code = "llm_not_configured"


class LLMOutputTruncatedError(LLMError):
    """The model hit its output-token limit before it finished the response."""

    code = "llm_output_truncated"


class SearchError(ExternalServiceError):
    code = "search_error"


class SearchNotConfiguredError(SearchError):
    status_code = 503
    code = "search_not_configured"


class WorkflowError(AppError):
    status_code = 500
    code = "workflow_error"


class ExportError(AppError):
    status_code = 500
    code = "export_error"
