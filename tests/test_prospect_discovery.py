"""Offline tests: fixtures are synthetic and MUST NOT be published as real leads."""
import httpx
import pytest
from fastapi.testclient import TestClient
from app.config import Settings
from app.schemas import DiscoveryRequest, SearchResult
from app.services.llm_service import fallback_intent, IntentService
from app.services.search_service import SearchService, SearchProviderError
from app.services.prospect_service import DiscoveryService
from app.services.profile_extractor import extract_candidate, canonical_public_url
from app.services.deduplication_service import consolidate

QUERIES = [
    "Football lovers in Washington DC in USA",
    "Digital marketing agency owners in New York USA",
    "Startup founders in London UK",
    "Cricket lovers in Ahmedabad India",
    "Restaurant owners in Dubai UAE",
]

@pytest.mark.parametrize("query", QUERIES)
def test_five_required_query_patterns(query):
    intent = fallback_intent(query)
    assert intent.audience and intent.location.city and intent.location.country
    assert "in " not in intent.audience.lower()

@pytest.mark.parametrize("bad", [" ", "..", "12", "a"*301])
def test_input_rejected(bad):
    with pytest.raises(ValueError):
        DiscoveryRequest(query=bad)

@pytest.mark.parametrize("url", [
    "http://linkedin.com/in/alice", "https://127.0.0.1/admin", "https://localhost/",
    "https://user:password@instagram.com/alice", "https://169.254.169.254/latest/meta-data",
    "javascript:alert(1)", "https://example.com:1234/internal",
])
def test_unsafe_urls_blocked(url):
    assert canonical_public_url(url) is None

def test_fake_search_results_do_not_become_prospects():
    assert extract_candidate(SearchResult(title="Football Lovers", url="https://www.google.com/search?q=test")) is None
    assert extract_candidate(SearchResult(title="Log in", url="https://instagram.com/login")) is None
    assert extract_candidate(SearchResult(title="Unknown", url="https://linkedin.com/company/")) is None

def test_contact_validation_and_no_guessing():
    hit = SearchResult(title="Avery Example - Football community | LinkedIn", url="https://www.linkedin.com/in/avery-example/?utm_source=bad",
        description="Public page: Avery Example, Washington DC, football volunteers. Email: avery@example.org; contact +12025550199")
    c = extract_candidate(hit)
    assert c is not None and c.name == "Avery Example"
    assert c.url == "https://www.linkedin.com/in/avery-example"
    assert c.emails == {"avery@example.org"}
    assert "+12025550199" in c.phones
    assert not c.whatsapp

def test_consolidation_requires_strong_proof():
    from app.services.profile_extractor import Candidate
    a = Candidate("Alex Lee", "https://linkedin.com/in/a", "LinkedIn", "football in Washington DC", "Washington DC", {"alex@example.org"})
    b = Candidate("Alex Lee", "https://instagram.com/alex1", "Instagram", "football in Washington DC", "Washington DC", {"alex@example.org"})
    c = Candidate("Alex Lee", "https://instagram.com/alex2", "Instagram", "football in Washington DC", "Washington DC")
    merged = consolidate([a, b, c])
    assert len(merged) == 2  # Same name & city is not enough; verified same email is.
    assert len(next(p for p in merged if any(x.platform == "LinkedIn" for x in p.social_link)).social_link) == 3

def test_live_api_requires_real_search_credentials(monkeypatch):
    import app.main as main_mod
    monkeypatch.setattr(main_mod, "settings", Settings())
    app = main_mod.create_app()
    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"
        resp = client.post("/prospect-discovery", json={"query": QUERIES[0]})
        assert resp.status_code == 503
        assert "no synthetic" in resp.json()["detail"]

def test_api_requires_auth_if_configured(monkeypatch):
    import app.main as main_mod
    monkeypatch.setattr(main_mod, "settings", Settings(brave_search_api_key="example", app_api_key="secret-123"))
    app = main_mod.create_app()
    with TestClient(app) as client:
        assert client.post("/prospect-discovery", json={"query": QUERIES[0]}).status_code == 401
        assert client.post("/prospect-discovery", json={"query": QUERIES[0]}, headers={"X-API-Key": "bad"}).status_code == 401

@pytest.mark.asyncio
async def test_real_search_api_contract_and_integration_without_network():
    seen=[]
    def mock_handler(req):
        seen.append(req.url)
        return httpx.Response(200, json={"web":{"results":[
          {"title":"Avery Example - Football coordinator | LinkedIn",
           "url":"https://www.linkedin.com/in/avery-example/",
           "description":"Avery Example is part of Washington DC football community. Contact avery@example.org"},
          {"title":"Football guide", "url":"https://www.google.com/search?q=football", "description":"Unknown"},
        ]}})
    client=httpx.AsyncClient(transport=httpx.MockTransport(mock_handler))
    settings=Settings(brave_search_api_key="fake-test-only")
    try:
        engine=DiscoveryService(settings, IntentService(settings, client), SearchService(settings, client))
        result=await engine.discover(QUERIES[0])
        assert result.success
        assert result.total_prospects == 1
        assert result.prospects[0].name == "Avery Example"
        assert any(x.platform=="Email" for x in result.prospects[0].social_link)
        assert len(seen) == 6  # Query all 6 platform-specific discovery paths.
        again=await engine.discover(QUERIES[0])
        assert again == result
        assert len(seen) == 6  # Cache hits avoid paid requests.
    finally:
        await client.aclose()

@pytest.mark.asyncio
async def test_provider_failure_does_not_return_fake_success():
    client=httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(503)))
    try:
        settings=Settings(brave_search_api_key="fixture", request_timeout_seconds=2)
        service=SearchService(settings,client)
        with pytest.raises(SearchProviderError):
            await service.discover(fallback_intent(QUERIES[0]))
    finally:
        await client.aclose()
