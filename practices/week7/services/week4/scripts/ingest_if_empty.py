"""Initialize the Week 4 RAG schema and ingest fixtures only when empty."""
import json
from app.db import get_connection, init_schema
from app.ingest import ingest


def main():
    init_schema()
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS count FROM document_chunks").fetchone()
        count = int(row["count"])
    if count:
        print(json.dumps({"status": "already_indexed", "chunks_indexed": count}))
        return
    print(json.dumps({"status": "ingested", **ingest()}, indent=2))


if __name__ == "__main__":
    main()
