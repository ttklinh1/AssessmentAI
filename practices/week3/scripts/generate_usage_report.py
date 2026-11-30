"""Generate JSON and Markdown cost/usage reports from embedding_usage.jsonl."""
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import settings
from app.usage import load_usage_events


def build_report(events: list[dict]) -> dict:
    grouped: dict[str, dict] = defaultdict(lambda: {
        'api_requests': 0, 'input_count': 0, 'prompt_tokens': 0,
        'estimated_cost_usd': 0.0,
    })
    for event in events:
        group = grouped[event.get('operation', 'unspecified')]
        for key in ('api_requests', 'input_count', 'prompt_tokens'):
            group[key] += int(event.get(key, 0))
        group['estimated_cost_usd'] += float(event.get('estimated_cost_usd', 0.0))

    total_requests = sum(int(e.get('api_requests', 0)) for e in events)
    total_inputs = sum(int(e.get('input_count', 0)) for e in events)
    total_tokens = sum(int(e.get('prompt_tokens', 0)) for e in events)
    total_cost = sum(float(e.get('estimated_cost_usd', 0.0)) for e in events)
    return {
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'provider': 'OpenAI',
        'endpoint': 'Embeddings API',
        'models': sorted({e.get('model', 'unknown') for e in events}),
        'price_per_1m_input_tokens_usd': settings.embedding_price_per_1m_tokens,
        'pricing_basis': 'Standard API price; configurable via EMBEDDING_PRICE_PER_1M_TOKENS',
        'total_api_requests': total_requests,
        'total_input_items': total_inputs,
        'total_prompt_tokens': total_tokens,
        'estimated_total_cost_usd': round(total_cost, 12),
        'average_cost_per_api_request_usd': round(total_cost / total_requests, 12) if total_requests else 0.0,
        'average_tokens_per_api_request': round(total_tokens / total_requests, 2) if total_requests else 0.0,
        'by_operation': {
            name: {**values, 'estimated_cost_usd': round(values['estimated_cost_usd'], 12),
                   'average_cost_per_request_usd': round(values['estimated_cost_usd'] / values['api_requests'], 12)
                   if values['api_requests'] else 0.0}
            for name, values in sorted(grouped.items())
        },
        'requests': events,
        'scope_note': 'Includes successful OpenAI embedding requests only. Excludes PostgreSQL, hosting, network, retries that failed before usage was returned, and non-embedding APIs.',
    }


def render_markdown(report: dict) -> str:
    lines = [
        '# OpenAI Embedding Usage & Cost Report', '',
        f"- Generated (UTC): {report['generated_at']}",
        f"- Model(s): {', '.join(report['models']) or 'No usage recorded'}",
        f"- Price: ${report['price_per_1m_input_tokens_usd']:.6f} / 1M input tokens",
        '', '## Overall summary', '',
        '| Metric | Value |', '|---|---:|',
        f"| Successful API requests | {report['total_api_requests']} |",
        f"| Input items (texts) | {report['total_input_items']} |",
        f"| Prompt tokens | {report['total_prompt_tokens']:,} |",
        f"| Estimated total cost | ${report['estimated_total_cost_usd']:.8f} |",
        f"| Average cost / API request | ${report['average_cost_per_api_request_usd']:.8f} |",
        f"| Average tokens / API request | {report['average_tokens_per_api_request']} |",
        '', '## Breakdown by operation', '',
        '| Operation | Requests | Text inputs | Tokens | Estimated cost (USD) | Avg. cost/request (USD) |',
        '|---|---:|---:|---:|---:|---:|',
    ]
    for name, row in report['by_operation'].items():
        lines.append(f"| {name} | {row['api_requests']} | {row['input_count']} | {row['prompt_tokens']:,} | ${row['estimated_cost_usd']:.8f} | ${row['average_cost_per_request_usd']:.8f} |")
    lines += ['', '## Calculation', '',
              '`estimated_cost = prompt_tokens / 1,000,000 × price_per_1m_input_tokens`', '',
              report['scope_note'], '',
              'Pricing source: https://developers.openai.com/api/docs/models/text-embedding-3-small', '',
              '> Cost is an estimate based on the configured list price and token usage returned by the API. Verify actual billing in the OpenAI platform usage dashboard.']
    return '\n'.join(lines) + '\n'


def main() -> None:
    events = load_usage_events()
    report = build_report(events)
    json_path = ROOT / 'evidence' / 'embedding_usage_report.json'
    md_path = ROOT / 'evidence' / 'embedding_usage_report.md'
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    md_path.write_text(render_markdown(report), encoding='utf-8')
    print(f"API requests: {report['total_api_requests']}")
    print(f"Input tokens: {report['total_prompt_tokens']}")
    print(f"Estimated cost: ${report['estimated_total_cost_usd']:.8f}")
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {md_path}")


if __name__ == '__main__':
    main()
