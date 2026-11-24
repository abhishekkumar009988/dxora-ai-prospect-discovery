# AI-Powered Multi-Platform Prospect Discovery API

FastAPI implementation of the Dxora practical assignment. One required endpoint: `POST /prospect-discovery` on port **4000**. **Only genuinely indexed, attributable public results** are returned: never invented prospect names/contacts/URLs.

## Features

- Pydantic input/output contracts; structured JSON with the exact required top-level keys
- Optional LLM-based natural-language intent parsing (`OPENAI_API_KEY`, JSON mode) and clearly limited deterministic fallback
- Live authorized Brave Search API **or** Google Programmable Search API discovery
- Site-targeted discovery adapters for **LinkedIn, X, YouTube, Instagram, Facebook and Threads**. **Google** is the search provider; published **Email**, **Phone** and **WhatsApp** links are treated as contact details, not identity profiles
- URL canonicalization, strict profile host/path checks, evidence-gated relevance, public contact extraction, conservative deduplication
- Retries for transient failures, per-provider timeouts, bounded concurrency and 5-minute cache
- Optional X-API-Key authentication; non-root Docker container, healthcheck, CI, security guidance and offline tests

## Setup

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
# Set BRAVE_SEARCH_API_KEY or BOTH GOOGLE_CSE_KEY and GOOGLE_CSE_ID; optionally OPENAI_API_KEY.
# Export environment values using your terminal or .env manager. Python does NOT auto-load .env.
uvicorn app.main:app --host 127.0.0.1 --port 4000
```

Docs: http://localhost:4000/docs

```bash
curl -X POST http://localhost:4000/prospect-discovery \
  -H 'Content-Type: application/json' \
  -d '{"query":"Football lovers in Washington DC in USA"}'
```

When `APP_API_KEY` is configured, also provide `-H 'X-API-Key: <YOUR_API_KEY>'`.

**No API credentials?** `POST` returns HTTP 503 rather than pretending to discover real prospects. You can still run all unit/integration tests offline using API fixtures.

## Contract

Example shape below is a **schema demonstration only, not actual discovered people**:

```json
{
  "success": true,
  "query": "Football lovers in Washington DC in USA",
  "total_prospects": 0,
  "prospects": []
}
```

An empty result is correct when no indexed results have sufficient evidence; a search failure is reported as HTTP 503. Results include independently validated platform URLs returned by authorized public search APIs and explicitly published contact details; search-index verification is not proof of real-world identity. Real output requires paid/free search-provider access and network connectivity.

## Required five manual test queries

1. `Football lovers in Washington DC in USA`
2. `Digital marketing agency owners in New York USA`
3. `Startup founders in London UK`
4. `Cricket lovers in Ahmedabad India`
5. `Restaurant owners in Dubai UAE`

All five parser patterns are covered offline by `pytest`; **live discovery needs API credentials**, and therefore cannot be claimed as tested on live provider data here. The offline MockTransport test exercises all six platform queries and confirms profile evidence validation, deduplication and cache behavior. Save actual response JSON/screenshots after running against a real search provider; do not label test fixtures as real people.

## Automated tests

```bash
pip install -r requirements-dev.txt
pytest -q
ruff check app tests
bandit -r app
pip-audit -r requirements.txt
```

Docker:

```bash
docker build -t dxora-prospect-api .
docker run --rm -p 4000:4000 --env-file .env dxora-prospect-api
```

## Multi-platform and integrity limitations

Platform names supported by the assessment: Google (discovery), LinkedIn, X, YouTube, Instagram, WhatsApp (published contact link), Facebook, Email (published email), Phone (published phone), Threads. These are **not** direct authenticated platform integrations: direct LinkedIn/Instagram/etc API querying is not attempted because public search API access varies by platform, permission and billing. Profiles are located through an authorized search provider's indexing of public pages and independently URL-validated. Zero profile results are better than fake results. See [security report](docs/SECURITY.md).

No UI is required by the stated assignment: the test explicitly requires **one JSON API** and built-in Swagger `/docs`, not a frontend. Building a visual frontend would consume time without improving assessed endpoints.

## Architecture

`/prospect-discovery` → Pydantic input → LLM/fallback intent → site-scoped search queries (6 public platforms, capped concurrency) → public profile URL/host validation → source evidence/contacts → conservative entity dedup → Pydantic output. Search adapters share a common interface so an authorized direct platform connector can be added without changing the endpoint.

## Deployment and submission checklist

- [ ] Create a **new public GitHub repository**, upload this source (never `.env`).
- [ ] Configure authorized search API key and, preferably, LLM API key in server secrets.
- [ ] Deploy `Dockerfile` on an HTTPS hosting platform; API must be externally reachable.
- [ ] Check `/health`, `/docs`, and `POST /prospect-discovery` for all five official inputs.
- [ ] Record **real** API outputs/screenshots without inventing data.
- [ ] Include GitHub URL, live demo URL, LinkedIn and Instagram profile URLs, location, phone, preferred discussion time in the final email to `hr@chivoxai.com`.

**Important:** The invitation email says **2 hours**, whereas the linked GitHub document says **4 hours**. Follow the stricter 2-hour limit or ask the recruiter to clarify. Both list **30 November 2026** as the deadline. Sending just this zip without a real deployed demo would *not* satisfy the entire submission checklist.

LLM cost analysis and sources: [docs/MODEL_RESEARCH.md](docs/MODEL_RESEARCH.md).
