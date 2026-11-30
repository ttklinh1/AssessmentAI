# Retrieval implementation and evaluation report

## Dataset audit

- Manifest entries: 15.
- Source documents present: 15/15.
- Gold evaluation queries: 20.
- Projects: ALPHA, BETA, GAMMA.
- The supplied documents are short (approximately 69–71 whitespace-separated words each), so the configured 650-token chunk size creates one chunk per source file. The source offsets and line range are stored for traceability.

## Implementation

- PostgreSQL with the `pgvector` extension stores each chunk's text and embedding.
- Every row includes `project_id`, `document_id`, category, title, source path, chunk index, character offsets and line range.
- Embeddings use the OpenAI Embeddings API with `text-embedding-3-small` (1536 dimensions) by default. No local embedding model or model download is used. `OPENAI_API_KEY` must be configured in `.env`, and the API account must have available quota/billing.
- Search uses cosine distance and returns at most five chunks with metadata.

## Authorization invariant

The project ACL is part of the SQL query:

```sql
WHERE project_id = ANY(%s)
ORDER BY embedding <=> %s::vector
LIMIT %s
```

The database filters unauthorized projects before ranking and limiting. The API obtains the allowed project list from `X-Allowed-Project`; this header is a training fixture only and must be populated by a trusted authentication/authorization layer in production.

## Evaluation status

The supplied gold file has 20 queries. Run `python scripts/evaluate_retrieval.py` after starting PostgreSQL and ingesting documents to generate `evidence/retrieval_report.json` with Recall@5, per-query retrieved document IDs and unauthorized-result counts.

**The Recall@5 result is intentionally not pre-filled:** it requires running the actual embedding model and database. The evaluation fixture's README also warns that repeated facts can have multiple supporting documents, so the gold relevance set should be mentor-reviewed before treating the score as a definitive relevance judgment.

## Trade-offs

- **Chunk size:** smaller chunks improve localization and reduce irrelevant context but can split facts from their qualifiers; larger chunks preserve context but may dilute similarity. The provided files are short enough that one chunk per file is appropriate despite the 650-token upper target.
- **Overlap:** helps preserve context across boundaries for long documents. It adds duplicate text and storage. With these short files, overlap is not exercised because no document reaches the chunk limit.
- **Top-k:** a larger k improves the chance of including a relevant chunk but increases downstream context, latency and noise. The required default is 5; the API allows a bounded override.
- **Similarity:** cosine similarity ranks semantic closeness, not truth or authorization. A score is a ranking signal, not a calibrated probability. ACL filtering must remain independent of similarity.
