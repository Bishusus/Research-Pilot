"""Research execution: parallel web search, page extraction, URL de-duplication.

The executor never fabricates sources. It only reports URLs and text returned
by Tavily and pages fetched with HTTPX/BeautifulSoup.
"""

from __future__ import annotations

import asyncio
import logging
import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Awaitable, Callable

from app.agents.references import duplicate_keys
from app.core.config import Settings
from app.core.errors import SearchError
from app.schemas.planning import ResearchConfigSchema
from app.tools.web_scraper import WebScraper
from app.tools.web_search import SearchResult, TavilySearchClient
from app.utils.text import (
    canonicalize_url,
    classify_source_type,
    domain_of,
    normalize_whitespace,
    truncate_text,
)

logger = logging.getLogger(__name__)

# emit(stage, fraction_complete_within_stage, activity_type, title, detail)
EmitFn = Callable[[str, float, str, str, str], Awaitable[None]]


@dataclass
class CollectedSource:
    title: str
    url: str
    domain: str
    published_date: datetime | None
    author: str | None
    snippet: str
    source_type: str
    extracted_content: str
    search_score: float
    question_id: str | None
    query: str
    source_metadata: dict[str, Any] = field(default_factory=dict)

    def to_prompt_dict(self) -> dict[str, Any]:
        return {
            "id": self.source_metadata.get("source_id", ""),
            "title": self.title,
            "url": self.url,
            "domain": self.domain,
            "published_date": self.published_date.isoformat() if self.published_date else None,
            "snippet": self.snippet,
            "extracted_content": self.extracted_content,
            "source_type": self.source_type,
        }


@dataclass
class QuestionOutcome:
    question_id: str
    question: str
    query: str
    results_found: int = 0
    error: str | None = None


@dataclass
class ResearchCollection:
    candidates: list[CollectedSource]
    outcomes: list[QuestionOutcome]
    total_results: int = 0
    duplicates_removed: int = 0
    scrape_failures: int = 0
    failed_questions: int = 0


class ResearcherAgent:
    def __init__(
        self,
        search: TavilySearchClient,
        scraper: WebScraper,
        settings: Settings,
    ) -> None:
        self.search = search
        self.scraper = scraper
        self.settings = settings

    def _build_query(self, question_text: str, topic: str, extra: str = "") -> str:
        query = normalize_whitespace(question_text)
        if len(query) < 35 and topic.lower() not in query.lower():
            query = f"{query} {topic}"
        # Different research questions use different queries; additional rounds add a new angle.
        if extra:
            query = f"{query} {extra}"
        return query[:400]

    async def collect(
        self,
        config: ResearchConfigSchema,
        questions: list[dict[str, Any]],
        emit: EmitFn,
        extra_query_terms: str = "",
    ) -> ResearchCollection:
        total_questions = max(1, len(questions))
        # Comprehensive briefs need more results per question to reach max_sources.
        per_query_limit = min(
            20,
            max(
                max(1, self.settings.search_max_results_per_query),
                math.ceil(max(1, config.max_sources) / total_questions) + 2,
            ),
        )
        search_semaphore = asyncio.Semaphore(max(1, self.settings.search_max_concurrency))
        scrape_semaphore = asyncio.Semaphore(max(1, self.settings.scrape_max_concurrency))
        outcomes: dict[str, QuestionOutcome] = {}

        await emit("searching", 0.02, "system", "Starting web source discovery", f"Running {len(questions)} targeted queries with Tavily.")

        async def _search_one(index: int, question: dict[str, Any]) -> tuple[str, list[SearchResult]]:
            question_id = str(question["id"])
            query = self._build_query(str(question["text"]), config.topic, extra_query_terms)
            outcome = QuestionOutcome(question_id=question_id, question=str(question["text"]), query=query)
            outcomes[question_id] = outcome
            async with search_semaphore:
                try:
                    results = await self.search.search(
                        query,
                        max_results=per_query_limit,
                        date_range=config.date_range,
                    )
                    outcome.results_found = len(results)
                    outcome.query = query
                    await emit(
                        "searching",
                        (index + 0.9) / total_questions,
                        "search",
                        f"Query {index + 1} of {total_questions}",
                        f"{query} — {len(results)} results returned",
                    )
                    return question_id, results
                except SearchError as exc:
                    outcome.error = exc.message
                    await emit(
                        "searching",
                        (index + 0.9) / total_questions,
                        "system",
                        f"Search failed for question {index + 1}",
                        f"{query} — {exc.message}",
                    )
                    logger.warning("Search failed for question %s: %s", question_id, exc.message)
                    return question_id, []
                except Exception as exc:  # noqa: BLE001 - keep other queries running
                    outcome.error = "Unexpected search error"
                    await emit(
                        "searching",
                        (index + 0.9) / total_questions,
                        "system",
                        f"Search failed for question {index + 1}",
                        f"{query} — unexpected search error",
                    )
                    logger.exception("Unexpected search error for question %s: %s", question_id, exc)
                    return question_id, []

        search_tasks = [asyncio.create_task(_search_one(index, question)) for index, question in enumerate(questions)]
        raw_results = await asyncio.gather(*search_tasks)

        # Merge and de-duplicate by canonical URL, DOI and full normalized title.
        # Keep the best Tavily score and first question.
        deduped: dict[str, dict[str, Any]] = {}
        seen_keys: dict[tuple[str, str], str] = {}
        duplicates = 0
        total_results = 0
        for question_id, results in raw_results:
            total_results += len(results)
            for result in results:
                canonical = canonicalize_url(result.url)
                if not canonical:
                    continue
                keys = duplicate_keys({"url": result.url, "title": result.title})
                matched_canonical = next((seen_keys[key] for key in keys if key in seen_keys), None)
                if matched_canonical is None:
                    for key in keys:
                        seen_keys.setdefault(key, canonical)
                    deduped[canonical] = {
                        "canonical_url": canonical,
                        "result": result,
                        "question_id": question_id,
                        "score": result.score,
                    }
                    continue
                duplicates += 1
                existing = deduped.get(matched_canonical)
                if existing:
                    existing["score"] = max(existing["score"], result.score)

        failed_questions = sum(1 for outcome in outcomes.values() if outcome.error)
        if failed_questions == total_questions or not deduped:
            detail = (
                "All web search queries failed. Check the search API configuration and try again."
                if failed_questions == total_questions
                else "Web search returned no usable results for this brief."
            )
            raise SearchError(detail)

        ranked = sorted(deduped.values(), key=lambda item: item["score"], reverse=True)
        limit = max(1, config.max_sources)
        selected = ranked[:limit]
        dropped_over_limit = max(0, len(ranked) - len(selected))

        await emit(
            "searching",
            1.0,
            "system",
            "Source discovery complete",
            f"{total_results} search results, {len(deduped)} unique URLs, {len(selected)} selected for extraction"
            + (f" ({duplicates} duplicates removed)" if duplicates else ""),
        )

        # Scrape selected pages concurrently; fall back to the search snippet if needed.
        collected: list[CollectedSource | None] = [None] * len(selected)
        scrape_failures = 0
        completed = 0
        progress_lock = asyncio.Lock()

        async def _scrape_one(position: int, item: dict[str, Any]) -> None:
            nonlocal scrape_failures, completed
            result: SearchResult = item["result"]
            canonical = str(item["canonical_url"])
            domain = domain_of(canonical)
            async with scrape_semaphore:
                page = await self.scraper.fetch(canonical)
            if page.ok and page.text.strip():
                extracted = page.text.strip()
                title = page.title or result.title
                published = page.published_date or result.published_date
                author = page.author
                snippet = result.content or truncate_text(extracted, 320)
                extraction_status = "scraped"
            else:
                scrape_failures += 1
                extracted = result.content.strip()
                title = result.title or (domain or "Untitled source")
                published = result.published_date
                author = None
                snippet = truncate_text(result.content, 320) or "No excerpt available."
                extraction_status = "search_snippet_only"
            collected[position] = CollectedSource(
                title=normalize_whitespace(title)[:500] or domain,
                url=canonical,
                domain=domain or "unknown",
                published_date=published,
                author=author,
                snippet=snippet,
                source_type=classify_source_type(domain),
                extracted_content=extracted,
                search_score=float(item["score"]),
                question_id=item["question_id"],
                query=outcomes[item["question_id"]].query if item["question_id"] in outcomes else "",
                source_metadata={
                    "tavily_score": float(item["score"]),
                    "extraction_status": extraction_status,
                    "question_id": item["question_id"],
                    "scrape_error": page.error,
                    # Raw page metadata is kept separately so verification can distinguish
                    # what came from the fetched page from what came from search results.
                    "page_title": page.title if page.ok else None,
                    "page_author": page.author if page.ok else None,
                    "page_site_name": page.site_name if page.ok else None,
                    "page_published_date": page.published_date.isoformat() if page.ok and page.published_date else None,
                    "final_url": page.url if page.ok else None,
                },
            )
            async with progress_lock:
                completed += 1
                fraction = completed / max(1, len(selected))
                kind = "source" if page.ok else "evidence"
                headline = (
                    f"Source collected — {domain}"
                    if page.ok
                    else f"Limited extraction — {domain}"
                )
                detail = (
                    normalize_whitespace(title)[:180]
                    if page.ok
                    else f"{normalize_whitespace(title)[:150]} — using the search excerpt ({page.error or 'page unavailable'})."
                )
                await emit("collecting", fraction, kind, headline, detail)

        await emit(
            "collecting",
            0.01,
            "system",
            "Collecting evidence",
            f"Fetching and extracting readable text from up to {len(selected)} sources.",
        )
        await asyncio.gather(*[_scrape_one(index, item) for index, item in enumerate(selected)])
        candidates = [source for source in collected if source is not None]
        if not candidates:
            raise SearchError("No source content could be collected from the search results.")

        extracted_count = sum(1 for source in candidates if source.source_metadata.get("extraction_status") == "scraped")
        extras: list[str] = []
        if duplicates:
            extras.append(f"{duplicates} duplicate URLs removed")
        if dropped_over_limit:
            extras.append(f"{dropped_over_limit} lower-ranked results beyond the source cap")
        await emit(
            "collecting",
            1.0,
            "evidence",
            "Evidence collection complete",
            f"Extracted full text from {extracted_count} of {len(candidates)} sources"
            + (f"; {scrape_failures} used search excerpts" if scrape_failures else "")
            + (f". {', '.join(extras)}." if extras else "."),
        )

        return ResearchCollection(
            candidates=candidates,
            outcomes=list(outcomes.values()),
            total_results=total_results,
            duplicates_removed=duplicates,
            scrape_failures=scrape_failures,
            failed_questions=failed_questions,
        )
