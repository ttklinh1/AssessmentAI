# OpenAI Embedding Usage & Cost Report

- Generated (UTC): 2026-12-03T04:14:27.544437+00:00
- Model(s): text-embedding-3-small
- Price: $0.020000 / 1M input tokens

## Overall summary

| Metric | Value |
|---|---:|
| Successful API requests | 76 |
| Input items (texts) | 104 |
| Prompt tokens | 2,948 |
| Estimated total cost | $0.00005896 |
| Average cost / API request | $0.00000078 |
| Average tokens / API request | 38.79 |

## Breakdown by operation

| Operation | Requests | Text inputs | Tokens | Estimated cost (USD) | Avg. cost/request (USD) |
|---|---:|---:|---:|---:|---:|
| evaluation | 50 | 50 | 604 | $0.00001208 | $0.00000024 |
| ingest | 2 | 30 | 2,276 | $0.00004552 | $0.00002276 |
| search | 24 | 24 | 68 | $0.00000136 | $0.00000006 |

## Calculation

`estimated_cost = prompt_tokens / 1,000,000 × price_per_1m_input_tokens`

Includes successful OpenAI embedding requests only. Excludes PostgreSQL, hosting, network, retries that failed before usage was returned, and non-embedding APIs.

Pricing source: https://developers.openai.com/api/docs/models/text-embedding-3-small

> Cost is an estimate based on the configured list price and token usage returned by the API. Verify actual billing in the OpenAI platform usage dashboard.
