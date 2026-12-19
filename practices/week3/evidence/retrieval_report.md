# Retrieval implementation and evaluation report

## 1. Dataset audit

The Week 3 retrieval evaluation uses two datasets to assess retrieval performance, project-level authorization and generalization.

### Dataset 1: Original retrieval dataset

- Manifest entries: 15.
- Source documents present: 15/15.
- Gold evaluation queries: 20.
- Projects: ALPHA, BETA, GAMMA.
- The supplied documents are short (approximately 69–71 whitespace-separated words each), so the configured 650-token chunk size creates one chunk per source file.
- Source offsets and line ranges are stored for traceability.

### Dataset 2: Generalization evaluation dataset

- Dataset name: `week3_rag_generalization.json`.
- Source documents: 15.
- Evaluation queries: 30.
- Projects: PROJECT_A, PROJECT_B, PROJECT_C, PROJECT_D.
- Answerable queries: 28.
- Unanswerable queries: 2.
- The dataset includes direct questions, paraphrased questions, scenario-based questions, boundary-condition questions and questions requesting information not available in the source documents.
- Two unanswerable queries are included to evaluate whether the RAG pipeline can handle missing information without assuming that every question has a supporting answer.

### Dataset summary

| Metric | Original dataset | Generalization dataset |
|---|---:|---:|
| Documents | 15 | 15 |
| Queries | 20 | 30 |
| Projects | 3 | 4 |
| Answerable queries | 20 | 28 |
| Unanswerable queries | 0 | 2 |

Total: 30 source documents and 50 evaluation queries across two datasets.

## 2. Implementation

- PostgreSQL with the `pgvector` extension stores each chunk's text and embedding.
- Every row includes `project_id`, `document_id`, category, title, source path, chunk index, character offsets and line range.
- Embeddings use the OpenAI Embeddings API with `text-embedding-3-small` (1536 dimensions) by default.
- No local embedding model or model download is used.
- `OPENAI_API_KEY` must be configured in `.env`, and the API account must have available quota/billing.
- Search uses cosine distance and returns at most five chunks with metadata.

The same retrieval implementation is evaluated against both datasets to compare its performance across different project collections and query patterns.

## 3. Authorization invariant

The project ACL is part of the SQL query:

```sql
WHERE project_id = ANY(%s)
ORDER BY embedding <=> %s::vector
LIMIT %s
```

The database applies the project authorization predicate as part of the retrieval query before returning ranked and limited results.

The API obtains the allowed project list from `X-Allowed-Project`; this header is a training fixture only and must be populated by a trusted authentication/authorization layer in production.

The evaluation verifies that no documents outside the authorized projects are returned.

## 4. Evaluation results

Both datasets were evaluated using Top-K retrieval with K = 5.

### 4.1 Overall evaluation comparison

| Metric | Original dataset | Generalization dataset |
|---|---:|---:|
| Queries evaluated | 20 | 30 |
| Answerable queries | 20 | 28 |
| Unanswerable queries | 0 | 2 |
| Relevant documents expected | 20 | 28 |
| Relevant documents retrieved | 20 | 28 |
| Recall@5 | 100% | 100% |
| Recall target | ≥85% | ≥85% |
| Unauthorized results | 0 | 0 |
| Overall status | PASS | PASS |

### 4.2 Original dataset: Retrieval performance

The original dataset evaluates whether the system can retrieve expected relevant documents across ALPHA, BETA and GAMMA.

Recall@5 measures the proportion of expected relevant documents successfully retrieved within the top five results.

Formula:

```text
Recall@5 = Relevant documents retrieved in Top-5
           / Total expected relevant documents
```

Actual result:

```text
Recall@5 = 20 / 20 = 1.0 (100%)
```

All 20 evaluation queries successfully retrieved their expected relevant documents within the top five results.

### 4.3 Generalization dataset: Retrieval performance

The second dataset evaluates retrieval performance using 30 queries across PROJECT_A, PROJECT_B, PROJECT_C and PROJECT_D.

The dataset contains:
- 28 answerable queries with expected relevant documents.
- 2 unanswerable queries without expected relevant documents.

Actual result:

```text
Recall@5 = 28 / 28 = 1.0 (100%)
```

All 28 answerable queries successfully retrieved their expected relevant documents within the top five results.

The two unanswerable queries are excluded from Recall@5 because they have no expected relevant document IDs.

### 4.4 Unanswerable-query evaluation

The generalization dataset includes two queries that request information not available in the source documents.

| Query ID | Question | Expected documents | Retrieval result |
|---|---|---|---|
| V2-Q029 | What is the name of the employee who last approved a production release? | None | 4 chunks retrieved |
| V2-Q030 | Which supplier delivered the largest order last month? | None | 3 chunks retrieved |

Both queries are correctly labelled as unanswerable in the evaluation dataset.

Although the retrieval system returns related document chunks, these chunks do not establish the requested facts.

This distinction is important:

- Retrieval finds potentially relevant context.
- Answerability determines whether that context contains sufficient evidence to answer the question.
- The LLM should avoid inventing information when the required evidence is unavailable.

The current retrieval report confirms the expected-document labels and retrieval results. It does not independently prove that the answer-generation layer correctly abstains from answering.

### 4.5 Project-level authorization evaluation

Both datasets evaluate project-level access restrictions.

| Metric | Original dataset | Generalization dataset |
|---|---:|---:|
| Queries evaluated | 20 | 30 |
| Unauthorized documents retrieved | 0 | 0 |
| Security target | 0 | 0 |
| Result | PASS | PASS |

The evaluation confirms that no unauthorized document IDs were returned across either dataset.

This validates the project-level filtering behavior under the evaluated test cases.

## 5. Evaluation methodology

Each evaluation query compares expected document IDs against retrieved document IDs.

The number of correctly retrieved documents is calculated using set intersection:

```python
hit = len(expected & found)
```

Where:
- `expected`: Expected relevant document IDs from the gold dataset.
- `found`: Document IDs returned by the retrieval system.
- `hit`: Number of expected documents successfully retrieved.

For answerable queries, Recall@5 is calculated using:

```python
recall = hit / len(expected)
```

For unanswerable queries, `expected` is empty, so Recall@5 is not applicable (`None`). These queries must be evaluated separately through answerability and abstention tests.

## 6. Unit test results

The retrieval implementation is also covered by a suite of **26 unit tests**. These tests provide automated regression checks for the retrieval code independently of the dataset-level evaluation described above.

| Metric | Result |
|---|---:|
| Unit tests | 26 |
| Passed | 26|
| Failed | 0|
| Skipped | 0 |

The results cover four areas:
- API tests: 13 passed — health check, request validation, project headers, error handling, and authorization boundary.
- Retrieval pipeline: 4 passed — chunking, overlap, configuration validation, and dataset manifest.
- Authorization: 2 passed — ACL filtering in SQL and empty authorization behavior.
- Usage and cost control: 7 passed — embedding cost calculation, token validation, usage logging, aggregation, and budget enforcement.

Run the unit tests with:

```bash
pytest
```

The unit-test count should be reported separately from the retrieval evaluation metrics. The 26 unit tests do not change the dataset-level results reported above (Recall@5 and unauthorized-result counts).

## 7. Trade-offs

### Chunk size

Smaller chunks improve localization and reduce irrelevant context but can split facts from their qualifiers. Larger chunks preserve context but may dilute similarity.

The original dataset documents are short enough that one chunk per file is appropriate despite the 650-token upper target.

The generalization dataset should also be evaluated against its actual chunk distribution rather than assuming that all documents have the same length.

### Overlap

Overlap helps preserve context across boundaries for long documents. However, it adds duplicate text and storage.

With the short original documents, overlap is not exercised because no document reaches the chunk limit.

### Top-K

A larger K improves the chance of including a relevant chunk but increases downstream context, latency and noise.

The required default is 5; the API allows a bounded override.

### Similarity

Cosine similarity ranks semantic closeness, not truth or authorization.

A similarity score is a ranking signal, not a calibrated probability. ACL filtering must remain independent of similarity.

### Generalization

A high Recall@5 score on the original dataset alone does not guarantee that the retrieval system generalizes to different queries or document collections.

The second dataset introduces new projects, different information categories, scenario-based questions and unanswerable queries to provide additional evaluation coverage.

However, the current results should be treated as a baseline rather than definitive proof of generalization because the dataset is still relatively small.

## 8. Limitations and future improvements

- Both datasets contain a relatively small number of source documents and evaluation queries.
- The 100% Recall@5 result applies only to the supplied evaluation datasets and does not guarantee equivalent performance on unseen data.
- The generalization dataset contains only two unanswerable queries, which is insufficient to establish reliable abstention performance.
- Unanswerable-query handling should be evaluated at the answer-generation level, not only through retrieval metrics.
- Additional unseen documents, paraphrased queries and more challenging negative questions should be introduced.
- Gold relevance sets should be mentor-reviewed, especially when multiple documents contain overlapping or repeated facts.
- Future evaluation should measure answer correctness, hallucination rate and answerability detection separately from retrieval recall.

## 9. Reproducing the evaluation

For the original dataset, run:

```bash
python scripts/evaluate_retrieval.py
```

After starting PostgreSQL and ingesting the documents, the evaluation generates:

```text
evidence/retrieval_report.json
```

The report contains:
- Overall Recall@5.
- Per-query retrieved document IDs.
- Relevant hit counts.
- Unauthorized-result counts.
- Evaluation status.

The generalization evaluation uses:

```text
week3_rag_generalization.json
```

Its results are recorded in the corresponding generalization evaluation report.

Both JSON reports should be retained as evidence for the Week 3 retrieval and generalization evaluation.

## 10. Final conclusion

The Week 3 RAG retrieval implementation successfully passed the defined retrieval and project-level authorization targets on both evaluation datasets.

**Retrieval performance:**
- Original dataset: 100% Recall@5 across 20 queries.
- Generalization dataset: 100% Recall@5 across 28 answerable queries.
- Both results exceed the minimum Recall@5 target of 85%.

**Security:**
- Original dataset: 0 unauthorized results.
- Generalization dataset: 0 unauthorized results.
- Project-level authorization filtering is enforced directly in the SQL retrieval query.

**Generalization coverage:**
- Evaluated 15 additional source documents.
- Added 30 queries across four projects.
- Included 28 answerable and 2 unanswerable queries.
- Expanded testing with scenario-based questions and missing-information cases.

**Overall retrieval and security status: PASS**

The two evaluation datasets provide evidence that the current retrieval implementation can retrieve expected documents across different project collections while respecting project-level access restrictions.

The next step is to strengthen answer-generation evaluation, particularly unanswerable-query handling, hallucination prevention and performance on unseen datasets.
