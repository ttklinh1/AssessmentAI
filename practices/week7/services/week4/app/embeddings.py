from functools import lru_cache

from openai import OpenAI

from app.config import settings
from app.usage import UsageTracker
from app.cost_control import CostController


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    # The official SDK reads OPENAI_API_KEY from the environment/.env.
    return OpenAI(timeout=settings.openai_timeout_seconds)


class EmbeddingService:
    """Create OpenAI embeddings, enforce budget, and record actual token usage.

    Public interface is intentionally unchanged:
        EmbeddingService().embed(list[str], operation='ingest') -> list[list[float]]
    """

    def __init__(self, usage_tracker: UsageTracker | None = None):
        self.usage_tracker = usage_tracker or UsageTracker()
        self.cost_controller = CostController(self.usage_tracker)

    def embed(self, texts: list[str], operation: str = 'unspecified') -> list[list[float]]:
        if not texts:
            return []
        if not isinstance(texts, list) or any(
            not isinstance(text, str) or not text.strip() for text in texts
        ):
            raise ValueError('texts must be a list of non-empty strings')

        # Preflight check occurs before the paid API call.
        self.cost_controller.check_request(texts)

        response = _client().embeddings.create(
            model=settings.embedding_model,
            input=texts,
            dimensions=settings.embedding_dimensions,
            encoding_format='float',
        )
        print(f'OpenAI embedding response: {response}')
        items = sorted(response.data, key=lambda item: item.index)
        vectors = [item.embedding for item in items]
        if len(vectors) != len(texts):
            raise RuntimeError(
                f'OpenAI returned {len(vectors)} embeddings for {len(texts)} inputs'
            )
        if any(len(vector) != settings.embedding_dimensions for vector in vectors):
            raise ValueError(
                f'Expected {settings.embedding_dimensions}-dimension embeddings; '
                'check EMBEDDING_MODEL and EMBEDDING_DIMENSIONS'
            )

        usage = getattr(response, 'usage', None)
        print(f'OpenAI usage for {operation}: {usage}')
        prompt_tokens = getattr(usage, 'prompt_tokens', None)
        total_tokens = getattr(usage, 'total_tokens', None)

        if prompt_tokens is None:
            # Fail closed: do not return an unmetered paid result.
            raise RuntimeError('OpenAI response did not include usage.prompt_tokens')

        self.usage_tracker.record_embedding(
            operation=operation,
            model=settings.embedding_model,
            input_count=len(texts),
            prompt_tokens=int(prompt_tokens),
            total_tokens=int(total_tokens),
            request_id=getattr(response, '_request_id', None),
        )
        return vectors
