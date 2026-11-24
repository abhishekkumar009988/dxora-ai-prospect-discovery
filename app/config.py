"""Application configuration. Secrets are read from the environment, never logged."""
from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    brave_search_api_key: str = ""
    google_cse_key: str = ""
    google_cse_id: str = ""
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    app_api_key: str = ""
    max_results_per_platform: int = 5
    max_parallel_requests: int = 4
    request_timeout_seconds: float = 8.0
    cache_ttl_seconds: int = 300

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            brave_search_api_key=os.getenv("BRAVE_SEARCH_API_KEY", ""),
            google_cse_key=os.getenv("GOOGLE_CSE_KEY", ""),
            google_cse_id=os.getenv("GOOGLE_CSE_ID", ""),
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            app_api_key=os.getenv("APP_API_KEY", ""),
            max_results_per_platform=max(1, min(10, int(os.getenv("MAX_RESULTS_PER_PLATFORM", "5")))),
            max_parallel_requests=max(1, min(8, int(os.getenv("MAX_PARALLEL_REQUESTS", "4")))),
            request_timeout_seconds=max(2.0, min(20.0, float(os.getenv("REQUEST_TIMEOUT_SECONDS", "8")))),
            cache_ttl_seconds=max(0, min(3600, int(os.getenv("CACHE_TTL_SECONDS", "300")))),
        )

    @property
    def search_ready(self) -> bool:
        return bool(self.brave_search_api_key or (self.google_cse_key and self.google_cse_id))
