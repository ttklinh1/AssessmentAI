from app import search as search_module


class FakeConnection:
    def __init__(self):
        self.sql = ''
        self.params = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params):
        self.sql = sql
        self.params = params
        return self

    def fetchall(self):
        return [{'project_id': 'ALPHA', 'document_id': 'REQ-01', 'similarity': 0.9}]


class FakeConnectionContext:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self.connection

    def __exit__(self, *args):
        return False


def test_project_acl_is_in_sql_before_order_and_limit(monkeypatch):
    fake = FakeConnection()
    monkeypatch.setattr(search_module, 'get_connection', lambda: FakeConnectionContext(fake))
    rows = search_module.search_chunks([0.1, 0.2], ['ALPHA'], top_k=5)
    sql = ' '.join(fake.sql.lower().split())
    assert 'where project_id = any(%s)' in sql
    assert sql.index('where project_id = any(%s)') < sql.index('order by') < sql.index('limit')
    assert fake.params[1] == ['ALPHA']
    assert all(row['project_id'] == 'ALPHA' for row in rows)


def test_empty_authorization_returns_no_results(monkeypatch):
    def fail_if_db_called():
        raise AssertionError('Database must not be queried without authorized projects')
    monkeypatch.setattr(search_module, 'get_connection', fail_if_db_called)
    assert search_module.search_chunks([0.1], [], top_k=5) == []
