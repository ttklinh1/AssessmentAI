import pytest

from app.retry import RetryExhausted, bounded_retry


def test_retry_then_success():
    calls = {"n": 0}
    def operation():
        calls["n"] += 1
        if calls["n"] < 3:
            raise TimeoutError("private URL or details")
        return "ok"
    result = bounded_retry(operation, max_attempts=3, base_delay=0, sleep=lambda _: None)
    assert result == "ok"
    assert calls["n"] == 3


def test_retry_exhaustion_is_bounded():
    calls = {"n": 0}
    def operation():
        calls["n"] += 1
        raise TimeoutError("timeout")
    with pytest.raises(RetryExhausted):
        bounded_retry(operation, max_attempts=2, base_delay=0, sleep=lambda _: None)
    assert calls["n"] == 2


def test_non_transient_exception_not_retried():
    calls = {"n": 0}
    def operation():
        calls["n"] += 1
        raise PermissionError("forbidden")
    with pytest.raises(PermissionError):
        bounded_retry(operation, max_attempts=3, sleep=lambda _: None)
    assert calls["n"] == 1
