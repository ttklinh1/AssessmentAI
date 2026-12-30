
import pytest
from app.mock_jira import MockJira


@pytest.fixture
def jira():
    return MockJira()


def test_project(jira):
    result = jira.get_project_info("ALPHA")

    assert result["project"]["key"] == "ALPHA"
    assert result["project"]["issue_count"] == 10


def test_sprint_filter(jira):
    result = jira.get_sprint_issues("ALPHA", 12)
    rows = result["issues"]

    assert len(rows) == 10
    assert all(row["project_id"] == "ALPHA" for row in rows)
    assert all(row["sprint_id"] == 12 for row in rows)


def test_issue_traceability(jira):
    result = jira.get_issue_details("ALPHA-101")
    issue = result["issue"]

    assert issue["issue_key"] == "ALPHA-101"
    assert issue["project_id"] == "ALPHA"


def test_missing_issue(jira):
    with pytest.raises(KeyError):
        jira.get_issue_details("NO-404")


def test_missing_project(jira):
    with pytest.raises(KeyError):
        jira.get_project_info("DEMO")


@pytest.mark.parametrize("project", ["ALPHA", "BETA", "GAMMA"])
def test_all_projects_available(jira, project):
    result = jira.get_project_info(project)

    assert result["project"]["key"] == project
    assert result["project"]["issue_count"] == 10
