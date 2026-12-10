from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from app.embeddings import EmbeddingService
from app.search import search_chunks
from app.rag import answer_question

app = FastAPI(title='Project-scoped RAG API', version='2.0.0')

class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)

class RAGRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=20)
    requested_project: str | None = Field(default=None, min_length=2, max_length=64)

def _allowed_projects(header: str | None) -> list[str]:
    # Training fixture only. Production must derive this from verified identity/ACL.
    if not header:
        raise HTTPException(status_code=403, detail='Missing project authorization')
    allowed = [value.strip().upper() for value in header.split(',') if value.strip()]
    if not allowed:
        raise HTTPException(status_code=403, detail='No authorized projects')
    return allowed

@app.get('/health')
def health():
    return {'status': 'ok'}

@app.post('/search')
def search(request: SearchRequest, x_allowed_project: str | None = Header(default=None)):
    allowed_projects = _allowed_projects(x_allowed_project)
    try:
        query_vector = EmbeddingService().embed([request.query], operation='search')[0]
        results = search_chunks(query_vector, allowed_projects, request.top_k)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f'Search unavailable: {exc}') from exc
    if any(row['project_id'] not in allowed_projects for row in results):
        raise HTTPException(status_code=500, detail='Authorization boundary violation')
    return {'query': request.query, 'top_k': request.top_k,
            'authorized_projects': allowed_projects, 'count': len(results), 'results': results}

@app.post('/rag/answer')
def rag_answer(request: RAGRequest, x_allowed_project: str | None = Header(default=None)):
    allowed_projects = _allowed_projects(x_allowed_project)
    if request.requested_project and request.requested_project.strip().upper() not in allowed_projects:
        raise HTTPException(status_code=403, detail='Requested project is not authorized')
    try:
        return answer_question(
            request.question, allowed_projects, request.top_k,
            requested_project=request.requested_project,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f'RAG answer unavailable: {exc}') from exc
