# Dxora Prospect Discovery API

A FastAPI service that turns a natural-language query into an audience and location, searches indexed public profiles across six platforms and returns matching profiles as JSON. The service extracts contact details from search results and omits missing contacts.

## How matching works

The [discovery service](app/services/prospect_service.py) checks each result for a supported profile URL and evidence of the requested topic and location. The [deduplication service](app/services/deduplication_service.py) uses hash maps and union-find to group results.

- The same canonical profile URL connects repeated results, including results with complementary contact details.
- Different profile URLs can match when both the case-insensitive name and the extracted email agree.
- Different names can share an inbox. Each name keeps its own match for that email. A shared name and city alone also leave profiles separate.

The [regression tests](tests/test_deduplication.py) check all six input orders for three profiles sharing an inbox. Two matching profiles merge and the third stays separate in every order. See the [offline test run](docs/TEST_RUN.log).

## Features

- Pydantic validation of requests and responses
- Optional OpenAI intent parsing with a rule-based fallback
- Search via Brave Search or Google Programmable Search across LinkedIn, X, YouTube, Instagram, Facebook and Threads
- Timeouts, retries, bounded concurrency and a five-minute in-memory cache by default
- Optional API key authentication, a health endpoint and interactive API documentation

## Setup

Use Python 3.12. The commands below assume a Unix-like shell.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env to set BRAVE_SEARCH_API_KEY or both GOOGLE_CSE_KEY and GOOGLE_CSE_ID.
# OPENAI_API_KEY is optional. Keep .env private.
uvicorn app.main:app --host 127.0.0.1 --port 4000 --env-file .env
```

Open the [interactive API docs](http://localhost:4000/docs).

```bash
curl -X POST http://localhost:4000/prospect-discovery \
  -H 'Content-Type: application/json' \
  -d '{"query":"Football lovers in Washington DC in USA"}'
```

When `APP_API_KEY` is configured, also provide `-H 'X-API-Key: <YOUR_API_KEY>'`.

Without search provider credentials, `POST /prospect-discovery` returns HTTP 503. The automated tests use offline fixtures.

## Contract

Example response for a successful search with no matches

```json
{
  "success": true,
  "query": "Football lovers in Washington DC in USA",
  "total_prospects": 0,
  "prospects": []
}
```

If all searches fail, the API returns HTTP 503. Results depend on the search index and available snippets. Matching a profile URL does not verify a person's identity. See the [security notes](docs/SECURITY.md).

## Example queries

1. `Football lovers in Washington DC in USA`
2. `Digital marketing agency owners in New York USA`
3. `Startup founders in London UK`
4. `Cricket lovers in Ahmedabad India`
5. `Restaurant owners in Dubai UAE`

The [offline tests](tests/test_prospect_discovery.py) cover all five query patterns and use an HTTP mock to check the six platform searches and cache reuse. Live discovery requires separate testing with provider credentials.

## Automated tests

```bash
pip install -r requirements-dev.txt
pytest -q
ruff check app tests
bandit -r app
pip-audit -r requirements.txt
```

## Docker

```bash
docker build -t dxora-prospect-api .
docker run --rm -p 4000:4000 --env-file .env dxora-prospect-api
```
