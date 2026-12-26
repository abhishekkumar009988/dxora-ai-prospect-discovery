# Dxora · Prospect Discovery API

Dxora converts a natural-language audience and location into six site-specific searches. It validates the returned profile URLs and supporting text, then merges duplicate profiles into a JSON response. Missing contacts stay empty.

**Stack** · Python 3.12, FastAPI, Pydantic, HTTPX and asyncio

## Run without provider credentials

Use a clean Python environment from the repository root. These tests use synthetic profiles and mocked HTTP responses. They do not send searches to a live provider.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

On Windows PowerShell, activate the environment with `.\.venv\Scripts\Activate.ps1`. See the [recorded offline run](docs/TEST_RUN.log) for the 30 passing tests and the dependency warning.

## How a query travels through the service

```mermaid
flowchart TD
    A[Validate the query] --> B{Unexpired cache entry?}
    B -->|Yes| C[Return a copy]
    B -->|No| D[Extract audience and location]
    D --> E[Search six sites concurrently]
    E -->|All fail| F[Return HTTP 503]
    E -->|At least one succeeds| G[Validate profiles and merge matches]
    G -->|Complete search| H[Cache the response and return it]
    G -->|Partial search| I[Return available matches without caching]
```

1. The [intent service](app/services/llm_service.py) uses the OpenAI API when configured. It falls back to rules if parsing is unavailable or fails.
2. The [search client](app/services/search_service.py) uses Brave Search or Google Programmable Search. Supported sites are LinkedIn, X, YouTube, Instagram, Facebook and Threads. See the [platform registry](app/platforms/registry.py).
3. The [extractor](app/services/profile_extractor.py) and [relevance checks](app/services/relevance_service.py) filter profile URLs and snippets before grouping results.
4. The [deduplicator](app/services/deduplication_service.py) uses hash maps and union-find. Profiles connect by canonical URL or by a matching name and email. A shared inbox alone is insufficient.

## What the tests establish

| Scenario | Expected result | Evidence |
| --- | --- | --- |
| Repeat a successful query | The first request makes six mocked search calls. The repeat adds zero. | [HTTP mock](tests/test_prospect_discovery.py) |
| Five sites fail temporarily | Empty and nonempty partial results both trigger a fresh search on retry. | [Recovery tests](tests/test_search_cache.py) |
| All sites succeed with no matches | The empty response stays cached until expiry. | [Expiry test](tests/test_search_cache.py) |
| Different people share an email | Only the matching name and email pair merges across all six input orders. | [Deduplication tests](tests/test_deduplication.py) |

The [cache](app/services/prospect_service.py) is local to one service process, holds up to 256 entries and defaults to five minutes. A partial response can omit relevant profiles. A successful response does not guarantee complete coverage or confirm anyone's identity. Mock call counts do not predict live latency or cost.

## Run the API locally

Copy `.env.example` to `.env`. Configure `BRAVE_SEARCH_API_KEY` or both `GOOGLE_CSE_KEY` and `GOOGLE_CSE_ID`. The OpenAI key is optional. Keep credentials local and use only authorized data sources. See [configuration](app/config.py) and [security notes](docs/SECURITY.md).

```bash
uvicorn app.main:app --host 127.0.0.1 --port 4000 --env-file .env
```

Open [interactive docs](http://localhost:4000/docs). Check `GET /health` for `search_configured`. With a provider configured, a cache miss on the following request can use external API quota.

```bash
curl -X POST http://localhost:4000/prospect-discovery \
  -H 'Content-Type: application/json' \
  -d '{"query":"Football lovers in Washington DC in USA"}'
```

Add the `X-API-Key` header if `APP_API_KEY` is set. The [API](app/main.py) returns 401 for a rejected application key, 429 when request capacity is unavailable and 503 for missing provider credentials or a total search failure.

An empty successful response has this shape.

```json
{
  "success": true,
  "query": "Football lovers in Washington DC in USA",
  "total_prospects": 0,
  "prospects": []
}
```

## Container and development tools

```bash
docker build -t dxora-prospect-api .
docker run --rm -p 127.0.0.1:4000:4000 --env-file .env dxora-prospect-api
```

The development requirements include Ruff, Bandit and pip-audit. Run `ruff check app tests`, `bandit -r app` and `pip-audit -r requirements.txt` separately from the offline test suite.
