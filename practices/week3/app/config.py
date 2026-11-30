import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv('DATABASE_URL', 'postgresql://training:training@127.0.0.1:5432/aibootcamp')
    embedding_provider: str = 'openai'
    embedding_model: str = os.getenv('EMBEDDING_MODEL', 'text-embedding-3-small')
    embedding_dimensions: int = int(os.getenv('EMBEDDING_DIMENSIONS', '1536'))
    chunk_size: int = int(os.getenv('CHUNK_SIZE', '650'))
    chunk_overlap: int = int(os.getenv('CHUNK_OVERLAP', '100'))
    top_k: int = int(os.getenv('TOP_K', '5'))
    embedding_price_per_1m_tokens: float = float(os.getenv('EMBEDDING_PRICE_PER_1M_TOKENS', '0.02'))
    usage_log_path: Path = Path(os.getenv('USAGE_LOG_PATH', 'evidence/embedding_usage.jsonl'))


settings = Settings()
