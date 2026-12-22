"""HTTP adapter for the Week 4 project-scoped RAG API."""
import requests
from app.week6_config import RAG_API_URL, RAG_TIMEOUT_SECONDS

class RAGClient:
    def __init__(self, base_url=RAG_API_URL, timeout=RAG_TIMEOUT_SECONDS, session=None):
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
        self.session = session or requests

    def ask(self, project_key: str, question: str, top_k: int = 5) -> dict:
        response = self.session.post(
            f'{self.base_url}/rag/answer',
            headers={'X-Allowed-Project': project_key.upper()},
            json={'question': question, 'top_k': top_k, 'requested_project': project_key.upper()},
            timeout=self.timeout,
        )
        if response.status_code == 403:
            raise PermissionError(f'RAG authorization denied for {project_key}')
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or payload.get('status') not in {'answered', 'conflict', 'insufficient_evidence'}:
            raise ValueError('RAG returned an invalid response contract')
        citations = payload.get('citations', [])
        if not isinstance(citations, list):
            raise ValueError('RAG citations must be a list')
        for citation in citations:
            if citation.get('project_id') != project_key.upper():
                raise PermissionError('RAG returned evidence outside the authorized project')
        return payload
