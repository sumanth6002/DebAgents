import os
from collections import deque
from hmac import compare_digest
from ipaddress import ip_address
from time import monotonic

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

LOCAL_ORIGINS = ("http://localhost:3000", "http://localhost:5173", "http://127.0.0.1:5173")
MAX_BODY_BYTES = 32_768


def setting_list(name, default):
    value = os.getenv(name)
    return tuple(item.strip() for item in value.split(",") if item.strip()) if value is not None else default


def loopback(scope):
    try:
        return bool(scope.get("client") and ip_address(scope["client"][0]).is_loopback)
    except ValueError:
        return False


class ApiAccess:
    """Single-owner API access, with bounded input and start rate."""

    def __init__(self, app, allowed_origins, token=None, starts_per_minute=24):
        self.app = app
        self.origins = allowed_origins
        self.token = token
        self.starts_per_minute = starts_per_minute
        self.recent = deque()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = Headers(scope=scope)
        method = scope["method"]

        async def reject(status, message, extra=None):
            await JSONResponse({"detail": message}, status, headers=extra)(scope, receive, send)

        if self.token:
            sent = headers.get("authorization", "").encode("utf-8")
            if not compare_digest(sent, f"Bearer {self.token}".encode("utf-8")):
                await reject(401, "Authentication required.", {"WWW-Authenticate": "Bearer"})
                return
        elif not loopback(scope):
            await reject(403, "This API accepts local connections only.")
            return
        if method != "POST":
            await self.app(scope, receive, send)
            return
        if headers.get("origin") and headers["origin"] not in self.origins:
            await reject(403, "This request origin is not allowed.")
            return
        raw_length = headers.get("content-length")
        if raw_length and (not raw_length.isdecimal() or len(raw_length) > 10 or int(raw_length) > MAX_BODY_BYTES):
            await reject(413, "Request body is too large.")
            return
        now = monotonic()
        while self.recent and self.recent[0] <= now - 60:
            self.recent.popleft()
        if len(self.recent) >= self.starts_per_minute:
            await reject(429, "Too many execution requests. Try again in a minute.", {"Retry-After": "60"})
            return
        self.recent.append(now)

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_BODY_BYTES:
                await reject(413, "Request body is too large.")
                return
            body.extend(chunk)
            if not message.get("more_body"):
                break
        delivered = False

        async def bounded_receive():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, bounded_receive, send)
