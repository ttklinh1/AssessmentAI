
from datetime import date
def calculate_issue_metrics(issues, today=None):
    today = today or date.today()
    overdue, blockers = [], []
    for x in issues:
        if x.get("due_date") and x.get("status", "").lower() not in {"done","closed","resolved"}:
            try:
                if date.fromisoformat(x["due_date"]) < today: overdue.append(x["key"])
            except ValueError: pass
        if x.get("is_blocker") or x.get("priority", "").lower() in {"blocker","critical"}:
            blockers.append(x["key"])
    return {"issue_count":len(issues), "overdue_issue_keys":overdue,
            "overdue_count":len(overdue), "blocker_issue_keys":blockers,
            "blocker_count":len(blockers), "calculated_on":today.isoformat()}
