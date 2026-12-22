import pytest
from fastapi.testclient import TestClient
from app.mock_jira import app

client = TestClient(app)

def test_project_requires_matching_project_header():
    response = client.get("/projects/ALPHA")
    assert response.status_code == 403

def test_project_access_allowed():
    response = client.get("/projects/ALPHA", headers={"X-Allowed-Project":"ALPHA"})
    assert response.status_code == 200
    assert response.json()["issue_count"] == 10

def test_sprint_issues():
    response = client.get("/projects/BETA/sprints/12/issues",
                          headers={"X-Allowed-Project":"BETA"})
    assert response.status_code == 200
    assert len(response.json()) == 10

def test_issue_details_rejects_cross_project_access():
    response = client.get("/issues/GAMMA-103", headers={"X-Allowed-Project":"ALPHA"})
    assert response.status_code == 403

def test_issue_details_returns_source_record():
    response = client.get("/issues/GAMMA-103", headers={"X-Allowed-Project":"GAMMA"})
    assert response.status_code == 200
    assert response.json()["issue_key"] == "GAMMA-103"
