"""Cache behavior with partial failures, recovery and complete searches."""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from app.config import Settings
from app.platforms.registry import PLATFORMS
from app.schemas import SearchResult
from app.services import prospect_service
from app.services.llm_service import IntentService
from app.services.prospect_service import DiscoveryService
from app.services.search_service import SearchProviderError, SearchService

QUERY = "Football lovers in Washington DC in USA"
SITES = len(PLATFORMS)
PROFILE = SearchResult(
    title="Avery Example | LinkedIn",
    url="https://www.linkedin.com/in/avery-example",
    description="Football in Washington DC",
)
OTHER = SearchResult(
    title="Morgan Example | LinkedIn",
    url="https://www.linkedin.com/in/morgan-example",
    description="Football in Washington DC",
)


@pytest.mark.asyncio
@pytest.mark.parametrize("first_hits", [[], [PROFILE]], ids=["empty", "nonempty"])
async def test_partial_search_is_retried_then_complete_result_is_cached(first_hits):
    settings = Settings(cache_ttl_seconds=300)
    async with httpx.AsyncClient() as client:
        search = SearchService(settings, client)
        # Only one site succeeds at first. The next attempt succeeds everywhere.
        search.search = AsyncMock(
            side_effect=[SearchProviderError("temporary outage")] * (SITES - 1)
            + [first_hits, [PROFILE], [OTHER]]
            + [[]] * (SITES - 2)
        )
        service = DiscoveryService(settings, IntentService(settings, client), search)

        first = await service.discover(QUERY)
        assert first.total_prospects == len(first_hits)
        assert search.search.await_count == SITES

        recovered = await service.discover(QUERY)
        assert {p.name for p in recovered.prospects} == {
            "Avery Example",
            "Morgan Example",
        }
        assert search.search.await_count == 2 * SITES

        assert await service.discover(QUERY) == recovered
        assert search.search.await_count == 2 * SITES


@pytest.mark.asyncio
async def test_complete_empty_result_is_cached_until_expiry(monkeypatch):
    clock = SimpleNamespace(monotonic=lambda: 100.0)
    monkeypatch.setattr(prospect_service, "time", clock)
    settings = Settings(cache_ttl_seconds=300)
    async with httpx.AsyncClient() as client:
        search = SearchService(settings, client)
        search.search = AsyncMock(return_value=[])
        service = DiscoveryService(settings, IntentService(settings, client), search)

        assert (await service.discover(QUERY)).total_prospects == 0
        search.search.return_value = [PROFILE]
        clock.monotonic = lambda: 399.0
        assert (await service.discover(QUERY)).total_prospects == 0
        assert search.search.await_count == SITES

        clock.monotonic = lambda: 400.0
        assert (await service.discover(QUERY)).total_prospects == 1
        assert search.search.await_count == 2 * SITES
