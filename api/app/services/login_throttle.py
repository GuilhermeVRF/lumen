import threading
import time
from collections import defaultdict, deque

MAX_FAILURES = 5
WINDOW_SECONDS = 15 * 60


class LoginThrottle:
    """In-memory limiter of failed logins per e-mail.

    Lumen runs as a single API process for one user, so process memory is enough;
    a restart clears the counters, which is acceptable for this threat model.
    """

    def __init__(self, max_failures: int = MAX_FAILURES, window_seconds: int = WINDOW_SECONDS):
        self._max_failures = max_failures
        self._window_seconds = window_seconds
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def is_blocked(self, key: str) -> bool:
        """Whether ``key`` reached the failure limit inside the window."""
        with self._lock:
            return len(self._recent_failures(key)) >= self._max_failures

    def record_failure(self, key: str) -> None:
        """Register one failed attempt for ``key``."""
        with self._lock:
            self._recent_failures(key).append(time.monotonic())

    def reset(self, key: str) -> None:
        """Forget the failures of ``key`` after a successful login."""
        with self._lock:
            self._failures.pop(key, None)

    def clear(self) -> None:
        """Forget every recorded failure."""
        with self._lock:
            self._failures.clear()

    def _recent_failures(self, key: str) -> deque[float]:
        failures = self._failures[key]
        cutoff = time.monotonic() - self._window_seconds
        while failures and failures[0] < cutoff:
            failures.popleft()
        return failures


login_throttle = LoginThrottle()
