"""Basic request protection for the public demo."""
import asyncio
import os
import time
from collections import deque
from starlette.responses import JSONResponse


class RequestGuard:
    def __init__(self, app):
        self.app = app
        self.clients = {}
        self.inflight = 0

    async def __call__(self, scope, receive, original_send):
        if (
            scope["type"] != "http"
            or os.getenv("PUBLIC_DEMO", "0") != "1"
        ):
            await self.app(scope, receive, original_send)
            return

        method = scope["method"]
        path = scope["path"]

        async def send(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", ()),
                                      (b"cache-control", b"no-store"),
                                      (b"referrer-policy", b"no-referrer")]
            await original_send(message)

        if method == "GET" and path in ("/", "/status"):
            await self.app(scope, receive, send)
            return

        async def reject(status, message):
            response = JSONResponse(
                {"detail": message}, status_code=status
            )
            await response(scope, receive, send)

        # Browser defense only. Direct clients can omit Fetch Metadata.
        if dict(scope["headers"]).get(b"sec-fetch-site") == b"cross-site":
            await reject(403, "Open the demo directly to practice.")
            return

        now = time.monotonic()

        for key in list(self.clients):
            if now - self.clients[key][-1] >= 60:
                del self.clients[key]

        client = scope.get("client")
        ip = client[0] if client else "unknown"

        if ip not in self.clients:
            if len(self.clients) >= 2000:
                await reject(429, "Demo busy. Try again shortly.")
                return
            self.clients[ip] = deque()

        recent = self.clients[ip]

        while recent and now - recent[0] >= 60:
            recent.popleft()

        if len(recent) >= 30:
            await reject(429, "Too many requests. Wait a minute.")
            return

        recent.append(now)

        if method in ("POST", "PUT", "PATCH"):
            maximum = 32_000 if path.startswith("/grade/") else 6_000_000
            lengths = [v for k, v in scope["headers"] if k.lower() == b"content-length"]
            raw = lengths[0] if lengths else b"0"
            if len(lengths) > 1 or not raw.isdigit() or len(raw) > 20:
                await reject(400, "Invalid request length.")
                return

            if int(raw) > maximum:
                await reject(413, "Request is too large.")
                return

            # One event loop per worker. Hold the slot through form parsing
            # and processing, not just until the last network chunk arrives.
            if self.inflight >= 3:
                await reject(429, "Demo busy. Try again shortly.")
                return
            self.inflight += 1
            try:
                await self._upload(scope, receive, send, maximum, reject)
            finally:
                self.inflight -= 1
            return

        await self.app(scope, receive, send)

    async def _upload(self, scope, receive, send, maximum, reject):
        buffer = bytearray()
        deadline = time.monotonic() + 30
        try:
            while True:
                message = await asyncio.wait_for(receive(), deadline - time.monotonic())

                if message["type"] == "http.disconnect":
                    return

                chunk = message.get("body", b"")
                if len(buffer) + len(chunk) > maximum:
                    await reject(413, "Request is too large.")
                    return

                buffer.extend(chunk)

                if not message.get("more_body", False):
                    break

        except TimeoutError:
            await reject(408, "Upload timed out. Try again.")
            return

        body = bytes(buffer)
        del buffer

        async def replay():
            nonlocal body
            if body is None:
                return await receive()
            data, body = body, None
            return {"type": "http.request", "body": data, "more_body": False}

        await self.app(scope, replay, send)
