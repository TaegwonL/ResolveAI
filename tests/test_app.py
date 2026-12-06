from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app


pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as test_client:
        yield test_client


async def test_homepage_serves_workspace(client: AsyncClient):
    response = await client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert '<html lang="en">' in response.text
    assert "<title>Overview | ResolveAI</title>" in response.text
    assert 'href="/static/styles.css"' in response.text
    assert 'src="/static/health.js"' in response.text
    assert 'id="health-status"' in response.text


async def test_health_endpoint_returns_liveness(client: AsyncClient):
    response = await client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "resolveai"}


@pytest.mark.parametrize(
    ("url", "content_type"),
    [("/static/styles.css", "text/css"), ("/static/health.js", "javascript")],
)
async def test_workspace_assets_are_served(client: AsyncClient, url: str, content_type: str):
    response = await client.get(url)

    assert response.status_code == 200
    assert content_type in response.headers["content-type"]
    assert response.content


async def test_api_schema_exposes_health_route(client: AsyncClient):
    response = await client.get("/openapi.json")

    assert response.status_code == 200
    assert "/api/health" in response.json()["paths"]
    assert (await client.get("/docs")).status_code == 200
