import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[1]
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
JIRA_API_URL = os.getenv("JIRA_API_URL", "http://127.0.0.1:8000")
DEFAULT_ALLOWED_PROJECT = os.getenv("X_ALLOWED_PROJECT")
TRACE_LOG_PATH = Path(os.getenv("AGENT_TRACE_LOG_PATH", "evidence/agent_traces.jsonl"))
USAGE_LOG_PATH = Path(os.getenv("GENERATION_USAGE_LOG_PATH", "evidence/generation_usage.jsonl"))
MAX_BUDGET_USD = float(os.getenv("GENERATION_MAX_BUDGET_USD", "1.00"))
INPUT_PRICE_PER_1M = float(os.getenv("GPT4O_MINI_INPUT_PER_1M", "0.15"))
CACHED_INPUT_PRICE_PER_1M = float(os.getenv("GPT4O_MINI_CACHED_INPUT_PER_1M", "0.075"))
OUTPUT_PRICE_PER_1M = float(os.getenv("GPT4O_MINI_OUTPUT_PER_1M", "0.60"))
REQUEST_TIMEOUT_SECONDS = float(os.getenv("JIRA_REQUEST_TIMEOUT_SECONDS", "10"))
