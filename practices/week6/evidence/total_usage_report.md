# Total API Usage Report — Weeks 3–6

## Overall summary

| Metric | Value |
|---|---:|
| API requests | 217 |
| Successful requests | 214 |
| Failed requests | 3 |
| Success rate | 98.62% |
| Known cost (USD) | $0.04950555 |
| Records with unknown cost | 3 |
| Malformed log lines | 0 |

## Usage by week

| Week | Requests | Success | Failed | Input tokens | Output tokens | Known cost (USD) |
|---|---:|---:|---:|---:|---:|---:|
| WEEK3 | 1 | 1 | 0 | 1658 | 0 | $0.00003316 |
| WEEK4 | 115 | 115 | 0 | 150236 | 21400 | $0.03092114 |
| WEEK5 | 88 | 88 | 0 | 40352 | 6991 | $0.01016100 |
| WEEK6 | 13 | 10 | 3 | 41038 | 5348 | $0.00839025 |

## Usage by service

| Service | Requests | Known cost (USD) |
|---|---:|---:|
| embedding | 16 | $0.00004200 |
| generation | 201 | $0.04946355 |

## Usage by model

| Model | Requests | Known cost (USD) |
|---|---:|---:|
| gpt-4o-mini | 194 | $0.04414080 |
| gpt-6-luna | 7 | $0.00532275 |
| text-embedding-3-small | 16 | $0.00004200 |

## Notes

- Week 3 embedding prompt_tokens are normalized as input_tokens.
- Generation records use actual_cost_usd when present; estimated_cost_usd is the fallback.
- Week 6 report-generation calls are read from WEEK6_GENERATION_USAGE_LOG_PATH (default: evidence/generation_usage.jsonl).
- Missing token/cost values remain unknown and are not treated as zero usage.
- Failed requests are included in request counts; unknown costs are excluded from known-cost totals.
- Duplicate request IDs from overlapping source files are counted once.
- This report aggregates historical usage; it does not enforce one shared real-time budget across separate applications.
- Prompts, retrieved evidence, and API keys are not collected.
