from functools import lru_cache
from openai import OpenAI
from app.config import settings
from app.usage import UsageTracker


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    # OPENAI_API_KEY is read from the environment/.env by the official SDK.
    return OpenAI()


class EmbeddingService:
    """Create OpenAI embeddings and record actual token usage for cost reporting."""

    def __init__(self, usage_tracker: UsageTracker | None = None):
        self.usage_tracker = usage_tracker or UsageTracker()

    def embed(self, texts: list[str], operation: str = 'unspecified') -> list[list[float]]:
        if not texts:
            return []
        response = _client().embeddings.create(
            model=settings.embedding_model,
            input=texts,
            dimensions=settings.embedding_dimensions,
            encoding_format='float',
        )
        items = sorted(response.data, key=lambda item: item.index)
        vectors = [item.embedding for item in items]
        if len(vectors) != len(texts):
            raise RuntimeError(f'OpenAI returned {len(vectors)} embeddings for {len(texts)} inputs')
        if any(len(vector) != settings.embedding_dimensions for vector in vectors):
            raise ValueError(
                f'Expected {settings.embedding_dimensions}-dimension embeddings; '
                'check EMBEDDING_MODEL and EMBEDDING_DIMENSIONS'
            )
        usage = getattr(response, 'usage', None)
        prompt_tokens = getattr(usage, 'prompt_tokens', None)
        if prompt_tokens is not None:
            self.usage_tracker.record_embedding(
                operation=operation,
                model=settings.embedding_model,
                input_count=len(texts),
                prompt_tokens=int(prompt_tokens),
                request_id=getattr(response, '_request_id', None),
            )
        return vectors
