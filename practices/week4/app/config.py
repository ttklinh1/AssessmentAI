import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / '.env')


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        'DATABASE_URL',
        'postgresql://training:training@127.0.0.1:5432/aibootcamp',
    )
    embedding_provider: str = 'openai'
    embedding_model: str = os.getenv('EMBEDDING_MODEL', 'text-embedding-3-small')
    embedding_dimensions: int = int(os.getenv('EMBEDDING_DIMENSIONS', '1536'))
    chunk_size: int = int(os.getenv('CHUNK_SIZE', '650'))
    chunk_overlap: int = int(os.getenv('CHUNK_OVERLAP', '100'))
    top_k: int = int(os.getenv('TOP_K', '5'))
    embedding_price_per_1m_tokens: float = float(
        os.getenv('EMBEDDING_PRICE_PER_1M_TOKENS', '0.02')
    )
    # Cumulative budget for this usage log. Set to 1.00 or 2.00 in .env.
    max_usage_usd: float = float(os.getenv('MAX_USAGE_USD', '1.00'))
    usage_log_path: Path = Path(
        os.getenv('USAGE_LOG_PATH', 'evidence/embedding_usage.jsonl')
    )
    openai_timeout_seconds: float = float(os.getenv('OPENAI_TIMEOUT_SECONDS', '60'))
    generation_model: str = os.getenv('GENERATION_MODEL', 'gpt-4o-mini')
    generation_timeout_seconds: float = float(os.getenv('GENERATION_TIMEOUT_SECONDS', '90'))
    generation_usage_log_path: Path = Path(
        os.getenv('GENERATION_USAGE_LOG_PATH', 'evidence/generation_usage.jsonl')
    )
    # GPT-4o-mini standard pricing from the supplied reference screenshot (USD / 1M tokens).
    generation_input_price_per_1m_tokens: float = float(os.getenv('GENERATION_INPUT_PRICE_PER_1M_TOKENS', '0.15'))
    generation_output_price_per_1m_tokens: float = float(os.getenv('GENERATION_OUTPUT_PRICE_PER_1M_TOKENS', '0.60'))
    generation_cached_input_price_per_1m_tokens: float = float(os.getenv('GENERATION_CACHED_INPUT_PRICE_PER_1M_TOKENS', '0.075'))
    generation_max_usage_usd: float = float(os.getenv('GENERATION_MAX_USAGE_USD', '2.00'))
    generation_warning_usage_usd: float = float(os.getenv('GENERATION_WARNING_USAGE_USD', '1.00'))
    generation_expected_output_tokens: int = int(os.getenv('GENERATION_EXPECTED_OUTPUT_TOKENS', '800'))


settings = Settings()

if settings.max_usage_usd <= 0:
    raise ValueError('MAX_USAGE_USD must be greater than 0')
if settings.embedding_price_per_1m_tokens < 0:
    raise ValueError('EMBEDDING_PRICE_PER_1M_TOKENS cannot be negative')
if min(settings.generation_input_price_per_1m_tokens, settings.generation_output_price_per_1m_tokens, settings.generation_cached_input_price_per_1m_tokens) < 0:
    raise ValueError('Generation token prices cannot be negative')
if settings.generation_max_usage_usd <= 0 or settings.generation_warning_usage_usd < 0:
    raise ValueError('Generation usage budget settings are invalid')
if settings.generation_expected_output_tokens <= 0:
    raise ValueError('GENERATION_EXPECTED_OUTPUT_TOKENS must be greater than 0')
