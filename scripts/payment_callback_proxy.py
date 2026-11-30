"""Local, VNPay-only ingress for an explicitly authorized sandbox tunnel.

No settings/.env loading. Run with the backend virtualenv; never tunnel API port 58000 directly.
"""

from __future__ import annotations

import httpx
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse, Response
from starlette.routing import Route

VNPAY_PATH = "/api/v1/account/billing/webhooks/vnpay"
UPSTREAM = f"http://127.0.0.1:58000{VNPAY_PATH}"
MAX_QUERY_BYTES = 8192
SAFE_HEADERS = {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


def create_callback_app(*, transport: httpx.AsyncBaseTransport | None = None) -> Starlette:
    async def landing(request: Request) -> Response:
        return PlainTextResponse(
            "FocusFlow — môi trường kiểm thử VNPay. Không dùng để thanh toán thật.\n",
            headers=SAFE_HEADERS,
        )

    async def forward_ipn(request: Request) -> Response:
        if request.method != "GET":
            return Response(status_code=405, headers=SAFE_HEADERS)
        query = request.scope["query_string"]
        if len(query) > MAX_QUERY_BYTES:
            return Response(status_code=414, headers=SAFE_HEADERS)
        # Keep encoded query bytes intact for VNPay signature verification downstream.
        url = httpx.URL(UPSTREAM).copy_with(query=query)
        try:
            async with httpx.AsyncClient(
                transport=transport, timeout=30.0, trust_env=False, follow_redirects=False
            ) as client:
                upstream = await client.get(url)
        except httpx.HTTPError:
            return PlainTextResponse("Sandbox backend unavailable", status_code=502)
        # Never redirect to another host or forward backend cookies to a caller.
        if upstream.status_code != 200 or len(upstream.content) > 8192:
            return PlainTextResponse("Sandbox backend unavailable", status_code=502)
        return Response(
            content=upstream.content,
            status_code=upstream.status_code,
            media_type="application/json",
            headers=SAFE_HEADERS,
        )

    app = Starlette(
        debug=False,
        routes=[
            Route("/", landing, methods=["GET"]),
            Route(VNPAY_PATH, forward_ipn, methods=["GET"]),
        ],
    )
    app.router.redirect_slashes = False
    return app


if __name__ == "__main__":
    import uvicorn

    # Callback queries contain signatures. Never enable access/debug logging here.
    uvicorn.run(
        create_callback_app(),
        host="127.0.0.1",
        port=58080,
        access_log=False,
        log_level="warning",
        proxy_headers=False,
    )
