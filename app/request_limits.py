from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


MAX_API_BODY_BYTES = 512 * 1024


class LimitAPIRequestBody:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (scope["type"] != "http" or not scope["path"].startswith("/api/")
                or scope["method"] not in {"POST", "PUT", "PATCH"}):
            await self.app(scope, receive, send)
            return

        limit = JSONResponse({"detail": "Request body exceeds 512 KiB"}, status_code=413)
        size = Headers(scope=scope).get("content-length", "")
        numeric_size = size.lstrip("0") or "0"
        if size.isascii() and size.isdecimal() and (len(numeric_size) > 6 or int(numeric_size) > MAX_API_BODY_BYTES):
            await limit(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_API_BODY_BYTES:
                await limit(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        delivered = False

        async def read_body():
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, read_body, send)
