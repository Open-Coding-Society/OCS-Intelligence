"""The gateway's optional Rig 2 lane: own upstream, own stored key. No GPU / no network."""

import unittest
from unittest import mock

from fastapi.testclient import TestClient
from starlette.requests import ClientDisconnect

from gateway import lanes as gateway_lanes
from gateway import main as gateway_main
from gateway.config import settings

BRIDGE_KEY = "gateway-bridge-key"
RIG1_KEY = "rig1-key"
RIG2_KEY = "rig2-key"
RIG2_URL = "http://rig2.test:9000"
RIG2_MODEL = "qwen3.6:35b-a3b"


def rig2_settings():
    return mock.patch.multiple(
        settings,
        GATEWAY_INBOUND_API_KEY=BRIDGE_KEY,
        RIG1_UPSTREAM_API_KEY=RIG1_KEY,
        RIG2_MODEL_ALIAS=RIG2_MODEL,
        RIG2_UPSTREAM_URL=RIG2_URL,
        RIG2_UPSTREAM_API_KEY=RIG2_KEY,
        RIG2_INFLIGHT=2,
    )


class Rig2LaneTests(unittest.TestCase):
    def test_no_rig2_lane_by_default(self):
        with mock.patch.object(settings, "RIG2_MODEL_ALIAS", ""):
            self.assertNotIn(RIG2_MODEL, gateway_lanes._lanes())

    def test_rig2_lane_has_its_own_upstream_and_key(self):
        with rig2_settings():
            built = gateway_lanes._lanes()
        lane = built[RIG2_MODEL]
        self.assertEqual((lane.upstream_url, lane.upstream_key), (RIG2_URL, RIG2_KEY))
        self.assertEqual(lane.inflight_limit, 2)
        rig1 = built[settings.GROUP_A_MODEL_ALIAS]
        self.assertEqual((rig1.upstream_url, rig1.upstream_key), (settings.UPSTREAM_URL, RIG1_KEY))


class Rig2RoutingTests(unittest.TestCase):
    def setUp(self):
        patcher = rig2_settings()
        patcher.start()
        self.addCleanup(patcher.stop)
        lanes_patch = mock.patch.dict(gateway_main.lanes, gateway_lanes._lanes(), clear=True)
        lanes_patch.start()
        self.addCleanup(lanes_patch.stop)
        self.client = TestClient(gateway_main.app)
        self.auth = {"Authorization": f"Bearer {BRIDGE_KEY}"}

    def _chat(self, model):
        calls = []

        async def fake_blocking(path, body, api_key, base_url=None):
            calls.append((api_key, base_url))
            return 200, {"ok": True}

        with mock.patch.object(gateway_main, "proxy_blocking", fake_blocking):
            resp = self.client.post(
                "/v1/chat/completions", json={"model": model}, headers=self.auth
            )
        self.assertEqual(resp.status_code, 200)
        return calls

    def test_rig2_model_goes_to_rig2_with_stored_key(self):
        self.assertEqual(self._chat(RIG2_MODEL), [(RIG2_KEY, RIG2_URL)])

    def test_rig1_model_uses_its_private_credential(self):
        self.assertEqual(
            self._chat(settings.GROUP_A_MODEL_ALIAS), [(RIG1_KEY, settings.UPSTREAM_URL)]
        )

    def test_gateway_rejects_student_and_rig_keys(self):
        for key in ("student-key", RIG1_KEY, RIG2_KEY):
            with self.subTest(key=key):
                resp = self.client.post(
                    "/v1/chat/completions",
                    json={"model": RIG2_MODEL},
                    headers={"Authorization": f"Bearer {key}"},
                )
                self.assertEqual(resp.status_code, 401)

    def test_missing_bridge_key_fails_closed(self):
        with mock.patch.object(settings, "GATEWAY_INBOUND_API_KEY", ""):
            self.assertEqual(self.client.get("/v1/models", headers=self.auth).status_code, 401)
            with self.assertRaisesRegex(RuntimeError, "GATEWAY_INBOUND_API_KEY"):
                with TestClient(gateway_main.app):
                    pass

    def test_stream_requests_usage_and_routes_with_rig_key(self):
        async def fake_stream(path, body, api_key, base_url=None):
            self.assertEqual((api_key, base_url), (RIG2_KEY, RIG2_URL))
            self.assertEqual(body["stream_options"], {"include_usage": True})
            yield b'data: {"usage":{"prompt_tokens":17,"completion_tokens":5}}\n\n'
            yield b"data: [DONE]\n\n"

        with mock.patch.object(gateway_main, "proxy_streaming", fake_stream):
            resp = self.client.post(
                "/v1/chat/completions",
                json={
                    "model": RIG2_MODEL,
                    "stream": True,
                    "stream_options": {"include_usage": False},
                },
                headers=self.auth,
            )
        self.assertEqual(resp.status_code, 200)
        self.assertIn('"prompt_tokens":17', resp.text)
        self.assertEqual(gateway_main.lanes[RIG2_MODEL].occupancy, 0)

    def _models(self, rig2_result):
        async def fake_get(path, api_key, base_url=None):
            if base_url == RIG2_URL:
                self.assertEqual(api_key, RIG2_KEY)
                if isinstance(rig2_result, Exception):
                    raise rig2_result
                return rig2_result
            self.assertEqual(api_key, RIG1_KEY)
            return 200, {"object": "list", "data": [{"id": "qwen3.8:27b"}]}

        with mock.patch.object(gateway_main, "proxy_get", fake_get):
            resp = self.client.get("/v1/models", headers=self.auth)
        self.assertEqual(resp.status_code, 200)
        return [m["id"] for m in resp.json()["data"]]

    def test_models_lists_both_rigs(self):
        ids = self._models((200, {"data": [{"id": RIG2_MODEL}]}))
        self.assertEqual(ids, ["qwen3.8:27b", RIG2_MODEL])

    def test_models_survives_rig2_down(self):
        self.assertEqual(self._models(OSError("down")), ["qwen3.8:27b"])


class StreamingCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_disconnect_before_response_start_releases_reserved_waiter(self):
        lane = gateway_lanes.Lane("test", inflight=1, max_waiters=1)
        await lane.enter_line()
        response = gateway_main._handle_streaming(mock.Mock(), lane, {})

        async def closed_connection(_message):
            raise OSError("connection closed")

        with self.assertRaises(ClientDisconnect):
            await response(
                {"type": "http", "asgi": {"spec_version": "2.4"}},
                mock.AsyncMock(),
                closed_connection,
            )
        self.assertEqual(lane.occupancy, 0)

    async def test_disconnect_after_keepalive_frees_the_queued_slot(self):
        lane = gateway_lanes.Lane("test", inflight=1, max_waiters=1)
        request = mock.Mock(is_disconnected=mock.AsyncMock(return_value=False))
        await lane.enter_line()
        await lane.wait_blocking(request)
        await lane.enter_line()
        response = gateway_main._handle_streaming(request, lane, {})

        async def close_after_keepalive(message):
            if message["type"] == "http.response.body":
                self.assertEqual(message["body"], b": queued\n\n")
                raise OSError("connection closed")

        with mock.patch.object(settings, "KEEPALIVE_INTERVAL", 0.01):
            with self.assertRaises(ClientDisconnect):
                await response(
                    {"type": "http", "asgi": {"spec_version": "2.4"}},
                    mock.AsyncMock(),
                    close_after_keepalive,
                )
        self.assertEqual(lane.occupancy, 1)
        lane.release()


if __name__ == "__main__":
    unittest.main()
