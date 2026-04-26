"""Tests for RequestContextMiddleware and current_request_origin contextvar."""

import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from openhands.app_server.utils.request_context import (
    RequestContextMiddleware,
    current_request_origin,
)


def _make_app() -> tuple[FastAPI, dict[str, str | None]]:
    """Build a FastAPI app that records the contextvar value during a request."""
    captured: dict[str, str | None] = {}

    app = FastAPI()
    app.add_middleware(RequestContextMiddleware)

    @app.get('/echo')
    async def echo() -> dict[str, str | None]:
        captured['origin'] = current_request_origin.get()
        return {'origin': captured['origin']}

    @app.get('/spawn')
    async def spawn() -> dict[str, str | None]:
        # Simulate background work spawned from a route handler. The
        # contextvar must propagate to the task because that's where
        # DockerSandboxService.start_sandbox actually runs.
        async def _record() -> None:
            captured['origin_in_task'] = current_request_origin.get()

        await asyncio.create_task(_record())
        return {'origin': captured.get('origin_in_task')}

    return app, captured


def test_origin_header_populates_contextvar():
    app, captured = _make_app()
    client = TestClient(app)

    response = client.get('/echo', headers={'origin': 'http://192.168.1.50:3000'})

    assert response.status_code == 200
    assert captured['origin'] == 'http://192.168.1.50:3000'


def test_missing_origin_leaves_contextvar_none():
    app, captured = _make_app()
    client = TestClient(app)

    # TestClient strips the Origin header by default; explicitly send only Host.
    response = client.get('/echo')

    assert response.status_code == 200
    # No browser Origin header → no origin captured. Server-to-server callers
    # must not be able to widen agent-server CORS just by reaching the API.
    assert captured['origin'] is None


def test_origin_propagates_to_spawned_tasks():
    app, captured = _make_app()
    client = TestClient(app)

    response = client.get('/spawn', headers={'origin': 'http://example.com'})

    assert response.status_code == 200
    assert captured['origin_in_task'] == 'http://example.com'


def test_contextvar_resets_between_requests():
    app, _ = _make_app()
    client = TestClient(app)

    client.get('/echo', headers={'origin': 'http://first.example'})
    # Without the middleware resetting the token, a subsequent request with
    # no Origin header would leak the previous value.
    response = client.get('/echo')

    assert response.json()['origin'] is None


@pytest.mark.asyncio
async def test_non_http_scope_passes_through():
    """Middleware tolerates non-HTTP ASGI scopes.

    Lifespan and websocket scopes don't carry HTTP headers in the same
    shape, so the middleware must pass them through without inspecting
    the headers list or setting the contextvar.
    """

    async def inner_app(scope, receive, send):
        # Simulate a lifespan event handler.
        await send({'type': 'lifespan.startup.complete'})

    middleware = RequestContextMiddleware(inner_app)

    sent: list[dict] = []

    async def send(message):
        sent.append(message)

    async def receive():
        return {'type': 'lifespan.startup'}

    await middleware({'type': 'lifespan'}, receive, send)
    assert sent == [{'type': 'lifespan.startup.complete'}]
