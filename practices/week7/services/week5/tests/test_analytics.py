
from datetime import date
from app.analytics import calculate_issue_metrics
def test_metrics():
    rows=[{"key":"A-1","status":"In Progress","due_date":"2026-01-01","priority":"High"},
          {"key":"A-2","status":"To Do","due_date":"2027-01-01","priority":"Blocker"},
          {"key":"A-3","status":"Done","due_date":"2025-01-01","priority":"Low"}]
    m=calculate_issue_metrics(rows,date(2026,12,15))
    assert m["overdue_issue_keys"]==["A-1"] and m["blocker_issue_keys"]==["A-2"]
