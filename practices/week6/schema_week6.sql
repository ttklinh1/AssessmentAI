-- Run against the existing aibootcamp PostgreSQL database.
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
CREATE INDEX IF NOT EXISTS idx_week6_reports_project_sprint ON week6_reports(project_key, sprint_id);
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
CREATE INDEX IF NOT EXISTS idx_week6_audit_report_id ON week6_audit_log(report_id, audit_id);
