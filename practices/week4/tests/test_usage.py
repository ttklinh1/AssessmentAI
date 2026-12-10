import pytest
from app.usage import UsageTracker, calculate_embedding_cost, load_usage_events
from scripts.generate_usage_report import build_report, render_markdown


def test_calculate_embedding_cost():
    assert calculate_embedding_cost(1_000_000, 0.02) == pytest.approx(0.02)
    assert calculate_embedding_cost(25_000, 0.02) == pytest.approx(0.0005)


def test_reject_negative_tokens():
    with pytest.raises(ValueError):
        calculate_embedding_cost(-1, 0.02)


def test_tracker_writes_usage_without_prompt_text(tmp_path):
    path = tmp_path / 'usage.jsonl'
    tracker = UsageTracker(path)
    event = tracker.record_embedding(
        operation='evaluation', model='text-embedding-3-small',
        input_count=1, prompt_tokens=100, total_tokens=100, request_id='req_test',
    )
    events = load_usage_events(path)
    assert len(events) == 1
    assert events[0]['total_tokens'] == 100
    assert events[0]['api_requests'] == 1
    assert 'text' not in events[0]
    assert event['estimated_cost_usd'] == pytest.approx(0.000002)


def test_report_aggregates_by_operation():
    report = build_report([
        {'operation': 'ingest', 'api_requests': 1, 'input_count': 15,
         'prompt_tokens': 1500, 'estimated_cost_usd': 0.00003, 'model': 'text-embedding-3-small'},
        {'operation': 'evaluation', 'api_requests': 20, 'input_count': 20,
         'prompt_tokens': 1000, 'estimated_cost_usd': 0.00002, 'model': 'text-embedding-3-small'},
    ])
    assert report['total_api_requests'] == 21
    assert report['total_prompt_tokens'] == 2500
    assert report['by_operation']['evaluation']['api_requests'] == 20
    assert report['average_cost_per_api_request_usd'] == pytest.approx(0.00005 / 21)
    assert 'Breakdown by operation' in render_markdown(report)


def test_budget_blocks_request_before_api_call(tmp_path):
    from app.usage import BudgetExceededError

    tracker = UsageTracker(tmp_path / 'usage.jsonl', max_budget_usd=0.000001)
    with pytest.raises(BudgetExceededError):
        tracker.check_budget(100)  # 100 tokens cost $0.000002 at $0.02/1M


def test_budget_allows_request_within_limit(tmp_path):
    tracker = UsageTracker(tmp_path / 'usage.jsonl', max_budget_usd=1.00)
    tracker.check_budget(100)
    assert tracker.get_usage_summary()['remaining_budget_usd'] == 1.0


def test_budget_counts_successful_usage_from_existing_jsonl(tmp_path):
    path = tmp_path / 'usage.jsonl'
    tracker = UsageTracker(path, max_budget_usd=0.000003)
    tracker.record_embedding(
        operation='ingest', model='text-embedding-3-small',
        input_count=1, prompt_tokens=100, total_tokens=100,
    )
    assert tracker.get_total_usage() == pytest.approx(0.000002)
    with pytest.raises(Exception, match='cost limit'):
        tracker.check_budget(100)
