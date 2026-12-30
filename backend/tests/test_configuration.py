"""Configuration and failure-path tests for external integrations."""

from __future__ import annotations

import asyncio
import json

import pytest
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import LLMNotConfiguredError, SearchNotConfiguredError
from app.llm.model import LLMClient
from app.tools.web_search import TavilySearchClient


class _Probe(BaseModel):
    status: str


def test_missing_api_keys_fail_with_clear_errors_and_stay_out_of_public_config() -> None:
    settings = Settings(
        database_url="sqlite+aiosqlite:///:memory:",
        openrouter_api_key=None,
        tavily_api_key=None,
    )
    assert settings.llm_configured is False
    assert settings.search_configured is False
    public = settings.public_config()
    assert public["llm_configured"] is False
    assert public["search_configured"] is False
    assert "api_key" not in json.dumps(public).lower()

    llm = LLMClient(settings)
    with pytest.raises(LLMNotConfiguredError) as llm_error:
        asyncio.run(llm.structured(_Probe, system="Return a status.", user="Return ok."))
    assert "OPENROUTER_API_KEY" in llm_error.value.message

    search = TavilySearchClient(settings)
    try:
        with pytest.raises(SearchNotConfiguredError) as search_error:
            asyncio.run(search.search("entry-level technology employment generative AI"))
        assert "TAVILY_API_KEY" in search_error.value.message
    finally:
        asyncio.run(search.close())
