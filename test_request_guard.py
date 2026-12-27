import unittest
import asyncio
from unittest.mock import AsyncMock, patch
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from request_guard import RequestGuard


class RequestGuardTests(unittest.TestCase):

    def setUp(self):
        self.env = patch.dict(
            "os.environ", {"PUBLIC_DEMO": "1"}
        )
        self.env.start()
        self.addCleanup(self.env.stop)

        app = FastAPI()
        app.add_middleware(RequestGuard)

        @app.get("/status")
        def status():
            return {"ok": True}

        @app.post("/upload")
        async def upload(request: Request):
            return {"size": len(await request.body())}

        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_normal_request(self):
        r = self.client.post("/upload", content=b"hello")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["size"], 5)

    def test_oversized_request(self):
        r = self.client.post(
            "/upload", content=b"x" * 6_000_001
        )
        self.assertEqual(r.status_code, 413)

    def test_invalid_length(self):
        r = self.client.post(
            "/upload",
            content=b"hello",
            headers={"Content-Length": "invalid"}
        )
        self.assertEqual(r.status_code, 400)

    def test_cross_site_form_blocked(self):
        r = self.client.post("/upload", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(r.status_code, 403)

    def test_answer_size_limit(self):
        r = self.client.post("/grade/demo/0", content=b"x"*32_001)
        self.assertEqual(r.status_code, 413)

    def test_rate_limit(self):
        for _ in range(30):
            r = self.client.post("/upload", content=b"x")
            self.assertEqual(r.status_code, 200)
        r = self.client.post("/upload", content=b"x")
        self.assertEqual(r.status_code, 429)

    def test_health_check_exempt(self):
        for _ in range(35):
            self.assertEqual(
                self.client.get("/status").status_code, 200
            )

    def test_local_mode(self):
        with patch.dict("os.environ", {"PUBLIC_DEMO": "0"}):
            for _ in range(35):
                r = self.client.post("/upload", content=b"x")
                self.assertEqual(r.status_code, 200)


class StreamTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        env = patch.dict("os.environ", PUBLIC_DEMO="1")
        env.start()
        self.addCleanup(env.stop)
        self.scope = dict(type="http", method="POST", path="/upload",
                          client=("192.0.2.1", 10), headers=[])
        self.app = AsyncMock()
        self.guard = RequestGuard(self.app)
        self.send = AsyncMock()

    def status(self):
        return self.send.await_args_list[0].args[0]["status"]

    async def test_stream_overflow(self):
        for headers in ([], [(b"content-length", b"1")]):
            self.send.reset_mock()
            receive = AsyncMock(side_effect=[
                dict(type="http.request", body=b"x"*6_000_000, more_body=True),
                dict(type="http.request", body=b"x", more_body=True),
            ])
            await self.guard(dict(self.scope, headers=headers), receive, self.send)
            self.assertEqual(self.status(), 413)
            self.assertEqual(receive.await_count, 2)
            self.app.assert_not_awaited()
            self.assertEqual(self.guard.inflight, 0)

    async def test_stream_replayed_once(self):
        receive = AsyncMock(side_effect=[
            dict(type="http.request", body=b"abc", more_body=True),
            dict(type="http.request", body=b"def"),
            dict(type="http.disconnect"),
        ])
        await self.guard(self.scope, receive, self.send)
        replay = self.app.await_args.args[1]
        self.assertEqual(await replay(), dict(type="http.request", body=b"abcdef", more_body=False))
        self.assertEqual(await replay(), dict(type="http.disconnect"))

    async def test_disconnect_and_timeout_release_slots(self):
        await self.guard(self.scope, AsyncMock(return_value=dict(type="http.disconnect")), self.send)
        self.assertEqual(self.guard.inflight, 0)
        await self.guard(self.scope, AsyncMock(side_effect=TimeoutError), self.send)
        self.assertEqual(self.status(), 408)
        self.assertEqual(self.guard.inflight, 0)
        self.app.assert_not_awaited()

    async def test_saturated_uploads_reject_before_reading(self):
        ready, release = asyncio.Event(), asyncio.Event()
        async def blocked():
            if self.guard.inflight == 3:
                ready.set()
            await release.wait()
            return {"type": "http.disconnect"}
        tasks = [asyncio.create_task(self.guard(self.scope, blocked, self.send)) for _ in range(3)]
        try:
            await asyncio.wait_for(ready.wait(), 2)
            receive = AsyncMock()
            await self.guard(self.scope, receive, self.send)
            self.assertEqual(self.status(), 429)
            receive.assert_not_awaited()
        finally:
            release.set()
            await asyncio.gather(*tasks)
        self.assertEqual(self.guard.inflight, 0)

    async def test_rate_window_peer_isolation_and_forwarded_headers(self):
        with patch("request_guard.time") as clock:
            clock.monotonic.return_value = 100
            for i in range(31):
                headers = [(b"x-forwarded-for", str(i).encode())]
                await self.guard(dict(self.scope, method="GET", headers=headers), None, self.send)
            self.assertEqual(self.status(), 429)
            self.assertEqual(self.app.await_count, 30)
            await self.guard(dict(self.scope, method="GET", client=("192.0.2.2", 1)), None, self.send)
            self.assertEqual(self.app.await_count, 31)
            clock.monotonic.return_value = 160
            await self.guard(dict(self.scope, method="GET"), None, self.send)
            self.assertEqual(self.app.await_count, 32)


if __name__ == "__main__":
    unittest.main()
