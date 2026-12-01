from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from app.embeddings import EmbeddingService
from app.search import search_chunks

app = FastAPI(title='Project-scoped Semantic Search API', version='1.0.0')


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.post('/search')
def search(request: SearchRequest, x_allowed_project: str | None = Header(default=None)):
    # Training fixture only. In production this value must come from verified identity/ACL.
    if not x_allowed_project:
        raise HTTPException(status_code=403, detail='Missing project authorization')
    allowed_projects = [value.strip().upper() for value in x_allowed_project.split(',') if value.strip()]
    if not allowed_projects:
        raise HTTPException(status_code=403, detail='No authorized projects')
    try:
        query_vector = EmbeddingService().embed([request.query], operation='search')[0]
        results = search_chunks(query_vector, allowed_projects, request.top_k)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f'Search unavailable: {exc}') from exc
    # Defense-in-depth assertion: SQL is the security boundary; this catches regressions.
    if any(row['project_id'] not in allowed_projects for row in results):
        raise HTTPException(status_code=500, detail='Authorization boundary violation')
    return {'query': request.query, 'top_k': request.top_k,
            'authorized_projects': allowed_projects, 'count': len(results), 'results': results}
