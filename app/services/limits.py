"""
Enkla gränser mot gissning av lösenord och skenande AI-kostnader. De hålls i
minnet, vilket räcker så länge backend körs som en enda process.
"""

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


class SlidingWindow:
    def __init__(self, limit: int, seconds: int):
        self.limit = limit
        self.seconds = seconds
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque:
        hits = self.hits[key]

        while hits and hits[0] <= now - self.seconds:
            hits.popleft()

        return hits

    def is_blocked(self, key: str) -> bool:
        with self.lock:
            return len(self._prune(key, time.monotonic())) >= self.limit

    def add(self, key: str) -> None:
        with self.lock:
            now = time.monotonic()
            self._prune(key, now).append(now)

    def clear(self, key: str) -> None:
        with self.lock:
            self.hits.pop(key, None)


# Misslyckade inloggningar per e-postadress och per IP-adress
LOGIN_FAILURES_BY_EMAIL = SlidingWindow(limit=10, seconds=15 * 60)
LOGIN_FAILURES_BY_IP = SlidingWindow(limit=30, seconds=15 * 60)

SIGNUPS_BY_IP = SlidingWindow(limit=10, seconds=60 * 60)

ASSISTANT_QUESTIONS = SlidingWindow(limit=200, seconds=24 * 60 * 60)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "okänd"


def too_many_attempts() -> HTTPException:
    return HTTPException(
        status_code=429,
        detail="För många försök. Vänta en stund och försök igen.",
    )
