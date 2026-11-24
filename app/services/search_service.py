"""Provider APIs only. No login bypass, private scraping or search-result fabrication."""
import asyncio
import random
import httpx
from app.schemas import SearchIntent, SearchResult
from app.config import Settings
from app.platforms.registry import PLATFORMS, Platform

class SearchProviderError(Exception):
    pass

class SearchService:
    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client
        self._semaphore = asyncio.Semaphore(settings.max_parallel_requests)

    async def _request(self, url: str, headers: dict, params: dict) -> dict:
        async with self._semaphore:
            for attempt in range(2):
                try:
                    resp = await self.client.get(url, headers=headers, params=params, timeout=self.settings.request_timeout_seconds)
                    if resp.status_code in (429, 502, 503, 504) and attempt == 0:
                        await asyncio.sleep(0.15 + random.uniform(0, 0.15))
                        continue
                    resp.raise_for_status()
                    return resp.json()
                except (httpx.HTTPError, ValueError) as exc:
                    if attempt == 1:
                        raise SearchProviderError("Authorized search API unavailable") from exc
                    await asyncio.sleep(0.1)
        raise SearchProviderError("Search API unavailable")

    async def search(self, text: str) -> list[SearchResult]:
        if self.settings.brave_search_api_key:
            data = await self._request("https://api.search.brave.com/res/v1/web/search",
                {"X-Subscription-Token": self.settings.brave_search_api_key, "Accept": "application/json"},
                {"q": text, "count": self.settings.max_results_per_platform, "safesearch": "strict"})
            return [SearchResult(title=x.get("title", ""), url=x.get("url", ""),
                    description=x.get("description", ""), search_engine="Brave") for x in data.get("web", {}).get("results", [])]
        if self.settings.google_cse_key and self.settings.google_cse_id:
            data = await self._request("https://www.googleapis.com/customsearch/v1", {},
                {"key": self.settings.google_cse_key, "cx": self.settings.google_cse_id,
                 "q": text, "num": self.settings.max_results_per_platform, "safe": "active"})
            return [SearchResult(title=x.get("title", ""), url=x.get("link", ""),
                description=x.get("snippet", ""), search_engine="GoogleCSE") for x in data.get("items", [])]
        raise SearchProviderError("Configure BRAVE_SEARCH_API_KEY or Google CSE credentials")

    @staticmethod
    def query_for(intent: SearchIntent, platform: Platform) -> str:
        terms = [intent.audience or intent.interest]
        terms += [x for x in (intent.location.city, intent.location.state, intent.location.country) if x]
        return f"site:{platform.domain.split('/')[0]} " + " ".join(terms)

    async def discover(self, intent: SearchIntent) -> tuple[list[SearchResult], int]:
        tasks = [self.search(self.query_for(intent, p)) for p in PLATFORMS]
        outputs = await asyncio.gather(*tasks, return_exceptions=True)
        results, failed = [], 0
        for platform, out in zip(PLATFORMS, outputs):
            if isinstance(out, Exception):
                failed += 1
                continue
            # Critical: never trust a search engine's domain filter alone.
            results.extend(out)
        if failed == len(PLATFORMS):
            raise SearchProviderError("All platform discovery requests failed")
        return results, failed
