
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch

from app.main import app

client = TestClient(app)

@pytest.fixture
def mock_embeddings():
    """
    Mock EmbeddingService at the API layer.

    Prevents:
    - Real OpenAI API calls
    - Actual cost calculation
    - Actual usage tracking
    """

    with patch("app.main.EmbeddingService") as mock_class:
        mock_instance = mock_class.return_value

        mock_instance.embed.return_value = [
            [0.1, 0.2, 0.3]
        ]

        yield mock_instance

@pytest.fixture
def mock_search_chunks():
    """Mock PostgreSQL retrieval function."""

    with patch("app.main.search_chunks") as mock:
        mock.return_value = [
            {
                "project_id": "PROJECT_001",
                "document_id": "DOC_001",
                "category": "technical",
                "title": "Cost Control Guide",
                "source_path": "documents/cost_control.md",
                "chunk_index": 0,
                "content": "Cost control implementation",
                "start_char": 0,
                "end_char": 28,
                "start_line": 1,
                "end_line": 2,
                "similarity": 0.95
            }
        ]

        yield mock

# TC-01: Health check
def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# TC-02: Successful search
def test_search_success_with_project_header(
    mock_embeddings,
    mock_search_chunks
):
    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "PROJECT_001"
        },
        json={
            "query": "cost control",
            "top_k": 5
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["query"] == "cost control"
    assert data["top_k"] == 5
    assert data["authorized_projects"] == ["PROJECT_001"]
    assert data["count"] == 1
    assert data["results"][0]["project_id"] == "PROJECT_001"

    mock_embeddings.embed.assert_called_once_with(
        ["cost control"],
        operation="search"
    )

    mock_search_chunks.assert_called_once_with(
        [0.1, 0.2, 0.3],
        ["PROJECT_001"],
        5
    )


# TC-03: Missing project header
def test_search_missing_project_header():
    response = client.post(
        "/search",
        json={
            "query": "cost control",
            "top_k": 5
        }
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Missing project authorization"
    )


# TC-04: Empty project header
def test_search_empty_project_header():
    response = client.post(
        "/search",
        headers={
            "x-allowed-project": ""
        },
        json={
            "query": "cost control",
            "top_k": 5
        }
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Missing project authorization"
    )


# TC-05: Header contains only whitespace
def test_search_whitespace_project_header():
    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "   "
        },
        json={
            "query": "cost control"
        }
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "No authorized projects"
    )


# TC-06: Multiple authorized projects
def test_search_multiple_allowed_projects(
    mock_embeddings,
    mock_search_chunks
):
    mock_search_chunks.return_value = [
        {
            "id": "chunk_001",
            "project_id": "PROJECT_001",
            "content": "Document A",
            "distance": 0.1
        },
        {
            "id": "chunk_002",
            "project_id": "PROJECT_002",
            "content": "Document B",
            "distance": 0.2
        }
    ]

    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "project_001, project_002"
        },
        json={
            "query": "project documents"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["authorized_projects"] == [
        "PROJECT_001",
        "PROJECT_002"
    ]
    assert data["count"] == 2

    mock_search_chunks.assert_called_once_with(
        [0.1, 0.2, 0.3],
        ["PROJECT_001", "PROJECT_002"],
        5
    )


# TC-07: Invalid query - shorter than 2 characters
def test_search_invalid_query():
    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "project_001"
        },
        json={
            "query": "a"
        }
    )

    assert response.status_code == 422


# TC-08: Invalid top_k - greater than 20
def test_search_invalid_top_k():
    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "project_001"
        },
        json={
            "query": "cost control",
            "top_k": 21
        }
    )

    assert response.status_code == 422


# TC-09: Default top_k is 5
def test_search_default_top_k(
    mock_embeddings,
    mock_search_chunks
):
    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "project_001"
        },
        json={
            "query": "cost control"
        }
    )

    assert response.status_code == 200
    assert response.json()["top_k"] == 5

    mock_search_chunks.assert_called_once_with(
        [0.1, 0.2, 0.3],
        ["PROJECT_001"],
        5
    )


# TC-10: No matching documents
def test_search_empty_results(
    mock_embeddings,
    mock_search_chunks
):
    mock_search_chunks.return_value = []

    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "project_001"
        },
        json={
            "query": "unknown document"
        }
    )

    assert response.status_code == 200
    assert response.json()["count"] == 0
    assert response.json()["results"] == []


# TC-11: Embedding service failure
def test_search_embedding_error(
    mock_embeddings,
    mock_search_chunks
):
    mock_embeddings.embed.side_effect = Exception(
        "Embedding service unavailable"
    )

    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "project_001"
        },
        json={
            "query": "cost control"
        }
    )

    assert response.status_code == 503
    assert "Search unavailable" in response.json()["detail"]

    mock_search_chunks.assert_not_called()


# TC-12: Retrieval service failure
def test_search_retrieval_error(
    mock_embeddings,
    mock_search_chunks
):
    mock_search_chunks.side_effect = Exception(
        "Database connection failed"
    )

    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "project_001"
        },
        json={
            "query": "cost control"
        }
    )

    assert response.status_code == 503
    assert "Database connection failed" in response.json()["detail"]


# # TC-13: Authorization boundary violation
def test_search_authorization_boundary_violation(
    mock_embeddings,
    mock_search_chunks
):
    mock_search_chunks.return_value = [
        {
            "id": "chunk_999",
            "project_id": "PROJECT_002",
            "content": "Unauthorized document",
            "distance": 0.1
        }
    ]

    response = client.post(
        "/search",
        headers={
            "x-allowed-project": "ALPHA"
        },
        json={
            "query": "cost control"
        }
    )

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Authorization boundary violation"
    )
