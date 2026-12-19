import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.embeddings import EmbeddingService
from app.search import search_chunks

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / 'data' / 'evaluation' / 'retrieval_gold.json'


def evaluate() -> dict:
    cases = json.loads(GOLD.read_text(encoding='utf-8'))
    embedder = EmbeddingService()
    report_rows = []
    relevant_total = 0
    retrieved_relevant = 0
    leakage_count = 0
    for case in cases:
        vector = embedder.embed([case['question']], operation='evaluation')[0]
        results = search_chunks(vector, [case['project_id']], top_k=5)
        expected = set(case['relevant_doc_ids'])
        found = {row['document_id'] for row in results}
        hit = len(expected & found)
        relevant_total += len(expected)
        retrieved_relevant += hit
        leakage = [row['document_id'] for row in results if row['project_id'] != case['project_id']]
        leakage_count += len(leakage)
        report_rows.append({
            'query_id': case['query_id'], 'project_id': case['project_id'],
            'question': case['question'], 'expected_doc_ids': sorted(expected),
            'retrieved_doc_ids': [row['document_id'] for row in results],
            'relevant_hits': hit, 'recall_at_5': hit / len(expected) if expected else 0.0,
            'unauthorized_doc_ids': leakage,
        })
    recall = retrieved_relevant / relevant_total if relevant_total else 0.0
    report = {'queries_evaluated': len(cases), 'relevant_doc_count': relevant_total,
              'relevant_hits': retrieved_relevant, 'recall_at_5': recall,
              'recall_target_met': recall >= 0.80, 'unauthorized_results': leakage_count,
              'security_target_met': leakage_count == 0, 'per_query': report_rows}
    output = ROOT / 'evidence' / 'retrieval_report.json'
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'per_query'}, indent=2))
    print(f'Full report: {output}')
    return report


if __name__ == '__main__':
    evaluate()
