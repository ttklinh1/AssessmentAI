import json
from collections import defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.embeddings import EmbeddingService
from app.search import search_chunks


# --------------------------------------------------
# Configuration
# --------------------------------------------------

GOLD = ROOT / "data" / "evaluation" / "week3_rag_generalization.json"
OUTPUT = ROOT / "evidence" / "week3_retrieval_report.json"

TOP_K = 5
RECALL_TARGET = 0.80

# --------------------------------------------------
# Helpers
# --------------------------------------------------

def normalize_project_id(project_id: str) -> str:
    return project_id.strip().upper()


def get_ranked_documents(results: list[dict]) -> list[str]:
    """
    Return unique document IDs while preserving retrieval order.
    Multiple chunks from the same document count only once.
    """
    ranked_docs = []
    seen = set()

    for row in results:
        document_id = row["document_id"]

        if document_id not in seen:
            ranked_docs.append(document_id)
            seen.add(document_id)

    return ranked_docs


def calculate_metrics(rows: list[dict]) -> dict:
    """
    Calculate micro Recall@K and mean reciprocal rank.
    Unanswerable queries are excluded.
    """
    answerable_rows = [
        row for row in rows if row["answerable"]
    ]

    relevant_total = sum(
        len(row["expected_doc_ids"])
        for row in answerable_rows
    )

    relevant_hits = sum(
        row["relevant_hits"]
        for row in answerable_rows
    )

    recall = (
        relevant_hits / relevant_total
        if relevant_total > 0
        else None
    )

    return {
        "queries_evaluated": len(rows),
        "answerable_queries": len(answerable_rows),
        "unanswerable_queries": len(rows) - len(answerable_rows),
        "relevant_doc_count": relevant_total,
        "relevant_hits": relevant_hits,
        "recall_at_5": recall,
        "recall_target_met": (
            recall >= RECALL_TARGET if recall is not None else None
        )
    }


# --------------------------------------------------
# Evaluation
# --------------------------------------------------

def evaluate() -> dict:

    if not GOLD.exists():
        raise FileNotFoundError(
            f"Dataset not found: {GOLD}"
        )

    cases = json.loads(GOLD.read_text(encoding="utf-8"))['queries']

    if not isinstance(cases, list):
        raise ValueError(
            "Expected dataset to be a JSON list of query records."
        )

    embedder = EmbeddingService()

    report_rows = []

    relevant_total = 0
    retrieved_relevant = 0
    leakage_count = 0

    # Group results by split if the dataset contains a split field.
    split_rows = defaultdict(list)

    for case in cases:

        query_id = case["query_id"]
        project_id = normalize_project_id(case["project_id"])
        question = case["question"]

        expected = set(case.get("relevant_doc_ids") or [])

        # An empty relevant_doc_ids list means unanswerable
        # unless the dataset explicitly specifies otherwise.
        answerable = case.get(
            "answerable",
            bool(expected)
        )

        # Generate query embedding
        vector = embedder.embed(
            [question],
            operation="evaluation"
        )[0]

        # Retrieve Top-K chunks
        results = search_chunks(
            vector,
            [project_id],
            top_k=TOP_K
        )

        # Preserve retrieval ranking at document level
        ranked_docs = get_ranked_documents(results)

        # Calculate project leakage
        unauthorized_docs = [
            row["document_id"]
            for row in results
            if normalize_project_id(row["project_id"]) != project_id
        ]

        leakage_count += len(unauthorized_docs)

        # Calculate metrics only for answerable queries
        if answerable:
            hits = len(expected.intersection(ranked_docs))

            recall_at_k = (
                hits / len(expected)
                if expected
                else None
            )

            relevant_total += len(expected)
            retrieved_relevant += hits

        else:
            hits = 0
            recall_at_k = None

        row = {
            "query_id": query_id,
            "split": case.get("split", "unspecified"),
            "project_id": project_id,
            "question": question,
            "answerable": answerable,
            "expected_doc_ids": sorted(expected),
            "retrieved_doc_ids": ranked_docs,
            "relevant_hits": hits,
            "recall_at_5": recall_at_k,
            "unauthorized_doc_ids": unauthorized_docs,
        }

        report_rows.append(row)
        split_rows[row["split"]].append(row)

    # --------------------------------------------------
    # Overall metrics
    # --------------------------------------------------

    overall_metrics = calculate_metrics(report_rows)

    report = {
        "dataset": GOLD.name,
        "top_k": TOP_K,
        "queries_evaluated": len(cases),

        **overall_metrics,

        "unauthorized_results": leakage_count,
        "security_target_met": leakage_count == 0,

        "split_metrics": {
            split: calculate_metrics(rows)
            for split, rows in split_rows.items()
        },

        "per_query": report_rows,
    }

    # --------------------------------------------------
    # Save report
    # --------------------------------------------------

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    OUTPUT.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    # Print summary
    summary = {
        key: value
        for key, value in report.items()
        if key not in ("per_query", "split_metrics")
    }

    print("\n========== RETRIEVAL EVALUATION ==========")
    print(json.dumps(summary, indent=2))

    print("\n========== SPLIT METRICS ==========")
    print(json.dumps(report["split_metrics"], indent=2))

    print(f"\nFull report: {OUTPUT}")

    return report


if __name__ == "__main__":
    evaluate()
