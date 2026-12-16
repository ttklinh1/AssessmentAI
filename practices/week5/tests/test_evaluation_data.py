
import json
from pathlib import Path


def test_twenty_eval_cases():
    rows = json.loads(
        Path("data/evaluation/agent_cases.json").read_text(
            encoding="utf-8"
        )
    )

    assert len(rows) == 20
    assert sum(
        not x["authorized"] for x in rows
    ) == 3
