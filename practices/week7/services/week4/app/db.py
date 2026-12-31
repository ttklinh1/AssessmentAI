from contextlib import contextmanager
from app.config import settings


@contextmanager
def get_connection():
    import psycopg
    from psycopg.rows import dict_row
    with psycopg.connect(settings.database_url, row_factory=dict_row) as conn:
        yield conn


def init_schema() -> None:
    dimensions = settings.embedding_dimensions
    if dimensions <= 0:
        raise ValueError('EMBEDDING_DIMENSIONS must be a positive integer')
    with get_connection() as conn:
        conn.execute('CREATE EXTENSION IF NOT EXISTS vector')
        conn.execute(f'''
            CREATE TABLE IF NOT EXISTS document_chunks (
                id BIGSERIAL PRIMARY KEY,
                project_id TEXT NOT NULL,
                document_id TEXT NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                source_path TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                start_char INTEGER NOT NULL,
                end_char INTEGER NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                embedding vector({dimensions}) NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                UNIQUE (document_id, chunk_index)
            )
        ''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_document_chunks_project ON document_chunks(project_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops)')
