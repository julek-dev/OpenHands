"""Request-scoped context for cross-cutting metadata.

Captures the origin (scheme://host[:port]) of the current HTTP request in a
``contextvars.ContextVar`` so that downstream code — including background
tasks spawned via ``asyncio.create_task`` from the request handler — can
discover where the user is accessing the server from. Used to auto-configure
CORS for agent-server containers when OpenHands is reached from a non-
localhost origin (e.g. a LAN IP).
"""

from __future__ import annotations

import contextvars

from starlette.types import ASGIApp, Receive, Scope, Send

current_request_origin: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    'current_request_origin', default=None
)


def _origin_from_scope(scope: Scope) -> str | None:
    """Return the browser-supplied ``Origin`` header, if any.

    Only browsers attach this header (and only for CORS-relevant requests),
    which is exactly when we want to thread the value through to agent-server
    CORS configuration. Server-to-server clients that omit ``Origin`` should
    not influence CORS allowlists, so we deliberately do not fall back to
    ``Host`` here — that would let any HTTP client widen the allowlist.
    """
    for key, value in scope.get('headers', ()):
        if key.decode('latin-1').lower() == 'origin':
            return value.decode('latin-1') or None
    return None


class RequestContextMiddleware:
    """ASGI middleware that publishes the current request's origin.

    Implemented at the raw ASGI layer (rather than via
    ``BaseHTTPMiddleware``) so that ``ContextVar`` mutations propagate
    reliably to the route handler and any tasks it spawns.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope['type'] != 'http':
            await self.app(scope, receive, send)
            return

        token = current_request_origin.set(_origin_from_scope(scope))
        try:
            await self.app(scope, receive, send)
        finally:
            current_request_origin.reset(token)
