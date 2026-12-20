"""Request limit (WBS-2.4, NFR-15): over 100 requests a minute answer 429.

A client is the signed-in member (user ID from a valid access token) or,
without one, the IP address. On Render it comes from CF-Connecting-IP, which
Render's Cloudflare proxy always sets itself: a client can write its own values into
X-Forwarded-For, the header Uvicorn reads (--proxy-headers). The window slides: a request counts
for 60 seconds after it was made.

The counters live in memory. That is correct because the backend runs as
exactly one instance (Design Specification D6); several instances would need a
shared store. WebSocket traffic and /health are not counted.
"""

import json
import math
import os
import time
from collections import deque
from collections.abc import Callable

from app.auth import tokens

DEFAULT_LIMIT = 100
WINDOW_SECONDS = 60.0
EXEMPT_PATHS = frozenset({"/health"})
# Above this many tracked clients, idle ones are dropped so memory stays small.
SWEEP_THRESHOLD = 10_000

RATE_LIMITED_BODY = {
    "detail": {
        "code": "RATE_LIMITED",
        "message": "Too many requests. Wait a moment and try again.",
    }
}


def limit_per_minute() -> int:
    return int(os.getenv("RATE_LIMIT_PER_MINUTE", str(DEFAULT_LIMIT)))


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def reset(self) -> None:
        self._hits.clear()

    def hit(self, key: str, limit: int) -> float | None:
        """Counts a request; returns None if allowed, else the seconds to wait."""
        now = self._clock()
        start = now - WINDOW_SECONDS
        hits = self._hits.get(key)
        if hits is None:
            if len(self._hits) >= SWEEP_THRESHOLD:
                self._sweep(start)
            hits = self._hits[key] = deque()
        while hits and hits[0] <= start:
            hits.popleft()
        if len(hits) >= limit:
            return hits[0] + WINDOW_SECONDS - now
        hits.append(now)
        return None

    def _sweep(self, start: float) -> None:
        for key in [k for k, hits in self._hits.items() if not hits or hits[-1] <= start]:
            del self._hits[key]


limiter = RateLimiter()


def _client_address(scope: dict) -> str:
    if os.getenv("RENDER"):  # set by Render; elsewhere any client could send the header
        for name, value in scope.get("headers", []):
            if name == b"cf-connecting-ip" and value.strip():
                return value.decode("latin-1").strip()
    client = scope.get("client")
    return client[0] if client else "unknown"


def client_key(scope: dict) -> str:
    for name, value in scope.get("headers", []):
        if name == b"authorization":
            scheme, _, token = value.decode("latin-1").partition(" ")
            if scheme.lower() == "bearer" and token:
                try:
                    return f"user:{tokens.decode_access_token(token.strip()).user_id}"
                except (tokens.TokenError, RuntimeError):  # RuntimeError: no JWT_SECRET
                    break  # an invalid token counts against the IP address
    return f"ip:{_client_address(scope)}"


class RateLimitMiddleware:
    """Pure ASGI middleware; answers 429 RATE_LIMITED with Retry-After."""

    def __init__(self, app, limiter: RateLimiter = limiter):
        self.app = app
        self.limiter = limiter

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return
        wait = self.limiter.hit(client_key(scope), limit_per_minute())
        if wait is None:
            await self.app(scope, receive, send)
            return
        body = json.dumps(RATE_LIMITED_BODY).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 429,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                    (b"retry-after", str(max(1, math.ceil(wait))).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
