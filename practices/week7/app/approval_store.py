"""Transactional PostgreSQL persistence for Week 6 reports and approval audit."""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.week6_config import WEEK7_DATABASE_URL, WEEK7_AUDIT_PATH
from app.security import redact

VALID_STATES = {'draft', 'awaiting_review', 'approved', 'rejected'}
TRANSITIONS = {
    'draft': {'awaiting_review'},
    'awaiting_review': {'approved', 'rejected'},
    'approved': set(),
    'rejected': set(),
}

SCHEMA_SQL = '''
CREATE TABLE IF NOT EXISTS week6_reports (
    report_id TEXT PRIMARY KEY,
    project_key TEXT NOT NULL,
    sprint_id INTEGER NOT NULL CHECK (sprint_id > 0),
    state TEXT NOT NULL CHECK (state IN ('draft','awaiting_review','approved','rejected')),
    reviewer_id TEXT,
    report_json JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_week6_reports_project_sprint
    ON week6_reports(project_key, sprint_id);
CREATE INDEX IF NOT EXISTS idx_week6_reports_state ON week6_reports(state);
CREATE TABLE IF NOT EXISTS week6_audit_log (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    report_id TEXT NOT NULL REFERENCES week6_reports(report_id),
    actor_id TEXT NOT NULL,
    action TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT,
    event_timestamp TIMESTAMPTZ NOT NULL,
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS idx_week6_audit_report_id
    ON week6_audit_log(report_id, audit_id);
'''


def now_utc():
    return datetime.now(timezone.utc)


class ApprovalStore:
    def __init__(self, database_url=None, audit_path=WEEK7_AUDIT_PATH, initialize=True):
        self.database_url = database_url or WEEK7_DATABASE_URL
        if not self.database_url:
            raise RuntimeError(
                'WEEK7_DATABASE_URL is required. Configure PostgreSQL in the .env file.'
            )
        self.audit_path = Path(audit_path) if audit_path else None
        if self.audit_path:
            self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        if initialize:
            self.initialize_schema()

    def _connect(self):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError("Install psycopg[binary] to use PostgreSQL persistence") from exc
        return psycopg.connect(self.database_url, row_factory=dict_row)

    def initialize_schema(self):
        with self._connect() as conn:
            for statement in SCHEMA_SQL.split(';'):
                if statement.strip():
                    conn.execute(statement)

    def _insert_audit(self, conn, report_id, actor_id, action, before, after, details=None):
        stamp = now_utc()
        details = redact(details or {})
        conn.execute(
            '''INSERT INTO week6_audit_log
               (report_id, actor_id, action, from_state, to_state, event_timestamp, details_json)
               VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)''',
            (report_id, actor_id, action, before, after, stamp,
             json.dumps(details, ensure_ascii=False)),
        )
        return {
            'report_id': report_id, 'actor_id': actor_id, 'action': action,
            'from_state': before, 'to_state': after,
            'timestamp': stamp.isoformat(), 'details': details,
        }

    def _export_audit(self, event):
        # PostgreSQL is the source of truth; JSONL is a supplementary evidence export.
        if not self.audit_path:
            return
        try:
            with self.audit_path.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(event, ensure_ascii=False) + '\n')
        except OSError:
            # The committed PostgreSQL audit row remains authoritative.
            pass

    def create_draft(self, project_key, sprint_id, report, reviewer_id=None, actor_id='workflow'):
        report_id = f'W6-{uuid.uuid4().hex[:12].upper()}'
        stamp = now_utc()
        with self._connect() as conn:
            conn.execute(
                '''INSERT INTO week6_reports
                   (report_id, project_key, sprint_id, state, reviewer_id, report_json, created_at, updated_at)
                   VALUES (%s, %s, %s, 'draft', %s, %s::jsonb, %s, %s)''',
                (report_id, project_key, sprint_id, reviewer_id,
                 json.dumps(report, ensure_ascii=False), stamp, stamp),
            )
            event = self._insert_audit(conn, report_id, actor_id, 'create_draft', None, 'draft')
        self._export_audit(event)
        return self.get_report(report_id)

    def transition(self, report_id, target_state, actor_id, details=None):
        if target_state not in VALID_STATES:
            raise ValueError('Unknown report state')
        event = None
        with self._connect() as conn:
            row = conn.execute(
                'SELECT * FROM week6_reports WHERE report_id=%s FOR UPDATE', (report_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f'Report not found: {report_id}')
            before = row['state']
            if target_state not in TRANSITIONS[before]:
                raise ValueError(f'Invalid state transition: {before} -> {target_state}')
            if target_state in {'approved', 'rejected'} and row['reviewer_id'] and actor_id != row['reviewer_id']:
                raise PermissionError('Only the assigned reviewer may approve or reject this report')
            reviewer = row['reviewer_id'] or (actor_id if target_state in {'approved', 'rejected'} else None)
            conn.execute(
                '''UPDATE week6_reports SET state=%s, reviewer_id=%s, updated_at=%s
                   WHERE report_id=%s''',
                (target_state, reviewer, now_utc(), report_id),
            )
            event = self._insert_audit(
                conn, report_id, actor_id, f'transition:{target_state}', before, target_state, details
            )
        self._export_audit(event)
        return self.get_report(report_id)

    def get_report(self, report_id):
        with self._connect() as conn:
            row = conn.execute(
                'SELECT * FROM week6_reports WHERE report_id=%s', (report_id,)
            ).fetchone()
        if row is None:
            raise KeyError(f'Report not found: {report_id}')
        result = dict(row)
        result['report'] = result.pop('report_json')
        return result

    def record_approved_action(self, report_id, actor_id, action):
        if action not in {'send', 'update'}:
            raise ValueError('Unsupported approved action')
        event = None
        with self._connect() as conn:
            row = conn.execute(
                'SELECT state FROM week6_reports WHERE report_id=%s FOR UPDATE', (report_id,)
            ).fetchone()
            if row is None:
                raise KeyError(f'Report not found: {report_id}')
            if row['state'] != 'approved':
                raise PermissionError(f'Action blocked: report state is {row["state"]}')
            event = self._insert_audit(conn, report_id, actor_id, action, 'approved', 'approved')
        self._export_audit(event)

    def list_reports(self, limit=100):
        """Return the most recently updated reports for the Week 6 dashboard."""
        limit = max(1, min(int(limit), 500))
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT report_id, project_key, sprint_id, state, reviewer_id,
                          report_json, created_at, updated_at
                   FROM week6_reports ORDER BY updated_at DESC LIMIT %s""",
                (limit,),
            ).fetchall()
        results = []
        for row in rows:
            item = dict(row)
            item["report"] = item.pop("report_json")
            results.append(item)
        return results

    def list_audit(self, report_id):
        with self._connect() as conn:
            rows = conn.execute(
                '''SELECT audit_id, report_id, actor_id, action, from_state, to_state,
                          event_timestamp, details_json
                   FROM week6_audit_log WHERE report_id=%s ORDER BY audit_id''',
                (report_id,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item['timestamp'] = item.pop('event_timestamp').isoformat()
            item['details'] = item.pop('details_json')
            result.append(item)
        return result
