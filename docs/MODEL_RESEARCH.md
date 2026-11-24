# LLM research (checked 23 Nov 2026)

| Provider / model | List price, USD/1M input/output | Context | JSON capability | Accuracy / speed | Fit |
|---|---:|---:|---|---|---|
| OpenAI `gpt-4o-mini` | $0.15 / $0.60 | 128k | JSON mode | Fast, inexpensive; needs task-specific eval | **Implemented default** for structured intent parsing |
| Google `gemini-2.5-flash-lite` | $0.10 / $0.40 | 1M | Structured JSON outputs | Fast and low cost (not locally benchmarked) | Strong cost-focused alternative |
| Anthropic `claude-haiku-4-5` | $1.00 / $5.00 | 200k | Structured output via tool/JSON schema | Fast; higher cost (not locally benchmarked) | Fallback if provider constraints change |

Sources (model/version prices and availability can change):
- https://platform.openai.com/pricing/
- https://developers.openai.com/api/docs/models/gpt-4o-mini
- https://aistudio.google.com/docs/pricing
- https://platform.claude.com/docs/en/models/haiku-4-5/overview

**Recommendation:** `gpt-4o-mini` for its simple Chat Completions JSON integration; `gemini-2.5-flash-lite` as a potential lower-cost alternate after implementing its structured-output client and measuring quality. There is no synthetic model evaluation accuracy score: compare live providers with the five required prompts and a manually reviewed golden set before making accuracy claims. `gpt-4o-mini` availability / pricing must be rechecked before deployment.

**Estimated intent-only cost:** 300 input + 150 output tokens = (300×$0.15 + 150×$0.60) / 1,000,000 = **$0.000135 per uncached discovery request** using `gpt-4o-mini`. Search API fees are **not** included, may dominate costs, and depend on your plan. Estimated model response ~0.5–5 s depending on network/provider load; this is **not a measured benchmark**. Search across six platforms runs concurrently with a configured concurrency cap; total wall-time may be dominated by slow search APIs.

Cost controls: short system prompt; JSON with 200-token maximum; deterministic URL, contact and relevance checks; no per-profile LLM; 5-minute bounded in-process response cache; strict platform result caps; bounded parallelism; Google CSE fallback when Brave isn't configured. Provider API costs are not inferred from absent credentials.
