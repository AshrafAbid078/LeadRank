import asyncio

from httpx import ASGITransport, AsyncClient, Response

from app.main import app


def test_openapi_document_is_available() -> None:
    async def fetch_openapi() -> Response:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.get("/openapi.json")

    response = asyncio.run(fetch_openapi())

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "LeadRank API"
