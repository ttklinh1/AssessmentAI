
import json
from pathlib import Path

from app.chunking import chunk_text
from app.config import settings
from app.db import get_connection, init_schema
from app.embeddings import EmbeddingService


ROOT = Path(__file__).resolve().parents[1]

TEST_DATA = (
    ROOT
    / "data"
    / "evaluation"
    / "week3_rag_generalization.json"
)


def load_test_documents(path: Path = TEST_DATA) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(f"Test dataset not found: {path}")

    dataset = json.loads(path.read_text(encoding="utf-8"))

    if not isinstance(dataset, dict):
        raise ValueError("Test dataset must be a JSON object")

    if dataset.get("dataset_name") != "week3_rag_generalization":
        raise ValueError("Unexpected dataset_name")

    documents = dataset.get("documents")

    if not isinstance(documents, list):
        raise ValueError("'documents' must be a JSON array")

    if len(documents) != 15:
        raise ValueError(
            f"Expected 15 documents, found {len(documents)}"
        )

    return documents

def validate_documents(documents: list[dict]) -> None:
    required_fields = {
        "doc_id",
        "project_id",
        "category",
        "title",
        "uat",
        "release",
        "risk",
        "owner",
        "content",
    }

    seen_ids: set[str] = set()

    for item in documents:
        if not isinstance(item, dict):
            raise ValueError("Each document must be a JSON object")

        missing = required_fields - item.keys()

        if missing:
            raise ValueError(
                f"Missing fields: {sorted(missing)}"
            )

        document_id = item["doc_id"]

        if not isinstance(document_id, str) or not document_id.strip():
            raise ValueError("Invalid document_id")

        if document_id in seen_ids:
            raise ValueError(
                f"Duplicate document id: {document_id}"
            )

        seen_ids.add(document_id)

        for field in ("project_id", "title", "content"):
            if not isinstance(item[field], str) or not item[field].strip():
                raise ValueError(
                    f"{document_id}: {field} must be non-empty"
                )


def ingest(
    embedding_service: EmbeddingService | None = None
) -> dict:
    service = embedding_service or EmbeddingService()

    documents = load_test_documents()
    validate_documents(documents)

    prepared: list[dict] = []

    for item in documents:
        document_id = item["doc_id"]

        chunks = chunk_text(
            item["content"],
            settings.chunk_size,
            settings.chunk_overlap,
        )

        if not chunks:
            raise ValueError(
                f"No text found for {document_id}"
            )

        for chunk in chunks:
            prepared.append({
                "project_id": item["project_id"].strip().upper(),
                "doc_id": document_id,
                "category": item.get("category", "general"),
                "title": item["title"],
                "source_path": (
                    f"{TEST_DATA.name}#{document_id}"
                ),
                "chunk_index": chunk.chunk_index,
                "content": chunk.text,
                "start_char": chunk.start_char,
                "end_char": chunk.end_char,
                "start_line": chunk.start_line,
                "end_line": chunk.end_line,
            })

    vectors = service.embed(
        [row["content"] for row in prepared],
        operation="ingest",
    )

    if len(vectors) != len(prepared):
        raise RuntimeError(
            "Embedding count does not match chunk count"
        )

    init_schema()

    with get_connection() as conn:

        # # Replace only the test documents.
        # # Existing training documents are preserved.
        # conn.execute(
        #     """
        #     DELETE FROM document_chunks
        #     WHERE document_id = ANY(%s)
        #     """,
        #     (document_ids,),
        # )

        for row, vector in zip(prepared, vectors):
            conn.execute(
                """
                INSERT INTO document_chunks (
                    project_id,
                    document_id,
                    category,
                    title,
                    source_path,
                    chunk_index,
                    content,
                    start_char,
                    end_char,
                    start_line,
                    end_line,
                    embedding
                )
                VALUES (
                    %(project_id)s,
                    %(doc_id)s,
                    %(category)s,
                    %(title)s,
                    %(source_path)s,
                    %(chunk_index)s,
                    %(content)s,
                    %(start_char)s,
                    %(end_char)s,
                    %(start_line)s,
                    %(end_line)s,
                    %(embedding)s
                )
                """,
                {
                    **row,
                    "embedding": str(vector),
                },
            )

    return {
        "dataset": "week3_rag_generalization",
        "documents_indexed": len(documents),
        "chunks_indexed": len(prepared),
        "projects": sorted({
            item["project_id"].strip().upper()
            for item in documents
        }),
    }


if __name__ == "__main__":
    print(json.dumps(ingest(), indent=2))
