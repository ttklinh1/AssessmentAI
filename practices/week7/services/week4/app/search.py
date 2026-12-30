from app.db import get_connection


def search_chunks(query_embedding: list[float], allowed_project_ids: list[str], top_k: int = 5) -> list[dict]:
    """Search only within authorized projects; ACL predicate executes before LIMIT."""
    if not allowed_project_ids:
        return []
    if not 1 <= top_k <= 20:
        raise ValueError('top_k must be between 1 and 20')
    vector_literal = '[' + ','.join(str(float(value)) for value in query_embedding) + ']'
    with get_connection() as conn:
        rows = conn.execute('''
            SELECT project_id, document_id, category, title, source_path,
                   chunk_index, content, start_char, end_char, start_line, end_line,
                   1 - (embedding <=> %s::vector) AS similarity
            FROM document_chunks
            WHERE project_id = ANY(%s)
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        ''', (vector_literal, allowed_project_ids, vector_literal, top_k)).fetchall()
    return [dict(row) for row in rows]
