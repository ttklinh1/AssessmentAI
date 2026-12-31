"""Phase 2: bounded retry for transient upstream failures."""
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class RetryExhausted(RuntimeError):
    pass


def bounded_retry(
    operation: Callable[[], T],
    *,
    max_attempts: int = 3,
    base_delay: float = 0.5,
    sleep: Callable[[float], None] = time.sleep,
    retryable_exceptions: tuple[type[BaseException], ...] = (TimeoutError, ConnectionError),
) -> T:
    if not 1 <= max_attempts <= 5:
        raise ValueError("max_attempts must be between 1 and 5")
    if not 0 <= base_delay <= 5:
        raise ValueError("base_delay must be between 0 and 5")
    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except retryable_exceptions as exc:
            if attempt == max_attempts:
                raise RetryExhausted(
                    f"Operation failed after {max_attempts} attempts"
                ) from exc
            sleep(base_delay * (2 ** (attempt - 1)))
    raise RetryExhausted("Operation failed")
