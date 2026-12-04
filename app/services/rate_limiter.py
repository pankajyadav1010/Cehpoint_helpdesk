"""Process-local sliding-window rate limiter for public ticket submissions."""

from collections import defaultdict, deque
import logging
import threading
import time

from app.config import get_settings

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-key sliding-window rate limiter.

    Note: State is process-local (appropriate for single-process SQLite deployments;
    multi-worker deployments would require a shared store).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = defaultdict(deque)

    def check_and_record(
        self,
        key: str,
        *,
        limit: int | None = None,
        window_seconds: int | None = None,
        now_monotonic: float | None = None,
    ) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds). Fails open if state errors."""
        try:
            settings = get_settings()
            max_requests = settings.public_ticket_rate_limit if limit is None else limit
            window = (
                settings.public_ticket_rate_window_seconds
                if window_seconds is None
                else window_seconds
            )
            now = time.monotonic() if now_monotonic is None else now_monotonic
            cutoff = now - window

            with self._lock:
                bucket = self._events[key]
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()
                if len(bucket) >= max_requests:
                    retry_after = max(1, int(bucket[0] + window - now) + 1)
                    return False, retry_after
                bucket.append(now)
                return True, 0
        except Exception as exc:  # pragma: no cover - defensive fail-open
            logger.warning("Rate limiter error (%s); failing open.", type(exc).__name__)
            return True, 0

    def reset(self) -> None:
        """Clear all recorded timestamps (useful in tests)."""
        with self._lock:
            self._events.clear()


public_ticket_rate_limiter = SlidingWindowRateLimiter()
