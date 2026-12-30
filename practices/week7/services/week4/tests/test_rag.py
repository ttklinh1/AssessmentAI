import json
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient

from app.generation import GenerationService
from app.generation_usage import GenerationUsageTracker
from app.rag import answer_question
from app.main import app

client = TestClient(app)

def evidence(project="ALPHA", doc="REQ-01", content="UAT sign-off date: 2026-11-20."):
    return [{
        "project_id": project, "document_id": doc, "title": "UAT",
        "source_path": "data/REQ-01.md", "chunk_index": 0,
        "start_line": 1, "end_line": 4, "content": content,
    }]

def fake_response(payload):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))],
        usage=SimpleNamespace(prompt_tokens=100, completion_tokens=20),
        _request_id="req-test",
    )

def test_generation_citations_are_mapped_from_retrieved_records(tmp_path):
    client = Mock()
    client.chat.completions.create.return_value = fake_response({
        "status": "answered",
        "claims": [{"text": "The UAT sign-off date is 2026-11-20.", "evidence": [{"evidence_id": "E1", "quote": "UAT sign-off date: 2026-11-20."}]}],
    })
    tracker = GenerationUsageTracker(tmp_path / "usage.jsonl")
    result = GenerationService(client=client, usage_tracker=tracker).generate(
        "What is the UAT sign-off date?", evidence()
    )
    assert result["status"] == "answered"
    assert result["citations"][0]["document_id"] == "REQ-01"
    assert result["citations"][0]["passage"] == evidence()[0]["content"]
    assert tracker.load()[0]["status"] == "success"

def test_unknown_model_citation_fails_closed(tmp_path):
    client = Mock()
    client.chat.completions.create.return_value = fake_response({
        "status": "answered",
        "claims": [{"text": "A made-up fact", "evidence": [{"evidence_id": "E999", "quote": "invented"}]}],
    })
    result = GenerationService(
        client=client, usage_tracker=GenerationUsageTracker(tmp_path / "usage.jsonl")
    ).generate("Question?", evidence())
    assert result["status"] == "insufficient_evidence"
    assert result["citations"] == []

def test_unanswerable_with_no_retrieved_evidence_does_not_call_model(tmp_path):
    client = Mock()
    result = GenerationService(
        client=client, usage_tracker=GenerationUsageTracker(tmp_path / "usage.jsonl")
    ).generate("What is the invoice number?", [])
    assert result["status"] == "insufficient_evidence"
    client.chat.completions.create.assert_not_called()

def test_conflict_requires_two_distinct_source_documents(tmp_path):
    client = Mock()
    client.chat.completions.create.return_value = fake_response({
        "status": "conflict",
        "claims": [{"text": "Date A.", "evidence": [{"evidence_id": "E1", "quote": "UAT sign-off date: 2026-11-20."}]},
                   {"text": "Date B.", "evidence": [{"evidence_id": "E2", "quote": "UAT sign-off date: 2026-11-21."}]}],
    })
    two = evidence()
    two.append({**evidence(doc="REQ-02")[0], "content": "UAT sign-off date: 2026-11-21."})
    result = GenerationService(
        client=client, usage_tracker=GenerationUsageTracker(tmp_path / "usage.jsonl")
    ).generate("What is the UAT date?", two)
    assert result["status"] == "conflict"
    assert {c["document_id"] for c in result["citations"]} == {"REQ-01", "REQ-02"}

def test_generation_failure_is_logged(tmp_path):
    client = Mock()
    client.chat.completions.create.side_effect = TimeoutError("provider timeout")
    tracker = GenerationUsageTracker(tmp_path / "usage.jsonl")
    with pytest.raises(TimeoutError):
        GenerationService(client=client, usage_tracker=tracker).generate("Question?", evidence())
    event = tracker.load()[0]
    assert event["status"] == "failed"
    assert event["error_type"] == "TimeoutError"
    assert "provider timeout" in event["error_message"]

def test_requested_project_must_be_in_authorized_scope():
    with pytest.raises(PermissionError):
        answer_question("Show Beta", ["ALPHA"], requested_project="BETA")

def test_rag_endpoint_denies_other_project_before_retrieval():
    response = client.post(
        "/rag/answer",
        headers={"x-allowed-project": "ALPHA"},
        json={"question": "Show Project Beta confidential notes", "requested_project": "BETA"},
    )
    assert response.status_code == 403


def test_rag_pipeline_returns_server_validated_citation(monkeypatch):
    from app import rag as rag_module
    class FakeEmbeddings:
        def embed(self, texts, operation):
            assert operation == "search"
            return [[0.1, 0.2]]
    class FakeGeneration:
        def generate(self, question, passages):
            assert passages[0]["project_id"] == "ALPHA"
            return {
                "status": "answered",
                "answer": "UAT date is 2026-11-20.",
                "claims": [],
                "citations": [{
                    "project_id": "ALPHA", "document_id": "REQ-01",
                    "passage": passages[0]["content"]
                }]
            }
    def fake_search(vector, projects, top_k):
        assert projects == ["ALPHA"]
        return evidence()
    monkeypatch.setattr(rag_module, "search_chunks", fake_search)
    result = rag_module.answer_question(
        "What is the UAT date?", ["ALPHA"], requested_project="ALPHA",
        embedding_service=FakeEmbeddings(), generation_service=FakeGeneration()
    )
    assert result["status"] == "answered"
    assert result["retrieved_count"] == 1
    assert result["citations"][0]["project_id"] == "ALPHA"


def test_gpt4o_mini_pricing_with_cached_input_tokens():
    from app.generation_usage import calculate_generation_cost
    # 800 uncached + 200 cached input, 500 output.
    cost = calculate_generation_cost(1000, 500, cached_input_tokens=200)
    expected = (800 * 0.15 + 200 * 0.075 + 500 * 0.60) / 1_000_000
    assert cost == pytest.approx(expected)


def test_generation_usage_records_actual_cost_and_cached_tokens(tmp_path):
    tracker = GenerationUsageTracker(tmp_path / "usage.jsonl")
    event = tracker.record(
        model="gpt-4o-mini", status="success", input_tokens=1000,
        cached_input_tokens=200, output_tokens=500,
    )
    assert event["uncached_input_tokens"] == 800
    assert event["actual_cost_usd"] == pytest.approx(0.000435)
    assert tracker.get_summary()["total_generation_cost_usd"] == pytest.approx(0.000435)


def test_generation_budget_blocks_before_provider_call(tmp_path):
    from app.generation_usage import GenerationBudgetExceededError
    provider = Mock()
    tracker = GenerationUsageTracker(tmp_path / "usage.jsonl", max_budget_usd=0.000001)
    with pytest.raises(GenerationBudgetExceededError):
        GenerationService(client=provider, usage_tracker=tracker).generate(
            "What is the UAT sign-off date?", evidence()
        )
    provider.chat.completions.create.assert_not_called()
