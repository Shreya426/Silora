from collections import OrderedDict
from time import monotonic

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send


class RequestLimits:
    """Bound mutation bodies and burst rates per peer, before multipart parsing."""

    def __init__(self, app: ASGIApp):
        self.app = app
        self.windows: OrderedDict[str, tuple[float, int]] = OrderedDict()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] in {"POST", "PATCH", "GET"}
            and scope["path"] != "/health"
        ):
            peer = (scope.get("client") or ("local",))[0]
            reading = scope["method"] == "GET"
            peer = ("read:" if reading else "write:") + peer
            now = monotonic()
            start, count = self.windows.pop(peer, (now, 0))
            if now - start >= 60:
                start, count = now, 0
            self.windows[peer] = (start, count + 1)
            if len(self.windows) > 4096:
                self.windows.popitem(last=False)
            headers = Headers(scope=scope)
            length = headers.get("content-length", "")
            limit = 25_065_536 if scope["path"].endswith("/documents") else 65536
            if count >= (360 if reading else 90):
                await JSONResponse(
                    {"detail": "Too many changes. Retry in a minute."},
                    429,
                    headers={"Retry-After": "60"},
                )(scope, receive, send)
                return
            if not reading and (
                "transfer-encoding" in headers
                or not length.isdecimal()
                or len(length) > 12
                or int(length) > limit
            ):
                await JSONResponse(
                    {"detail": "A bounded request body is required. Files must be at most 25 MB."},
                    413,
                )(scope, receive, send)
                return
        await self.app(scope, receive, send)
