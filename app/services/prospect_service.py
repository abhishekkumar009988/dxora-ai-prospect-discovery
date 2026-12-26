"""Orchestrator. Works with test-injected search clients; never returns fake prospects."""

import asyncio
import time

from app.config import Settings
from app.schemas import DiscoveryResponse
from app.services.deduplication_service import consolidate
from app.services.llm_service import IntentService
from app.services.profile_extractor import extract_candidate
from app.services.relevance_service import check_relevance
from app.services.search_service import SearchService


class DiscoveryService:
    def __init__(self, settings: Settings, llm: IntentService, search: SearchService):
        self.settings = settings
        self.llm = llm
        self.search = search
        self._cache: dict[str, tuple[float, DiscoveryResponse]] = {}
        self._cache_lock = asyncio.Lock()

    async def discover(self, query: str) -> DiscoveryResponse:
        now = time.monotonic()
        key = query.casefold()
        async with self._cache_lock:
            entry = self._cache.get(key)
            if entry and entry[0] > now:
                return entry[1].model_copy(deep=True)
        intent = await self.llm.understand(query)
        hits, failed_searches = await self.search.discover(intent)
        candidates = []
        # Repeated URLs may have different contact evidence. Merge after validation.
        for hit in hits:
            c = extract_candidate(hit)
            if c and check_relevance(c, intent):
                candidates.append(c)
        prospects = consolidate(candidates)
        response = DiscoveryResponse(
            query=query, total_prospects=len(prospects), prospects=prospects
        )
        # Return partial results now, but retry on the next request. An empty
        # result is safe to cache only when all platform searches succeeded.
        if self.settings.cache_ttl_seconds and failed_searches == 0:
            async with self._cache_lock:
                # Bound to avoid unbounded growth on public endpoints.
                if len(self._cache) >= 256:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[key] = (
                    now + self.settings.cache_ttl_seconds,
                    response.model_copy(deep=True),
                )
        return response
