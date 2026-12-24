import asyncio

import httpx
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from debagents.access import ApiAccess, MAX_BODY_BYTES


def test_api_bounds_and_private_access():
    async def handler(request):
        return JSONResponse({"bytes": len(await request.body())})

    app = Starlette(routes=[Route("/debates", handler, methods=["POST"])])
    secret = "local-test-value" * 3
    api = ApiAccess(app, ("http://localhost:5173",), token=secret, starts_per_minute=3)

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api), base_url="http://localhost") as client:
            assert (await client.post("/debates")).status_code == 401
            client.headers["Authorization"] = "Bearer " + secret
            assert (await client.post("/debates", headers={"Origin": "https://example.test"})).status_code == 403
            assert (await client.post("/debates", content=b"x" * (MAX_BODY_BYTES + 1))).status_code == 413
            assert (await client.post("/debates", json={"query": "example"})).json()["bytes"] > 0
            assert (await client.post("/debates")).status_code == 200
            assert (await client.post("/debates")).status_code == 200
            assert (await client.post("/debates")).status_code == 429
        public = ApiAccess(app, ())
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=public, client=("192.0.2.1", 5000)), base_url="http://localhost") as client:
            assert (await client.post("/debates")).status_code == 403

    asyncio.run(run())
