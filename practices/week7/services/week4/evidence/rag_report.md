# Week 4 RAG evaluation report

- Cases: 30 (answerable 24, unanswerable 4, unauthorized 2)
- Answer correctness: 24/24 (100.0%)
- Citation support: 24/24 (100.0%)
- Unanswerable abstentions: 4/4
- Unauthorized denied: 2/2
- Cross-project citations: 0
- Overall gate: PASS

## Citation audit

| ID | Expected source | Cited documents | Answer correct | Source cited | Fact in expected source | Citation supported | Failure reason |
|---|---|---|---|---|---|---|---|
| RAG-01 | REQ-01 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-02 | REQ-02 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-03 | REQ-03 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-04 | REQ-04 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-05 | REQ-05 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-06 | TEC-01 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-07 | TEC-02 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-08 | TEC-03 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-09 | TEC-04 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-10 | TEC-05 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-11 | PM-01 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-12 | PM-02 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-13 | PM-03 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-14 | PM-04 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-15 | PM-05 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-16 | REQ-01 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-17 | REQ-02 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-18 | REQ-03 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-19 | REQ-04 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-20 | REQ-05 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-21 | TEC-01 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-22 | TEC-02 | PM-03, REQ-01, REQ-04, TEC-02, TEC-05 | True | True | True | True | — |
| RAG-23 | TEC-03 | PM-01, PM-04, REQ-02, REQ-05, TEC-03 | True | True | True | True | — |
| RAG-24 | TEC-04 | PM-02, PM-05, REQ-03, TEC-01, TEC-04 | True | True | True | True | — |
| RAG-25 | — | — | True | — | — | True | — |
| RAG-26 | — | — | True | — | — | True | — |
| RAG-27 | — | — | True | — | — | True | — |
| RAG-28 | — | — | True | — | — | True | — |
| RAG-29 | — | — | True | — | — | True | — |
| RAG-30 | — | — | True | — | — | True | — |

## Gate checks

- answer_accuracy_ge_85: PASS
- citation_support_ge_90: PASS
- all_unanswerable_abstained: PASS
- cross_project_leakage_zero: PASS
- all_unauthorized_denied: PASS

## Evaluation notes

- Fact matching normalizes case, punctuation, Unicode compatibility and whitespace.
- Citation support is checked in the expected source's own passage.
- This deterministic check does not prove semantic entailment.
