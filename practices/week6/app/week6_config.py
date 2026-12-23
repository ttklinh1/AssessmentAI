import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parents[1]
RAG_API_URL = os.getenv('RAG_API_URL', 'http://127.0.0.1:8001')
RAG_TIMEOUT_SECONDS = float(os.getenv('RAG_TIMEOUT_SECONDS', '20'))
# Week 6 approval/report data is stored in PostgreSQL. No SQLite fallback.
WEEK6_DATABASE_URL = os.getenv('WEEK6_DATABASE_URL') or os.getenv('DATABASE_URL')
WEEK6_AUDIT_PATH = Path(os.getenv('WEEK6_AUDIT_PATH', 'evidence/approval_audit.jsonl'))
WEEK6_TRACE_PATH = Path(os.getenv('WEEK6_TRACE_PATH', 'evidence/week6_workflow_traces.jsonl'))
WEEK6_REPORT_DIR = Path(os.getenv('WEEK6_REPORT_DIR', 'evidence/reports'))
