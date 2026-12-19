import json
from pathlib import Path
from app.chunking import chunk_text
from app.config import settings
from app.db import get_connection, init_schema
from app.embeddings import EmbeddingService

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data' / 'documents' / 'manifest.json'


def load_manifest(path: Path = MANIFEST) -> list[dict]:
    records = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(records, list):
        raise ValueError('manifest.json must contain a JSON array')
    return records


def ingest(embedding_service: EmbeddingService | None = None) -> dict:
    service = embedding_service or EmbeddingService()
    manifest = load_manifest()
    if len(manifest) != 15:
        raise ValueError(f'Expected 15 manifest records, found {len(manifest)}')

    prepared: list[dict] = []
    seen_ids: set[str] = set()
    for item in manifest:
        doc_id = item['doc_id']
        if doc_id in seen_ids:
            raise ValueError(f'Duplicate document id: {doc_id}')
        seen_ids.add(doc_id)
        source = (ROOT / item['path']).resolve()
        if ROOT not in source.parents or not source.is_file():
            raise FileNotFoundError(f"Missing or invalid document path: {item['path']}")
        raw_text = source.read_text(encoding='utf-8')
        chunks = chunk_text(raw_text, settings.chunk_size, settings.chunk_overlap)
        if not chunks:
            raise ValueError(f'No text found in {item["path"]}')
        for chunk in chunks:
            prepared.append({
                'project_id': item['project_id'], 'document_id': doc_id,
                'category': item['category'], 'title': item['title'],
                'source_path': item['path'], 'chunk_index': chunk.chunk_index,
                'content': chunk.text, 'start_char': chunk.start_char,
                'end_char': chunk.end_char, 'start_line': chunk.start_line,
                'end_line': chunk.end_line,
            })

    vectors = service.embed([row['content'] for row in prepared], operation='ingest')
    if len(vectors) != len(prepared):
        raise RuntimeError('Embedding count does not match chunk count')

    init_schema()
    with get_connection() as conn:
        # Re-ingestion is idempotent: replace the existing rows for these documents.
        conn.execute('DELETE FROM document_chunks WHERE document_id = ANY(%s)',
                     ([item['doc_id'] for item in manifest],))
        for row, vector in zip(prepared, vectors):
            conn.execute('''
                INSERT INTO document_chunks (
                    project_id, document_id, category, title, source_path,
                    chunk_index, content, start_char, end_char, start_line,
                    end_line, embedding
                ) VALUES (
                    %(project_id)s, %(document_id)s, %(category)s, %(title)s,
                    %(source_path)s, %(chunk_index)s, %(content)s, %(start_char)s,
                    %(end_char)s, %(start_line)s, %(end_line)s, %(embedding)s
                )
            ''', {**row, 'embedding': str(vector)})
    return {'documents_indexed': len(manifest), 'chunks_indexed': len(prepared),
            'projects': sorted({item['project_id'] for item in manifest})}


if __name__ == '__main__':
    print(json.dumps(ingest(), indent=2))
