import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parents[1]
RAG_API_URL = os.getenv('RAG_API_URL', 'http://127.0.0.1:8001')
RAG_TIMEOUT_SECONDS = float(os.getenv('RAG_TIMEOUT_SECONDS', '20'))
# Week 7 approval/report data is stored in PostgreSQL. No SQLite fallback.
WEEK7_DATABASE_URL = os.getenv('WEEK7_DATABASE_URL') or os.getenv('DATABASE_URL')
WEEK7_AUDIT_PATH = Path(os.getenv('WEEK7_AUDIT_PATH', 'evidence/approval_audit.jsonl'))
WEEK7_TRACE_PATH = Path(os.getenv('WEEK7_TRACE_PATH', 'evidence/week7_workflow_traces.jsonl'))
WEEK7_REPORT_DIR = Path(os.getenv('WEEK7_REPORT_DIR', 'evidence/reports'))
