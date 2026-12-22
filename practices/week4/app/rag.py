"""Project-scoped retrieval + grounded generation orchestration."""
from app.embeddings import EmbeddingService
from app.search import search_chunks
from app.generation import GenerationService

def answer_question(question: str, allowed_projects: list[str], top_k: int = 5,
                    requested_project: str | None = None,
                    embedding_service=None, generation_service=None) -> dict:
    allowed = list(dict.fromkeys(p.strip().upper() for p in allowed_projects if p.strip()))
    if not allowed:
        raise PermissionError("No authorized projects")
    if requested_project:
        requested = requested_project.strip().upper()
        if requested not in allowed:
            raise PermissionError("Requested project is not authorized")
        search_scope = [requested]
    else:
        search_scope = allowed

    vector = (embedding_service or EmbeddingService()).embed(
        [question], operation="search"
    )[0]
    passages = search_chunks(vector, search_scope, top_k)
    # Defense in depth: never pass a cross-project row to the model.
    if any(row["project_id"] not in search_scope for row in passages):
        raise RuntimeError("Authorization boundary violation")
    generated = (generation_service or GenerationService()).generate(question, passages)
    generated.update({
        "question": question,
        "authorized_projects": allowed,
        "retrieved_count": len(passages),
        "retrieved_evidence": [
            {
                "project_id": row["project_id"], "document_id": row["document_id"],
                "title": row.get("title"), "source_path": row.get("source_path"),
                "start_line": row.get("start_line"), "end_line": row.get("end_line"),
                "passage": row["content"],
            } for row in passages
            if(row["similarity"] is not None and row["similarity"] > 0.5)
        ],
    })
    return generated
