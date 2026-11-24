# Security and responsible discovery

- The service uses **authorized search APIs only**. It never bypasses login, paywalls, anti-bot systems, private profiles, or social-platform access restrictions. A `site:` query is only a best-effort discovery hint; every returned URL is independently validated.
- API keys are taken from environment variables; `.env` is gitignored. Examples use blank values only. Secrets are never included in responses or logs.
- No arbitrary URLs are fetched from users or search results. API requests go only to fixed trusted vendor endpoints, minimizing server-side request forgery (SSRF) risk.
- Pydantic rejects extra request fields and invalid input; query length is bounded. LLM output is parsed as structured data only, not executed.
- HTTPS social links are canonicalized; domains and public-profile URL shapes are checked; unsafe schemes, userinfo, internal hosts and IP addresses are rejected.
- Email addresses must be explicitly present on public source snippets, pass a conservative syntax check, and be associated with the same source hit. Only E.164-style, publicly printed phone numbers are accepted; no guessed phone/WhatsApp links.
- Relevance requires evidence in actual search result title/description, including interest and explicit city when present. Unknown location is not assumed. Duplicate merge happens only on identical URLs or same verified email AND same name. Result sets may therefore undercount instead of risking bad attribution.
- Independent platform-search failures are isolated. If all fail, a 503 is returned. No synthetic success responses or fake prospects are generated.
- Bounded HTTP timeouts, per-request concurrency, response caching (TTL) and an overall request semaphore reduce accidental overload and provider cost. In-memory limits are per process, **not** a cross-instance global rate limit; use an API gateway + Redis if deployed at scale.
- Optional `APP_API_KEY` gates access with constant-time equality; use it for public deployments. Configure HTTPS at the hosting ingress. The built-in `/docs` is exposed as required by the assessment and shows the auth header.
- Never use results for unsolicited bulk messaging. Respect privacy, data protection rules, and relevant platform ToS. Do not persist emails or phone numbers; the cache is ephemeral and bounded.

## Known tradeoffs

No guarantee of exhaustive contact discovery: provider indexes are incomplete, and snippet evidence does not prove ownership of a handle/contact beyond the published hit. Result verification is **source-attributed**, not a real-world identity check. No CAPTCHA bypass, authentication scraping or internal social APIs are attempted. Rate limit status is per process. A production rollout should add upstream request quotas, monitoring, data deletion policy, integration audit logs with redaction, and network egress policy.
