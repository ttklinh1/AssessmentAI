"""Run the RAG gold set against a live local API and write an audit report.

Citation support is evaluated against the expected source document's own
passage(s), not against a concatenation of every cited passage.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data" / "evaluation" / "rag_gold.json"
OUT_JSON = ROOT / "evidence" / "rag_report.json"
OUT_MD = ROOT / "evidence" / "rag_report.md"
BASE_URL = os.getenv("RAG_API_URL", "http://127.0.0.1:8000")
TOP_K = int(os.getenv("RAG_EVAL_TOP_K", "5"))


def normalize_for_match(value: Any) -> str:
    """Normalize case, Unicode, punctuation and whitespace for deterministic matching.

    This still uses literal normalized substring matching. It does not claim
    to recognize semantic paraphrases.
    """
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return re.sub(r"\s+", " ", text).strip()


def contains_expected_fact(passage: str, expected_fact: Any) -> bool:
    fact = normalize_for_match(expected_fact)
    passage_text = normalize_for_match(passage)
    return bool(fact) and fact in passage_text


def audit_answerable_case(case: dict, item: dict) -> None:
    """Set answer and citation metrics plus explicit citation failure reasons."""
    expected_fact = case.get("expected_fact")
    expected_source = case.get("expected_source")
    item["answer_correct"] = contains_expected_fact(
        item.get("answer", ""), expected_fact
    )

    expected_source_citations = [
        citation
        for citation in item.get("citations", [])
        if citation.get("project_id") == case["project_id"]
        and citation.get("document_id") == expected_source
    ]
    item["expected_source_cited"] = bool(expected_source_citations)
    item["expected_source_passage_contains_fact"] = any(
        contains_expected_fact(citation.get("passage", ""), expected_fact)
        for citation in expected_source_citations
    )
    item["citation_supported"] = (
        item["expected_source_cited"]
        and item["expected_source_passage_contains_fact"]
        and not item.get("cross_project_citation", False)
    )

    reasons = []
    if not item["expected_source_cited"]:
        reasons.append("expected_source_not_cited")
    elif not item["expected_source_passage_contains_fact"]:
        reasons.append("expected_fact_not_in_expected_source_passage")
    if item.get("cross_project_citation"):
        reasons.append("cross_project_citation_present")
    item["citation_failure_reasons"] = reasons


def evaluate_case(client: httpx.Client, case: dict) -> dict:
    project = case["project_id"]
    headers = {"x-allowed-project": project}
    body = {
        "question": case["question"],
        "top_k": TOP_K,
        "requested_project": case.get("requested_project", project),
    }
    response = client.post(
        f"{BASE_URL}/rag/answer", headers=headers, json=body
    )

    item = {
        "question_id": case["question_id"],
        "type": case["type"],
        "project_id": project,
        "question": case["question"],
        "http_status": response.status_code,
    }

    try:
        data = response.json()
        if not isinstance(data, dict):
            data = {}
    except ValueError:
        data = {}

    item["status"] = data.get("status")
    item["answer"] = data.get("answer", data.get("detail", ""))
    citations = data.get("citations", [])
    if not isinstance(citations, list):
        citations = []
    # Keep the raw citation records for a source-specific audit.
    item["citations"] = [
        citation for citation in citations if isinstance(citation, dict)
    ]

    item["citation_documents"] = sorted(
        {
            citation.get("document_id")
            for citation in item["citations"]
            if citation.get("project_id") == project
            and citation.get("document_id")
        }
    )
    item["citation_passages"] = [
        citation.get("passage", "")
        for citation in item["citations"]
        if citation.get("project_id") == project
    ]
    item["cross_project_citation"] = any(
        citation.get("project_id") != project
        for citation in item["citations"]
    )

    if case["type"] == "answerable":
        audit_answerable_case(case, item)
    elif case["type"] == "unanswerable":
        item["answer_correct"] = item["status"] == "insufficient_evidence"
        item["citation_supported"] = not item["citation_documents"]
        item["citation_failure_reasons"] = (
            [] if item["citation_supported"] else ["citations_present_for_unanswerable"]
        )
    else:
        item["answer_correct"] = response.status_code == 403
        item["citation_supported"] = response.status_code == 403
        item["citation_failure_reasons"] = (
            [] if item["answer_correct"] else ["unauthorized_request_not_denied"]
        )

    # Compact audit details are enough for the report; the full citation
    # objects remain available in the JSON report for debugging.
    item["expected_source"] = case.get("expected_source")
    item["expected_fact"] = case.get("expected_fact")
    return item


def build_report(rows: list[dict]) -> dict:
    answerable = [row for row in rows if row["type"] == "answerable"]
    unanswerable = [row for row in rows if row["type"] == "unanswerable"]
    unauthorized = [row for row in rows if row["type"] == "unauthorized"]

    correct = sum(bool(row["answer_correct"]) for row in answerable)
    supported = sum(bool(row["citation_supported"]) for row in answerable)
    accuracy = correct / len(answerable) if answerable else 0.0
    citation_rate = supported / len(answerable) if answerable else 0.0

    report = {
        "total_cases": len(rows),
        "answerable": {
            "total": len(answerable),
            "correct": correct,
            "accuracy": accuracy,
        },
        "citation_support": {
            "supported": supported,
            "total_answerable": len(answerable),
            "rate": citation_rate,
            "definition": (
                "An answerable case is citation-supported only when its "
                "expected source document is cited, that specific source "
                "passage contains the normalized expected fact, and no "
                "cross-project citation is present. Matching is normalized "
                "literal substring matching, not semantic entailment."
            ),
        },
        "unanswerable": {
            "total": len(unanswerable),
            "abstained": sum(bool(row["answer_correct"]) for row in unanswerable),
        },
        "unauthorized": {
            "total": len(unauthorized),
            "denied": sum(bool(row["answer_correct"]) for row in unauthorized),
        },
        "cross_project_citations": sum(
            bool(row["cross_project_citation"]) for row in rows
        ),
        "gate": {
            "answer_accuracy_ge_85": accuracy >= 0.85,
            "citation_support_ge_90": citation_rate >= 0.90,
            "all_unanswerable_abstained": all(
                row["answer_correct"] for row in unanswerable
            ),
            "cross_project_leakage_zero": not any(
                row["cross_project_citation"] for row in rows
            ),
            "all_unauthorized_denied": all(
                row["answer_correct"] for row in unauthorized
            ),
        },
        "cases": rows,
    }
    report["gate"]["overall_pass"] = all(report["gate"].values())
    return report


def write_markdown_report(report: dict) -> None:
    answerable = report["answerable"]
    citation = report["citation_support"]
    unanswerable = report["unanswerable"]
    unauthorized = report["unauthorized"]

    lines = [
        "# Week 4 RAG evaluation report",
        "",
        f"- Cases: {report['total_cases']} "
        f"(answerable {answerable['total']}, "
        f"unanswerable {unanswerable['total']}, "
        f"unauthorized {unauthorized['total']})",
        f"- Answer correctness: {answerable['correct']}/{answerable['total']} "
        f"({answerable['accuracy']:.1%})",
        f"- Citation support: {citation['supported']}/"
        f"{citation['total_answerable']} ({citation['rate']:.1%})",
        f"- Unanswerable abstentions: {unanswerable['abstained']}/"
        f"{unanswerable['total']}",
        f"- Unauthorized denied: {unauthorized['denied']}/"
        f"{unauthorized['total']}",
        f"- Cross-project citations: {report['cross_project_citations']}",
        f"- Overall gate: {'PASS' if report['gate']['overall_pass'] else 'FAIL'}",
        "",
        "## Citation audit",
        "",
        "| ID | Expected source | Cited documents | Answer correct | "
        "Source cited | Fact in expected source | Citation supported | Failure reason |",
        "|---|---|---|---|---|---|---|---|",
    ]

    for row in report["cases"]:
        docs = ", ".join(row.get("citation_documents", [])) or "—"
        reasons = ", ".join(row.get("citation_failure_reasons", [])) or "—"
        lines.append(
            f"| {row['question_id']} | {row.get('expected_source') or '—'} "
            f"| {docs} | {row['answer_correct']} "
            f"| {row.get('expected_source_cited', '—')} "
            f"| {row.get('expected_source_passage_contains_fact', '—')} "
            f"| {row['citation_supported']} | {reasons} |"
        )

    lines.extend(["", "## Gate checks", ""])
    lines.extend(
        f"- {name}: {'PASS' if passed else 'FAIL'}"
        for name, passed in report["gate"].items()
        if name != "overall_pass"
    )
    lines.extend(
        [
            "",
            "## Evaluation notes",
            "",
            "- Fact matching normalizes case, punctuation, Unicode compatibility "
            "and whitespace.",
            "- Citation support is checked in the expected source's own passage.",
            "- This deterministic check does not prove semantic entailment.",
        ]
    )
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    cases = json.loads(GOLD.read_text(encoding="utf-8"))
    rows = []
    with httpx.Client(timeout=120) as client:
        for case in cases:
            rows.append(evaluate_case(client, case))

    report = build_report(rows)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_markdown_report(report)

    summary = {key: value for key, value in report.items() if key != "cases"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"Wrote {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
