"""FastAPI entrypoint; all discovery is performed only by permitted provider APIs."""
from contextlib import asynccontextmanager
import secrets
import asyncio
import httpx
from fastapi import FastAPI, Depends, Header, HTTPException, status
from app.config import Settings
from app.schemas import DiscoveryRequest, DiscoveryResponse
from app.services.llm_service import IntentService
from app.services.search_service import SearchService, SearchProviderError
from app.services.prospect_service import DiscoveryService

settings = Settings.from_env()

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(follow_redirects=False, trust_env=False) as client:
        app.state.discovery = DiscoveryService(settings, IntentService(settings, client), SearchService(settings, client))
        app.state.limiter = asyncio.Semaphore(10)
        yield

def create_app() -> FastAPI:
    app = FastAPI(title="Dxora Prospect Discovery API", version="1.0.0", lifespan=lifespan,
        description="Authorized-public-source discovery. No generated prospects or guessed contacts.")
    @app.middleware("http")
    async def secure_headers(request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    async def authenticated(x_api_key: str | None = Header(default=None)) -> None:
        if settings.app_api_key and not secrets.compare_digest(x_api_key or "", settings.app_api_key):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

    @app.get("/health", include_in_schema=False)
    async def health():
        return {"status": "ok", "search_configured": settings.search_ready}

    @app.post("/prospect-discovery", response_model=DiscoveryResponse, dependencies=[Depends(authenticated)])
    async def discover(payload: DiscoveryRequest):
        if not settings.search_ready:
            raise HTTPException(status_code=503, detail="Configure an authorized search provider; no synthetic prospects are returned")
        try:
            await asyncio.wait_for(app.state.limiter.acquire(), timeout=1.0)
        except asyncio.TimeoutError:
            raise HTTPException(status_code=429, detail="Too many concurrent discovery requests") from None
        try:
            return await app.state.discovery.discover(payload.query)
        except SearchProviderError:
            raise HTTPException(status_code=503, detail="Discovery source temporarily unavailable") from None
        finally:
            app.state.limiter.release()
    return app

app = create_app()
