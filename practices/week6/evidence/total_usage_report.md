# Total API Usage Report — Weeks 3–6

## Overall summary

| Metric | Value |
|---|---:|
| API requests | 111 |
| Successful requests | 111 |
| Failed requests | 0 |
| Success rate | 100.0% |
| Known cost (USD) | $0.04177520 |
| Records with unknown cost | 0 |
| Malformed log lines | 0 |

## Usage by week

| Week | Requests | Success | Failed | Input tokens | Output tokens | Known cost (USD) |
|---|---:|---:|---:|---:|---:|---:|
| WEEK3 | 0 | 0 | 0 | 0 | 0 | $0.00000000 |
| WEEK4 | 108 | 108 | 0 | 156521 | 24424 | $0.03371885 |
| WEEK5 | 0 | 0 | 0 | 0 | 0 | $0.00000000 |
| WEEK6 | 3 | 3 | 0 | 45041 | 2167 | $0.00805635 |

## Usage by service

| Service | Requests | Known cost (USD) |
|---|---:|---:|
| embedding | 4 | $0.00000260 |
| generation | 107 | $0.04177260 |

## Usage by model

| Model | Requests | Known cost (USD) |
|---|---:|---:|
| gpt-4o-mini | 104 | $0.03371625 |
| gpt-6-luna | 3 | $0.00805635 |
| text-embedding-3-small | 4 | $0.00000260 |

## Notes

- Week 3 embedding prompt_tokens are normalized as input_tokens.
- Generation records use actual_cost_usd when present; estimated_cost_usd is the fallback.
- Week 6 report-generation calls are read from WEEK6_GENERATION_USAGE_LOG_PATH (default: evidence/generation_usage.jsonl).
- Missing token/cost values remain unknown and are not treated as zero usage.
- Failed requests are included in request counts; unknown costs are excluded from known-cost totals.
- Duplicate request IDs from overlapping source files are counted once.
- This report aggregates historical usage; it does not enforce one shared real-time budget across separate applications.
- Prompts, retrieved evidence, and API keys are not collected.
