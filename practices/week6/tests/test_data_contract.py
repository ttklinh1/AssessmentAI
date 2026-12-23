import json
from pathlib import Path

def test_user_supplied_issues_are_preserved():
    rows = json.loads(Path("data/jira/issues.json").read_text(encoding="utf-8"))
    assert len(rows) == 30
    assert {x["project_id"] for x in rows} == {"ALPHA", "BETA", "GAMMA"}
    assert all(x["sprint_id"] == 12 for x in rows)

def test_user_supplied_evaluation_cases_are_preserved():
    cases = json.loads(Path("data/evaluation/agent_cases.json").read_text(encoding="utf-8"))
    assert len(cases) == 20
    assert sum(not x["authorized"] for x in cases) == 3
    assert {x["expected_tool"] for x in cases} == {
        "get_project_info", "get_sprint_issues", "get_issue_details"
    }
